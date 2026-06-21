"""Pydantic models for API request/response validation."""

import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field, field_validator


class BaseResponse(BaseModel):
    """Base response model."""

    success: bool = True
    message: Optional[str] = None


class VariantQueryRequest(BaseModel):
    """Request model for variant queries."""

    sample_id: str
    chromosome: str
    start: int
    end: int
    variant_types: Optional[List[str]] = None
    consequences: Optional[List[str]] = None
    min_af: Optional[float] = Field(None, ge=0.0, le=1.0)
    genes: Optional[List[str]] = None
    limit: int = Field(10000, ge=1, le=100000)
    offset: int = Field(0, ge=0)
    use_cache: bool = True

    @field_validator("chromosome")
    @classmethod
    def normalize_chromosome(cls, v: str) -> str:
        """Normalize chromosome names."""
        v = v.replace("chr", "")
        if v in ["X", "Y", "M", "MT"]:
            return v
        try:
            return str(int(v))
        except ValueError:
            return v


class VariantAnnotation(BaseModel):
    """Annotation data for a variant."""

    variant_id: Optional[str] = None
    hgvsc: Optional[str] = None
    hgvsp: Optional[str] = None
    clinvar_sig: Optional[str] = None
    gnomad_af: Optional[float] = None
    sift: Optional[float] = None
    polyphen: Optional[float] = None


class Variant(BaseModel):
    """Variant response model."""

    chromosome: str
    position: int
    ref: str
    alt: str
    variant_type: str
    consequence: str
    gene_id: str
    af: float
    quality: float
    filter: str
    annotations: Optional[VariantAnnotation] = None
    info: Optional[Dict[str, Any]] = None


class VariantQueryResponse(BaseResponse):
    """Response model for variant queries."""

    data: List[Variant] = []
    total: int = 0
    page: int = 0
    page_size: int = 0


class DensityBin(BaseModel):
    """Density histogram bin."""

    bin_start: int
    bin_end: int
    count: int


class DensityResponse(BaseResponse):
    """Response model for density queries."""

    data: List[DensityBin] = []


class GenomeDensityResponse(BaseResponse):
    """Response model for genome-wide density."""

    data: Dict[str, List[DensityBin]] = {}


class SampleComparisonRequest(BaseModel):
    """Request model for sample comparison."""

    sample1_id: str
    sample2_id: str
    chromosome: str
    start: int
    end: int
    use_cache: bool = True


class ComparedVariant(BaseModel):
    """Variant in sample comparison."""

    position: int
    ref: str
    alt: str
    variant_type: Optional[str] = None
    consequence: Optional[str] = None
    variant_type_sample1: Optional[str] = None
    variant_type_sample2: Optional[str] = None
    consequence_sample1: Optional[str] = None
    consequence_sample2: Optional[str] = None


class SampleComparisonResponse(BaseResponse):
    """Response model for sample comparison."""

    unique_to_sample1: List[ComparedVariant] = []
    unique_to_sample2: List[ComparedVariant] = []
    shared: List[ComparedVariant] = []


class SampleCreateRequest(BaseModel):
    """Request model for creating a sample."""

    name: str
    species: str = "Homo sapiens"
    assembly: str = "hg38"
    file_path: Optional[str] = None
    metadata: Optional[Dict[str, Any]] = None


class SampleUpdateRequest(BaseModel):
    """Request model for updating sample status."""

    status: str
    variant_count: Optional[int] = None
    error_message: Optional[str] = None


class SampleResponse(BaseModel):
    """Sample response model."""

    id: uuid.UUID
    name: str
    species: str
    assembly: str
    file_path: Optional[str] = None
    variant_count: int = 0
    status: str
    metadata: Optional[Dict[str, Any]] = None
    created_at: datetime

    class Config:
        from_attributes = True


class SampleListResponse(BaseResponse):
    """Response model for sample list."""

    data: List[SampleResponse] = []
    total: int = 0


class VariantIdsRequest(BaseModel):
    """Request model for getting variants by IDs."""

    sample_id: str
    variant_ids: List[str]


class SearchRequest(BaseModel):
    """Request model for variant search."""

    sample_id: str
    query: str
    limit: int = Field(100, ge=1, le=1000)


class AnalysisTaskCreateRequest(BaseModel):
    """Request model for creating analysis task."""

    sample_id: uuid.UUID
    task_type: str
    parameters: Optional[Dict[str, Any]] = None


class AnalysisTaskUpdateRequest(BaseModel):
    """Request model for updating analysis task."""

    status: str
    result: Optional[Dict[str, Any]] = None
    error_message: Optional[str] = None


class AnalysisTaskResponse(BaseModel):
    """Analysis task response model."""

    id: uuid.UUID
    sample_id: uuid.UUID
    type: str
    status: str
    parameters: Optional[Dict[str, Any]] = None
    result: Optional[Dict[str, Any]] = None
    error_message: Optional[str] = None
    created_at: datetime
    completed_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class AnalysisTaskListResponse(BaseResponse):
    """Response model for analysis task list."""

    data: List[AnalysisTaskResponse] = []
    total: int = 0


class SampleStatsResponse(BaseResponse):
    """Response model for sample statistics."""

    total_variants: int = 0
    by_chromosome: Dict[str, int] = {}
    by_type: Dict[str, int] = {}
    by_consequence: Dict[str, int] = {}
    metadata: Optional[Dict[str, Any]] = None


class LDAnalysisRequest(BaseModel):
    """Request model for LD analysis."""

    sample_id: str
    variant_ids: List[str]
    window_size: int = Field(1000000, ge=1000, le=10000000)
    ld_measure: str = Field("r2", pattern="^(r2|d)$")


class LDAnalysisResponse(BaseResponse):
    """Response model for LD analysis."""

    task_id: Optional[str] = None
    status: str = "pending"
    matrix: Optional[List[List[float]]] = None
    variant_ids: Optional[List[str]] = None
    positions: Optional[List[int]] = None


class PathwayEnrichmentRequest(BaseModel):
    """Request model for pathway enrichment analysis."""

    sample_id: str
    variant_ids: List[str]
    database: str = Field("KEGG", pattern="^(KEGG|Reactome|both)$")
    background: Optional[List[str]] = None


class PhenotypeAssociationRequest(BaseModel):
    """Request model for phenotype association analysis."""

    sample_id: str
    variant_ids: List[str]
    phenotype_data: Dict[str, Any]
    test_type: str = Field("chi_square", pattern="^(chi_square|logistic_regression)$")
    covariates: Optional[List[str]] = None


class UploadProgress(BaseModel):
    """VCF upload progress update."""

    sample_id: str
    processed: int
    total: int
    status: str
