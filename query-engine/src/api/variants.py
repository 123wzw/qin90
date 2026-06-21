"""Variant query API endpoints."""

import logging
from typing import Any, Dict

from fastapi import APIRouter, Depends, HTTPException, WebSocket, WebSocketDisconnect

from api.models import (
    DensityResponse,
    GenomeDensityResponse,
    SampleComparisonRequest,
    SampleComparisonResponse,
    SampleStatsResponse,
    SearchRequest,
    VariantIdsRequest,
    VariantQueryRequest,
    VariantQueryResponse,
)
from config import get_settings
from db.clickhouse import ClickHouseClient
from db.postgres import PostgresClient
from services.cache_service import CacheService
from services.variant_service import QueryFilters, VariantService

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/variants", tags=["variants"])

settings = get_settings()


async def get_variant_service() -> VariantService:
    """Dependency injection for VariantService."""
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

    await clickhouse.connect()
    await postgres.connect()
    await cache.connect()

    return VariantService(clickhouse, postgres, cache)


@router.post("/query", response_model=VariantQueryResponse)
async def query_variants(
    request: VariantQueryRequest,
    service: VariantService = Depends(get_variant_service),
) -> Dict[str, Any]:
    """Query variants in a genomic region with filters."""
    try:
        filters = QueryFilters(
            variant_types=request.variant_types,
            consequences=request.consequences,
            min_af=request.min_af,
            genes=request.genes,
        )

        variants, total = await service.get_variants(
            sample_id=request.sample_id,
            chromosome=request.chromosome,
            start=request.start,
            end=request.end,
            filters=filters,
            limit=request.limit,
            offset=request.offset,
            use_cache=request.use_cache,
        )

        return {
            "success": True,
            "data": variants,
            "total": total,
            "page": request.offset // request.limit,
            "page_size": request.limit,
        }

    except Exception as e:
        logger.exception(f"Error querying variants: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/density/{sample_id}/{chromosome}", response_model=DensityResponse)
async def get_density(
    sample_id: str,
    chromosome: str,
    start: int = 0,
    end: int = 300000000,
    bin_size: int = 1000000,
    use_cache: bool = True,
    service: VariantService = Depends(get_variant_service),
) -> Dict[str, Any]:
    """Get variant density histogram for a genomic region."""
    try:
        density = await service.get_density(
            sample_id=sample_id,
            chromosome=chromosome,
            start=start,
            end=end,
            bin_size=bin_size,
            use_cache=use_cache,
        )

        return {
            "success": True,
            "data": density,
        }

    except Exception as e:
        logger.exception(f"Error getting density: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/density/genome/{sample_id}", response_model=GenomeDensityResponse)
async def get_genome_density(
    sample_id: str,
    bin_size: int = 1000000,
    use_cache: bool = True,
    service: VariantService = Depends(get_variant_service),
) -> Dict[str, Any]:
    """Get variant density across all chromosomes."""
    try:
        density = await service.get_genome_wide_density(
            sample_id=sample_id,
            bin_size=bin_size,
            use_cache=use_cache,
        )

        return {
            "success": True,
            "data": density,
        }

    except Exception as e:
        logger.exception(f"Error getting genome density: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/compare", response_model=SampleComparisonResponse)
async def compare_samples(
    request: SampleComparisonRequest,
    service: VariantService = Depends(get_variant_service),
) -> Dict[str, Any]:
    """Compare variants between two samples."""
    try:
        comparison = await service.compare_samples(
            sample1_id=request.sample1_id,
            sample2_id=request.sample2_id,
            chromosome=request.chromosome,
            start=request.start,
            end=request.end,
            use_cache=request.use_cache,
        )

        return {
            "success": True,
            **comparison,
        }

    except Exception as e:
        logger.exception(f"Error comparing samples: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/stats/{sample_id}", response_model=SampleStatsResponse)
async def get_sample_stats(
    sample_id: str,
    use_cache: bool = True,
    service: VariantService = Depends(get_variant_service),
) -> Dict[str, Any]:
    """Get comprehensive statistics for a sample."""
    try:
        stats = await service.get_sample_stats(
            sample_id=sample_id,
            use_cache=use_cache,
        )

        return {
            "success": True,
            **stats,
        }

    except Exception as e:
        logger.exception(f"Error getting sample stats: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/by-ids", response_model=VariantQueryResponse)
async def get_variants_by_ids(
    request: VariantIdsRequest,
    service: VariantService = Depends(get_variant_service),
) -> Dict[str, Any]:
    """Get specific variants by their IDs."""
    try:
        variants = await service.get_variants_by_ids(
            sample_id=request.sample_id,
            variant_ids=request.variant_ids,
        )

        return {
            "success": True,
            "data": variants,
            "total": len(variants),
            "page": 0,
            "page_size": len(variants),
        }

    except Exception as e:
        logger.exception(f"Error getting variants by IDs: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/search", response_model=VariantQueryResponse)
async def search_variants(
    request: SearchRequest,
    service: VariantService = Depends(get_variant_service),
) -> Dict[str, Any]:
    """Search variants by gene symbol or position."""
    try:
        variants = await service.search_variants(
            sample_id=request.sample_id,
            query=request.query,
            limit=request.limit,
        )

        return {
            "success": True,
            "data": variants,
            "total": len(variants),
            "page": 0,
            "page_size": len(variants),
        }

    except Exception as e:
        logger.exception(f"Error searching variants: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.delete("/cache/{sample_id}")
async def invalidate_sample_cache(
    sample_id: str,
    service: VariantService = Depends(get_variant_service),
) -> Dict[str, Any]:
    """Invalidate all cache entries for a sample."""
    try:
        if service.cache:
            await service.cache.invalidate_sample_cache(sample_id)

        return {
            "success": True,
            "message": f"Cache invalidated for sample {sample_id}",
        }

    except Exception as e:
        logger.exception(f"Error invalidating cache: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.websocket("/ws/stream")
async def stream_variants(
    websocket: WebSocket,
) -> None:
    """WebSocket endpoint for streaming variant data for large queries."""
    await websocket.accept()

    service: Optional[VariantService] = None
    try:
        service = await get_variant_service()

        while True:
            request_data = await websocket.receive_json()
            request = VariantQueryRequest(**request_data)

            filters = QueryFilters(
                variant_types=request.variant_types,
                consequences=request.consequences,
                min_af=request.min_af,
                genes=request.genes,
            )

            variants, total = await service.get_variants(
                sample_id=request.sample_id,
                chromosome=request.chromosome,
                start=request.start,
                end=request.end,
                filters=filters,
                limit=request.limit,
                offset=request.offset,
                use_cache=request.use_cache,
            )

            await websocket.send_json({
                "type": "data",
                "data": variants,
                "total": total,
            })

    except WebSocketDisconnect:
        logger.info("WebSocket client disconnected")
    except Exception as e:
        logger.exception(f"WebSocket error: {e}")
        try:
            await websocket.send_json({
                "type": "error",
                "message": str(e),
            })
        except Exception:
            pass
    finally:
        try:
            await websocket.close()
        except Exception:
            pass
