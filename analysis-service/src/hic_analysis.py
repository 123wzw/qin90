import numpy as np
from typing import List, Dict, Tuple, Optional
import logging
from scipy import linalg

logger = logging.getLogger(__name__)

CHROMATIN_COLORS = {
    "active_enhancer": "#E74C3C",
    "heterochromatin": "#3498DB",
    "tad": "#2ECC71",
    "promoter": "#F39C12",
    "enhancer": "#E67E22",
    "insulator": "#9B59B6",
}

DEFAULT_CHROMATIN_STATE = "heterochromatin"


def normalize_contact_matrix(matrix: np.ndarray, max_iter: int = 50, tol: float = 1e-5) -> np.ndarray:
    n = matrix.shape[0]
    if matrix.shape[0] != matrix.shape[1]:
        raise ValueError("Contact matrix must be square")

    normalized = matrix.copy().astype(np.float64)
    normalized[np.isnan(normalized)] = 0.0
    np.fill_diagonal(normalized, 0.0)

    bias = np.ones(n, dtype=np.float64)

    for iteration in range(max_iter):
        old_bias = bias.copy()

        row_sums = normalized.sum(axis=1)
        total = row_sums.sum()
        if total == 0:
            break

        bias = row_sums / total * n
        bias[bias == 0] = 1.0

        for i in range(n):
            for j in range(n):
                normalized[i, j] = matrix[i, j] / (bias[i] * bias[j])

        np.fill_diagonal(normalized, 0.0)

        diff = np.max(np.abs(bias - old_bias))
        if diff < tol:
            logger.debug(f"ICE converged after {iteration + 1} iterations")
            break

    normalized = (normalized + normalized.T) / 2.0
    return normalized


def contact_to_distance(matrix: np.ndarray, epsilon: float = 1e-6) -> np.ndarray:
    distance = 1.0 / (matrix + epsilon)
    np.fill_diagonal(distance, 0.0)
    return distance


def compute_3d_coordinates(distance_matrix: np.ndarray, n_dims: int = 3) -> np.ndarray:
    n = distance_matrix.shape[0]
    if n <= n_dims:
        raise ValueError(f"Need at least {n_dims + 1} regions for {n_dims}D embedding")

    D_sq = distance_matrix ** 2

    row_means = D_sq.mean(axis=1, keepdims=True)
    col_means = D_sq.mean(axis=0, keepdims=True)
    grand_mean = D_sq.mean()

    B = -0.5 * (D_sq - row_means - col_means + grand_mean)

    eigenvalues, eigenvectors = linalg.eigh(B)

    sorted_indices = np.argsort(eigenvalues)[::-1]
    eigenvalues = eigenvalues[sorted_indices]
    eigenvectors = eigenvectors[:, sorted_indices]

    top_indices = eigenvalues[:n_dims] > 0
    if not np.all(top_indices):
        eigenvalues[:n_dims][~top_indices] = 0.0

    coords = eigenvectors[:, :n_dims] * np.sqrt(np.maximum(eigenvalues[:n_dims], 0.0))

    return coords


def annotate_chromatin_states(regions: List[Dict], state_map: Optional[Dict] = None) -> List[Dict]:
    result = []
    for region in regions:
        annotated = dict(region)
        state = DEFAULT_CHROMATIN_STATE
        if state_map is not None:
            region_key = (region.get("chrom", ""), region.get("start", 0), region.get("end", 0))
            if region_key in state_map:
                state = state_map[region_key]
            elif "chromatin_state" in region:
                state = region["chromatin_state"]
        elif "chromatin_state" in region:
            state = region["chromatin_state"]

        annotated["chromatin_state"] = state
        annotated["color"] = CHROMATIN_COLORS.get(state, CHROMATIN_COLORS[DEFAULT_CHROMATIN_STATE])
        result.append(annotated)

    return result


def virtual_slice(
    coordinates: np.ndarray,
    regions: List[Dict],
    plane_normal: List[float],
    plane_offset: float,
    thickness: float = 0.5
) -> Dict:
    normal = np.array(plane_normal, dtype=np.float64)
    norm = np.linalg.norm(normal)
    if norm == 0:
        raise ValueError("Plane normal cannot be zero vector")
    normal = normal / norm

    signed_distances = coordinates @ normal - plane_offset
    abs_distances = np.abs(signed_distances)

    mask = abs_distances <= thickness
    indices = np.where(mask)[0]

    sliced_regions = []
    for idx in indices:
        region = dict(regions[idx])
        region["slice_distance"] = float(signed_distances[idx])
        sliced_regions.append(region)

    genes = []
    variants = []
    for region in sliced_regions:
        if "genes" in region:
            genes.extend(region["genes"])
        if "variants" in region:
            variants.extend(region["variants"])

    return {
        "regions": sliced_regions,
        "genes": genes,
        "variants": variants,
        "n_regions": len(sliced_regions),
        "plane_normal": plane_normal,
        "plane_offset": plane_offset,
        "thickness": thickness,
    }


def process_time_series(matrices: List[np.ndarray], n_dims: int = 3) -> List[np.ndarray]:
    if not matrices:
        return []

    all_coords = []
    for matrix in matrices:
        normalized = normalize_contact_matrix(matrix)
        dist = contact_to_distance(normalized)
        coords = compute_3d_coordinates(dist, n_dims)
        all_coords.append(coords)

    if len(all_coords) <= 2:
        return all_coords

    reference = all_coords[0].copy()
    for i in range(1, len(all_coords)):
        best_coords = all_coords[i].copy()
        best_score = -np.inf
        best_flip = best_coords.copy()

        for dim in range(n_dims):
            flipped = best_coords.copy()
            flipped[:, dim] = -flipped[:, dim]
            score = np.sum(reference * flipped)
            if score > best_score:
                best_score = score
                best_flip = flipped.copy()

        original_score = np.sum(reference * best_coords)
        if best_score > original_score:
            all_coords[i] = best_flip
        else:
            all_coords[i] = best_coords

    interpolated = [all_coords[0]]
    for i in range(1, len(all_coords)):
        n_interp = 5
        for t in range(1, n_interp + 1):
            alpha = t / (n_interp + 1)
            interp_coords = (1 - alpha) * all_coords[i - 1] + alpha * all_coords[i]
            interpolated.append(interp_coords)
        interpolated.append(all_coords[i])

    return interpolated


def detect_tad_boundaries(matrix: np.ndarray, window_size: int = 5) -> List[int]:
    n = matrix.shape[0]
    if n < 2 * window_size + 1:
        return []

    contact_sums_upstream = np.zeros(n, dtype=np.float64)
    contact_sums_downstream = np.zeros(n, dtype=np.float64)

    for i in range(n):
        for w in range(1, window_size + 1):
            if i - w >= 0:
                contact_sums_upstream[i] += matrix[i, i - w]
            if i + w < n:
                contact_sums_downstream[i] += matrix[i, i + w]

    di = np.zeros(n, dtype=np.float64)
    for i in range(n):
        up = contact_sums_upstream[i]
        down = contact_sums_downstream[i]
        expected = (up + down) / 2.0
        if expected > 0:
            di[i] = ((down - up) / expected) * ((down - up + up) / expected)

    boundaries = []
    for i in range(window_size, n - window_size):
        if di[i] > 0 and (i == window_size or di[i] > di[i - 1]):
            is_local_max = True
            for j in range(max(window_size, i - 2), min(n - window_size, i + 3)):
                if j != i and di[j] > di[i]:
                    is_local_max = False
                    break
            if is_local_max:
                boundaries.append(i)

    return boundaries


def generate_3d_structure(
    contact_matrix: np.ndarray,
    regions: List[Dict],
    chromatin_states: Optional[Dict] = None
) -> Dict:
    normalized = normalize_contact_matrix(contact_matrix)
    distance_matrix = contact_to_distance(normalized)
    coordinates = compute_3d_coordinates(distance_matrix, n_dims=3)
    tad_boundaries = detect_tad_boundaries(normalized)

    annotated_regions = annotate_chromatin_states(regions, chromatin_states)

    nodes = []
    for i in range(len(regions)):
        node = {
            "id": i,
            "position": coordinates[i].tolist(),
            "chromatin_state": annotated_regions[i].get("chromatin_state", DEFAULT_CHROMATIN_STATE),
            "color": annotated_regions[i].get("color", CHROMATIN_COLORS[DEFAULT_CHROMATIN_STATE]),
        }
        for key in ("chrom", "start", "end", "name", "genes", "variants"):
            if key in annotated_regions[i]:
                node[key] = annotated_regions[i][key]
        nodes.append(node)

    n = contact_matrix.shape[0]
    edges = []
    for i in range(n):
        for j in range(i + 1, n):
            weight = float(normalized[i, j])
            if weight > 0:
                dist = float(np.linalg.norm(coordinates[i] - coordinates[j]))
                edges.append({
                    "source": i,
                    "target": j,
                    "weight": weight,
                    "distance": dist,
                })

    return {
        "nodes": nodes,
        "edges": edges,
        "tad_boundaries": tad_boundaries,
        "metadata": {
            "n_regions": n,
            "n_edges": len(edges),
            "n_tad_boundaries": len(tad_boundaries),
        },
    }
