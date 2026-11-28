"""Local JSON API for the web app. Binds to loopback only; config can't change it."""

from pathlib import Path
from typing import Final

import uvicorn
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException
from starlette.responses import Response
from starlette.types import Scope

from budget.api.routes import router
from budget.api.security import add_security
from budget.config import Config

HOST: Final = "127.0.0.1"
PORT: Final = 8765


class _Spa(StaticFiles):
    async def get_response(self, path: str, scope: Scope) -> Response:
        try:
            return await super().get_response(path, scope)
        except HTTPException as e:
            if e.status_code != 404:
                raise
            return await super().get_response("index.html", scope)


def create_app(cfg: Config, static_dir: Path | None, dev: bool = False) -> FastAPI:
    # No docs: Swagger UI pulls CDN assets (no-remote rule).
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None, debug=False)
    app.state.cfg = cfg
    app.include_router(router)
    if static_dir is not None and static_dir.is_dir():
        app.mount("/", _Spa(directory=static_dir), name="web")
    add_security(app, dev)
    return app


def serve(cfg: Config, static_dir: Path, dev: bool = False) -> None:
    uvicorn.run(
        create_app(cfg, static_dir, dev),
        host=HOST,
        port=PORT,
        log_level="warning",
        access_log=False,
    )
