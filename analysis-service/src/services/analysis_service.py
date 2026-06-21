import logging
import uuid
from typing import List, Dict, Any, Optional
import numpy as np
from datetime import datetime, timezone

from src.db.clickhouse import clickhouse_client
from src.ld_analysis import calculate_ld_matrix, generate_ld_plot_data
from src.pathway_enrichment import pathway_enrichment_analysis
from src.phenotype_association import (
    gwas_analysis,
    generate_simulated_genotypes,
    generate_simulated_phenotypes
)
from src.models import (
    LDAnalysisRequest,
    LDAnalysisResponse,
    PathwayEnrichmentRequest,
    PathwayEnrichmentResponse,
    PhenotypeAssociationRequest,
    PhenotypeAssociationResponse,
    AnalysisTask,
    AnalysisTaskStatus
)

logger = logging.getLogger(__name__)


class AnalysisService:
    def __init__(self):
        self.tasks: Dict[str, AnalysisTask] = {}

    def _generate_task_id(self) -> str:
        return f"task_{uuid.uuid4().hex[:12]}"

    def _create_task(
        self,
        task_type: str,
        sample_id: str,
        parameters: Dict[str, Any]
    ) -> AnalysisTask:
        task_id = self._generate_task_id()
        task = AnalysisTask(
            id=task_id,
            type=task_type,
            status=AnalysisTaskStatus.PENDING,
            sample_id=sample_id,
            parameters=parameters,
            created_at=datetime.now(timezone.utc).isoformat()
        )
        self.tasks[task_id] = task
        return task

    async def run_ld_analysis(
        self,
        request: LDAnalysisRequest
    ) -> LDAnalysisResponse:
        task_id = self._generate_task_id()
        
        try:
            variants = await clickhouse_client.get_variants_for_ld(
                sample_id=request.sample_id,
                variant_ids=request.variant_ids
            )
            
            if len(variants) < 2:
                logger.warning(f"Only {len(variants)} variants found for LD analysis")
                return LDAnalysisResponse(
                    task_id=task_id,
                    status="completed",
                    matrix=[[0.0]],
                    variant_ids=[v["id"] for v in variants],
                    positions=[v["position"] for v in variants],
                    chromosomes=[v["chromosome"] for v in variants]
                )
            
            variant_ids = [v["id"] for v in variants]
            positions = [v["position"] for v in variants]
            chromosomes = [v["chromosome"] for v in variants]
            
            genotypes = await clickhouse_client.get_genotype_matrix(
                sample_id=request.sample_id,
                variant_ids=variant_ids,
                n_samples=100
            )
            
            matrix, variant_ids, positions, chromosomes = calculate_ld_matrix(
                genotypes=genotypes,
                variant_ids=variant_ids,
                positions=positions,
                chromosomes=chromosomes,
                ld_measure=request.ld_measure.value
            )
            
            return LDAnalysisResponse(
                task_id=task_id,
                status="completed",
                matrix=matrix,
                variant_ids=variant_ids,
                positions=positions,
                chromosomes=chromosomes
            )
            
        except Exception as e:
            logger.error(f"LD analysis failed: {e}")
            return LDAnalysisResponse(
                task_id=task_id,
                status="failed",
                matrix=[[0.0]],
                variant_ids=[],
                positions=[],
                chromosomes=[]
            )

    async def run_pathway_enrichment(
        self,
        request: PathwayEnrichmentRequest
    ) -> PathwayEnrichmentResponse:
        try:
            result = pathway_enrichment_analysis(
                gene_ids=request.gene_ids,
                database=request.database.value,
                background_genes=request.background,
                p_value_cutoff=request.p_value_cutoff
            )
            
            return PathwayEnrichmentResponse(
                pathways=result["pathways"],
                total_pathways=result["total_pathways"],
                significant_count=result["significant_count"]
            )
            
        except Exception as e:
            logger.error(f"Pathway enrichment failed: {e}")
            return PathwayEnrichmentResponse(
                pathways=[],
                total_pathways=0,
                significant_count=0
            )

    async def run_phenotype_association(
        self,
        request: PhenotypeAssociationRequest
    ) -> PhenotypeAssociationResponse:
        try:
            variants = await clickhouse_client.get_variants_for_gwas(
                sample_id=request.sample_id,
                chromosome=request.chromosome
            )
            
            if len(variants) == 0:
                logger.warning("No variants found for GWAS analysis")
                return PhenotypeAssociationResponse(
                    results=[],
                    total_variants=0,
                    significant_count=0,
                    lambda_gc=1.0,
                    manhattan_data=[]
                )
            
            n_variants = len(variants)
            n_samples = 200
            
            variant_ids = [v["id"] for v in variants]
            chromosomes = [v["chromosome"] for v in variants]
            positions = [v["position"] for v in variants]
            genes = [v.get("gene") for v in variants]
            consequences = [v.get("consequence") for v in variants]
            
            genotypes = generate_simulated_genotypes(
                n_variants=n_variants,
                n_samples=n_samples,
                seed=42
            )
            
            phenotypes = generate_simulated_phenotypes(
                n_samples=n_samples,
                seed=42
            )
            
            covariates = None
            if request.covariates:
                covariates = np.random.randn(n_samples, len(request.covariates))
            
            result = gwas_analysis(
                genotypes=genotypes,
                phenotypes=phenotypes,
                variant_ids=variant_ids,
                chromosomes=chromosomes,
                positions=positions,
                genes=genes,
                consequences=consequences,
                method=request.method.value,
                covariates=covariates,
                chromosome=request.chromosome
            )
            
            return PhenotypeAssociationResponse(
                results=result["results"],
                total_variants=result["total_variants"],
                significant_count=result["significant_count"],
                lambda_gc=result["lambda_gc"],
                manhattan_data=result["manhattan_data"]
            )
            
        except Exception as e:
            logger.error(f"Phenotype association failed: {e}")
            return PhenotypeAssociationResponse(
                results=[],
                total_variants=0,
                significant_count=0,
                lambda_gc=1.0,
                manhattan_data=[]
            )

    def get_task(self, task_id: str) -> Optional[AnalysisTask]:
        return self.tasks.get(task_id)

    def get_all_tasks(self) -> List[AnalysisTask]:
        return list(self.tasks.values())


analysis_service = AnalysisService()
