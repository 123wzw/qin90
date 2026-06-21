"""ClickHouse database connection and query utilities."""

import logging
from contextlib import asynccontextmanager
from typing import Any, AsyncGenerator, Dict, List, Optional, Tuple

import clickhouse_connect
from clickhouse_connect.driver import AsyncClient

logger = logging.getLogger(__name__)


class ClickHouseClient:
    """Async wrapper for ClickHouse client with connection pooling."""

    _instance: Optional["ClickHouseClient"] = None

    def __init__(
        self,
        host: str = "localhost",
        port: int = 8123,
        username: str = "default",
        password: str = "",
        database: str = "genome_viz",
    ):
        """Initialize ClickHouse client."""
        self.host = host
        self.port = port
        self.username = username
        self.password = password
        self.database = database
        self._client: Optional[AsyncClient] = None

    @classmethod
    def get_instance(cls, **kwargs) -> "ClickHouseClient":
        """Get singleton instance."""
        if cls._instance is None:
            cls._instance = cls(**kwargs)
        return cls._instance

    async def connect(self) -> None:
        """Establish async connection to ClickHouse."""
        if self._client is not None:
            return

        logger.info(f"Connecting to ClickHouse at {self.host}:{self.port}")
        self._client = clickhouse_connect.get_async_client(
            host=self.host,
            port=self.port,
            username=self.username,
            password=self.password,
            database=self.database,
            connect_timeout=30,
            send_receive_timeout=300,
        )
        await self._client.command(f"CREATE DATABASE IF NOT EXISTS {self.database}")
        await self._client.command(f"USE {self.database}")
        logger.info("Connected to ClickHouse successfully")

    async def close(self) -> None:
        """Close the connection."""
        if self._client is not None:
            await self._client.close()
            self._client = None
            logger.info("ClickHouse connection closed")

    async def query(
        self,
        query: str,
        parameters: Optional[Dict[str, Any]] = None,
    ) -> List[Dict[str, Any]]:
        """Execute a query and return results as list of dicts.

        Args:
            query: SQL query string
            parameters: Query parameters

        Returns:
            List of result rows as dictionaries
        """
        if self._client is None:
            await self.connect()

        result = await self._client.query(query, parameters=parameters)
        columns = result.column_names
        return [dict(zip(columns, row)) for row in result.result_rows]

    async def query_value(
        self,
        query: str,
        parameters: Optional[Dict[str, Any]] = None,
    ) -> Any:
        """Execute a query and return a single value.

        Args:
            query: SQL query string
            parameters: Query parameters

        Returns:
            First value of first row
        """
        results = await self.query(query, parameters)
        if results and len(results) > 0:
            return list(results[0].values())[0]
        return None

    async def query_with_progress(
        self,
        query: str,
        parameters: Optional[Dict[str, Any]] = None,
        chunk_size: int = 10000,
    ) -> AsyncGenerator[List[Dict[str, Any]], None]:
        """Execute query and yield results in chunks.

        Args:
            query: SQL query string
            parameters: Query parameters
            chunk_size: Number of rows per chunk

        Yields:
            Chunks of result rows
        """
        if self._client is None:
            await self.connect()

        result = await self._client.query(query, parameters=parameters)
        columns = result.column_names
        rows = result.result_rows

        for i in range(0, len(rows), chunk_size):
            chunk = rows[i : i + chunk_size]
            yield [dict(zip(columns, row)) for row in chunk]

    async def command(
        self,
        cmd: str,
        parameters: Optional[Dict[str, Any]] = None,
    ) -> Any:
        """Execute a non-query command.

        Args:
            cmd: SQL command
            parameters: Command parameters

        Returns:
            Command result
        """
        if self._client is None:
            await self.connect()
        return await self._client.command(cmd, parameters=parameters)

    async def insert(
        self,
        table: str,
        data: List[Dict[str, Any]],
        column_names: Optional[List[str]] = None,
    ) -> None:
        """Insert data into a table.

        Args:
            table: Table name
            data: List of row dictionaries
            column_names: Optional column names
        """
        if self._client is None:
            await self.connect()

        if not data:
            return

        if column_names is None:
            column_names = list(data[0].keys())

        await self._client.insert(table, data, column_names=column_names)

    async def get_variants_in_region(
        self,
        sample_id: str,
        chromosome: str,
        start: int,
        end: int,
        variant_types: Optional[List[str]] = None,
        consequences: Optional[List[str]] = None,
        min_af: Optional[float] = None,
        genes: Optional[List[str]] = None,
        limit: int = 10000,
        offset: int = 0,
    ) -> Tuple[List[Dict[str, Any]], int]:
        """Get variants in a genomic region with filters.

        Args:
            sample_id: Sample UUID
            chromosome: Chromosome name
            start: Start position
            end: End position
            variant_types: Filter by variant types
            consequences: Filter by consequences
            min_af: Minimum allele frequency
            genes: Filter by gene IDs
            limit: Max results
            offset: Pagination offset

        Returns:
            Tuple of (variants list, total count)
        """
        conditions = [
            "sample_id = {sample_id:UUID}",
            "chromosome = {chromosome:String}",
            "position >= {start:Int32}",
            "position <= {end:Int32}",
        ]
        params: Dict[str, Any] = {
            "sample_id": sample_id,
            "chromosome": str(chromosome),
            "start": start,
            "end": end,
        }

        if variant_types:
            conditions.append("variant_type IN ({variant_types:Array(String)})")
            params["variant_types"] = variant_types

        if consequences:
            conditions.append("consequence IN ({consequences:Array(String)})")
            params["consequences"] = consequences

        if min_af is not None:
            conditions.append("af >= {min_af:Float32}")
            params["min_af"] = min_af

        if genes:
            conditions.append("gene_id IN ({genes:Array(String)})")
            params["genes"] = genes

        where_clause = " AND ".join(conditions)

        count_query = f"""
            SELECT COUNT(*) as total
            FROM variants
            WHERE {where_clause}
        """
        total = await self.query_value(count_query, params) or 0

        query = f"""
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
                filter,
                info.key as info_keys,
                info.value as info_values
            FROM variants
            WHERE {where_clause}
            ORDER BY position
            LIMIT {limit} OFFSET {offset}
        """

        variants = await self.query(query, params)

        for v in variants:
            if "info_keys" in v and "info_values" in v:
                v["info"] = dict(zip(v.pop("info_keys", []), v.pop("info_values", [])))

        return variants, total

    async def get_variant_density(
        self,
        sample_id: str,
        chromosome: str,
        start: int,
        end: int,
        bin_size: int = 1000000,
    ) -> List[Dict[str, Any]]:
        """Get variant density histogram for a region.

        Args:
            sample_id: Sample UUID
            chromosome: Chromosome name
            start: Start position
            end: End position
            bin_size: Bin size in base pairs

        Returns:
            List of density bins
        """
        query = """
            SELECT
                bin_start,
                bin_end,
                count
            FROM variant_density
            WHERE sample_id = {sample_id:UUID}
              AND chromosome = {chromosome:String}
              AND bin_end >= {start:Int32}
              AND bin_start <= {end:Int32}
            ORDER BY bin_start
        """
        params = {
            "sample_id": sample_id,
            "chromosome": str(chromosome),
            "start": start,
            "end": end,
        }

        return await self.query(query, params)

    async def get_variant_annotations(
        self,
        sample_id: str,
        variant_ids: List[str],
    ) -> Dict[str, Dict[str, Any]]:
        """Get annotations for multiple variants.

        Args:
            sample_id: Sample UUID
            variant_ids: List of variant IDs

        Returns:
            Dictionary mapping variant_id to annotation
        """
        query = """
            SELECT
                variant_id,
                hgvsc,
                hgvsp,
                clinvar_sig,
                gnomad_af,
                sift,
                polyphen
            FROM variant_annotations
            WHERE sample_id = {sample_id:UUID}
              AND variant_id IN ({variant_ids:Array(String)})
        """
        params = {
            "sample_id": sample_id,
            "variant_ids": variant_ids,
        }

        results = await self.query(query, params)
        return {row["variant_id"]: row for row in results}

    async def compare_samples(
        self,
        sample1_id: str,
        sample2_id: str,
        chromosome: str,
        start: int,
        end: int,
    ) -> Dict[str, List[Dict[str, Any]]]:
        """Compare variants between two samples in a region.

        Args:
            sample1_id: First sample UUID
            sample2_id: Second sample UUID
            chromosome: Chromosome name
            start: Start position
            end: End position

        Returns:
            Dictionary with 'unique_to_sample1', 'unique_to_sample2', 'shared'
        """
        query = """
            SELECT
                v1.position as pos1,
                v1.ref as ref1,
                v1.alt as alt1,
                v1.variant_type as type1,
                v1.consequence as cons1,
                v2.position as pos2,
                v2.ref as ref2,
                v2.alt as alt2,
                v2.variant_type as type2,
                v2.consequence as cons2,
                CASE
                    WHEN v1.position = v2.position AND v1.alt = v2.alt THEN 'shared'
                    WHEN v2.position IS NULL THEN 'sample1_only'
                    ELSE 'sample2_only'
                END as category
            FROM (
                SELECT position, ref, alt, variant_type, consequence
                FROM variants
                WHERE sample_id = {sample1:UUID}
                  AND chromosome = {chrom:String}
                  AND position BETWEEN {start:Int32} AND {end:Int32}
            ) v1
            ANY LEFT JOIN (
                SELECT position, ref, alt, variant_type, consequence
                FROM variants
                WHERE sample_id = {sample2:UUID}
                  AND chromosome = {chrom:String}
                  AND position BETWEEN {start:Int32} AND {end:Int32}
            ) v2 ON v1.position = v2.position AND v1.alt = v2.alt

            UNION ALL

            SELECT
                v1.position as pos1,
                v1.ref as ref1,
                v1.alt as alt1,
                v1.variant_type as type1,
                v1.consequence as cons1,
                v2.position as pos2,
                v2.ref as ref2,
                v2.alt as alt2,
                v2.variant_type as type2,
                v2.consequence as cons2,
                'sample2_only' as category
            FROM (
                SELECT position, ref, alt, variant_type, consequence
                FROM variants
                WHERE sample_id = {sample2:UUID}
                  AND chromosome = {chrom:String}
                  AND position BETWEEN {start:Int32} AND {end:Int32}
            ) v2
            ANY LEFT JOIN (
                SELECT position, ref, alt, variant_type, consequence
                FROM variants
                WHERE sample_id = {sample1:UUID}
                  AND chromosome = {chrom:String}
                  AND position BETWEEN {start:Int32} AND {end:Int32}
            ) v1 ON v2.position = v1.position AND v2.alt = v1.alt
            WHERE v1.position IS NULL
        """
        params = {
            "sample1": sample1_id,
            "sample2": sample2_id,
            "chrom": str(chromosome),
            "start": start,
            "end": end,
        }

        results = await self.query(query, params)

        comparison = {
            "unique_to_sample1": [],
            "unique_to_sample2": [],
            "shared": [],
        }

        for row in results:
            cat = row["category"]
            if cat == "shared" and row.get("pos1"):
                comparison["shared"].append({
                    "position": row["pos1"],
                    "ref": row["ref1"],
                    "alt": row["alt1"],
                    "variant_type_sample1": row["type1"],
                    "variant_type_sample2": row["type2"],
                    "consequence_sample1": row["cons1"],
                    "consequence_sample2": row["cons2"],
                })
            elif cat == "sample1_only" and row.get("pos1"):
                comparison["unique_to_sample1"].append({
                    "position": row["pos1"],
                    "ref": row["ref1"],
                    "alt": row["alt1"],
                    "variant_type": row["type1"],
                    "consequence": row["cons1"],
                })
            elif cat == "sample2_only" and row.get("pos2"):
                comparison["unique_to_sample2"].append({
                    "position": row["pos2"],
                    "ref": row["ref2"],
                    "alt": row["alt2"],
                    "variant_type": row["type2"],
                    "consequence": row["cons2"],
                })

        return comparison

    async def get_sample_stats(
        self,
        sample_id: str,
    ) -> Dict[str, Any]:
        """Get statistics for a sample.

        Args:
            sample_id: Sample UUID

        Returns:
            Dictionary with sample statistics
        """
        queries = {
            "total_variants": "SELECT COUNT(*) FROM variants WHERE sample_id = {sample_id:UUID}",
            "by_chromosome": """
                SELECT chromosome, COUNT(*) as count
                FROM variants WHERE sample_id = {sample_id:UUID}
                GROUP BY chromosome ORDER BY chromosome
            """,
            "by_type": """
                SELECT variant_type, COUNT(*) as count
                FROM variants WHERE sample_id = {sample_id:UUID}
                GROUP BY variant_type
            """,
            "by_consequence": """
                SELECT consequence, COUNT(*) as count
                FROM variants WHERE sample_id = {sample_id:UUID}
                GROUP BY consequence
            """,
        }

        params = {"sample_id": sample_id}
        stats = {}

        for key, query in queries.items():
            results = await self.query(query, params)
            if key == "total_variants":
                stats[key] = results[0]["count"] if results else 0
            else:
                stats[key] = {r[list(r.keys())[0]]: r["count"] for r in results}

        return stats


@asynccontextmanager
async def get_clickhouse_client(
    host: str = "localhost",
    port: int = 8123,
    username: str = "default",
    password: str = "",
    database: str = "genome_viz",
) -> AsyncGenerator[ClickHouseClient, None]:
    """Context manager for ClickHouse client."""
    client = ClickHouseClient(host, port, username, password, database)
    await client.connect()
    try:
        yield client
    finally:
        await client.close()
