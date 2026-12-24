"""
Streamable HTTP transport, for self-hosting the server for a chatbot or agent.

The server acts as one identity (its own Azure login) for every caller, so every request
must carry the deployment's bearer token. Listens on localhost only.
"""

import contextlib
import hmac
import os
import secrets
import sys
from pathlib import Path

from mcp.server import Server
from mcp.server.streamable_http_manager import StreamableHTTPSessionManager
from starlette.applications import Starlette
from starlette.responses import JSONResponse
from starlette.routing import Route

TOKEN_ENV = "ADF_MCP_HTTP_TOKEN"
_MIN_TOKEN_LENGTH = 32


def load_or_create_token(state_dir: Path) -> tuple[str, Path | None]:
    """
    The bearer token: ADF_MCP_HTTP_TOKEN if set, else the one saved in the state folder,
    else a new random one saved there, readable only by the current user. Returns
    (token, path it was created at). Refuses to start on a missing, empty or short token.
    """
    if token := os.environ.get(TOKEN_ENV):
        _check_token(token, TOKEN_ENV)
        return token, None
    path = state_dir / "http-token"
    if path.exists():
        token = path.read_text(encoding="utf-8").strip()
        _check_token(token, str(path))
        return token, None
    state_dir.mkdir(parents=True, exist_ok=True)
    token = secrets.token_urlsafe(32)
    tmp = path.with_name(f"http-token.{secrets.token_hex(4)}.tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(token)
    _owner_only(tmp)
    os.replace(tmp, path)  # never a half-written token file
    return token, path


def _check_token(token: str, source: str) -> None:
    if len(token) < _MIN_TOKEN_LENGTH:
        sys.exit(f"lakeward-adf: the HTTP token from {source} must be at least {_MIN_TOKEN_LENGTH} characters")


def _owner_only(path: Path) -> None:
    """0o600 covers POSIX. On Windows it doesn't restrict reading, so replace the file's
    inherited permissions with full control for the current user only."""
    if os.name != "nt":
        return
    import subprocess
    user = os.environ.get("USERNAME", "")
    done = user and subprocess.run(
        ["icacls", str(path), "/inheritance:r", "/grant:r", f"{user}:F"],
        capture_output=True).returncode == 0
    if not done:
        print(f"lakeward-adf: couldn't restrict {path} to the current user; protect it, or set "
              f"{TOKEN_ENV} instead", file=sys.stderr)


class BearerAuth:
    """Rejects every HTTP request without `Authorization: Bearer <token>` (constant-time check)."""

    def __init__(self, app, token: str):
        if len(token) < _MIN_TOKEN_LENGTH:
            raise ValueError("HTTP token too short")
        self.app = app
        self._token = token.encode()

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http":
            header = dict(scope["headers"]).get(b"authorization", b"")
            given = header[7:] if header[:7].lower() == b"bearer " else b""
            if not given or not hmac.compare_digest(given, self._token):
                response = JSONResponse({"error": "unauthorized"}, status_code=401,
                                        headers={"WWW-Authenticate": "Bearer"})
                await response(scope, receive, send)
                return
        await self.app(scope, receive, send)


class _Endpoint:
    def __init__(self, manager: StreamableHTTPSessionManager):
        self.manager = manager

    async def __call__(self, scope, receive, send):
        await self.manager.handle_request(scope, receive, send)


def build_app(server: Server, token: str, **manager_options):
    """ASGI app serving MCP at /mcp behind the bearer token."""
    manager = StreamableHTTPSessionManager(app=server, **manager_options)

    @contextlib.asynccontextmanager
    async def lifespan(_app):
        async with manager.run():
            yield

    app = Starlette(routes=[Route("/mcp", endpoint=_Endpoint(manager), methods=["GET", "POST", "DELETE"])],
                    lifespan=lifespan)
    return BearerAuth(app, token)


def serve(server: Server, state_dir: Path, port: int) -> None:
    import uvicorn

    token, created = load_or_create_token(state_dir)
    if created:
        print(f"lakeward-adf: new HTTP token saved to {created}", file=sys.stderr)
    print(f"lakeward-adf: MCP over HTTP at http://127.0.0.1:{port}/mcp "
          "(send Authorization: Bearer <token>)", file=sys.stderr)
    uvicorn.run(build_app(server, token), host="127.0.0.1", port=port, log_level="warning")
