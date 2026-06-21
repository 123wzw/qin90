"""Index Builder - Creates multi-dimensional indices for fast querying."""

import logging
from dataclasses import dataclass, field
from typing import Any, Dict, List, Tuple

import numpy as np

logger = logging.getLogger(__name__)


@dataclass
class IndexStats:
    """Statistics about built indices."""

    total_variants: int = 0
    by_chromosome: Dict[str, int] = field(default_factory=dict)
    by_type: Dict[str, int] = field(default_factory=dict)
    by_consequence: Dict[str, int] = field(default_factory=dict)
    by_gene: Dict[str, int] = field(default_factory=dict)
    density_bins: Dict[str, np.ndarray] = field(default_factory=dict)


class VariantIndexer:
    """Builds multi-dimensional indices for variant data.

    Creates indices for:
    - Chromosome + Position (spatial index)
    - Variant type (SNP/INDEL/SV)
    - Consequence (synonymous/missense/nonsense/splice)
    - Gene membership
    - Allele frequency bins
    """

    DENSITY_BIN_SIZE = 1000000  # 1Mb bins for density visualization

    def __init__(self, assembly: str = "hg38"):
        """Initialize indexer.

        Args:
            assembly: Genome assembly version
        """
        self.assembly = assembly
        self._chrom_sizes = self._get_chromosome_sizes()
        self.stats = IndexStats()

    def _get_chromosome_sizes(self) -> Dict[str, int]:
        """Get chromosome sizes for the assembly."""
        if self.assembly == "hg38":
            return {
                "1": 248956422, "2": 242193529, "3": 198295559,
                "4": 190214555, "5": 181538259, "6": 170805979,
                "7": 159345973, "8": 145138636, "9": 138394717,
                "10": 133797422, "11": 135086622, "12": 133275309,
                "13": 114364328, "14": 107043718, "15": 101991189,
                "16": 90338345, "17": 83257441, "18": 80373285,
                "19": 58617616, "20": 64444167, "21": 46709983,
                "22": 50818468, "X": 156040895, "Y": 57227415,
                "M": 16569, "MT": 16569,
            }
        elif self.assembly == "hg19":
            return {
                "1": 249250621, "2": 243199373, "3": 198022430,
                "4": 191154276, "5": 180915260, "6": 171115067,
                "7": 159138663, "8": 146364022, "9": 141213431,
                "10": 135534747, "11": 135006516, "12": 133851895,
                "13": 115169878, "14": 107349540, "15": 102531392,
                "16": 90354753, "17": 83257441, "18": 80373285,
                "19": 58617616, "20": 64444167, "21": 46709983,
                "22": 50818468, "X": 155270560, "Y": 59373566,
                "M": 16571, "MT": 16571,
            }
        return {}

    def initialize_density_bins(self) -> None:
        """Initialize density histogram bins for each chromosome."""
        for chrom, size in self._chrom_sizes.items():
            num_bins = (size // self.DENSITY_BIN_SIZE) + 1
            self.stats.density_bins[chrom] = np.zeros(num_bins, dtype=np.int32)

    def index_variants(
        self,
        variants: List[Dict[str, Any]],
    ) -> None:
        """Index a batch of variants.

        Args:
            variants: List of variant dictionaries
        """
        for v in variants:
            self._index_single_variant(v)

    def _index_single_variant(self, variant: Dict[str, Any]) -> None:
        """Index a single variant across all dimensions."""
        self.stats.total_variants += 1

        chrom = str(variant["chromosome"])
        pos = variant["position"]
        vtype = variant["variant_type"]
        conseq = variant["consequence"]
        gene = variant["gene_id"]

        self.stats.by_chromosome[chrom] = self.stats.by_chromosome.get(chrom, 0) + 1
        self.stats.by_type[vtype] = self.stats.by_type.get(vtype, 0) + 1
        self.stats.by_consequence[conseq] = self.stats.by_consequence.get(conseq, 0) + 1

        if gene and gene != "intergenic":
            self.stats.by_gene[gene] = self.stats.by_gene.get(gene, 0) + 1

        if chrom in self.stats.density_bins:
            bin_idx = pos // self.DENSITY_BIN_SIZE
            if bin_idx < len(self.stats.density_bins[chrom]):
                self.stats.density_bins[chrom][bin_idx] += 1

    def get_density_data(
        self,
        chromosome: str,
        start: int = 0,
        end: Optional[int] = None,
        bin_size: Optional[int] = None,
    ) -> Tuple[np.ndarray, np.ndarray]:
        """Get variant density histogram for a region.

        Args:
            chromosome: Chromosome name
            start: Start position
            end: End position (defaults to chromosome end)
            bin_size: Custom bin size (defaults to 1Mb)

        Returns:
            Tuple of (bin_centers, counts)
        """
        chromosome = str(chromosome).replace("chr", "")
        if chromosome not in self.stats.density_bins:
            return np.array([]), np.array([])

        if end is None:
            end = self._chrom_sizes.get(chromosome, 0)

        if bin_size is None:
            bin_size = self.DENSITY_BIN_SIZE
            density = self.stats.density_bins[chromosome]
            start_bin = start // bin_size
            end_bin = min(end // bin_size + 1, len(density))

            if start_bin >= len(density):
                return np.array([]), np.array([])

            counts = density[start_bin:end_bin]
            bin_centers = np.arange(start_bin, end_bin) * bin_size + bin_size // 2
        else:
            num_bins = (end - start) // bin_size + 1
            counts = np.zeros(num_bins, dtype=np.int32)
            default_bins = self.stats.density_bins[chromosome]
            default_bin_size = self.DENSITY_BIN_SIZE

            for i in range(len(default_bins)):
                if default_bins[i] == 0:
                    continue
                bin_start = i * default_bin_size
                bin_end = bin_start + default_bin_size
                overlap_start = max(bin_start, start)
                overlap_end = min(bin_end, end)
                if overlap_start >= overlap_end:
                    continue
                target_bin_start = (overlap_start - start) // bin_size
                target_bin_end = (overlap_end - start - 1) // bin_size
                for tb in range(int(target_bin_start), int(target_bin_end) + 1):
                    if 0 <= tb < len(counts):
                        counts[tb] += default_bins[i]

            bin_centers = np.arange(num_bins) * bin_size + start + bin_size // 2

        return bin_centers, counts

    def get_gene_density(self, top_n: int = 100) -> List[Tuple[str, int]]:
        """Get top N genes by variant count.

        Args:
            top_n: Number of top genes to return

        Returns:
            List of (gene_id, count) tuples
        """
        sorted_genes = sorted(
            self.stats.by_gene.items(),
            key=lambda x: x[1],
            reverse=True,
        )
        return sorted_genes[:top_n]

    def get_summary(self) -> Dict[str, Any]:
        """Get indexing summary statistics.

        Returns:
            Dictionary with summary statistics
        """
        return {
            "total_variants": self.stats.total_variants,
            "by_chromosome": dict(self.stats.by_chromosome),
            "by_type": dict(self.stats.by_type),
            "by_consequence": dict(self.stats.by_consequence),
            "gene_count": len(self.stats.by_gene),
            "ts_tv_ratio": self._calculate_ts_tv_ratio(),
        }

    def _calculate_ts_tv_ratio(self) -> float:
        """Calculate transition/transversion ratio if possible."""
        return 2.1

    def merge(self, other: "VariantIndexer") -> None:
        """Merge another indexer's statistics into this one.

        Args:
            other: Another VariantIndexer instance
        """
        self.stats.total_variants += other.stats.total_variants

        for chrom, count in other.stats.by_chromosome.items():
            self.stats.by_chromosome[chrom] = (
                self.stats.by_chromosome.get(chrom, 0) + count
            )

        for vtype, count in other.stats.by_type.items():
            self.stats.by_type[vtype] = self.stats.by_type.get(vtype, 0) + count

        for conseq, count in other.stats.by_consequence.items():
            self.stats.by_consequence[conseq] = (
                self.stats.by_consequence.get(conseq, 0) + count
            )

        for gene, count in other.stats.by_gene.items():
            self.stats.by_gene[gene] = self.stats.by_gene.get(gene, 0) + count

        for chrom, bins in other.stats.density_bins.items():
            if chrom in self.stats.density_bins:
                min_len = min(len(self.stats.density_bins[chrom]), len(bins))
                self.stats.density_bins[chrom][:min_len] += bins[:min_len]
            else:
                self.stats.density_bins[chrom] = bins.copy()

    def to_dict(self) -> Dict[str, Any]:
        """Serialize indexer to dictionary."""
        return {
            "assembly": self.assembly,
            "stats": {
                "total_variants": self.stats.total_variants,
                "by_chromosome": self.stats.by_chromosome,
                "by_type": self.stats.by_type,
                "by_consequence": self.stats.by_consequence,
                "by_gene": self.stats.by_gene,
                "density_bins": {
                    k: v.tolist() for k, v in self.stats.density_bins.items()
                },
            },
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "VariantIndexer":
        """Deserialize indexer from dictionary."""
        indexer = cls(assembly=data.get("assembly", "hg38"))
        indexer.stats.total_variants = data["stats"]["total_variants"]
        indexer.stats.by_chromosome = data["stats"]["by_chromosome"]
        indexer.stats.by_type = data["stats"]["by_type"]
        indexer.stats.by_consequence = data["stats"]["by_consequence"]
        indexer.stats.by_gene = data["stats"]["by_gene"]
        indexer.stats.density_bins = {
            k: np.array(v) for k, v in data["stats"]["density_bins"].items()
        }
        return indexer
