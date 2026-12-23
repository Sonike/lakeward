import json
import os
import re
from datetime import datetime, timezone
from pathlib import Path

# Runtime state (audit logs, rollback snapshots) lives outside the package so it survives
# reinstalls and works from site-packages. Override with ADF_MCP_HOME.
STATE_DIR = Path(os.environ.get("ADF_MCP_HOME") or Path.home() / ".lakeward" / "adf")
_LOG_DIR = STATE_DIR / "_logs"

# Keys whose values are secrets in ADF definitions (linked services, credentials) or in
# tool arguments. Matched case-insensitively anywhere in the key name.
_SECRET_KEY = re.compile(
    r"password|passwd|pwd|secret|token|connectionstring|accountkey|accesskey|apikey|"
    r"privatekey|sharedaccess|sasuri|serviceprincipalkey|credential|authorization|signature|cookie",
    re.IGNORECASE,
)
# Secrets inside free text: connection-string parts, SAS signatures, bearer tokens and
# user:password@ in URLs, e.g. in an error message or a non-secret field.
_SECRET_TEXT = [
    # key=value / key: value, any prefix (client_secret, db_password), quoted or not
    (re.compile(r"""(?i)([\w-]*(?:password|passwd|pwd|accountkey|accesskey|api[_-]?key|secret|token|sig)"""
                r"""["']?\s*[=:]\s*)("[^"]*"|'[^']*'|[^;&\s"',}]+)"""), r"\1[REDACTED]"),
    (re.compile(r"(?i)\bbearer\s+[A-Za-z0-9._~+/=-]+"), "Bearer [REDACTED]"),
    # everything before the last @ of a URL's authority: user:pass@, :pass@, token@
    (re.compile(r"""(?i)(\b[a-z][a-z0-9+.-]*://)[^/\s?#"']+@"""), r"\1[REDACTED]@"),
]
# A field that names a secret makes the value next to it secret too, e.g. a global
# parameter called db_password: {"name": "db_password", "value": ...}.
_NAME_KEYS = ("name", "global_parameter_name", "parameter_name")
_VALUE_KEYS = ("value", "defaultValue")
REDACTED = "[REDACTED]"


def _scrub(text: str) -> str:
    for pattern, replacement in _SECRET_TEXT:
        text = pattern.sub(replacement, text)
    return text


def redact(value, _named_secret: bool = False):
    """Copy of `value` with secrets replaced: any key that names a secret, the value of a
    field whose name says it is secret, every field of an ADF SecureString except its type,
    and secrets embedded in strings. Never logs a secret."""
    if isinstance(value, dict):
        if str(value.get("type", "")).lower() == "securestring":
            return {k: (v if k == "type" else REDACTED) for k, v in value.items()}
        named = _named_secret or any(
            isinstance(value.get(n), str) and _SECRET_KEY.search(value[n]) for n in _NAME_KEYS)
        return {
            k: REDACTED if v not in (None, "") and (_SECRET_KEY.search(str(k)) or (named and k in _VALUE_KEYS))
            else redact(v, named)
            for k, v in value.items()
        }
    if isinstance(value, list):
        return [redact(v, _named_secret) for v in value]
    if isinstance(value, str):
        return _scrub(value)
    return value


def log_call(name: str, arguments: dict, *, mutating: bool, duration_ms: float,
             result: dict | None = None, error: BaseException | None = None,
             blocked: bool = False, requires_confirmation: bool = False) -> None:
    """Appends one audit entry to logs/<YYYY-MM-DD>/audit.jsonl.

    `arguments` must be the caller-supplied args only (never the merged dict that
    includes `_CREDS`) so credentials never reach disk.

    `blocked`/`requires_confirmation` distinguish a tool call that returned an
    {"error": ...} or {"requires_confirmation": ...} dict (no raised exception, but
    also not a genuine success — e.g. a rejected miscased-field write, or the
    pre-delete rollback confirmation gate) from an actual successful mutation. Without
    these, both outcomes were previously indistinguishable from success under "result".
    """
    now = datetime.now(timezone.utc)
    day_dir = _LOG_DIR / now.strftime("%Y-%m-%d")
    day_dir.mkdir(parents=True, exist_ok=True)

    entry = {
        "timestamp": now.isoformat(),
        "tool": name,
        "mutating": mutating,
        "arguments": redact(arguments),
        "duration_ms": round(duration_ms, 1),
    }
    if error is not None:
        entry["error"] = _scrub(str(error))
    else:
        # Results of read-only tools (run output, activity input/output, definitions) are
        # data, not changes: the log records that they were read, not their content.
        if mutating:
            entry["result"] = redact(result)
        if blocked:
            entry["blocked"] = True
        if requires_confirmation:
            entry["requires_confirmation"] = True

    with (day_dir / "audit.jsonl").open("a", encoding="utf-8") as f:
        f.write(json.dumps(entry) + "\n")
