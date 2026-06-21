from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
import logging

from src.config import settings
from src.db.clickhouse import clickhouse_client
from src.api.ld import router as ld_router
from src.api.pathway import router as pathway_router
from src.api.phenotype import router as phenotype_router
from src.api.tasks import router as tasks_router
from src.api.hic import router as hic_router

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    await clickhouse_client.connect()
    yield
    await clickhouse_client.close()


app = FastAPI(
    title="Genome Analysis Service",
    description="Bioinformatics analysis service for genome variation data",
    version="1.0.0",
    lifespan=lifespan
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(ld_router, prefix="/api/v1")
app.include_router(pathway_router, prefix="/api/v1")
app.include_router(phenotype_router, prefix="/api/v1")
app.include_router(tasks_router, prefix="/api/v1")
app.include_router(hic_router, prefix="/api/v1")


@app.get("/health")
async def health_check():
    return {
        "status": "healthy",
        "service": "analysis-service",
        "version": "1.0.0"
    }


@app.get("/")
async def root():
    return {
        "name": "Genome Analysis Service API",
        "version": "1.0.0",
        "endpoints": {
            "LD Analysis": "/api/v1/ld/analyze",
            "Pathway Enrichment": "/api/v1/pathway/enrich",
            "Phenotype Association": "/api/v1/phenotype/associate",
            "Tasks": "/api/v1/tasks"
        }
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "src.main:app",
        host=settings.api_host,
        port=settings.api_port,
        reload=True
    )
