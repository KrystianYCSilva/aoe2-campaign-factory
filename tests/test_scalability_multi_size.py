"""Multi-size scalability & E2E verification tests across all 7 valid AoE2 DE map sizes."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

from aoe2_factory.compiler import build_ciro_01_ir, compile_scenario
from aoe2_factory.terrain import VALID_MAP_SIZES, generate_base_map
from aoe2_factory.verifier import GateStatus

REPO_ROOT = Path(__file__).resolve().parent.parent
CIRO_01_SPEC_PATH = (
    REPO_ROOT / "campaigns" / "ciro_ii" / "scenarios" / "ciro_01_anshan" / "map_spec.yaml"
)


@pytest.mark.parametrize("map_size", list(VALID_MAP_SIZES))
def test_generate_base_map_all_seven_square_sizes(map_size: int, tmp_path: Path) -> None:
    max_total_objects = 11000
    res = generate_base_map(
        scenario_id=f"ciro_01_sz_{map_size}",
        width=map_size,
        height=map_size,
        biome_profile="montanha_passo",
        out_dir=tmp_path / f"sz_{map_size}",
        base_seed=559,
        map_spec=CIRO_01_SPEC_PATH,
        max_total_objects=max_total_objects,
    )

    metrics = res["manifest"]["l3_metrics"]
    assert metrics["water_land_steps_bad"] == 0
    assert metrics["overlap_count"] == 0
    assert metrics["invalid_elev_count"] == 0
    assert metrics["invalid_layer_count"] == 0
    assert metrics["bfs_connected"] is True
    assert metrics["total_units"] <= max_total_objects

    # scale_policy checks
    policy = res["skeleton"].scale_policy
    assert policy["reference_size"] == 240
    assert policy["absolute"]["road_width_tiles"] == 2
    assert policy["absolute"]["gate_width_tiles"] == 4
    cw = policy["clamped"]["corridor_width_tiles"]
    assert 7 <= cw <= 11
    if map_size == 480:
        assert cw == 11  # clamped ceiling, never ~18 tiles

    # Diagnostic exploration check
    diag = metrics["diagnostic_ranges"]
    assert diag["exploration_outside_pads_min_pct"]["value"] >= 50.0
    assert diag["exploration_outside_pads_min_pct"]["in_range"] is True

    # Valid .npz arrays
    with np.load(res["npz_path"], allow_pickle=False) as data:
        for arr_name in ("terrain_id", "elevation", "layer", "occupancy_kind", "footprint_owner"):
            assert data[arr_name].shape == (map_size, map_size)
        assert tuple(data["map_size"].tolist()) == (map_size, map_size)
        assert bytes(data["schema_version"]).decode("ascii") == "0.3"
        n_gaia = len(data["gaia_const"])
        assert data["gaia_xy"].shape == (n_gaia, 2)
        assert data["gaia_rot"].shape == (n_gaia,)
        assert data["gaia_frame"].shape == (n_gaia,)


def test_generate_base_map_negative_missing_spec_and_invalid_sizes(tmp_path: Path) -> None:
    # Missing both map_spec and skeleton must raise ValueError (no silent Anshan fallback)
    with pytest.raises(ValueError, match="map_spec"):
        generate_base_map(
            scenario_id="no_spec",
            width=144,
            height=144,
            biome_profile="montanha_passo",
            out_dir=tmp_path / "no_spec",
        )

    # Non-standard square size
    with pytest.raises(ValueError, match="square"):
        generate_base_map(
            scenario_id="bad_size_100",
            width=100,
            height=100,
            biome_profile="montanha_passo",
            out_dir=tmp_path / "bad_100",
            map_spec=CIRO_01_SPEC_PATH,
        )

    # Non-square size
    with pytest.raises(ValueError, match="square"):
        generate_base_map(
            scenario_id="bad_nonsquare",
            width=144,
            height=240,
            biome_profile="montanha_passo",
            out_dir=tmp_path / "bad_ns",
            map_spec=CIRO_01_SPEC_PATH,
        )


@pytest.mark.parametrize("map_size", [144, 240, 480])
def test_e2e_compile_greenfield_strict_and_rt01_at_144_240_480(map_size: int, tmp_path: Path) -> None:
    base = generate_base_map(
        scenario_id="ciro_01_anshan",
        width=map_size,
        height=map_size,
        biome_profile="montanha_passo",
        out_dir=tmp_path / f"base_{map_size}",
        base_seed=559,
        map_spec=CIRO_01_SPEC_PATH,
        max_total_objects=11000,
    )
    ir = build_ciro_01_ir(base, build_mode="release")
    out_path = tmp_path / f"out_{map_size}" / f"ciro_01_anshan_{map_size}.aoe2scenario"

    res = compile_scenario(
        ir,
        base["npz_path"],
        out_path,
        run_rt01=True,
        audit_scope="greenfield_strict",
    )
    assert res["ok"] is True, res
    assert res["promoted"] is True
    assert res["release_eligible"] is True
    assert res["rt01"]["rt01_pass"] is True, res["rt01"]
    assert res["audit"]["map_size"] == [map_size, map_size]
    assert res["total_units"] <= ir.max_objects

    report = res["report"]
    assert report.failed_hard_gates() == [], report.failed_hard_gates()
    assert report.is_release_eligible() is True
    # The verifier rebuilt the generator's exact geometry (pads, curved corridors, anchored barriers)
    assert report.l3_metrics["geometry_source"] == "skeleton_exact"
    assert report.l3_metrics["resources_unreachable"] == 0
    gm = report.gate_map()
    for gid in ("L3-H1", "L3-H2", "L3-H_LAYER", "L3-H_OVERLAP", "L3-H3", "L3-H_BLOCKER", "L3-H_RUINS"):
        assert gm[gid].status == GateStatus.PASS, f"{map_size} {gid}: {gm[gid]}"


@pytest.mark.parametrize("map_size", [144, 240, 480])
def test_barrier_endpoints_anchor_to_corridor_pad_river_or_edge(map_size: int) -> None:
    """Regression: zagros_central_ridge stopped 3-4 tiles short of zagros_to_ecbatana at 240/480,
    leaving a walk-around gap (L3-H3 barrier_unsealed_leak). Both ridge tips must now touch an anchor."""
    import yaml

    from aoe2_factory.terrain.skeleton import build_skeleton_from_spec

    spec = yaml.safe_load(CIRO_01_SPEC_PATH.read_text(encoding="utf-8"))
    sk = build_skeleton_from_spec(spec, map_size, map_size)
    anchor = sk.corridor_mask | sk.pad_mask | sk.river_mask
    assert sk.barrier_records, "map_spec declares at least one barrier"
    for rec in sk.barrier_records:
        pts = rec["polyline_pts"]
        for tip in (pts[0], pts[-1]):
            tx, ty = int(round(tip[0])), int(round(tip[1]))
            at_edge = tx <= 0 or ty <= 0 or tx >= map_size - 1 or ty >= map_size - 1
            y0, y1 = max(0, ty - 1), min(map_size, ty + 2)
            x0, x1 = max(0, tx - 1), min(map_size, tx + 2)
            assert at_edge or anchor[y0:y1, x0:x1].any(), (
                f"{rec['barrier_id']} tip {tip} at size {map_size} is not anchored"
            )
