"""VCF File Parser - Core parsing logic using cyvcf2 for high performance."""

import logging
import os
from dataclasses import dataclass, field
from typing import Any, Dict, Generator, List, Optional, Tuple

import numpy as np
from cyvcf2 import VCF, Variant

logger = logging.getLogger(__name__)


@dataclass
class ParsedVariant:
    """Data class representing a parsed genomic variant."""

    variant_id: str
    chromosome: str
    position: int
    ref: str
    alt: str
    variant_type: str
    consequence: str
    gene_id: str
    af: float
    quality: float
    filter_status: str
    info: Dict[str, Any] = field(default_factory=dict)


class VCFParser:
    """High-performance VCF parser using cyvcf2.

    Handles parsing of VCF files with support for:
    - Multi-threaded parsing via cyvcf2's C backend
    - INFO field extraction
    - Genotype parsing
    - Variant type classification (SNP/INDEL/SV)
    """

    VARIANT_TYPES = {
        "snp": "SNP",
        "indel": "INDEL",
        "sv": "SV",
        "mnp": "SNP",
    }

    CONSEQUENCE_PRIORITY = [
        "nonsense",
        "splice",
        "missense",
        "synonymous",
        "other",
    ]

    def __init__(
        self,
        vcf_path: str,
        sample_id: str,
        assembly: str = "hg38",
        threads: int = 4,
    ):
        """Initialize VCF parser.

        Args:
            vcf_path: Path to VCF file (can be .vcf or .vcf.gz)
            sample_id: Unique identifier for the sample
            assembly: Genome assembly version (hg19, hg38, etc.)
            threads: Number of parsing threads
        """
        self.vcf_path = vcf_path
        self.sample_id = sample_id
        self.assembly = assembly
        self.threads = threads
        self._vcf: Optional[VCF] = None
        self._header = None

        if not os.path.exists(vcf_path):
            raise FileNotFoundError(f"VCF file not found: {vcf_path}")

    def __enter__(self) -> "VCFParser":
        """Context manager entry."""
        self.open()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        """Context manager exit."""
        self.close()

    def open(self) -> None:
        """Open the VCF file for parsing."""
        logger.info(f"Opening VCF file: {self.vcf_path}")
        self._vcf = VCF(self.vcf_path, threads=self.threads)
        self._header = self._vcf.header

    def close(self) -> None:
        """Close the VCF file."""
        if self._vcf is not None:
            self._vcf.close()
            self._vcf = None
            logger.info("VCF file closed")

    def get_samples(self) -> List[str]:
        """Get list of sample names in VCF."""
        if self._vcf is None:
            raise RuntimeError("VCF file not open")
        return list(self._vcf.samples)

    def get_header_info(self) -> Dict[str, Any]:
        """Extract VCF header metadata."""
        if self._header is None:
            raise RuntimeError("VCF file not open")

        info_fields = {}
        for h in self._header:
            if h.type == "INFO":
                info_fields[h["ID"]] = {
                    "Number": h["Number"],
                    "Type": h["Type"],
                    "Description": h["Description"],
                }

        return {
            "fileformat": self._header.version,
            "samples": self.get_samples(),
            "info_fields": info_fields,
            "contigs": {c.name: c.length for c in self._header.contigs.values()},
        }

    def count_variants(self, region: Optional[str] = None) -> int:
        """Count total variants in VCF file.

        Args:
            region: Optional region string (e.g., "chr1:1-1000000")

        Returns:
            Total number of variants
        """
        if self._vcf is None:
            raise RuntimeError("VCF file not open")

        count = 0
        iterator = self._vcf(region) if region else self._vcf
        for _ in iterator:
            count += 1
        return count

    def parse_variants(
        self,
        region: Optional[str] = None,
        chunk_size: int = 10000,
        progress_callback=None,
    ) -> Generator[List[ParsedVariant], None, None]:
        """Parse variants in chunks for memory efficiency.

        Args:
            region: Optional region to restrict parsing
            chunk_size: Number of variants per chunk
            progress_callback: Optional callback for progress updates

        Yields:
            Lists of ParsedVariant objects
        """
        if self._vcf is None:
            raise RuntimeError("VCF file not open")

        iterator = self._vcf(region) if region else self._vcf
        chunk: List[ParsedVariant] = []
        processed = 0

        for variant in iterator:
            parsed = self._parse_single_variant(variant)
            if parsed is not None:
                chunk.append(parsed)

            if len(chunk) >= chunk_size:
                yield chunk
                processed += len(chunk)
                if progress_callback:
                    progress_callback(processed)
                chunk = []

        if chunk:
            yield chunk
            processed += len(chunk)
            if progress_callback:
                progress_callback(processed)

        logger.info(f"Parsed {processed} variants total")

    def _parse_single_variant(self, variant: Variant) -> Optional[ParsedVariant]:
        """Parse a single VCF variant record.

        Args:
            variant: cyvcf2 Variant object

        Returns:
            ParsedVariant or None if variant is invalid
        """
        try:
            chrom = self._normalize_chromosome(variant.CHROM)
            pos = variant.POS
            ref = variant.REF
            alts = variant.ALT

            if not alts:
                return None

            alt = alts[0]
            variant_type = self._classify_variant_type(variant, ref, alt)
            consequence = self._extract_consequence(variant)
            gene_id = self._extract_gene(variant)
            af = self._extract_af(variant)
            variant_id = self._generate_variant_id(chrom, pos, ref, alt)

            return ParsedVariant(
                variant_id=variant_id,
                chromosome=chrom,
                position=pos,
                ref=ref,
                alt=alt,
                variant_type=variant_type,
                consequence=consequence,
                gene_id=gene_id,
                af=af,
                quality=float(variant.QUAL) if variant.QUAL else 0.0,
                filter_status=variant.FILTER or "PASS",
                info=self._extract_info(variant),
            )

        except Exception as e:
            logger.warning(f"Error parsing variant at {variant.CHROM}:{variant.POS}: {e}")
            return None

    @staticmethod
    def _normalize_chromosome(chrom: str) -> str:
        """Normalize chromosome names to consistent format."""
        chrom = chrom.replace("chr", "")
        if chrom in ["X", "Y", "M", "MT"]:
            return chrom
        try:
            return str(int(chrom))
        except ValueError:
            return chrom

    @staticmethod
    def _generate_variant_id(chrom: str, pos: int, ref: str, alt: str) -> str:
        """Generate unique variant identifier."""
        return f"{chrom}-{pos}-{ref}-{alt}"

    def _classify_variant_type(self, variant: Variant, ref: str, alt: str) -> str:
        """Classify variant into SNP, INDEL, or SV."""
        if variant.var_type in self.VARIANT_TYPES:
            return self.VARIANT_TYPES[variant.var_type]

        if len(ref) == 1 and len(alt) == 1:
            return "SNP"
        elif len(ref) > 50 or len(alt) > 50:
            return "SV"
        else:
            return "INDEL"

    def _extract_consequence(self, variant: Variant) -> str:
        """Extract variant consequence from INFO fields.

        Looks for CSQ (VEP), ANN (SnpEff), or other common annotation fields.
        """
        info = variant.INFO

        if "CSQ" in info:
            csq = info["CSQ"]
            if isinstance(csq, str):
                consequences = csq.split(",")[0].split("|")
                for c in self.CONSEQUENCE_PRIORITY:
                    if any(c in term.lower() for term in consequences):
                        return c
            return "other"

        if "ANN" in info:
            ann = info["ANN"]
            if isinstance(ann, str):
                annotation = ann.split(",")[0].split("|")
                if len(annotation) > 1:
                    effect = annotation[1].lower()
                    for c in self.CONSEQUENCE_PRIORITY:
                        if c in effect:
                            return c
            return "other"

        if "FUNC" in info:
            func = str(info["FUNC"]).lower()
            for c in self.CONSEQUENCE_PRIORITY:
                if c in func:
                    return c

        return "other"

    def _extract_gene(self, variant: Variant) -> str:
        """Extract associated gene from annotation."""
        info = variant.INFO

        if "CSQ" in info:
            csq = str(info["CSQ"]).split(",")[0].split("|")
            if len(csq) > 3 and csq[3]:
                return csq[3]

        if "ANN" in info:
            ann = str(info["ANN"]).split(",")[0].split("|")
            if len(ann) > 3 and ann[3]:
                return ann[3]

        if "GENE" in info:
            return str(info["GENE"])

        return "intergenic"

    def _extract_af(self, variant: Variant) -> float:
        """Extract allele frequency from INFO or genotypes."""
        info = variant.INFO

        for field in ["AF", "AF_ESP", "AF_EXAC", "AF_TGP", "gnomAD_AF"]:
            if field in info:
                val = info[field]
                if isinstance(val, (list, np.ndarray)) and len(val) > 0:
                    return float(val[0])
                if isinstance(val, (int, float)):
                    return float(val)

        if variant.genotypes is not None and len(variant.genotypes) > 0:
            gts = variant.genotypes
            alt_count = sum(sum(gt[:2]) for gt in gts if gt)
            total_count = sum(len([g for g in gt[:2] if g >= 0]) for gt in gts if gt)
            if total_count > 0:
                return alt_count / total_count

        return 0.0

    def _extract_info(self, variant: Variant) -> Dict[str, Any]:
        """Extract all INFO fields into a dictionary."""
        info = {}
        try:
            for key in variant.INFO:
                try:
                    val = variant.INFO[key]
                    if isinstance(val, np.ndarray):
                        info[key] = val.tolist()
                    elif isinstance(val, np.generic):
                        info[key] = val.item()
                    else:
                        info[key] = val
                except Exception:
                    continue
        except Exception:
            pass
        return info

    def get_variants_array(
        self,
        region: Optional[str] = None,
        max_variants: int = 1000000,
    ) -> Tuple[List[ParsedVariant], Dict[str, Any]]:
        """Parse all variants into memory (for smaller datasets).

        Args:
            region: Optional region to parse
            max_variants: Maximum variants to load

        Returns:
            Tuple of (variants list, stats dict)
        """
        all_variants: List[ParsedVariant] = []
        stats = {
            "by_type": {"SNP": 0, "INDEL": 0, "SV": 0},
            "by_consequence": {
                "synonymous": 0,
                "missense": 0,
                "nonsense": 0,
                "splice": 0,
                "other": 0,
            },
            "total": 0,
        }

        for chunk in self.parse_variants(region=region, chunk_size=10000):
            for v in chunk:
                if len(all_variants) >= max_variants:
                    break
                all_variants.append(v)
                stats["by_type"][v.variant_type] = stats["by_type"].get(v.variant_type, 0) + 1
                stats["by_consequence"][v.consequence] = (
                    stats["by_consequence"].get(v.consequence, 0) + 1
                )
                stats["total"] += 1
            if len(all_variants) >= max_variants:
                break

        stats["total"] = len(all_variants)
        return all_variants, stats
