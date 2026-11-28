"""Loopback hardening: Host allow-list, POST origin/content-type check, headers."""

from collections.abc import Awaitable, Callable

from fastapi import FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import JSONResponse

HEADERS = {
    "Content-Security-Policy": (
        "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; "
        "frame-ancestors 'none'"
    ),
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
}
_ORIGINS = ("http://127.0.0.1:8765", "http://localhost:8765")
_DEV_ORIGIN = "http://localhost:5173"
_SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}

Next = Callable[[Request], Awaitable[Response]]


def add_security(app: FastAPI, dev: bool) -> None:
    allowed = {*_ORIGINS, _DEV_ORIGIN} if dev else set(_ORIGINS)

    # 422 without the default "input" echo: it may be unencodable (lone
    # surrogate -> 500) and need not be reflected back.
    @app.exception_handler(RequestValidationError)
    async def invalid(request: Request, exc: RequestValidationError) -> Response:
        detail = [{"loc": e["loc"], "msg": e["msg"]} for e in exc.errors()]
        return JSONResponse({"detail": detail}, status_code=422)

    # Registered first = innermost; Host and CORS checks run before it.
    @app.middleware("http")
    async def check_origin(request: Request, call_next: Next) -> Response:
        if request.method not in _SAFE_METHODS:
            origin = request.headers.get("origin")
            ctype = request.headers.get("content-type", "")
            if (origin is not None and origin not in allowed) or (
                ctype.split(";")[0].strip().lower() != "application/json"
            ):
                return JSONResponse({"detail": "forbidden"}, status_code=403)
        return await call_next(request)

    if dev:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=[_DEV_ORIGIN],
            allow_methods=["GET", "POST"],
            allow_headers=["Content-Type"],
        )
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost"])

    # Outermost: catches everything so 500s carry headers and no traceback is
    # re-raised to uvicorn's logger (spec P5).
    @app.middleware("http")
    async def harden(request: Request, call_next: Next) -> Response:
        try:
            response = await call_next(request)
        except Exception:
            response = JSONResponse({"detail": "internal error"}, status_code=500)
        response.headers.update(HEADERS)
        return response
