"""
Patshala AI — FastAPI Application Entry Point

Creates and configures the FastAPI application with:
- CORS middleware
- Exception handlers
- Router registration
- Lifespan events (startup/shutdown)
"""

import os
# Prevent OpenBLAS memory allocation issues in multi-threaded/sandboxed environments
os.environ["OPENBLAS_NUM_THREADS"] = "1"
os.environ["MKL_NUM_THREADS"] = "1"
os.environ["OMP_NUM_THREADS"] = "1"
os.environ["NUMEXPR_NUM_THREADS"] = "1"

from contextlib import asynccontextmanager
from collections.abc import AsyncIterator

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.core.config import get_settings
from app.core.exceptions import PatshalaError
from app.core.logging import setup_logging, get_logger
from app.api.router import api_router

logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Application lifespan — runs on startup and shutdown."""
    setup_logging()
    settings = get_settings()

    # Ensure data directories exist
    os.makedirs(settings.faiss_index_dir, exist_ok=True)
    os.makedirs(settings.upload_dir, exist_ok=True)

    # Automatically create database tables if they do not exist
    try:
        from app.db.session import engine, Base
        import app.models.models
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        logger.info("db_schema_auto_verified")
    except Exception as e:
        logger.warning("db_schema_auto_verification_failed", error=str(e))

    logger.info("application_startup", app_name=settings.app_name)
    yield
    logger.info("application_shutdown")


def create_app() -> FastAPI:
    """Factory function to create and configure the FastAPI app."""
    settings = get_settings()

    app = FastAPI(
        title=settings.app_name,
        description="Transform Any PDF Into A Personal AI Teacher",
        version="0.1.0",
        docs_url="/docs" if settings.debug else None,
        redoc_url="/redoc" if settings.debug else None,
        lifespan=lifespan,
    )

    # ---- CORS ----
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # ---- Exception Handlers ----
    @app.exception_handler(PatshalaError)
    async def patshala_error_handler(
        request: Request, exc: PatshalaError
    ) -> JSONResponse:
        """Handle all application-specific errors with consistent response format."""
        logger.error(
            "application_error",
            error=exc.message,
            status_code=exc.status_code,
            path=str(request.url),
        )
        return JSONResponse(
            status_code=exc.status_code,
            content={
                "error": True,
                "message": exc.message,
                "status_code": exc.status_code,
            },
        )

    @app.exception_handler(Exception)
    async def unhandled_error_handler(
        request: Request, exc: Exception
    ) -> JSONResponse:
        """Catch-all for unexpected errors — never expose internals."""
        logger.exception(
            "unhandled_error",
            error=str(exc),
            path=str(request.url),
        )
        return JSONResponse(
            status_code=500,
            content={
                "error": True,
                "message": "An unexpected error occurred",
                "status_code": 500,
            },
        )

    # ---- Routes ----
    app.include_router(api_router, prefix="/api")

    # ---- Health Check ----
    @app.get("/health", tags=["health"])
    async def health_check() -> dict[str, str]:
        return {"status": "healthy", "service": settings.app_name}

    return app


app = create_app()
