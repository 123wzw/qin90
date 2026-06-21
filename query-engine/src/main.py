"""Main FastAPI application entry point."""

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from api import samples, variants
from config import get_settings

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)

settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan manager."""
    logger.info(f"Starting {settings.app_name} v{settings.app_version}")

    from db.clickhouse import ClickHouseClient
    from db.postgres import PostgresClient
    from services.cache_service import CacheService

    clickhouse = ClickHouseClient.get_instance(
        host=settings.clickhouse_host,
        port=settings.clickhouse_port,
        username=settings.clickhouse_user,
        password=settings.clickhouse_password,
        database=settings.clickhouse_db,
    )
    postgres = PostgresClient.get_instance(
        host=settings.postgres_host,
        port=settings.postgres_port,
        username=settings.postgres_user,
        password=settings.postgres_password,
        database=settings.postgres_db,
    )
    cache = CacheService.get_instance(
        host=settings.redis_host,
        port=settings.redis_port,
        db=settings.redis_db,
        default_ttl=settings.cache_ttl,
    )

    try:
        await clickhouse.connect()
        await postgres.connect()
        await cache.connect()
        logger.info("All database connections established")
    except Exception as e:
        logger.warning(f"Could not connect to all databases: {e}")

    yield

    await clickhouse.close()
    await postgres.close()
    await cache.close()
    logger.info("Application shutdown complete")


def create_app() -> FastAPI:
    """Create and configure FastAPI application."""
    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description="Genome Variation Query Engine - FastAPI server for variant data queries",
        lifespan=lifespan,
        debug=settings.debug,
    )

    origins = settings.cors_origins.split(",") if settings.cors_origins else ["*"]
    app.add_middleware(
        CORSMiddleware,
        allow_origins=origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(variants.router, prefix="/api/v1")
    app.include_router(samples.router, prefix="/api/v1")

    @app.get("/health")
    async def health_check() -> JSONResponse:
        """Health check endpoint."""
        return JSONResponse(
            status_code=200,
            content={
                "status": "healthy",
                "service": settings.app_name,
                "version": settings.app_version,
            },
        )

    @app.get("/")
    async def root() -> JSONResponse:
        """Root endpoint with API information."""
        return JSONResponse(
            status_code=200,
            content={
                "name": settings.app_name,
                "version": settings.app_version,
                "endpoints": {
                    "variants": "/api/v1/variants",
                    "samples": "/api/v1/samples",
                    "docs": "/docs",
                    "health": "/health",
                },
            },
        )

    return app


app = create_app()


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "main:app",
        host=settings.host,
        port=settings.port,
        reload=settings.debug,
        workers=1,
    )
