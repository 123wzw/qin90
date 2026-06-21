from fastapi import APIRouter, HTTPException
import logging

from src.models import PhenotypeAssociationRequest, PhenotypeAssociationResponse
from src.services.analysis_service import analysis_service
from src.phenotype_association import generate_qq_plot_data, power_calculation

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/phenotype", tags=["Phenotype Association"])


@router.post("/associate", response_model=PhenotypeAssociationResponse)
async def associate_phenotype(request: PhenotypeAssociationRequest):
    if not request.phenotype:
        raise HTTPException(
            status_code=400,
            detail="Phenotype name is required"
        )
    
    return await analysis_service.run_phenotype_association(request)


@router.post("/qq-plot")
async def get_qq_plot_data(request: QQPlotRequest):
    try:
        qq_data = generate_qq_plot_data(request.p_values)
        return qq_data
    except Exception as e:
        logger.error(f"Failed to generate QQ plot data: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/power")
async def calculate_power(
    n_cases: int,
    n_controls: int,
    maf: float,
    effect_size: float,
    alpha: float = 5e-8,
    model: str = "additive"
):
    try:
        power = power_calculation(
            n_cases=n_cases,
            n_controls=n_controls,
            maf=maf,
            effect_size=effect_size,
            alpha=alpha,
            model=model
        )
        return {"power": power}
    except Exception as e:
        logger.error(f"Failed to calculate power: {e}")
        raise HTTPException(status_code=500, detail=str(e))
