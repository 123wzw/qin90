import numpy as np
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))

from ld_analysis import (
    calculate_allele_frequencies,
    count_genotypes,
    estimate_haplotype_freq_em,
    calculate_ld_from_haplotypes,
    calculate_pairwise_ld,
    calculate_r2,
    calculate_d_prime,
    calculate_ld_matrix,
    generate_ld_plot_data,
    MISSING_GENO
)


def test_allele_frequencies():
    gt = np.array([0, 0, 1, 1, 2, 2, 0, 1, 2, -1])
    
    p, q = calculate_allele_frequencies(gt)
    
    assert abs(p - 0.5) < 0.01, f"Expected p=0.5, got {p}"
    assert abs(q - 0.5) < 0.01, f"Expected q=0.5, got {q}"
    
    print("✓ test_allele_frequencies passed")


def test_allele_frequencies_all_missing():
    gt = np.array([-1, -1, np.nan, -1])
    
    p, q = calculate_allele_frequencies(gt)
    
    assert p == 0.0, f"Expected p=0.0, got {p}"
    assert q == 0.0, f"Expected q=0.0, got {q}"
    
    print("✓ test_allele_frequencies_all_missing passed")


def test_count_genotypes():
    gt1 = np.array([0, 0, 1, 1, 2, 2, 0, 1, 2, -1])
    gt2 = np.array([0, 1, 0, 1, 2, 2, 2, 1, 0, 1])
    
    counts = count_genotypes(gt1, gt2)
    
    assert counts["n_00_00"] == 1
    assert counts["n_00_01"] == 1
    assert counts["n_00_11"] == 1
    assert counts["n_01_00"] == 1
    assert counts["n_01_01"] == 2
    assert counts["n_01_11"] == 0
    assert counts["n_11_00"] == 1
    assert counts["n_11_01"] == 0
    assert counts["n_11_11"] == 1
    
    print("✓ test_count_genotypes passed")


def test_ld_from_haplotypes_perfect_ld():
    p_AB = 0.5
    p_Ab = 0.0
    p_aB = 0.0
    p_ab = 0.5
    
    r2, d_prime = calculate_ld_from_haplotypes(p_AB, p_Ab, p_aB, p_ab)
    
    assert abs(r2 - 1.0) < 0.001, f"Expected r²=1.0 for perfect LD, got {r2}"
    assert abs(d_prime - 1.0) < 0.001, f"Expected D'=1.0 for perfect LD, got {d_prime}"
    
    print("✓ test_ld_from_haplotypes_perfect_ld passed")


def test_ld_from_haplotypes_no_ld():
    p_A = 0.5
    p_a = 0.5
    p_B = 0.5
    p_b = 0.5
    
    p_AB = p_A * p_B
    p_Ab = p_A * p_b
    p_aB = p_a * p_B
    p_ab = p_a * p_b
    
    r2, d_prime = calculate_ld_from_haplotypes(p_AB, p_Ab, p_aB, p_ab)
    
    assert abs(r2 - 0.0) < 0.001, f"Expected r²=0.0 for no LD, got {r2}"
    
    print("✓ test_ld_from_haplotypes_no_ld passed")


def test_ld_from_haplotypes_r2_range():
    p_AB = 0.3
    p_Ab = 0.2
    p_aB = 0.2
    p_ab = 0.3
    
    r2, d_prime = calculate_ld_from_haplotypes(p_AB, p_Ab, p_aB, p_ab)
    
    assert 0.0 <= r2 <= 1.0, f"r² should be in [0, 1], got {r2}"
    assert 0.0 <= d_prime <= 1.0, f"D' should be in [0, 1], got {d_prime}"
    
    print("✓ test_ld_from_haplotypes_r2_range passed")


def test_em_algorithm_unphased():
    np.random.seed(42)
    
    n_samples = 200
    p_A = 0.6
    p_B = 0.4
    p_AB = 0.3
    
    gt1 = np.zeros(n_samples, dtype=int)
    gt2 = np.zeros(n_samples, dtype=int)
    
    for i in range(n_samples):
        h1 = np.random.choice(['A', 'a'], p=[p_A, 1 - p_A])
        h2 = np.random.choice(['A', 'a'], p=[p_A, 1 - p_A])
        
        h1_B = np.random.choice(['B', 'b'], p=[p_B, 1 - p_B])
        h2_B = np.random.choice(['B', 'b'], p=[p_B, 1 - p_B])
        
        gt1[i] = (0 if h1 == 'A' else 1) + (0 if h2 == 'A' else 1)
        gt2[i] = (0 if h1_B == 'B' else 1) + (0 if h2_B == 'B' else 1)
    
    p_AB_est, p_Ab_est, p_aB_est, p_ab_est = estimate_haplotype_freq_em(gt1, gt2)
    
    assert abs((p_AB_est + p_Ab_est) - p_A) < 0.1, f"Estimated p_A should be close to {p_A}"
    assert abs((p_AB_est + p_aB_est) - p_B) < 0.1, f"Estimated p_B should be close to {p_B}"
    assert abs(p_AB_est + p_Ab_est + p_aB_est + p_ab_est - 1.0) < 0.001
    
    print("✓ test_em_algorithm_unphased passed")


def test_em_algorithm_convergence():
    gt1 = np.array([0, 0, 1, 1, 2, 2, 0, 1, 2, 1])
    gt2 = np.array([0, 1, 0, 1, 2, 2, 2, 1, 0, 1])
    
    p_AB1, p_Ab1, p_aB1, p_ab1 = estimate_haplotype_freq_em(gt1, gt2, max_iter=1)
    p_AB2, p_Ab2, p_aB2, p_ab2 = estimate_haplotype_freq_em(gt1, gt2, max_iter=1000)
    
    diff = abs(p_AB1 - p_AB2) + abs(p_Ab1 - p_Ab2) + abs(p_aB1 - p_aB2) + abs(p_ab1 - p_ab2)
    
    assert diff > 0.001, "EM should converge with more iterations"
    
    print("✓ test_em_algorithm_convergence passed")


def test_calculate_r2_known_values():
    gt1 = np.array([0, 0, 0, 0, 1, 1, 1, 1, 2, 2, 2, 2])
    gt2 = np.array([0, 0, 0, 0, 1, 1, 1, 1, 2, 2, 2, 2])
    
    r2 = calculate_r2(gt1, gt2)
    
    assert 0.8 <= r2 <= 1.0, f"Expected high r² for identical variants, got {r2}"
    assert 0.0 <= r2 <= 1.0, f"r² should be in [0, 1], got {r2}"
    
    print("✓ test_calculate_r2_known_values passed")


def test_calculate_r2_independent():
    np.random.seed(123)
    
    gt1 = np.random.choice([0, 1, 2], size=1000, p=[0.25, 0.5, 0.25])
    gt2 = np.random.choice([0, 1, 2], size=1000, p=[0.25, 0.5, 0.25])
    
    r2 = calculate_r2(gt1, gt2)
    
    assert 0.0 <= r2 <= 0.1, f"Expected low r² for independent variants, got {r2}"
    
    print("✓ test_calculate_r2_independent passed")


def test_calculate_r2_with_missing():
    gt1 = np.array([0, 0, 1, 1, 2, 2, -1, np.nan, MISSING_GENO, 1])
    gt2 = np.array([0, 1, 0, 1, 2, 2, 1, 0, 1, -1])
    
    r2 = calculate_r2(gt1, gt2)
    
    assert 0.0 <= r2 <= 1.0, f"r² should be in [0, 1], got {r2}"
    
    print("✓ test_calculate_r2_with_missing passed")


def test_calculate_r2_few_samples():
    gt1 = np.array([0, 1, -1, -1, -1, -1, -1, -1, -1, -1])
    gt2 = np.array([1, 0, -1, -1, -1, -1, -1, -1, -1, -1])
    
    r2 = calculate_r2(gt1, gt2)
    
    assert r2 == 0.0, f"Expected r²=0.0 for too few samples, got {r2}"
    
    print("✓ test_calculate_r2_few_samples passed")


def test_calculate_ld_matrix():
    np.random.seed(42)
    
    n_variants = 5
    n_samples = 100
    
    genotypes = np.random.choice([0, 1, 2], size=(n_variants, n_samples), p=[0.25, 0.5, 0.25])
    
    variant_ids = [f"var_{i}" for i in range(n_variants)]
    positions = [1000 + i * 100 for i in range(n_variants)]
    chromosomes = ["chr1"] * n_variants
    
    ld_matrix, _, _, _ = calculate_ld_matrix(
        genotypes, variant_ids, positions, chromosomes
    )
    
    assert len(ld_matrix) == n_variants
    assert len(ld_matrix[0]) == n_variants
    
    for i in range(n_variants):
        assert abs(ld_matrix[i][i] - 1.0) < 0.001, f"Diagonal should be 1.0, got {ld_matrix[i][i]}"
    
    for i in range(n_variants):
        for j in range(n_variants):
            assert 0.0 <= ld_matrix[i][j] <= 1.0, f"r² should be in [0, 1], got {ld_matrix[i][j]} at ({i}, {j})"
            assert abs(ld_matrix[i][j] - ld_matrix[j][i]) < 0.001, f"Matrix should be symmetric"
    
    print("✓ test_calculate_ld_matrix passed")


def test_generate_ld_plot_data_clamping():
    ld_matrix = [
        [1.0, 1.5, -0.5],
        [1.5, 1.0, 0.8],
        [-0.5, 0.8, 1.0]
    ]
    variant_ids = ["var1", "var2", "var3"]
    positions = [1000, 2000, 3000]
    
    result = generate_ld_plot_data(ld_matrix, variant_ids, positions)
    
    for item in result["plot_data"]:
        assert 0.0 <= item["r2"] <= 1.0, f"r² should be clamped to [0, 1], got {item['r2']}"
    
    for row in result["matrix"]:
        for val in row:
            assert 0.0 <= val <= 1.0, f"Matrix values should be clamped to [0, 1], got {val}"
    
    print("✓ test_generate_ld_plot_data_clamping passed")


def test_calculate_d_prime():
    gt1 = np.array([0, 0, 0, 0, 1, 1, 1, 1, 2, 2, 2, 2])
    gt2 = np.array([0, 0, 0, 0, 1, 1, 1, 1, 2, 2, 2, 2])
    
    d_prime = calculate_d_prime(gt1, gt2)
    
    assert 0.0 <= d_prime <= 1.0, f"D' should be in [0, 1], got {d_prime}"
    
    print("✓ test_calculate_d_prime passed")


def test_calculate_pairwise_ld_phased():
    gt1 = np.array([0, 1, 2, 1, 0, 2])
    gt2 = np.array([0, 1, 2, 1, 0, 2])
    
    phasing1 = np.array([True, True, True, True, True, True])
    phasing2 = np.array([True, True, True, True, True, True])
    
    r2_phased = calculate_pairwise_ld(gt1, gt2, "r2", phasing1, phasing2)
    r2_unphased = calculate_pairwise_ld(gt1, gt2, "r2")
    
    assert 0.0 <= r2_phased <= 1.0, f"r² should be in [0, 1], got {r2_phased}"
    assert 0.0 <= r2_unphased <= 1.0, f"r² should be in [0, 1], got {r2_unphased}"
    
    print("✓ test_calculate_pairwise_ld_phased passed")


def run_all_tests():
    print("Running LD analysis tests...\n")
    
    tests = [
        test_allele_frequencies,
        test_allele_frequencies_all_missing,
        test_count_genotypes,
        test_ld_from_haplotypes_perfect_ld,
        test_ld_from_haplotypes_no_ld,
        test_ld_from_haplotypes_r2_range,
        test_em_algorithm_unphased,
        test_em_algorithm_convergence,
        test_calculate_r2_known_values,
        test_calculate_r2_independent,
        test_calculate_r2_with_missing,
        test_calculate_r2_few_samples,
        test_calculate_ld_matrix,
        test_generate_ld_plot_data_clamping,
        test_calculate_d_prime,
        test_calculate_pairwise_ld_phased,
    ]
    
    passed = 0
    failed = 0
    
    for test in tests:
        try:
            test()
            passed += 1
        except AssertionError as e:
            print(f"✗ {test.__name__} FAILED: {e}")
            failed += 1
        except Exception as e:
            print(f"✗ {test.__name__} ERROR: {e}")
            failed += 1
    
    print(f"\n{'='*50}")
    print(f"Tests passed: {passed}/{len(tests)}")
    print(f"Tests failed: {failed}/{len(tests)}")
    
    if failed == 0:
        print("\nAll tests passed! ✓")
    else:
        print(f"\n{failed} test(s) failed! ✗")
        sys.exit(1)


if __name__ == "__main__":
    run_all_tests()
