"""ClickHouse Writer - Batch inserts variant data into ClickHouse efficiently."""

import logging
import os
import uuid
from typing import Any, Dict, List, Optional

import clickhouse_connect
from clickhouse_connect.driver import Client

logger = logging.getLogger(__name__)


class ClickHouseWriter:
    """High-performance writer for variant data into ClickHouse.

    Features:
    - Batch inserts with configurable batch size
    - Automatic table creation with proper schema
    - Connection pooling and retry logic
    - Index creation for fast queries
    """

    DEFAULT_BATCH_SIZE = 50000
    DEFAULT_INSERT_BLOCK_SIZE = 1000000

    VARIANTS_TABLE_DDL = """
    CREATE TABLE IF NOT EXISTS variants (
        sample_id UUID,
        chromosome LowCardinality(String),
        position Int32,
        ref String,
        alt String,
        variant_type LowCardinality(String),
        consequence LowCardinality(String),
        gene_id LowCardinality(String),
        af Float32,
        quality Float32,
        filter String,
        info Nested(
            key String,
            value String
        ),
        created_at DateTime DEFAULT now()
    ) ENGINE = MergeTree()
    PARTITION BY (chromosome, toYYYYMM(created_at))
    ORDER BY (sample_id, chromosome, position, gene_id)
    SETTINGS index_granularity = 8192
    """

    ANNOTATIONS_TABLE_DDL = """
    CREATE TABLE IF NOT EXISTS variant_annotations (
        variant_id String,
        sample_id UUID,
        hgvsc String,
        hgvsp String,
        clinvar_sig String,
        gnomad_af Nullable(Float32),
        sift Nullable(Float32),
        polyphen Nullable(Float32)
    ) ENGINE = MergeTree()
    ORDER BY (variant_id, sample_id)
    """

    GENES_TABLE_DDL = """
    CREATE TABLE IF NOT EXISTS genes (
        gene_id String,
        symbol String,
        name String,
        chromosome String,
        start Int32,
        end Int32,
        strand String,
        biotype String
    ) ENGINE = ReplacingMergeTree()
    ORDER BY gene_id
    """

    DENSITY_TABLE_DDL = """
    CREATE TABLE IF NOT EXISTS variant_density (
        sample_id UUID,
        chromosome LowCardinality(String),
        bin_start Int32,
        bin_end Int32,
        count Int32
    ) ENGINE = MergeTree()
    PARTITION BY chromosome
    ORDER BY (sample_id, chromosome, bin_start)
    """

    def __init__(
        self,
        host: str = "localhost",
        port: int = 8123,
        username: str = "default",
        password: str = "",
        database: str = "genome_viz",
        batch_size: int = DEFAULT_BATCH_SIZE,
    ):
        """Initialize ClickHouse writer.

        Args:
            host: ClickHouse server hostname
            port: ClickHouse HTTP port
            username: Database username
            password: Database password
            database: Database name
            batch_size: Number of records per insert batch
        """
        self.host = host
        self.port = port
        self.username = username
        self.password = password
        self.database = database
        self.batch_size = batch_size
        self._client: Optional[Client] = None
        self._variant_buffer: List[Dict[str, Any]] = []
        self._annotation_buffer: List[Dict[str, Any]] = []

    def connect(self) -> None:
        """Establish connection to ClickHouse."""
        logger.info(f"Connecting to ClickHouse at {self.host}:{self.port}")
        self._client = clickhouse_connect.get_client(
            host=self.host,
            port=self.port,
            username=self.username,
            password=self.password,
            database=self.database,
            connect_timeout=30,
            send_receive_timeout=300,
        )
        self._client.command(f"CREATE DATABASE IF NOT EXISTS {self.database}")
        self._client.command(f"USE {self.database}")
        logger.info("Connected to ClickHouse successfully")

    def close(self) -> None:
        """Close connection to ClickHouse."""
        if self._variant_buffer:
            self.flush_variants()
        if self._annotation_buffer:
            self.flush_annotations()
        if self._client is not None:
            self._client.close()
            self._client = None
            logger.info("ClickHouse connection closed")

    def __enter__(self) -> "ClickHouseWriter":
        """Context manager entry."""
        self.connect()
        self.create_tables()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        """Context manager exit."""
        self.close()

    def create_tables(self) -> None:
        """Create all required tables and indices."""
        if self._client is None:
            raise RuntimeError("Not connected to ClickHouse")

        logger.info("Creating database tables...")

        self._client.command(self.VARIANTS_TABLE_DDL)
        self._client.command(self.ANNOTATIONS_TABLE_DDL)
        self._client.command(self.GENES_TABLE_DDL)
        self._client.command(self.DENSITY_TABLE_DDL)

        self._create_indices()
        logger.info("Tables created successfully")

    def _create_indices(self) -> None:
        """Create data skipping indices for fast filtering."""
        if self._client is None:
            return

        indices = [
            (
                "idx_variant_position",
                "variants",
                "position",
                "minmax GRANULARITY 4",
            ),
            (
                "idx_variant_type",
                "variants",
                "variant_type",
                "set(0) GRANULARITY 1",
            ),
            (
                "idx_consequence",
                "variants",
                "consequence",
                "set(0) GRANULARITY 1",
            ),
            (
                "idx_gene_id",
                "variants",
                "gene_id",
                "bloom_filter(0.01) GRANULARITY 4",
            ),
            (
                "idx_af",
                "variants",
                "af",
                "minmax GRANULARITY 4",
            ),
        ]

        for idx_name, table, column, idx_type in indices:
            try:
                self._client.command(
                    f"ALTER TABLE {table} ADD INDEX IF NOT EXISTS "
                    f"{idx_name} ({column}) TYPE {idx_type}"
                )
                self._client.command(f"ALTER TABLE {table} MATERIALIZE INDEX {idx_name}")
            except Exception as e:
                logger.warning(f"Could not create index {idx_name}: {e}")

    def insert_variant(
        self,
        sample_id: uuid.UUID,
        variant: Dict[str, Any],
    ) -> None:
        """Buffer a single variant for insertion.

        Args:
            sample_id: Sample UUID
            variant: Variant dictionary from parser
        """
        info_keys: List[str] = []
        info_values: List[str] = []
        for k, v in variant.get("info", {}).items():
            info_keys.append(str(k))
            info_values.append(str(v)[:255])

        record = {
            "sample_id": sample_id,
            "chromosome": str(variant["chromosome"]),
            "position": int(variant["position"]),
            "ref": variant["ref"],
            "alt": variant["alt"],
            "variant_type": variant["variant_type"],
            "consequence": variant["consequence"],
            "gene_id": variant["gene_id"],
            "af": float(variant["af"]),
            "quality": float(variant.get("quality", 0.0)),
            "filter": variant.get("filter_status", "PASS"),
            "info.key": info_keys,
            "info.value": info_values,
        }

        self._variant_buffer.append(record)

        if len(self._variant_buffer) >= self.batch_size:
            self.flush_variants()

    def insert_annotation(
        self,
        sample_id: uuid.UUID,
        annotation: Dict[str, Any],
    ) -> None:
        """Buffer a single annotation for insertion.

        Args:
            sample_id: Sample UUID
            annotation: Annotation dictionary
        """
        record = {
            "variant_id": annotation["variant_id"],
            "sample_id": sample_id,
            "hgvsc": annotation.get("hgvsc", ""),
            "hgvsp": annotation.get("hgvsp", ""),
            "clinvar_sig": annotation.get("clinvar_sig", ""),
            "gnomad_af": annotation.get("gnomad_af"),
            "sift": annotation.get("sift"),
            "polyphen": annotation.get("polyphen"),
        }

        self._annotation_buffer.append(record)

        if len(self._annotation_buffer) >= self.batch_size:
            self.flush_annotations()

    def flush_variants(self) -> None:
        """Flush buffered variants to database."""
        if not self._variant_buffer or self._client is None:
            return

        count = len(self._variant_buffer)
        logger.info(f"Inserting {count} variants into ClickHouse...")

        try:
            self._client.insert(
                "variants",
                self._variant_buffer,
                column_names=[
                    "sample_id", "chromosome", "position", "ref", "alt",
                    "variant_type", "consequence", "gene_id", "af",
                    "quality", "filter", "info.key", "info.value",
                ],
                settings={"insert_block_size": self.DEFAULT_INSERT_BLOCK_SIZE},
            )
            logger.info(f"Successfully inserted {count} variants")
        except Exception as e:
            logger.error(f"Error inserting variants: {e}")
            raise
        finally:
            self._variant_buffer = []

    def flush_annotations(self) -> None:
        """Flush buffered annotations to database."""
        if not self._annotation_buffer or self._client is None:
            return

        count = len(self._annotation_buffer)
        logger.info(f"Inserting {count} annotations into ClickHouse...")

        try:
            self._client.insert(
                "variant_annotations",
                self._annotation_buffer,
                column_names=[
                    "variant_id", "sample_id", "hgvsc", "hgvsp",
                    "clinvar_sig", "gnomad_af", "sift", "polyphen",
                ],
            )
            logger.info(f"Successfully inserted {count} annotations")
        except Exception as e:
            logger.error(f"Error inserting annotations: {e}")
            raise
        finally:
            self._annotation_buffer = []

    def insert_density_data(
        self,
        sample_id: uuid.UUID,
        chromosome: str,
        bin_centers: List[int],
        counts: List[int],
        bin_size: int = 1000000,
    ) -> None:
        """Insert pre-computed density histogram data.

        Args:
            sample_id: Sample UUID
            chromosome: Chromosome name
            bin_centers: List of bin center positions
            counts: List of variant counts per bin
            bin_size: Size of each bin in base pairs
        """
        if self._client is None:
            raise RuntimeError("Not connected to ClickHouse")

        records = []
        half_bin = bin_size // 2
        for center, count in zip(bin_centers, counts):
            if count == 0:
                continue
            records.append({
                "sample_id": sample_id,
                "chromosome": str(chromosome),
                "bin_start": center - half_bin,
                "bin_end": center + half_bin,
                "count": int(count),
            })

        if records:
            self._client.insert(
                "variant_density",
                records,
                column_names=["sample_id", "chromosome", "bin_start", "bin_end", "count"],
            )
            logger.info(f"Inserted {len(records)} density records for chr{chromosome}")

    def insert_genes(self, genes: List[Dict[str, Any]]) -> None:
        """Insert gene annotations into genes table.

        Args:
            genes: List of gene dictionaries
        """
        if not genes or self._client is None:
            return

        records = []
        for gene in genes:
            records.append({
                "gene_id": gene["gene_id"],
                "symbol": gene["symbol"],
                "name": gene.get("name", ""),
                "chromosome": str(gene["chromosome"]),
                "start": int(gene["start"]),
                "end": int(gene["end"]),
                "strand": gene.get("strand", "."),
                "biotype": gene.get("biotype", "protein_coding"),
            })

        self._client.insert(
            "genes",
            records,
            column_names=[
                "gene_id", "symbol", "name", "chromosome",
                "start", "end", "strand", "biotype",
            ],
        )
        logger.info(f"Inserted {len(records)} genes")

    def optimize_tables(self) -> None:
        """Optimize tables after bulk insertion."""
        if self._client is None:
            return

        logger.info("Optimizing tables...")
        for table in ["variants", "variant_annotations", "variant_density"]:
            try:
                self._client.command(f"OPTIMIZE TABLE {table} FINAL")
                logger.info(f"Optimized table {table}")
            except Exception as e:
                logger.warning(f"Could not optimize table {table}: {e}")

    def get_variant_count(self, sample_id: uuid.UUID) -> int:
        """Get count of variants for a sample.

        Args:
            sample_id: Sample UUID

        Returns:
            Number of variants
        """
        if self._client is None:
            return 0

        result = self._client.query(
            "SELECT COUNT(*) FROM variants WHERE sample_id = %s",
            parameters=[sample_id],
        )
        return int(result.result_rows[0][0])
