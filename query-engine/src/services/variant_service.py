"""Variant data service - business logic for variant queries."""

import logging
import uuid
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Tuple

from config import get_settings
from db.clickhouse import ClickHouseClient
from db.postgres import PostgresClient
from services.cache_service import CacheService

logger = logging.getLogger(__name__)

settings = get_settings()


@dataclass
class QueryFilters:
    """Filter parameters for variant queries."""

    variant_types: Optional[List[str]] = None
    consequences: Optional[List[str]] = None
    min_af: Optional[float] = None
    max_af: Optional[float] = None
    genes: Optional[List[str]] = None
    quality_threshold: Optional[float] = None
    filter_pass: bool = False


class VariantService:
    """Service layer for variant data operations."""

    def __init__(
        self,
        clickhouse: ClickHouseClient,
        postgres: PostgresClient,
        cache: Optional[CacheService] = None,
    ):
        """Initialize variant service.

        Args:
            clickhouse: ClickHouse client instance
            postgres: PostgreSQL client instance
            cache: Optional cache service instance
        """
        self.clickhouse = clickhouse
        self.postgres = postgres
        self.cache = cache

    async def get_variants(
        self,
        sample_id: str,
        chromosome: str,
        start: int,
        end: int,
        filters: Optional[QueryFilters] = None,
        limit: int = 10000,
        offset: int = 0,
        use_cache: bool = True,
    ) -> Tuple[List[Dict[str, Any]], int]:
        """Get variants in a genomic region.

        Args:
            sample_id: Sample UUID
            chromosome: Chromosome name
            start: Start position
            end: End position
            filters: Optional query filters
            limit: Max results
            offset: Pagination offset
            use_cache: Whether to use cache

        Returns:
            Tuple of (variants list, total count)
        """
        filters = filters or QueryFilters()
        limit = min(limit, settings.max_query_limit)

        params = {
            "sample_id": sample_id,
            "chromosome": chromosome,
            "start": start,
            "end": end,
            "variant_types": filters.variant_types,
            "consequences": filters.consequences,
            "min_af": filters.min_af,
            "genes": filters.genes,
            "limit": limit,
            "offset": offset,
        }

        if use_cache and self.cache:
            return await self.cache.cache_query(
                prefix="variants",
                params=params,
                func=self._fetch_variants,
                sample_id=sample_id,
                chromosome=chromosome,
                start=start,
                end=end,
                filters=filters,
                limit=limit,
                offset=offset,
            )

        return await self._fetch_variants(
            sample_id, chromosome, start, end, filters, limit, offset
        )

    async def _fetch_variants(
        self,
        sample_id: str,
        chromosome: str,
        start: int,
        end: int,
        filters: QueryFilters,
        limit: int,
        offset: int,
    ) -> Tuple[List[Dict[str, Any]], int]:
        """Fetch variants from ClickHouse."""
        variants, total = await self.clickhouse.get_variants_in_region(
            sample_id=sample_id,
            chromosome=chromosome,
            start=start,
            end=end,
            variant_types=filters.variant_types,
            consequences=filters.consequences,
            min_af=filters.min_af,
            genes=filters.genes,
            limit=limit,
            offset=offset,
        )

        if variants:
            variant_ids = [
                f"{v['chromosome']}-{v['position']}-{v['ref']}-{v['alt']}"
                for v in variants
            ]
            annotations = await self.clickhouse.get_variant_annotations(
                sample_id, variant_ids
            )

            for v in variants:
                vid = f"{v['chromosome']}-{v['position']}-{v['ref']}-{v['alt']}"
                if vid in annotations:
                    v["annotations"] = annotations[vid]

        return variants, total

    async def get_density(
        self,
        sample_id: str,
        chromosome: str,
        start: int,
        end: int,
        bin_size: int = 1000000,
        use_cache: bool = True,
    ) -> List[Dict[str, Any]]:
        """Get variant density for a region.

        Args:
            sample_id: Sample UUID
            chromosome: Chromosome name
            start: Start position
            end: End position
            bin_size: Bin size in base pairs
            use_cache: Whether to use cache

        Returns:
            List of density bins
        """
        params = {
            "sample_id": sample_id,
            "chromosome": chromosome,
            "start": start,
            "end": end,
            "bin_size": bin_size,
        }

        if use_cache and self.cache:
            return await self.cache.cache_query(
                prefix="density",
                params=params,
                func=self.clickhouse.get_variant_density,
                sample_id=sample_id,
                chromosome=chromosome,
                start=start,
                end=end,
                bin_size=bin_size,
            )

        return await self.clickhouse.get_variant_density(
            sample_id, chromosome, start, end, bin_size
        )

    async def get_genome_wide_density(
        self,
        sample_id: str,
        bin_size: int = 1000000,
        use_cache: bool = True,
    ) -> Dict[str, List[Dict[str, Any]]]:
        """Get variant density across all chromosomes.

        Args:
            sample_id: Sample UUID
            bin_size: Bin size in base pairs
            use_cache: Whether to use cache

        Returns:
            Dictionary mapping chromosome to density bins
        """
        chromosomes = [
            "1", "2", "3", "4", "5", "6", "7", "8", "9", "10",
            "11", "12", "13", "14", "15", "16", "17", "18", "19", "20",
            "21", "22", "X", "Y",
        ]

        results: Dict[str, List[Dict[str, Any]]] = {}

        for chrom in chromosomes:
            chrom_sizes = {
                "1": 248956422, "2": 242193529, "3": 198295559,
                "4": 190214555, "5": 181538259, "6": 170805979,
                "7": 159345973, "8": 145138636, "9": 138394717,
                "10": 133797422, "11": 135086622, "12": 133275309,
                "13": 114364328, "14": 107043718, "15": 101991189,
                "16": 90338345, "17": 83257441, "18": 80373285,
                "19": 58617616, "20": 64444167, "21": 46709983,
                "22": 50818468, "X": 156040895, "Y": 57227415,
            }
            if chrom in chrom_sizes:
                density = await self.get_density(
                    sample_id=sample_id,
                    chromosome=chrom,
                    start=0,
                    end=chrom_sizes[chrom],
                    bin_size=bin_size,
                    use_cache=use_cache,
                )
                results[chrom] = density

        return results

    async def compare_samples(
        self,
        sample1_id: str,
        sample2_id: str,
        chromosome: str,
        start: int,
        end: int,
        use_cache: bool = True,
    ) -> Dict[str, List[Dict[str, Any]]]:
        """Compare variants between two samples.

        Args:
            sample1_id: First sample UUID
            sample2_id: Second sample UUID
            chromosome: Chromosome name
            start: Start position
            end: End position
            use_cache: Whether to use cache

        Returns:
            Dictionary with 'unique_to_sample1', 'unique_to_sample2', 'shared'
        """
        params = {
            "sample1_id": sample1_id,
            "sample2_id": sample2_id,
            "chromosome": chromosome,
            "start": start,
            "end": end,
        }

        if use_cache and self.cache:
            return await self.cache.cache_query(
                prefix="comparison",
                params=params,
                func=self.clickhouse.compare_samples,
                sample1_id=sample1_id,
                sample2_id=sample2_id,
                chromosome=chromosome,
                start=start,
                end=end,
            )

        return await self.clickhouse.compare_samples(
            sample1_id, sample2_id, chromosome, start, end
        )

    async def get_sample_stats(
        self,
        sample_id: str,
        use_cache: bool = True,
    ) -> Dict[str, Any]:
        """Get comprehensive statistics for a sample.

        Args:
            sample_id: Sample UUID
            use_cache: Whether to use cache

        Returns:
            Dictionary with sample statistics
        """
        params = {"sample_id": sample_id, "type": "full_stats"}

        if use_cache and self.cache:
            return await self.cache.cache_query(
                prefix="stats",
                params=params,
                func=self._fetch_sample_stats,
                sample_id=sample_id,
            )

        return await self._fetch_sample_stats(sample_id)

    async def _fetch_sample_stats(self, sample_id: str) -> Dict[str, Any]:
        """Fetch and compute sample statistics."""
        base_stats = await self.clickhouse.get_sample_stats(sample_id)

        sample_metadata = await self.postgres.get_sample(uuid.UUID(sample_id))

        result = {
            **base_stats,
            "metadata": sample_metadata,
        }

        return result

    async def get_variants_by_ids(
        self,
        sample_id: str,
        variant_ids: List[str],
    ) -> List[Dict[str, Any]]:
        """Get specific variants by their IDs.

        Args:
            sample_id: Sample UUID
            variant_ids: List of variant IDs

        Returns:
            List of variant dictionaries
        """
        if not variant_ids:
            return []

        query = """
            SELECT
                chromosome,
                position,
                ref,
                alt,
                variant_type,
                consequence,
                gene_id,
                af,
                quality,
                filter
            FROM variants
            WHERE sample_id = {sample_id:UUID}
        """
        params: Dict[str, Any] = {"sample_id": sample_id}

        id_conditions = []
        for i, vid in enumerate(variant_ids):
            parts = vid.split("-")
            if len(parts) >= 3:
                chrom = parts[0]
                pos = int(parts[1])
                param_key = f"vid_{i}"
                id_conditions.append(
                    f"(chromosome = {{chrom_{i}:String}} AND position = {{pos_{i}:Int32}})"
                )
                params[f"chrom_{i}"] = chrom
                params[f"pos_{i}"] = pos

        if id_conditions:
            query += " AND (" + " OR ".join(id_conditions) + ")"

        results = await self.clickhouse.query(query, params)

        annotations = await self.clickhouse.get_variant_annotations(sample_id, variant_ids)
        for v in results:
            vid = f"{v['chromosome']}-{v['position']}-{v['ref']}-{v['alt']}"
            if vid in annotations:
                v["annotations"] = annotations[vid]

        return results

    async def search_variants(
        self,
        sample_id: str,
        query: str,
        limit: int = 100,
    ) -> List[Dict[str, Any]]:
        """Search variants by gene or variant ID.

        Args:
            sample_id: Sample UUID
            query: Search query
            limit: Max results

        Returns:
            List of matching variants
        """
        clickhouse_query = """
            SELECT
                chromosome,
                position,
                ref,
                alt,
                variant_type,
                consequence,
                gene_id,
                af,
                quality
            FROM variants
            WHERE sample_id = {sample_id:UUID}
              AND (
                gene_id ILIKE {query:String}
                OR toString(position) = {exact:String}
              )
            ORDER BY af DESC
            LIMIT {limit:Int32}
        """
        params = {
            "sample_id": sample_id,
            "query": f"%{query}%",
            "exact": query,
            "limit": limit,
        }

        return await self.clickhouse.query(clickhouse_query, params)
