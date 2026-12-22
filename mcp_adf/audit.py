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
# tool arguments. Matched case-insensitively against the whole key name.
_SECRET_KEY = re.compile(
    r"password|passwd|pwd|secret|token|connectionstring|accountkey|accesskey|apikey|"
    r"privatekey|sharedaccess|sasuri|servicePrincipalKey|credential",
    re.IGNORECASE,
)
REDACTED = "[REDACTED]"


def redact(value):
    """Copy of `value` with secrets replaced: any key that names a secret, and the value of
    every ADF SecureString ({"type": "SecureString", "value": ...}). Never logs a secret."""
    if isinstance(value, dict):
        if value.get("type") == "SecureString" and "value" in value:
            return {**value, "value": REDACTED}
        return {k: REDACTED if _SECRET_KEY.search(str(k)) and v not in (None, "") else redact(v)
                for k, v in value.items()}
    if isinstance(value, list):
        return [redact(v) for v in value]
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
        entry["error"] = str(error)
    else:
        entry["result"] = redact(result)
        if blocked:
            entry["blocked"] = True
        if requires_confirmation:
            entry["requires_confirmation"] = True

    with (day_dir / "audit.jsonl").open("a", encoding="utf-8") as f:
        f.write(json.dumps(entry) + "\n")
