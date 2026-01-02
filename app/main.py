from __future__ import annotations

import uvicorn
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import api_keys, auth, configs, extract, projects, runs
from app.core.logging import configure_logging
from app.core.middleware import private_network_middleware, request_id_middleware
from app.core.settings import get_settings


def create_app() -> FastAPI:
    settings = get_settings()
    configure_logging()

    app = FastAPI(title=settings.app_name)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.middleware("http")(request_id_middleware)
    app.middleware("http")(private_network_middleware)

    app.include_router(auth.router)
    app.include_router(projects.router)
    app.include_router(api_keys.router)
    app.include_router(configs.router)
    app.include_router(extract.router)
    app.include_router(runs.router)

    return app


app = create_app()


def run() -> None:
    settings = get_settings()
    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=8000,
        reload=settings.environment == "dev",
    )


if __name__ == "__main__":
    run()
