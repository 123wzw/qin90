from fastapi import APIRouter, HTTPException
import logging
import numpy as np
from typing import List, Dict, Any

from src.models import (
    HiCStructureRequest,
    HiCStructureResponse,
    VirtualSliceRequest,
    VirtualSliceResponse,
    HiCTimeSeriesRequest,
    HiCTimeSeriesResponse,
    HiCTADRequest,
    HiCTADResponse,
)
from src.hic_analysis import (
    generate_3d_structure,
    virtual_slice,
    process_time_series,
    detect_tad_boundaries,
    normalize_contact_matrix,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/hic", tags=["Hi-C Analysis"])


def _region_to_dict(region) -> Dict[str, Any]:
    d = region.model_dump()
    d["chrom"] = d.pop("chromosome", None)
    return d


def _dict_to_region_info(d: Dict[str, Any]):
    d = dict(d)
    if "chrom" in d:
        d["chromosome"] = d.pop("chrom")
    return d


@router.post("/structure", response_model=HiCStructureResponse)
async def generate_structure(request: HiCStructureRequest):
    if not request.contact_matrix or len(request.contact_matrix) < 2:
        raise HTTPException(
            status_code=400,
            detail="Contact matrix must have at least 2x2 dimensions"
        )
    try:
        matrix = np.array(request.contact_matrix, dtype=np.float64)
        regions = [_region_to_dict(r) for r in request.regions]

        state_map = None
        if request.chromatin_states:
            state_map = {}
            for key, state in request.chromatin_states.items():
                state_map[key] = state

        result = generate_3d_structure(matrix, regions, state_map)
        return HiCStructureResponse(
            nodes=result["nodes"],
            edges=result["edges"],
            tad_boundaries=result["tad_boundaries"],
            metadata=result["metadata"],
        )
    except Exception as e:
        logger.error(f"Failed to generate Hi-C structure: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/virtual-slice", response_model=VirtualSliceResponse)
async def compute_virtual_slice(request: VirtualSliceRequest):
    if len(request.plane_normal) != 3:
        raise HTTPException(
            status_code=400,
            detail="plane_normal must have exactly 3 elements"
        )
    try:
        nodes = request.structure.nodes
        if not nodes:
            return VirtualSliceResponse(
                regions=[],
                genes=[],
                variants=[],
                slice_coordinates=[],
            )

        coords_list = []
        regions_list = []
        for node in nodes:
            pos = node.get("position")
            if pos is None:
                x = node.get("x", 0.0)
                y = node.get("y", 0.0)
                z = node.get("z", 0.0)
                coords_list.append([x, y, z])
            else:
                coords_list.append(pos)
            region = node.get("region")
            if region is None:
                region = {k: node.get(k) for k in
                          ["chrom", "chromosome", "start", "end", "gene", "genes", "variants"]
                          if node.get(k) is not None}
            regions_list.append(region)

        coordinates = np.array(coords_list, dtype=np.float64)

        result = virtual_slice(
            coordinates,
            regions_list,
            request.plane_normal,
            request.plane_offset,
            request.thickness,
        )

        n_sliced = len(result["regions"])
        sliced_coords = []
        for i in range(len(coordinates)):
            signed_dist = float(
                np.dot(coordinates[i], np.array(request.plane_normal)) - request.plane_offset
            )
            if abs(signed_dist) <= request.thickness:
                sliced_coords.append(coordinates[i].tolist())

        return VirtualSliceResponse(
            regions=result["regions"],
            genes=result["genes"],
            variants=result["variants"],
            slice_coordinates=sliced_coords,
        )
    except Exception as e:
        logger.error(f"Failed to compute virtual slice: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/time-series", response_model=HiCTimeSeriesResponse)
async def process_time_series_endpoint(request: HiCTimeSeriesRequest):
    if not request.matrices or len(request.matrices) < 2:
        raise HTTPException(
            status_code=400,
            detail="At least 2 matrices required for time series"
        )
    try:
        matrices = [np.array(m, dtype=np.float64) for m in request.matrices]
        regions = [_region_to_dict(r) for r in request.regions]

        coords_list = process_time_series(matrices, n_dims=3)

        timepoints = []
        for t_idx, coords in enumerate(coords_list):
            nodes = []
            for i in range(len(regions)):
                node = {
                    "id": i,
                    "position": coords[i].tolist(),
                    "region": regions[i] if i < len(regions) else None,
                }
                nodes.append(node)

            edges = []
            if t_idx == 0 or t_idx % 6 == 0:
                n = len(regions)
                norm_matrix = normalize_contact_matrix(matrices[min(t_idx // 6, len(matrices) - 1)])
                for i in range(n):
                    for j in range(i + 1, n):
                        w = float(norm_matrix[i, j])
                        if w > 0:
                            dist = float(np.linalg.norm(coords[i] - coords[j]))
                            edges.append({
                                "source": i,
                                "target": j,
                                "weight": w,
                                "distance": dist,
                            })

            timepoints.append({
                "timepoint": t_idx,
                "nodes": nodes,
                "edges": edges,
            })

        return HiCTimeSeriesResponse(
            timepoints=timepoints,
            interpolation_steps=5,
        )
    except Exception as e:
        logger.error(f"Failed to process Hi-C time series: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/tad-boundaries", response_model=HiCTADResponse)
async def detect_tad(request: HiCTADRequest):
    if not request.contact_matrix or len(request.contact_matrix) < request.window_size * 2:
        raise HTTPException(
            status_code=400,
            detail="Contact matrix too small for given window_size"
        )
    try:
        matrix = np.array(request.contact_matrix, dtype=np.float64)
        boundaries = detect_tad_boundaries(matrix, request.window_size)

        tad_regions = []
        prev = 0
        for b in boundaries:
            tad_regions.append({"start_idx": prev, "end_idx": b})
            prev = b
        if prev < len(request.contact_matrix) - 1:
            tad_regions.append({"start_idx": prev, "end_idx": len(request.contact_matrix) - 1})

        return HiCTADResponse(
            boundaries=boundaries,
            tad_regions=tad_regions,
        )
    except Exception as e:
        logger.error(f"Failed to detect TAD boundaries: {e}")
        raise HTTPException(status_code=500, detail=str(e))
