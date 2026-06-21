from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any
from enum import Enum


class LDMeasure(str, Enum):
    R2 = "r2"
    D_PRIME = "d"


class LDAnalysisRequest(BaseModel):
    sample_id: str
    variant_ids: List[str]
    window_size: int = Field(default=1000000, ge=1000)
    ld_measure: LDMeasure = LDMeasure.R2


class LDAnalysisResponse(BaseModel):
    task_id: str
    status: str
    matrix: List[List[float]]
    variant_ids: List[str]
    positions: List[int]
    chromosomes: List[str]


class PathwayDatabase(str, Enum):
    KEGG = "KEGG"
    REACTOME = "Reactome"
    BOTH = "both"


class PathwayEnrichmentRequest(BaseModel):
    gene_ids: List[str]
    database: PathwayDatabase = PathwayDatabase.BOTH
    background: Optional[List[str]] = None
    p_value_cutoff: float = Field(default=0.05, gt=0, lt=1)


class PathwayResult(BaseModel):
    id: str
    name: str
    database: str
    gene_count: int
    gene_ratio: float
    bg_ratio: float
    p_value: float
    adjusted_p_value: float
    enrichment_factor: float
    genes: List[str]


class PathwayEnrichmentResponse(BaseModel):
    pathways: List[PathwayResult]
    total_pathways: int
    significant_count: int


class AssociationMethod(str, Enum):
    CHI_SQUARE = "chi-square"
    LOGISTIC = "logistic"
    LINEAR = "linear"


class PhenotypeAssociationRequest(BaseModel):
    sample_id: str
    phenotype: str
    covariates: Optional[List[str]] = None
    method: AssociationMethod = AssociationMethod.LOGISTIC
    chromosome: Optional[str] = None


class GWASResult(BaseModel):
    variant_id: str
    chromosome: str
    position: int
    p_value: float
    log_p_value: float
    effect_size: Optional[float] = None
    standard_error: Optional[float] = None
    gene: Optional[str] = None
    consequence: Optional[str] = None


class PhenotypeAssociationResponse(BaseModel):
    results: List[GWASResult]
    total_variants: int
    significant_count: int
    lambda_gc: float
    manhattan_data: List[Dict[str, Any]]


class AnalysisTaskStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"


class AnalysisTask(BaseModel):
    id: str
    type: str
    status: AnalysisTaskStatus
    sample_id: str
    parameters: Dict[str, Any]
    result: Optional[Dict[str, Any]] = None
    error_message: Optional[str] = None
    created_at: str
    completed_at: Optional[str] = None


class ChromatinState(str, Enum):
    ACTIVE_PROMOTER = "active_promoter"
    WEAK_PROMOTER = "weak_promoter"
    POISED_PROMOTER = "poised_promoter"
    STRONG_ENHANCER = "strong_enhancer"
    WEAK_ENHANCER = "weak_enhancer"
    TRANSITIONAL = "transitional"
    TRANSCRIBED = "transcribed"
    REPRESSED = "repressed"
    HETEROCHROMATIN = "heterochromatin"
    INSULATOR = "insulator"


class RegionInfo(BaseModel):
    chromosome: str
    start: int
    end: int
    gene: Optional[str] = None


class HiCStructureRequest(BaseModel):
    contact_matrix: List[List[float]]
    regions: List[RegionInfo]
    chromatin_states: Optional[Dict[str, ChromatinState]] = None
    normalize: bool = True
    n_dims: int = Field(default=3, ge=2, le=4)


class HiCStructureResponse(BaseModel):
    nodes: List[Dict[str, Any]]
    edges: List[Dict[str, Any]]
    tad_boundaries: List[int]
    metadata: Dict[str, Any]


class VirtualSliceRequest(BaseModel):
    structure: HiCStructureResponse
    plane_normal: List[float] = Field(..., min_length=3, max_length=3)
    plane_offset: float
    thickness: float = Field(default=0.5, gt=0)


class VirtualSliceResponse(BaseModel):
    regions: List[Dict[str, Any]]
    genes: List[str]
    variants: List[Dict[str, Any]]
    slice_coordinates: List[List[float]]


class HiCTimeSeriesRequest(BaseModel):
    matrices: List[List[List[float]]]
    regions: List[RegionInfo]
    n_timepoints: int = Field(..., ge=2)


class HiCTimeSeriesResponse(BaseModel):
    timepoints: List[Dict[str, Any]]
    interpolation_steps: int


class HiCTADRequest(BaseModel):
    contact_matrix: List[List[float]]
    window_size: int = Field(default=5, ge=1)


class HiCTADResponse(BaseModel):
    boundaries: List[int]
    tad_regions: List[Dict[str, int]]
