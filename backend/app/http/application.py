"""Application factory: composition only, with no account or transaction logic."""

import os

from fastapi import FastAPI

from ..openapi_contract import DOCUMENT
from ..web import install_web
from .errors import install_errors
from .lifecycle import lifespan
from .routing import install_routes
from .security import install_security


def create_app() -> FastAPI:
    app = FastAPI(
        lifespan=lifespan,
        title="WorthPath",
        docs_url="/api/docs",
        openapi_url="/api/openapi.json",
        redoc_url=None,
    )
    origins = [value.strip() for value in os.getenv("WEB_ORIGIN", "").split(",")]
    install_security(app, origins)
    install_errors(app)
    install_routes(app)
    app.openapi = lambda: DOCUMENT
    install_web(app)
    return app
