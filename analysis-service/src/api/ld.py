from fastapi import APIRouter, HTTPException
import logging
from typing import List

from src.models import LDAnalysisRequest, LDAnalysisResponse
from src.services.analysis_service import analysis_service
from src.ld_analysis import generate_ld_plot_data, ld_decay_curve

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/ld", tags=["Linkage Disequilibrium"])


@router.post("/analyze", response_model=LDAnalysisResponse)
async def analyze_ld(request: LDAnalysisRequest):
    if len(request.variant_ids) < 2:
        raise HTTPException(
            status_code=400,
            detail="At least 2 variant IDs are required for LD analysis"
        )
    
    return await analysis_service.run_ld_analysis(request)


@router.post("/plot-data")
async def get_ld_plot_data(request: LDPlotDataRequest):
    try:
        plot_data = generate_ld_plot_data(
            request.matrix,
            request.variant_ids,
            request.positions
        )
        return plot_data
    except Exception as e:
        logger.error(f"Failed to generate LD plot data: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/decay-curve")
async def get_ld_decay_curve(request: LDDecayRequest):
    try:
        decay_data = ld_decay_curve(
            request.matrix,
            request.positions,
            request.bin_size
        )
        return decay_data
    except Exception as e:
        logger.error(f"Failed to generate LD decay curve: {e}")
        raise HTTPException(status_code=500, detail=str(e))
