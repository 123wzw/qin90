import numpy as np
from typing import List, Dict, Tuple, Optional
import logging
from scipy import stats

logger = logging.getLogger(__name__)

MISSING_GENO = -1


def parse_genotype(gt: float, is_phased: bool = False) -> Optional[Tuple[int, int]]:
    if np.isnan(gt) or gt == MISSING_GENO:
        return None
    
    gt_int = int(gt)
    
    if is_phased:
        if gt_int == 0:
            return (0, 0)
        elif gt_int == 1:
            return (0, 1)
        elif gt_int == 2:
            return (1, 1)
    else:
        if gt_int == 0:
            return (0, 0)
        elif gt_int == 1:
            return (0, 1)
        elif gt_int == 2:
            return (1, 1)
    
    return None


def calculate_allele_frequencies(gt: np.ndarray) -> Tuple[float, float]:
    valid_mask = ~np.isnan(gt) & (gt != MISSING_GENO)
    gt_valid = gt[valid_mask].astype(int)
    
    n_samples = len(gt_valid)
    if n_samples == 0:
        return 0.0, 0.0
    
    n_alleles = 2 * n_samples
    n_ref = 2 * np.sum(gt_valid == 0) + np.sum(gt_valid == 1)
    n_alt = 2 * np.sum(gt_valid == 2) + np.sum(gt_valid == 1)
    
    p = n_ref / n_alleles
    q = n_alt / n_alleles
    
    return p, q


def count_genotypes(gt1: np.ndarray, gt2: np.ndarray) -> Dict[str, int]:
    valid_mask = (~np.isnan(gt1) & ~np.isnan(gt2) & 
                  (gt1 != MISSING_GENO) & (gt2 != MISSING_GENO))
    
    gt1_valid = gt1[valid_mask].astype(int)
    gt2_valid = gt2[valid_mask].astype(int)
    
    counts = {
        "n_00_00": 0, "n_00_01": 0, "n_00_11": 0,
        "n_01_00": 0, "n_01_01": 0, "n_01_11": 0,
        "n_11_00": 0, "n_11_01": 0, "n_11_11": 0,
    }
    
    for i in range(len(gt1_valid)):
        g1, g2 = gt1_valid[i], gt2_valid[i]
        key = f"n_{g1}_{g2}"
        if key in counts:
            counts[key] += 1
    
    return counts


def estimate_haplotype_freq_em(
    gt1: np.ndarray,
    gt2: np.ndarray,
    max_iter: int = 1000,
    tol: float = 1e-10
) -> Tuple[float, float, float, float]:
    counts = count_genotypes(gt1, gt2)
    
    p_A, p_a = calculate_allele_frequencies(gt1)
    p_B, p_b = calculate_allele_frequencies(gt2)
    
    p_AB = p_A * p_B
    p_Ab = p_A * p_b
    p_aB = p_a * p_B
    p_ab = p_a * p_b
    
    for iteration in range(max_iter):
        old_p_AB, old_p_Ab, old_p_aB, old_p_ab = p_AB, p_Ab, p_aB, p_ab
        
        n_AB = (2 * counts["n_00_00"] + counts["n_00_01"] + counts["n_01_00"])
        
        n_AB_from_01_01 = 0.0
        if counts["n_01_01"] > 0:
            denom = p_AB * p_ab + p_Ab * p_aB
            if denom > 0:
                n_AB_from_01_01 = counts["n_01_01"] * 2 * p_AB * p_ab / denom
        
        n_AB += n_AB_from_01_01 + counts["n_01_11"] + counts["n_11_01"]
        
        n_Ab = (counts["n_00_01"] + 2 * counts["n_00_11"] + counts["n_01_11"])
        n_Ab_from_01_01 = 0.0
        if counts["n_01_01"] > 0:
            denom = p_AB * p_ab + p_Ab * p_aB
            if denom > 0:
                n_Ab_from_01_01 = counts["n_01_01"] * 2 * p_Ab * p_aB / denom
        n_Ab += n_Ab_from_01_01
        
        n_aB = (counts["n_01_00"] + counts["n_11_00"] + 2 * counts["n_11_01"])
        n_aB_from_01_01 = counts["n_01_01"] * 2 * p_Ab * p_aB / (p_AB * p_ab + p_Ab * p_aB) if counts["n_01_01"] > 0 else 0.0
        n_aB += n_aB_from_01_01
        
        n_ab = (counts["n_01_01"] + counts["n_01_11"] + counts["n_11_01"] + 2 * counts["n_11_11"])
        n_ab_from_01_01 = counts["n_01_01"] * 2 * p_AB * p_ab / (p_AB * p_ab + p_Ab * p_aB) if counts["n_01_01"] > 0 else 0.0
        n_ab += n_ab_from_01_01
        
        total = n_AB + n_Ab + n_aB + n_ab
        if total == 0:
            break
        
        p_AB = n_AB / total
        p_Ab = n_Ab / total
        p_aB = n_aB / total
        p_ab = n_ab / total
        
        p_sum = p_AB + p_Ab + p_aB + p_ab
        if p_sum > 0:
            p_AB /= p_sum
            p_Ab /= p_sum
            p_aB /= p_sum
            p_ab /= p_sum
        
        diff = (abs(p_AB - old_p_AB) + abs(p_Ab - old_p_Ab) + 
                abs(p_aB - old_p_aB) + abs(p_ab - old_p_ab))
        
        if diff < tol:
            logger.debug(f"EM converged after {iteration + 1} iterations")
            break
    
    return p_AB, p_Ab, p_aB, p_ab


def calculate_haplotype_freq_phased(
    gt1: np.ndarray,
    gt2: np.ndarray,
    phasing1: np.ndarray,
    phasing2: np.ndarray
) -> Tuple[float, float, float, float]:
    valid_mask = (~np.isnan(gt1) & ~np.isnan(gt2) & 
                  (gt1 != MISSING_GENO) & (gt2 != MISSING_GENO))
    
    gt1_valid = gt1[valid_mask].astype(int)
    gt2_valid = gt2[valid_mask].astype(int)
    phasing1_valid = phasing1[valid_mask].astype(bool)
    phasing2_valid = phasing2[valid_mask].astype(bool)
    
    n_AB = n_Ab = n_aB = n_ab = 0
    
    for i in range(len(gt1_valid)):
        g1 = gt1_valid[i]
        g2 = gt2_valid[i]
        is_phased1 = phasing1_valid[i]
        is_phased2 = phasing2_valid[i]
        
        if is_phased1 and is_phased2:
            if g1 == 0 and g2 == 0:
                n_AB += 2
            elif g1 == 0 and g2 == 1:
                n_AB += 1
                n_Ab += 1
            elif g1 == 0 and g2 == 2:
                n_Ab += 2
            elif g1 == 1 and g2 == 0:
                n_AB += 1
                n_aB += 1
            elif g1 == 1 and g2 == 1:
                n_AB += 1
                n_ab += 1
            elif g1 == 1 and g2 == 2:
                n_Ab += 1
                n_ab += 1
            elif g1 == 2 and g2 == 0:
                n_aB += 2
            elif g1 == 2 and g2 == 1:
                n_aB += 1
                n_ab += 1
            elif g1 == 2 and g2 == 2:
                n_ab += 2
        else:
            if g1 == 0 and g2 == 0:
                n_AB += 2
            elif g1 == 0 and g2 == 2:
                n_Ab += 2
            elif g1 == 2 and g2 == 0:
                n_aB += 2
            elif g1 == 2 and g2 == 2:
                n_ab += 2
    
    total = n_AB + n_Ab + n_aB + n_ab
    if total == 0:
        return 0.25, 0.25, 0.25, 0.25
    
    return n_AB / total, n_Ab / total, n_aB / total, n_ab / total


def calculate_ld_from_haplotypes(
    p_AB: float,
    p_Ab: float,
    p_aB: float,
    p_ab: float
) -> Tuple[float, float]:
    p_A = p_AB + p_Ab
    p_a = p_aB + p_ab
    p_B = p_AB + p_aB
    p_b = p_Ab + p_ab
    
    D = p_AB - p_A * p_B
    
    if p_A == 0 or p_a == 0 or p_B == 0 or p_b == 0:
        return 0.0, 0.0
    
    r2 = (D * D) / (p_A * p_a * p_B * p_b)
    
    if D >= 0:
        D_max = min(p_A * p_b, p_a * p_B)
    else:
        D_max = min(p_A * p_B, p_a * p_b)
    
    if D_max == 0:
        D_prime = 0.0
    else:
        D_prime = D / D_max
    
    r2 = np.clip(r2, 0.0, 1.0)
    D_prime = np.clip(abs(D_prime), 0.0, 1.0)
    
    return r2, D_prime


def calculate_ld_matrix(
    genotypes: np.ndarray,
    variant_ids: List[str],
    positions: List[int],
    chromosomes: List[str],
    ld_measure: str = "r2",
    phasing: Optional[np.ndarray] = None
) -> Tuple[List[List[float]], List[str], List[int], List[str]]:
    n_variants = len(variant_ids)
    
    if n_variants < 2:
        logger.warning("Need at least 2 variants for LD analysis")
        return [[0.0]], variant_ids, positions, chromosomes

    if genotypes.shape[0] != n_variants:
        raise ValueError(f"Genotype array shape {genotypes.shape} does not match variant count {n_variants}")

    if phasing is not None and phasing.shape != genotypes.shape:
        raise ValueError(f"Phasing array shape {phasing.shape} does not match genotype array shape {genotypes.shape}")

    ld_matrix = np.zeros((n_variants, n_variants), dtype=np.float64)

    for i in range(n_variants):
        for j in range(i, n_variants):
            if i == j:
                ld_matrix[i, j] = 1.0
            else:
                phasing_i = phasing[i, :] if phasing is not None else None
                phasing_j = phasing[j, :] if phasing is not None else None
                
                ld = calculate_pairwise_ld(
                    genotypes[i, :],
                    genotypes[j, :],
                    ld_measure,
                    phasing_i,
                    phasing_j
                )
                
                ld = np.clip(ld, 0.0, 1.0)
                ld_matrix[i, j] = ld
                ld_matrix[j, i] = ld

    ld_matrix = np.clip(ld_matrix, 0.0, 1.0)

    return (
        ld_matrix.tolist(),
        variant_ids,
        positions,
        chromosomes
    )


def calculate_pairwise_ld(
    gt1: np.ndarray,
    gt2: np.ndarray,
    ld_measure: str = "r2",
    phasing1: Optional[np.ndarray] = None,
    phasing2: Optional[np.ndarray] = None
) -> float:
    valid_mask = (~np.isnan(gt1) & ~np.isnan(gt2) & 
                  (gt1 != MISSING_GENO) & (gt2 != MISSING_GENO))
    
    n_valid = valid_mask.sum()
    if n_valid < 10:
        logger.debug(f"Only {n_valid} valid samples, returning 0")
        return 0.0

    gt1_valid = gt1[valid_mask]
    gt2_valid = gt2[valid_mask]
    
    if phasing1 is not None and phasing2 is not None:
        phasing1_valid = phasing1[valid_mask]
        phasing2_valid = phasing2[valid_mask]
        
        has_phased = np.any(phasing1_valid & phasing2_valid)
        
        if has_phased:
            p_AB, p_Ab, p_aB, p_ab = calculate_haplotype_freq_phased(
                gt1_valid, gt2_valid, phasing1_valid, phasing2_valid
            )
        else:
            p_AB, p_Ab, p_aB, p_ab = estimate_haplotype_freq_em(gt1_valid, gt2_valid)
    else:
        p_AB, p_Ab, p_aB, p_ab = estimate_haplotype_freq_em(gt1_valid, gt2_valid)
    
    r2, d_prime = calculate_ld_from_haplotypes(p_AB, p_Ab, p_aB, p_ab)
    
    if ld_measure == "r2":
        return r2
    elif ld_measure == "d":
        return d_prime
    else:
        raise ValueError(f"Unknown LD measure: {ld_measure}")


def calculate_r2(
    gt1: np.ndarray, 
    gt2: np.ndarray,
    phasing1: Optional[np.ndarray] = None,
    phasing2: Optional[np.ndarray] = None
) -> float:
    return calculate_pairwise_ld(gt1, gt2, "r2", phasing1, phasing2)


def calculate_d_prime(
    gt1: np.ndarray, 
    gt2: np.ndarray,
    phasing1: Optional[np.ndarray] = None,
    phasing2: Optional[np.ndarray] = None
) -> float:
    return calculate_pairwise_ld(gt1, gt2, "d", phasing1, phasing2)


def generate_ld_plot_data(
    ld_matrix: List[List[float]],
    variant_ids: List[str],
    positions: List[int]
) -> Dict:
    n = len(variant_ids)
    plot_data = []
    
    for i in range(n):
        for j in range(n):
            if i >= j:
                r2_value = float(ld_matrix[i][j])
                r2_value = np.clip(r2_value, 0.0, 1.0)
                r2_value = round(r2_value, 6)
                
                plot_data.append({
                    "x": variant_ids[i],
                    "y": variant_ids[j],
                    "r2": r2_value,
                    "x_pos": positions[i],
                    "y_pos": positions[j]
                })
    
    clipped_matrix = [
        [float(np.clip(float(val), 0.0, 1.0)) for val in row]
        for row in ld_matrix
    ]
    
    return {
        "matrix": clipped_matrix,
        "variant_ids": variant_ids,
        "positions": positions,
        "plot_data": plot_data,
        "triangular": "lower"
    }


def ld_decay_curve(
    ld_matrix: List[List[float]],
    positions: List[int],
    bin_size: int = 10000
) -> Dict:
    n = len(positions)
    distance_bins: Dict[int, List[float]] = {}

    for i in range(n):
        for j in range(i + 1, n):
            distance = abs(positions[i] - positions[j])
            bin_idx = distance // bin_size
            if bin_idx not in distance_bins:
                distance_bins[bin_idx] = []
            distance_bins[bin_idx].append(ld_matrix[i][j])

    bins = []
    mean_ld = []
    
    for bin_idx in sorted(distance_bins.keys()):
        if len(distance_bins[bin_idx]) >= 3:
            bins.append(bin_idx * bin_size + bin_size / 2)
            mean_ld.append(np.mean(distance_bins[bin_idx]))

    return {
        "distances": bins,
        "mean_ld": mean_ld,
        "bin_size": bin_size
    }


def filter_variants_by_ld(
    ld_matrix: List[List[float]],
    variant_ids: List[str],
    r2_threshold: float = 0.8
) -> List[str]:
    n = len(variant_ids)
    to_remove = set()

    for i in range(n):
        if i in to_remove:
            continue
        for j in range(i + 1, n):
            if j in to_remove:
                continue
            if ld_matrix[i][j] >= r2_threshold:
                to_remove.add(j)

    return [variant_ids[i] for i in range(n) if i not in to_remove]


def calculate_ld_block(
    ld_matrix: List[List[float]],
    positions: List[int],
    r2_threshold: float = 0.8
) -> List[Dict]:
    n = len(positions)
    blocks = []
    
    i = 0
    while i < n:
        block_start = i
        block_end = i
        
        j = i + 1
        while j < n:
            all_above_threshold = True
            for k in range(block_start, j + 1):
                if ld_matrix[k][j] < r2_threshold:
                    all_above_threshold = False
                    break
            
            if all_above_threshold:
                block_end = j
                j += 1
            else:
                break
        
        if block_end > block_start:
            blocks.append({
                "start": positions[block_start],
                "end": positions[block_end],
                "n_variants": block_end - block_start + 1,
                "mean_ld": np.mean([ld_matrix[k][l] for k in range(block_start, block_end + 1) for l in range(k, block_end + 1)])
            })
        
        i = j if block_end > block_start else i + 1
    
    return blocks
