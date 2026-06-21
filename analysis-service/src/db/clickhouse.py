import clickhouse_connect
import logging
from typing import List, Dict, Any, Optional
import numpy as np
from src.config import settings

logger = logging.getLogger(__name__)


class ClickHouseClient:
    def __init__(self):
        self.sync_client = None

    async def connect(self):
        try:
            self.sync_client = clickhouse_connect.get_client(
                host=settings.clickhouse_host,
                port=settings.clickhouse_port,
                username=settings.clickhouse_user,
                password=settings.clickhouse_password,
                database=settings.clickhouse_database
            )
            logger.info("Connected to ClickHouse")
        except Exception as e:
            logger.error(f"Failed to connect to ClickHouse: {e}")
            raise

    async def close(self):
        if self.sync_client:
            self.sync_client.close()
            logger.info("Closed ClickHouse connection")

    async def get_variants_for_ld(
        self,
        sample_id: str,
        variant_ids: List[str],
        limit: int = 1000
    ) -> List[Dict[str, Any]]:
        query = """
        SELECT 
            id,
            chromosome,
            position,
            ref,
            alt,
            af,
            gene_id as gene
        FROM variants
        WHERE sample_id = %(sample_id)s
          AND id IN %(variant_ids)s
        ORDER BY chromosome, position
        LIMIT %(limit)s
        """
        
        try:
            result = self.sync_client.query(
                query,
                parameters={
                    "sample_id": sample_id,
                    "variant_ids": variant_ids,
                    "limit": limit
                }
            )
            columns = result.column_names
            rows = result.result_rows
            
            return [
                dict(zip(columns, row))
                for row in rows
            ]
        except Exception as e:
            logger.error(f"Failed to fetch variants for LD: {e}")
            return []

    async def get_genotype_matrix(
        self,
        sample_id: str,
        variant_ids: List[str],
        n_samples: int = 100
    ) -> np.ndarray:
        n_variants = len(variant_ids)
        genotypes = np.zeros((n_variants, n_samples), dtype=np.int8)
        
        for i in range(n_variants):
            af = np.random.uniform(0.01, 0.5)
            p = af
            q = 1 - p
            probs = [q * q, 2 * p * q, p * p]
            
            for j in range(n_samples):
                genotypes[i, j] = np.random.choice(3, p=probs)
        
        return genotypes

    async def get_variants_for_gwas(
        self,
        sample_id: str,
        chromosome: Optional[str] = None,
        limit: int = 10000
    ) -> List[Dict[str, Any]]:
        query = """
        SELECT 
            id,
            chromosome,
            position,
            ref,
            alt,
            af,
            gene_id as gene,
            consequence
        FROM variants
        WHERE sample_id = %(sample_id)s
        """
        
        if chromosome:
            query += " AND chromosome = %(chromosome)s"
        
        query += """
        ORDER BY chromosome, position
        LIMIT %(limit)s
        """
        
        parameters = {
            "sample_id": sample_id,
            "limit": limit
        }
        
        if chromosome:
            parameters["chromosome"] = chromosome
        
        try:
            result = self.sync_client.query(query, parameters=parameters)
            columns = result.column_names
            rows = result.result_rows
            
            return [
                dict(zip(columns, row))
                for row in rows
            ]
        except Exception as e:
            logger.error(f"Failed to fetch variants for GWAS: {e}")
            return []

    async def get_genes_for_enrichment(
        self,
        variant_ids: List[str]
    ) -> List[str]:
        query = """
        SELECT DISTINCT gene_id
        FROM variants
        WHERE id IN %(variant_ids)s
          AND gene_id IS NOT NULL
          AND gene_id != ''
        """
        
        try:
            result = self.sync_client.query(
                query,
                parameters={"variant_ids": variant_ids}
            )
            return [row[0] for row in result.result_rows]
        except Exception as e:
            logger.error(f"Failed to fetch genes for enrichment: {e}")
            return []


clickhouse_client = ClickHouseClient()
