"""Variant Annotation Engine - Adds biological context to variants."""

import logging
import os
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)


@dataclass
class VariantAnnotation:
    """Annotation data for a genomic variant."""

    variant_id: str
    hgvsc: Optional[str] = None
    hgvsp: Optional[str] = None
    clinvar_sig: Optional[str] = None
    gnomad_af: Optional[float] = None
    sift: Optional[float] = None
    polyphen: Optional[float] = None
    custom: Dict[str, Any] = field(default_factory=dict)


class VariantAnnotator:
    """Annotates variants with biological information from multiple sources.

    Supports:
    - VEP/SnpEff annotations from VCF INFO fields
    - ClinVar pathogenicity classifications
    - gnomAD population frequencies
    - SIFT/PolyPhen pathogenicity scores
    """

    CLINVAR_MAP = {
        "0": "uncertain",
        "1": "not-provided",
        "2": "benign",
        "3": "likely-benign",
        "4": "likely-pathogenic",
        "5": "pathogenic",
        "6": "drug-response",
        "7": "histocompatibility",
        "255": "other",
    }

    def __init__(
        self,
        annotation_db_path: Optional[str] = None,
        use_vep: bool = True,
        use_snpeff: bool = True,
    ):
        """Initialize annotator.

        Args:
            annotation_db_path: Path to local annotation database
            use_vep: Extract VEP annotations from INFO
            use_snpeff: Extract SnpEff annotations from INFO
        """
        self.annotation_db_path = annotation_db_path
        self.use_vep = use_vep
        self.use_snpeff = use_snpeff
        self._gene_cache: Dict[str, Dict[str, Any]] = {}

    def annotate_from_vcf_info(
        self,
        variant_id: str,
        info: Dict[str, Any],
    ) -> VariantAnnotation:
        """Extract annotations from VCF INFO fields.

        Args:
            variant_id: Unique variant identifier
            info: Parsed INFO dictionary from VCF

        Returns:
            VariantAnnotation object
        """
        annotation = VariantAnnotation(variant_id=variant_id)

        if self.use_vep and "CSQ" in info:
            self._parse_vep_annotation(annotation, info["CSQ"])

        if self.use_snpeff and "ANN" in info:
            self._parse_snpeff_annotation(annotation, info["ANN"])

        if "CLNSIG" in info:
            annotation.clinvar_sig = self._parse_clinvar_sig(info["CLNSIG"])

        for field in ["gnomAD_AF", "GNOMAD_AF", "AF_gnomAD"]:
            if field in info:
                val = info[field]
                if isinstance(val, list) and len(val) > 0:
                    annotation.gnomad_af = float(val[0])
                elif isinstance(val, (int, float)):
                    annotation.gnomad_af = float(val)
                break

        if "SIFT" in info:
            annotation.sift = self._parse_score(info["SIFT"])

        if "PolyPhen" in info or "POLYPHEN" in info:
            polyphen_val = info.get("PolyPhen", info.get("POLYPHEN"))
            annotation.polyphen = self._parse_score(polyphen_val)

        return annotation

    def _parse_vep_annotation(
        self, annotation: VariantAnnotation, csq_value: Any
    ) -> None:
        """Parse VEP CSQ annotation format."""
        if not isinstance(csq_value, str):
            return

        fields = [
            "Allele", "Consequence", "IMPACT", "SYMBOL", "Gene",
            "Feature_type", "Feature", "BIOTYPE", "EXON", "INTRON",
            "HGVSc", "HGVSp", "cDNA_position", "CDS_position",
            "Protein_position", "Amino_acids", "Codons",
        ]

        for transcript in csq_value.split(",")[:5]:
            parts = transcript.split("|")
            if len(parts) < len(fields):
                continue

            transcript_data = dict(zip(fields, parts))

            if not annotation.hgvsc and transcript_data.get("HGVSc"):
                annotation.hgvsc = transcript_data["HGVSc"]
            if not annotation.hgvsp and transcript_data.get("HGVSp"):
                annotation.hgvsp = transcript_data["HGVSp"]

            if annotation.hgvsc and annotation.hgvsp:
                break

    def _parse_snpeff_annotation(
        self, annotation: VariantAnnotation, ann_value: Any
    ) -> None:
        """Parse SnpEff ANN annotation format."""
        if not isinstance(ann_value, str):
            return

        fields = [
            "Allele", "Annotation", "Annotation_Impact", "Gene_Name",
            "Gene_ID", "Feature_Type", "Feature_ID", "Transcript_BioType",
            "Rank", "HGVS.c", "HGVS.p",
        ]

        for transcript in ann_value.split(",")[:5]:
            parts = transcript.split("|")
            if len(parts) < len(fields):
                continue

            transcript_data = dict(zip(fields, parts))

            if not annotation.hgvsc and transcript_data.get("HGVS.c"):
                annotation.hgvsc = transcript_data["HGVS.c"]
            if not annotation.hgvsp and transcript_data.get("HGVS.p"):
                annotation.hgvsp = transcript_data["HGVS.p"]

            if annotation.hgvsc and annotation.hgvsp:
                break

    def _parse_clinvar_sig(self, value: Any) -> str:
        """Parse ClinVar significance code."""
        if isinstance(value, list):
            value = value[0] if value else "0"
        value = str(value).strip()

        if value in self.CLINVAR_MAP:
            return self.CLINVAR_MAP[value]

        value_lower = value.lower()
        if "pathogenic" in value_lower:
            return "pathogenic"
        if "benign" in value_lower:
            return "benign"
        if "uncertain" in value_lower:
            return "uncertain"

        return value

    @staticmethod
    def _parse_score(value: Any) -> Optional[float]:
        """Parse prediction score from string."""
        if value is None:
            return None
        if isinstance(value, (int, float)):
            return float(value)
        if isinstance(value, list) and len(value) > 0:
            value = value[0]
        if isinstance(value, str):
            try:
                if "(" in value:
                    score_part = value.split("(")[0].strip()
                    return float(score_part)
                return float(value.strip())
            except (ValueError, IndexError):
                return None
        return None

    def batch_annotate(
        self,
        variants: List[Dict[str, Any]],
    ) -> List[VariantAnnotation]:
        """Batch annotate a list of variants.

        Args:
            variants: List of variant dictionaries with 'variant_id' and 'info'

        Returns:
            List of VariantAnnotation objects
        """
        annotations = []
        for variant in variants:
            ann = self.annotate_from_vcf_info(
                variant_id=variant["variant_id"],
                info=variant.get("info", {}),
            )
            annotations.append(ann)
        return annotations


class GeneAnnotator:
    """Annotates variants with gene information from reference databases."""

    def __init__(self, gtf_path: Optional[str] = None):
        """Initialize gene annotator.

        Args:
            gtf_path: Path to GTF gene annotation file
        """
        self.gtf_path = gtf_path
        self._genes: List[Dict[str, Any]] = []
        self._gene_index: Dict[str, List[Dict[str, Any]]] = {}

        if gtf_path and os.path.exists(gtf_path):
            self._load_gtf(gtf_path)

    def _load_gtf(self, gtf_path: str) -> None:
        """Load gene annotations from GTF file."""
        logger.info(f"Loading GTF from {gtf_path}")
        genes = []

        with open(gtf_path, "r") as f:
            for line in f:
                if line.startswith("#"):
                    continue

                parts = line.strip().split("\t")
                if len(parts) < 9 or parts[2] != "gene":
                    continue

                attrs = self._parse_gtf_attributes(parts[8])
                gene = {
                    "gene_id": attrs.get("gene_id", ""),
                    "symbol": attrs.get("gene_name", attrs.get("gene_id", "")),
                    "name": attrs.get("gene_name", ""),
                    "chromosome": parts[0].replace("chr", ""),
                    "start": int(parts[3]),
                    "end": int(parts[4]),
                    "strand": parts[6],
                    "biotype": attrs.get("gene_biotype", "protein_coding"),
                }
                genes.append(gene)

                chrom = gene["chromosome"]
                if chrom not in self._gene_index:
                    self._gene_index[chrom] = []
                self._gene_index[chrom].append(gene)

        self._genes = genes
        for chrom in self._gene_index:
            self._gene_index[chrom].sort(key=lambda g: g["start"])

        logger.info(f"Loaded {len(genes)} genes")

    @staticmethod
    def _parse_gtf_attributes(attr_str: str) -> Dict[str, str]:
        """Parse GTF attribute string."""
        attrs = {}
        for item in attr_str.strip(";").split(";"):
            item = item.strip()
            if not item:
                continue
            key, _, value = item.partition(" ")
            attrs[key.strip()] = value.strip('"')
        return attrs

    def find_overlapping_genes(
        self,
        chromosome: str,
        position: int,
        window: int = 0,
    ) -> List[Dict[str, Any]]:
        """Find genes overlapping a genomic position.

        Args:
            chromosome: Chromosome name
            position: Genomic position
            window: Window around position to search (default 0 for exact)

        Returns:
            List of overlapping gene dictionaries
        """
        chromosome = chromosome.replace("chr", "")
        if chromosome not in self._gene_index:
            return []

        genes = self._gene_index[chromosome]
        overlapping = []

        for gene in genes:
            if gene["start"] - window <= position <= gene["end"] + window:
                overlapping.append(gene)
            elif gene["start"] > position + window:
                break

        return overlapping

    def get_gene_by_id(self, gene_id: str) -> Optional[Dict[str, Any]]:
        """Get gene information by gene ID."""
        for gene in self._genes:
            if gene["gene_id"] == gene_id or gene["symbol"] == gene_id:
                return gene
        return None
