"""Main VCF parsing workflow - orchestrates parsing, annotation, and insertion."""

import asyncio
import logging
import os
import uuid
from dataclasses import dataclass
from typing import Any, Callable, Dict, Optional

from dotenv import load_dotenv

from parser import ParsedVariant, VCFParser
from annotator import VariantAnnotator
from indexer import VariantIndexer
from clickhouse_writer import ClickHouseWriter

load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)


@dataclass
class ParseResult:
    """Result of a VCF parsing job."""

    sample_id: uuid.UUID
    success: bool
    variant_count: int
    error_message: Optional[str] = None
    stats: Dict[str, Any] = None


class VCFParseWorkflow:
    """Orchestrates the complete VCF parsing and ingestion workflow."""

    def __init__(
        self,
        clickhouse_host: str = None,
        clickhouse_port: int = None,
        clickhouse_user: str = None,
        clickhouse_password: str = None,
        clickhouse_db: str = None,
    ):
        """Initialize the workflow.

        Args:
            clickhouse_host: ClickHouse hostname (defaults to env)
            clickhouse_port: ClickHouse port (defaults to env)
            clickhouse_user: ClickHouse username (defaults to env)
            clickhouse_password: ClickHouse password (defaults to env)
            clickhouse_db: ClickHouse database (defaults to env)
        """
        self.clickhouse_config = {
            "host": clickhouse_host or os.getenv("CLICKHOUSE_HOST", "localhost"),
            "port": clickhouse_port or int(os.getenv("CLICKHOUSE_PORT", "8123")),
            "username": clickhouse_user or os.getenv("CLICKHOUSE_USER", "default"),
            "password": clickhouse_password or os.getenv("CLICKHOUSE_PASSWORD", ""),
            "database": clickhouse_db or os.getenv("CLICKHOUSE_DB", "genome_viz"),
        }
        self.annotator = VariantAnnotator()

    async def parse_and_ingest(
        self,
        vcf_path: str,
        sample_name: str,
        sample_id: Optional[uuid.UUID] = None,
        assembly: str = "hg38",
        threads: int = 4,
        progress_callback: Optional[Callable[[int, int], None]] = None,
    ) -> ParseResult:
        """Parse VCF file and ingest into database.

        Args:
            vcf_path: Path to VCF file
            sample_name: Human-readable sample name
            sample_id: Optional pre-generated sample UUID
            assembly: Genome assembly version
            threads: Number of parsing threads
            progress_callback: Optional callback (processed, total)

        Returns:
            ParseResult with job status and statistics
        """
        sample_id = sample_id or uuid.uuid4()
        logger.info(f"Starting parse job for sample {sample_name} (ID: {sample_id})")

        try:
            total_variants = self._count_variants(vcf_path, assembly, threads)
            logger.info(f"Found {total_variants} variants to process")

            indexer = VariantIndexer(assembly=assembly)
            indexer.initialize_density_bins()

            processed = 0
            chunk_size = 10000

            with ClickHouseWriter(**self.clickhouse_config) as writer:
                with VCFParser(vcf_path, str(sample_id), assembly, threads) as parser:
                    for chunk in parser.parse_variants(chunk_size=chunk_size):
                        variant_dicts = []
                        annotations = []

                        for v in chunk:
                            v_dict = self._variant_to_dict(v)
                            variant_dicts.append(v_dict)
                            writer.insert_variant(sample_id, v_dict)

                            ann = self.annotator.annotate_from_vcf_info(
                                variant_id=v.variant_id,
                                info=v.info,
                            )
                            ann_dict = {
                                "variant_id": ann.variant_id,
                                "hgvsc": ann.hgvsc,
                                "hgvsp": ann.hgvsp,
                                "clinvar_sig": ann.clinvar_sig,
                                "gnomad_af": ann.gnomad_af,
                                "sift": ann.sift,
                                "polyphen": ann.polyphen,
                            }
                            annotations.append(ann_dict)
                            writer.insert_annotation(sample_id, ann_dict)

                        indexer.index_variants(variant_dicts)
                        processed += len(chunk)

                        if progress_callback:
                            await self._call_progress(
                                progress_callback, processed, total_variants
                            )

                for chrom in indexer.stats.density_bins:
                    bin_centers, counts = indexer.get_density_data(chrom)
                    writer.insert_density_data(
                        sample_id=sample_id,
                        chromosome=chrom,
                        bin_centers=bin_centers.tolist(),
                        counts=counts.tolist(),
                        bin_size=indexer.DENSITY_BIN_SIZE,
                    )

                writer.optimize_tables()
                actual_count = writer.get_variant_count(sample_id)

            stats = indexer.get_summary()
            stats["actual_count"] = actual_count

            logger.info(
                f"Successfully ingested {actual_count} variants for sample {sample_name}"
            )

            return ParseResult(
                sample_id=sample_id,
                success=True,
                variant_count=actual_count,
                stats=stats,
            )

        except Exception as e:
            logger.exception(f"Error parsing VCF: {e}")
            return ParseResult(
                sample_id=sample_id,
                success=False,
                variant_count=0,
                error_message=str(e),
            )

    def _count_variants(self, vcf_path: str, assembly: str, threads: int) -> int:
        """Count total variants for progress tracking."""
        try:
            with VCFParser(vcf_path, "count", assembly, threads) as parser:
                return parser.count_variants()
        except Exception:
            return 0

    @staticmethod
    def _variant_to_dict(variant: ParsedVariant) -> Dict[str, Any]:
        """Convert ParsedVariant dataclass to dictionary."""
        return {
            "variant_id": variant.variant_id,
            "chromosome": variant.chromosome,
            "position": variant.position,
            "ref": variant.ref,
            "alt": variant.alt,
            "variant_type": variant.variant_type,
            "consequence": variant.consequence,
            "gene_id": variant.gene_id,
            "af": variant.af,
            "quality": variant.quality,
            "filter_status": variant.filter_status,
            "info": variant.info,
        }

    @staticmethod
    async def _call_progress(
        callback: Callable[[int, int], None],
        processed: int,
        total: int,
    ) -> None:
        """Safely call progress callback, supporting both sync and async."""
        try:
            if asyncio.iscoroutinefunction(callback):
                await callback(processed, total)
            else:
                callback(processed, total)
        except Exception as e:
            logger.warning(f"Progress callback error: {e}")

    async def delete_sample(self, sample_id: uuid.UUID) -> bool:
        """Delete all data for a sample.

        Args:
            sample_id: Sample UUID to delete

        Returns:
            True if successful
        """
        try:
            with ClickHouseWriter(**self.clickhouse_config) as writer:
                for table in ["variants", "variant_annotations", "variant_density"]:
                    writer._client.command(
                        f"ALTER TABLE {table} DELETE WHERE sample_id = %s",
                        parameters=[sample_id],
                    )
            logger.info(f"Deleted sample data for {sample_id}")
            return True
        except Exception as e:
            logger.error(f"Error deleting sample {sample_id}: {e}")
            return False


async def main():
    """Command-line entry point."""
    import argparse

    parser = argparse.ArgumentParser(description="Parse VCF file and ingest into ClickHouse")
    parser.add_argument("vcf_path", help="Path to VCF file")
    parser.add_argument("sample_name", help="Sample name")
    parser.add_argument("--assembly", default="hg38", help="Genome assembly")
    parser.add_argument("--threads", type=int, default=4, help="Number of threads")

    args = parser.parse_args()

    workflow = VCFParseWorkflow()

    def progress(processed, total):
        if total > 0:
            pct = (processed / total) * 100
            logger.info(f"Progress: {processed}/{total} ({pct:.1f}%)")
        else:
            logger.info(f"Processed: {processed}")

    result = await workflow.parse_and_ingest(
        vcf_path=args.vcf_path,
        sample_name=args.sample_name,
        assembly=args.assembly,
        threads=args.threads,
        progress_callback=progress,
    )

    if result.success:
        print(f"Success! Sample ID: {result.sample_id}")
        print(f"Variants ingested: {result.variant_count}")
        if result.stats:
            print(f"Stats: {result.stats}")
    else:
        print(f"Failed: {result.error_message}")
        return 1

    return 0


if __name__ == "__main__":
    asyncio.run(main())
