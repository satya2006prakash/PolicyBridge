"""Safe ASGI entrypoint for Vercel serverless deployment."""
from fastapi import FastAPI
from fastapi.responses import JSONResponse

try:
    from app.main import app  # noqa: F401
except Exception as exc:
    _err_msg = str(exc)
    if "@" in _err_msg:
        _err_msg = _err_msg.split("@")[-1]
    _summary = f"{type(exc).__name__}: {_err_msg}"

    app = FastAPI(title="PolicyBridge AI (Startup Error)")

    @app.api_route("/{path:path}", methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"])
    def _startup_failed(path: str = ""):
        return JSONResponse(
            status_code=503,
            content={"detail": "Backend startup failed", "error": _summary},
        )
