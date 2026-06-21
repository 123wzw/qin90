from fastapi import APIRouter, HTTPException
import logging
from typing import List

from src.models import PathwayEnrichmentRequest, PathwayEnrichmentResponse
from src.services.analysis_service import analysis_service
from src.pathway_enrichment import calculate_gene_overlap, generate_gene_set

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/pathway", tags=["Pathway Enrichment"])


@router.post("/enrich", response_model=PathwayEnrichmentResponse)
async def enrich_pathways(request: PathwayEnrichmentRequest):
    if len(request.gene_ids) == 0:
        raise HTTPException(
            status_code=400,
            detail="At least one gene ID is required for pathway enrichment"
        )
    
    return await analysis_service.run_pathway_enrichment(request)


@router.post("/overlap")
async def get_gene_overlap(request: GeneOverlapRequest):
    try:
        overlap_data = calculate_gene_overlap(request.genes1, request.genes2)
        return overlap_data
    except Exception as e:
        logger.error(f"Failed to calculate gene overlap: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/generate-genes")
async def get_generated_genes(n_genes: int = 50, seed: int = None):
    try:
        genes = generate_gene_set(n_genes=n_genes, seed=seed)
        return {"genes": genes}
    except Exception as e:
        logger.error(f"Failed to generate gene set: {e}")
        raise HTTPException(status_code=500, detail=str(e))
