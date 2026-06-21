import numpy as np
import pandas as pd
from typing import List, Dict, Optional, Tuple
from scipy import stats
from statsmodels.stats.multitest import multipletests
import logging
from collections import defaultdict

logger = logging.getLogger(__name__)


def chi_square_test(
    genotypes: np.ndarray,
    phenotypes: np.ndarray
) -> Tuple[float, float]:
    valid_mask = (genotypes >= 0) & ~np.isnan(genotypes) & ~np.isnan(phenotypes)
    
    if valid_mask.sum() < 10:
        return 1.0, 0.0
    
    gt_valid = genotypes[valid_mask].astype(int)
    pheno_valid = phenotypes[valid_mask].astype(int)
    
    n_cases = np.sum(pheno_valid == 1)
    n_controls = np.sum(pheno_valid == 0)
    
    if n_cases < 5 or n_controls < 5:
        return 1.0, 0.0
    
    contingency = np.zeros((2, 3))
    
    for gt in range(3):
        for pheno in range(2):
            contingency[pheno, gt] = np.sum((gt_valid == gt) & (pheno_valid == pheno))
    
    try:
        chi2, p_value, dof, expected = stats.chi2_contingency(contingency)
        return p_value, chi2
    except Exception as e:
        logger.warning(f"Chi-square test failed: {e}")
        return 1.0, 0.0


def logistic_regression(
    genotypes: np.ndarray,
    phenotypes: np.ndarray,
    covariates: Optional[np.ndarray] = None
) -> Tuple[float, float, float]:
    valid_mask = (genotypes >= 0) & ~np.isnan(genotypes) & ~np.isnan(phenotypes)
    
    if covariates is not None:
        for i in range(covariates.shape[1]):
            valid_mask &= ~np.isnan(covariates[:, i])
    
    if valid_mask.sum() < 20:
        return 1.0, 0.0, 0.0
    
    gt_valid = genotypes[valid_mask].astype(np.float64)
    pheno_valid = phenotypes[valid_mask].astype(np.float64)
    
    n_cases = np.sum(pheno_valid == 1)
    n_controls = np.sum(pheno_valid == 0)
    
    if n_cases < 10 or n_controls < 10:
        return 1.0, 0.0, 0.0
    
    try:
        from statsmodels.discrete.discrete_model import Logit
        
        X = np.column_stack([np.ones(len(gt_valid)), gt_valid])
        
        if covariates is not None:
            cov_valid = covariates[valid_mask].astype(np.float64)
            X = np.column_stack([X, cov_valid])
        
        if np.linalg.matrix_rank(X) < X.shape[1]:
            return 1.0, 0.0, 0.0
        
        model = Logit(pheno_valid, X)
        result = model.fit(disp=False)
        
        p_value = result.pvalues[1]
        effect_size = result.params[1]
        standard_error = result.bse[1]
        
        if np.isnan(p_value) or np.isnan(effect_size):
            return 1.0, 0.0, 0.0
        
        return p_value, effect_size, standard_error
        
    except Exception as e:
        logger.warning(f"Logistic regression failed: {e}")
        return 1.0, 0.0, 0.0


def linear_regression(
    genotypes: np.ndarray,
    phenotypes: np.ndarray,
    covariates: Optional[np.ndarray] = None
) -> Tuple[float, float, float]:
    valid_mask = (genotypes >= 0) & ~np.isnan(genotypes) & ~np.isnan(phenotypes)
    
    if covariates is not None:
        for i in range(covariates.shape[1]):
            valid_mask &= ~np.isnan(covariates[:, i])
    
    if valid_mask.sum() < 20:
        return 1.0, 0.0, 0.0
    
    gt_valid = genotypes[valid_mask].astype(np.float64)
    pheno_valid = phenotypes[valid_mask].astype(np.float64)
    
    if np.std(gt_valid) == 0 or np.std(pheno_valid) == 0:
        return 1.0, 0.0, 0.0
    
    try:
        from statsmodels.regression.linear_model import OLS
        
        X = np.column_stack([np.ones(len(gt_valid)), gt_valid])
        
        if covariates is not None:
            cov_valid = covariates[valid_mask].astype(np.float64)
            X = np.column_stack([X, cov_valid])
        
        if np.linalg.matrix_rank(X) < X.shape[1]:
            return 1.0, 0.0, 0.0
        
        model = OLS(pheno_valid, X)
        result = model.fit()
        
        p_value = result.pvalues[1]
        effect_size = result.params[1]
        standard_error = result.bse[1]
        
        if np.isnan(p_value) or np.isnan(effect_size):
            return 1.0, 0.0, 0.0
        
        return p_value, effect_size, standard_error
        
    except Exception as e:
        logger.warning(f"Linear regression failed: {e}")
        return 1.0, 0.0, 0.0


def calculate_allele_frequency(
    genotypes: np.ndarray
) -> float:
    valid_mask = (genotypes >= 0) & ~np.isnan(genotypes)
    if valid_mask.sum() == 0:
        return 0.0
    
    gt_valid = genotypes[valid_mask]
    n_alleles = 2 * len(gt_valid)
    n_alt = np.sum(gt_valid)
    
    return n_alt / n_alleles if n_alleles > 0 else 0.0


def calculate_hardy_weinberg_equilibrium(
    genotypes: np.ndarray
) -> float:
    valid_mask = (genotypes >= 0) & ~np.isnan(genotypes)
    gt_valid = genotypes[valid_mask].astype(int)
    
    n = len(gt_valid)
    if n < 10:
        return 1.0
    
    n_00 = np.sum(gt_valid == 0)
    n_01 = np.sum(gt_valid == 1)
    n_11 = np.sum(gt_valid == 2)
    
    p = (2 * n_00 + n_01) / (2 * n)
    q = 1 - p
    
    expected_00 = n * p * p
    expected_01 = 2 * n * p * q
    expected_11 = n * q * q
    
    if expected_00 < 5 or expected_01 < 5 or expected_11 < 5:
        return 1.0
    
    try:
        observed = np.array([n_00, n_01, n_11])
        expected = np.array([expected_00, expected_01, expected_11])
        
        chi2 = np.sum((observed - expected) ** 2 / expected)
        p_value = 1 - stats.chi2.cdf(chi2, 1)
        
        return p_value
    except Exception as e:
        logger.warning(f"HWE calculation failed: {e}")
        return 1.0


def calculate_lambda_gc(p_values: List[float]) -> float:
    p_values = np.array([p for p in p_values if 0 < p < 1])
    
    if len(p_values) < 10:
        return 1.0
    
    chi2_values = stats.chi2.ppf(1 - p_values, 1)
    median_chi2 = np.median(chi2_values)
    lambda_gc = median_chi2 / stats.chi2.ppf(0.5, 1)
    
    return lambda_gc


def generate_manhattan_data(
    results: List[Dict],
    significance_threshold: float = 5e-8
) -> List[Dict]:
    manhattan_data = []
    
    for result in results:
        p_value = result.get("p_value", 1.0)
        log_p_value = -np.log10(max(p_value, 1e-300))
        
        manhattan_data.append({
            "chromosome": result.get("chromosome", "chr1"),
            "position": result.get("position", 0),
            "log_p_value": log_p_value,
            "is_significant": p_value < significance_threshold
        })
    
    return manhattan_data


def generate_qq_plot_data(p_values: List[float]) -> Dict:
    p_values = np.array([p for p in p_values if 0 < p < 1])
    p_values = np.sort(p_values)
    n = len(p_values)
    
    if n < 10:
        return {"expected": [], "observed": [], "lambda_gc": 1.0}
    
    expected = -np.log10((np.arange(1, n + 1) - 0.5) / n)
    observed = -np.log10(p_values)
    
    lambda_gc = calculate_lambda_gc(p_values)
    
    return {
        "expected": expected.tolist(),
        "observed": observed.tolist(),
        "lambda_gc": lambda_gc
    }


def gwas_analysis(
    genotypes: np.ndarray,
    phenotypes: np.ndarray,
    variant_ids: List[str],
    chromosomes: List[str],
    positions: List[int],
    genes: Optional[List[str]] = None,
    consequences: Optional[List[str]] = None,
    method: str = "logistic",
    covariates: Optional[np.ndarray] = None,
    chromosome: Optional[str] = None,
    p_value_cutoff: float = 5e-8
) -> Dict:
    n_variants = len(variant_ids)
    
    if genotypes.shape[0] != n_variants:
        raise ValueError(f"Genotype array shape {genotypes.shape} does not match variant count {n_variants}")
    
    results = []
    p_values = []
    
    for i in range(n_variants):
        if chromosome and chromosomes[i] != chromosome:
            continue
        
        gt = genotypes[i, :]
        
        if method == "chi-square":
            p_value, chi2 = chi_square_test(gt, phenotypes)
            effect_size = None
            standard_error = None
        elif method == "logistic":
            p_value, effect_size, standard_error = logistic_regression(gt, phenotypes, covariates)
        elif method == "linear":
            p_value, effect_size, standard_error = linear_regression(gt, phenotypes, covariates)
        else:
            raise ValueError(f"Unknown method: {method}")
        
        log_p_value = -np.log10(max(p_value, 1e-300))
        
        results.append({
            "variant_id": variant_ids[i],
            "chromosome": chromosomes[i],
            "position": positions[i],
            "p_value": p_value,
            "log_p_value": log_p_value,
            "effect_size": effect_size,
            "standard_error": standard_error,
            "gene": genes[i] if genes else None,
            "consequence": consequences[i] if consequences else None
        })
        
        p_values.append(p_value)
    
    if len(p_values) > 0:
        reject, pvals_corrected, _, _ = multipletests(
            p_values,
            method="fdr_bh",
            alpha=0.05
        )
        
        for i, r in enumerate(results):
            r["adjusted_p_value"] = pvals_corrected[i]
    
    results.sort(key=lambda x: x["p_value"])
    
    significant_count = sum(1 for r in results if r["p_value"] < p_value_cutoff)
    
    lambda_gc = calculate_lambda_gc(p_values)
    
    manhattan_data = generate_manhattan_data(results, p_value_cutoff)
    
    return {
        "results": results,
        "total_variants": len(results),
        "significant_count": significant_count,
        "lambda_gc": lambda_gc,
        "manhattan_data": manhattan_data
    }


def generate_simulated_phenotypes(
    n_samples: int,
    n_cases: Optional[int] = None,
    seed: Optional[int] = None
) -> np.ndarray:
    if seed is not None:
        np.random.seed(seed)
    
    if n_cases is None:
        n_cases = n_samples // 2
    
    phenotypes = np.zeros(n_samples)
    case_indices = np.random.choice(n_samples, n_cases, replace=False)
    phenotypes[case_indices] = 1
    
    return phenotypes


def generate_simulated_genotypes(
    n_variants: int,
    n_samples: int,
    maf_range: Tuple[float, float] = (0.01, 0.5),
    seed: Optional[int] = None
) -> np.ndarray:
    if seed is not None:
        np.random.seed(seed)
    
    genotypes = np.zeros((n_variants, n_samples), dtype=np.int8)
    
    for i in range(n_variants):
        maf = np.random.uniform(maf_range[0], maf_range[1])
        p = maf
        q = 1 - p
        
        probs = [q * q, 2 * p * q, p * p]
        
        for j in range(n_samples):
            genotypes[i, j] = np.random.choice(3, p=probs)
    
    return genotypes


def power_calculation(
    n_cases: int,
    n_controls: int,
    maf: float,
    effect_size: float,
    alpha: float = 5e-8,
    model: str = "additive"
) -> float:
    if model == "additive":
        risk_ratio_per_allele = effect_size
        q = maf
        p = 1 - q
        
        mean_cases = risk_ratio_per_allele * (2 * p * q + 2 * q * q) / (p * p + 2 * p * q + 2 * q * q * risk_ratio_per_allele)
        mean_controls = (2 * p * q + 2 * q * q) / (p * p + 2 * p * q + 2 * q * q)
        
        var_cases = 2 * q * (1 - q)
        var_controls = 2 * q * (1 - q)
        
        se = np.sqrt(var_cases / n_cases + var_controls / n_controls)
        z = (mean_cases - mean_controls) / se
        
        critical_value = stats.norm.ppf(1 - alpha / 2)
        
        power = 1 - stats.norm.cdf(critical_value - z) + stats.norm.cdf(-critical_value - z)
        
        return power
    else:
        raise NotImplementedError(f"Model {model} not implemented")
