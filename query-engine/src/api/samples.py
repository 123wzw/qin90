"""Sample management and VCF upload API endpoints."""

import asyncio
import logging
import os
import uuid
from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, WebSocket, WebSocketDisconnect
from fastapi.responses import JSONResponse

from api.models import (
    AnalysisTaskCreateRequest,
    AnalysisTaskListResponse,
    AnalysisTaskResponse,
    AnalysisTaskUpdateRequest,
    SampleCreateRequest,
    SampleListResponse,
    SampleResponse,
    SampleUpdateRequest,
    UploadProgress,
)
from config import get_settings
from db.postgres import PostgresClient

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/samples", tags=["samples"])

settings = get_settings()


async def get_postgres_client() -> PostgresClient:
    """Dependency injection for PostgresClient."""
    client = PostgresClient.get_instance(
        host=settings.postgres_host,
        port=settings.postgres_port,
        username=settings.postgres_user,
        password=settings.postgres_password,
        database=settings.postgres_db,
    )
    await client.connect()
    return client


class UploadProgressManager:
    """Manages WebSocket connections for upload progress updates."""

    _connections: Dict[str, WebSocket] = {}

    @classmethod
    async def connect(cls, sample_id: str, websocket: WebSocket) -> None:
        """Register a WebSocket connection for progress updates."""
        await websocket.accept()
        cls._connections[sample_id] = websocket

    @classmethod
    def disconnect(cls, sample_id: str) -> None:
        """Remove a WebSocket connection."""
        cls._connections.pop(sample_id, None)

    @classmethod
    async def send_progress(
        cls,
        sample_id: str,
        processed: int,
        total: int,
        status: str,
    ) -> None:
        """Send progress update to connected client."""
        if sample_id in cls._connections:
            try:
                progress = UploadProgress(
                    sample_id=sample_id,
                    processed=processed,
                    total=total,
                    status=status,
                )
                await cls._connections[sample_id].send_json(progress.model_dump())
            except Exception as e:
                logger.warning(f"Failed to send progress: {e}")
                cls.disconnect(sample_id)


@router.get("", response_model=SampleListResponse)
async def list_samples(
    user_id: Optional[str] = None,
    status: Optional[str] = None,
    limit: int = 100,
    offset: int = 0,
    db: PostgresClient = Depends(get_postgres_client),
) -> Dict[str, Any]:
    """List samples with optional filters."""
    try:
        user_uuid = uuid.UUID(user_id) if user_id else None
        samples = await db.list_samples(
            user_id=user_uuid,
            status=status,
            limit=limit,
            offset=offset,
        )

        return {
            "success": True,
            "data": samples,
            "total": len(samples),
        }

    except Exception as e:
        logger.exception(f"Error listing samples: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/{sample_id}", response_model=SampleResponse)
async def get_sample(
    sample_id: str,
    db: PostgresClient = Depends(get_postgres_client),
) -> Dict[str, Any]:
    """Get sample by ID."""
    try:
        sample = await db.get_sample(uuid.UUID(sample_id))
        if not sample:
            raise HTTPException(status_code=404, detail="Sample not found")

        return sample

    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid sample ID format")
    except HTTPException:
        raise
    except Exception as e:
        logger.exception(f"Error getting sample: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("", response_model=SampleResponse)
async def create_sample(
    request: SampleCreateRequest,
    db: PostgresClient = Depends(get_postgres_client),
) -> Dict[str, Any]:
    """Create a new sample record."""
    try:
        sample = await db.create_sample(
            user_id=None,
            name=request.name,
            species=request.species,
            assembly=request.assembly,
            file_path=request.file_path,
            metadata=request.metadata,
        )

        return sample

    except Exception as e:
        logger.exception(f"Error creating sample: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.patch("/{sample_id}", response_model=SampleResponse)
async def update_sample(
    sample_id: str,
    request: SampleUpdateRequest,
    db: PostgresClient = Depends(get_postgres_client),
) -> Dict[str, Any]:
    """Update sample status."""
    try:
        sample_uuid = uuid.UUID(sample_id)
        sample = await db.update_sample_status(
            sample_id=sample_uuid,
            status=request.status,
            variant_count=request.variant_count,
            error_message=request.error_message,
        )

        if not sample:
            raise HTTPException(status_code=404, detail="Sample not found")

        return sample

    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid sample ID format")
    except HTTPException:
        raise
    except Exception as e:
        logger.exception(f"Error updating sample: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.delete("/{sample_id}")
async def delete_sample(
    sample_id: str,
    db: PostgresClient = Depends(get_postgres_client),
) -> Dict[str, Any]:
    """Delete a sample and all associated data."""
    try:
        sample_uuid = uuid.UUID(sample_id)

        from db.clickhouse import ClickHouseClient
        from services.cache_service import CacheService

        clickhouse = ClickHouseClient.get_instance(
            host=settings.clickhouse_host,
            port=settings.clickhouse_port,
            username=settings.clickhouse_user,
            password=settings.clickhouse_password,
            database=settings.clickhouse_db,
        )
        await clickhouse.connect()

        for table in ["variants", "variant_annotations", "variant_density"]:
            await clickhouse.command(
                f"ALTER TABLE {table} DELETE WHERE sample_id = {{sample_id:UUID}}",
                parameters={"sample_id": sample_uuid},
            )

        cache = CacheService.get_instance(
            host=settings.redis_host,
            port=settings.redis_port,
            db=settings.redis_db,
        )
        await cache.connect()
        await cache.invalidate_sample_cache(sample_id)

        deleted = await db.delete_sample(sample_uuid)
        if not deleted:
            raise HTTPException(status_code=404, detail="Sample not found")

        return {
            "success": True,
            "message": f"Sample {sample_id} deleted successfully",
        }

    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid sample ID format")
    except HTTPException:
        raise
    except Exception as e:
        logger.exception(f"Error deleting sample: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/{sample_id}/upload")
async def upload_vcf(
    sample_id: str,
    file: UploadFile = File(...),
    assembly: str = Form("hg38"),
    threads: int = Form(4),
    db: PostgresClient = Depends(get_postgres_client),
) -> Dict[str, Any]:
    """Upload and parse a VCF file."""
    try:
        sample_uuid = uuid.UUID(sample_id)

        os.makedirs(settings.upload_dir, exist_ok=True)
        file_path = os.path.join(settings.upload_dir, f"{sample_uuid}.vcf.gz")

        file_size = 0
        with open(file_path, "wb") as f:
            while chunk := await file.read(8192 * 1024):
                f.write(chunk)
                file_size += len(chunk)

        if file_size == 0:
            raise HTTPException(status_code=400, detail="Empty file uploaded")

        if file_size > settings.max_upload_size:
            os.remove(file_path)
            raise HTTPException(
                status_code=413,
                detail=f"File too large. Max size: {settings.max_upload_size / 1e9:.0f}GB",
            )

        await db.update_sample_status(
            sample_id=sample_uuid,
            status="parsing",
        )

        asyncio.create_task(
            _parse_vcf_background(
                sample_id=sample_uuid,
                sample_name=file.filename or sample_id,
                file_path=file_path,
                assembly=assembly,
                threads=threads,
            )
        )

        return {
            "success": True,
            "message": "VCF upload completed, parsing started",
            "sample_id": sample_id,
            "file_size": file_size,
        }

    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid sample ID format")
    except HTTPException:
        raise
    except Exception as e:
        logger.exception(f"Error uploading VCF: {e}")
        raise HTTPException(status_code=500, detail=str(e))


async def _parse_vcf_background(
    sample_id: uuid.UUID,
    sample_name: str,
    file_path: str,
    assembly: str,
    threads: int,
) -> None:
    """Background task to parse VCF and ingest into database."""
    from clickhouse_writer import ClickHouseWriter
    from indexer import VariantIndexer
    from parser import VCFParser
    from annotator import VariantAnnotator

    try:
        logger.info(f"Starting background parse for sample {sample_id}")

        indexer = VariantIndexer(assembly=assembly)
        indexer.initialize_density_bins()
        annotator = VariantAnnotator()

        async def progress_callback(processed: int, total: int) -> None:
            await UploadProgressManager.send_progress(
                str(sample_id), processed, total, "parsing"
            )

        with ClickHouseWriter(
            host=settings.clickhouse_host,
            port=settings.clickhouse_port,
            username=settings.clickhouse_user,
            password=settings.clickhouse_password,
            database=settings.clickhouse_db,
        ) as writer:
            with VCFParser(file_path, str(sample_id), assembly, threads) as parser:
                for chunk in parser.parse_variants(chunk_size=10000):
                    variant_dicts = []
                    annotations = []

                    for v in chunk:
                        v_dict = {
                            "variant_id": v.variant_id,
                            "chromosome": v.chromosome,
                            "position": v.position,
                            "ref": v.ref,
                            "alt": v.alt,
                            "variant_type": v.variant_type,
                            "consequence": v.consequence,
                            "gene_id": v.gene_id,
                            "af": v.af,
                            "quality": v.quality,
                            "filter_status": v.filter_status,
                            "info": v.info,
                        }
                        variant_dicts.append(v_dict)
                        writer.insert_variant(sample_id, v_dict)

                        ann = annotator.annotate_from_vcf_info(v.variant_id, v.info)
                        ann_dict = {
                            "variant_id": ann.variant_id,
                            "hgvsc": ann.hgvsc,
                            "hgvsp": ann.hgvsp,
                            "clinvar_sig": ann.clinvar_sig,
                            "gnomad_af": ann.gnomad_af,
                            "sift": ann.sift,
                            "polyphen": ann.polyphen,
                        }
                        annotations.append(ann_dict)
                        writer.insert_annotation(sample_id, ann_dict)

                    indexer.index_variants(variant_dicts)

            for chrom in indexer.stats.density_bins:
                bin_centers, counts = indexer.get_density_data(chrom)
                writer.insert_density_data(
                    sample_id=sample_id,
                    chromosome=chrom,
                    bin_centers=bin_centers.tolist(),
                    counts=counts.tolist(),
                    bin_size=indexer.DENSITY_BIN_SIZE,
                )

            writer.optimize_tables()
            actual_count = writer.get_variant_count(sample_id)

        db = PostgresClient.get_instance(
            host=settings.postgres_host,
            port=settings.postgres_port,
            username=settings.postgres_user,
            password=settings.postgres_password,
            database=settings.postgres_db,
        )
        await db.connect()
        await db.update_sample_status(
            sample_id=sample_id,
            status="completed",
            variant_count=actual_count,
        )

        await UploadProgressManager.send_progress(
            str(sample_id), actual_count, actual_count, "completed"
        )

        logger.info(f"Completed parsing sample {sample_id}: {actual_count} variants")

    except Exception as e:
        logger.exception(f"Error parsing VCF for sample {sample_id}: {e}")
        try:
            db = PostgresClient.get_instance()
            await db.connect()
            await db.update_sample_status(
                sample_id=sample_id,
                status="failed",
                error_message=str(e),
            )
            await UploadProgressManager.send_progress(
                str(sample_id), 0, 0, "failed"
            )
        except Exception:
            pass


@router.websocket("/ws/progress/{sample_id}")
async def upload_progress_websocket(
    websocket: WebSocket,
    sample_id: str,
) -> None:
    """WebSocket endpoint for VCF parsing progress updates."""
    try:
        await UploadProgressManager.connect(sample_id, websocket)

        while True:
            data = await websocket.receive_text()
            if data == "ping":
                await websocket.send_text("pong")

    except WebSocketDisconnect:
        logger.info(f"Progress WebSocket disconnected for sample {sample_id}")
        UploadProgressManager.disconnect(sample_id)
    except Exception as e:
        logger.exception(f"Progress WebSocket error: {e}")
        UploadProgressManager.disconnect(sample_id)


@router.get("/{sample_id}/tasks", response_model=AnalysisTaskListResponse)
async def list_analysis_tasks(
    sample_id: str,
    status: Optional[str] = None,
    task_type: Optional[str] = None,
    limit: int = 100,
    offset: int = 0,
    db: PostgresClient = Depends(get_postgres_client),
) -> Dict[str, Any]:
    """List analysis tasks for a sample."""
    try:
        sample_uuid = uuid.UUID(sample_id)
        tasks = await db.list_analysis_tasks(
            sample_id=sample_uuid,
            status=status,
            task_type=task_type,
            limit=limit,
            offset=offset,
        )

        return {
            "success": True,
            "data": tasks,
            "total": len(tasks),
        }

    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid sample ID format")
    except Exception as e:
        logger.exception(f"Error listing analysis tasks: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/{sample_id}/tasks", response_model=AnalysisTaskResponse)
async def create_analysis_task(
    sample_id: str,
    request: AnalysisTaskCreateRequest,
    db: PostgresClient = Depends(get_postgres_client),
) -> Dict[str, Any]:
    """Create a new analysis task."""
    try:
        sample_uuid = uuid.UUID(sample_id)
        task = await db.create_analysis_task(
            sample_id=sample_uuid,
            task_type=request.task_type,
            parameters=request.parameters,
        )

        return task

    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid sample ID format")
    except Exception as e:
        logger.exception(f"Error creating analysis task: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/tasks/{task_id}", response_model=AnalysisTaskResponse)
async def get_analysis_task(
    task_id: str,
    db: PostgresClient = Depends(get_postgres_client),
) -> Dict[str, Any]:
    """Get analysis task by ID."""
    try:
        task_uuid = uuid.UUID(task_id)
        task = await db.get_analysis_task(task_uuid)

        if not task:
            raise HTTPException(status_code=404, detail="Task not found")

        return task

    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid task ID format")
    except HTTPException:
        raise
    except Exception as e:
        logger.exception(f"Error getting analysis task: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.patch("/tasks/{task_id}", response_model=AnalysisTaskResponse)
async def update_analysis_task(
    task_id: str,
    request: AnalysisTaskUpdateRequest,
    db: PostgresClient = Depends(get_postgres_client),
) -> Dict[str, Any]:
    """Update analysis task status and result."""
    try:
        task_uuid = uuid.UUID(task_id)
        task = await db.update_analysis_task(
            task_id=task_uuid,
            status=request.status,
            result=request.result,
            error_message=request.error_message,
        )

        if not task:
            raise HTTPException(status_code=404, detail="Task not found")

        return task

    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid task ID format")
    except HTTPException:
        raise
    except Exception as e:
        logger.exception(f"Error updating analysis task: {e}")
        raise HTTPException(status_code=500, detail=str(e))
