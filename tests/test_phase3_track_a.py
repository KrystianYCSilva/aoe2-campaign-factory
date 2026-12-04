"""Phase 3 tests: Track A base map generator, minimap PNG, and ciro_01_anshan compiler."""

from __future__ import annotations

from pathlib import Path

import numpy as np

from aoe2_factory.compiler import build_ciro_01_ir, compile_scenario, generate_medes_per_script
from aoe2_factory.terrain import generate_base_map
from aoe2_factory.verifier import GateStatus, verify_scenario_audit


def test_base_map_generator_montanha_passo_metrics_and_png(tmp_path: Path) -> None:
    res = generate_base_map(
        scenario_id="ciro_01_anshan_test",
        width=144,
        height=144,
        biome_profile="montanha_passo",
        out_dir=tmp_path,
        base_seed=559,
    )
    metrics = res["manifest"]["l3_metrics"]
    assert metrics["water_land_steps_bad"] == 0
    assert metrics["bfs_connected"] is True
    assert metrics["blocker_count"] == 0
    assert 25.0 <= metrics["layer_coverage_pct"] <= 50.0
    assert 35.0 <= metrics["elev_0_pct"] <= 60.0

    with np.load(res["npz_path"], allow_pickle=False) as data:
        assert data["terrain_id"].shape == (144, 144)
        assert data["elevation"].shape == (144, 144)
        assert data["layer"].shape == (144, 144)
        # Ensure layer never uses legacy 0..3 as overlay IDs
        valid_layers = data["layer"][data["layer"] >= 0]
        assert not np.any((valid_layers >= 0) & (valid_layers <= 3))

    png_bytes = res["preview_path"].read_bytes()
    assert png_bytes[:8] == b"\x89PNG\r\n\x1a\n"


def test_ciro_01_anshan_compile_release_and_debug(tmp_path: Path) -> None:
    base = generate_base_map(
        scenario_id="ciro_01_anshan",
        width=144,
        height=144,
        biome_profile="montanha_passo",
        out_dir=tmp_path / "base",
        base_seed=559,
    )

    # Release build
    ir_rel = build_ciro_01_ir(base, build_mode="release")
    rel_out = tmp_path / "ciro_01_release.aoe2scenario"
    rel_res = compile_scenario(ir_rel, base["npz_path"], rel_out, run_rt01=True)
    assert rel_res["ok"] is True, rel_res
    assert rel_res["rt01"]["rt01_pass"] is True, rel_res["rt01"]
    assert rel_res["report"].failed_hard_gates() == [], rel_res["report"].findings
    assert rel_res["report"].is_release_eligible() is True

    # Verify P4 Susiana uses SARACEN-CIV stats
    p4 = rel_res["audit"]["players"][4]
    assert p4["civilization"] == "SARACEN-CIV"
    assert p4["lock_civ"] is True

    # Debug build: fails L4-12 in release mode, passes in debug mode
    ir_dbg = build_ciro_01_ir(base, build_mode="debug")
    dbg_out = tmp_path / "ciro_01_debug.aoe2scenario"
    dbg_res = compile_scenario(ir_dbg, base["npz_path"], dbg_out, run_rt01=False)
    assert dbg_res["ok"] is True, dbg_res
    assert dbg_res["report"].failed_hard_gates() == []

    dbg_as_release = verify_scenario_audit(dbg_res["audit"], build_mode="release")
    l4_12 = next(f for f in dbg_as_release.findings if f.gate_id == "L4-12")
    assert l4_12.status == GateStatus.VIOLACAO_DEMONSTRADA

    per_text = generate_medes_per_script("ciro_01_anshan")
    assert "#load-if-defined DIFFICULTY-HARD" in per_text
    assert "(event-detected trigger SIGNAL-ZAGROS-BREACHED)" in per_text
