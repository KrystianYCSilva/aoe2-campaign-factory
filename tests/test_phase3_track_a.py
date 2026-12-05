"""Phase 3 tests (v0.3): Track A ciro_01_anshan v0.2 build, Typed IR validation, .per embedding, and ADR-11 emitter."""

from __future__ import annotations

import hashlib
import json
from copy import deepcopy
from pathlib import Path

import numpy as np
import pytest
import yaml

from aoe2_factory.compiler import (
    ConditionSpec,
    EffectSpec,
    PlayerSpec,
    ScenarioIR,
    TriggerSpec,
    UnitPlacement,
    build_ciro_01_ir,
    compile_scenario,
    generate_immobile_tribe_per,
    generate_medes_per_script,
    resolve_civ_enum_name,
    validate_ir,
)
from aoe2_factory.settlement import RUIN_IDS
from aoe2_factory.terrain import generate_base_map
from aoe2_factory.verifier import DIFFICULTY_PER_SYMBOLS, GateStatus, verify_scenario_audit

REPO_ROOT = Path(__file__).resolve().parent.parent
CIRO_MANIFEST_PATH = REPO_ROOT / "campaigns" / "ciro_ii" / "campaign_manifest.yaml"
CIRO_01_SPEC_PATH = (
    REPO_ROOT / "campaigns" / "ciro_ii" / "scenarios" / "ciro_01_anshan" / "map_spec.yaml"
)
ENUM_SNAPSHOT_PATH = REPO_ROOT / "schemas" / "enum_snapshot_0.9.1.json"


def _valid_terrain_ids() -> set[int]:
    snap = json.loads(ENUM_SNAPSHOT_PATH.read_text(encoding="utf-8"))
    return {int(v) for v in snap["enums"]["TerrainId"].values()}


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_ciro_01_base_map_v03_masks_layers_and_ruins(tmp_path: Path) -> None:
    res = generate_base_map(
        scenario_id="ciro_01_anshan",
        width=240,
        height=240,
        biome_profile="montanha_passo",
        out_dir=tmp_path,
        base_seed=559,
        map_spec=CIRO_01_SPEC_PATH,
        max_total_objects=11000,
    )
    metrics = res["manifest"]["l3_metrics"]
    assert metrics["water_land_steps_bad"] == 0
    assert metrics["bfs_connected"] is True
    assert metrics["overlap_count"] == 0
    assert metrics["invalid_elev_count"] == 0
    assert metrics["invalid_layer_count"] == 0
    assert metrics["total_units"] <= 11000

    # diagnostic_ranges must be recorded as diagnostics (not hardcoded legacy bounds)
    diag = metrics["diagnostic_ranges"]
    assert "elev_0_pct" in diag
    assert "layer_coverage_pct" in diag
    assert diag["exploration_outside_pads_min_pct"]["in_range"] is True

    skeleton = res["skeleton"]
    assert np.any(skeleton.road_center_mask)
    assert np.any(skeleton.corridor_mask & (~skeleton.road_center_mask))
    assert np.count_nonzero(skeleton.corridor_mask) > 2 * np.count_nonzero(skeleton.road_center_mask)
    assert np.any(skeleton.trail_mask)

    valid_tids = _valid_terrain_ids()
    with np.load(res["npz_path"], allow_pickle=False) as data:
        assert data["terrain_id"].shape == (240, 240)
        assert data["elevation"].shape == (240, 240)
        assert data["layer"].shape == (240, 240)
        assert data["occupancy_kind"].shape == (240, 240)
        assert data["footprint_owner"].shape == (240, 240)

        layer = data["layer"]
        terrain = data["terrain_id"]
        # v0.3: layer is -1 or any valid TerrainId (including 0 and 3)
        non_empty = layer[layer != -1]
        assert np.all(np.isin(non_empty, list(valid_tids)))
        # Secondary trails appear in layer (T_DIRT_3=3 or T_ROAD_BROKEN=25)
        assert np.any(np.isin(layer[skeleton.trail_mask], [3, 25]))
        # Road center tiles painted as road surface (25/78) outside corridors' dirt margins
        non_water_road = skeleton.road_center_mask & (~skeleton.river_mask) & (~skeleton.ford_mask)
        assert np.all(np.isin(terrain[non_water_road], [25, 78]))

        # Cultural ruins_whitelist: [2350], zero 1566 (TEMPLE_RUIN)
        gaia_consts = set(int(x) for x in data["gaia_const"].tolist())
        placed_ruins = gaia_consts & set(RUIN_IDS)
        assert 1566 not in placed_ruins
        assert placed_ruins.issubset({2350})

    png_bytes = res["preview_path"].read_bytes()
    assert png_bytes[:8] == b"\x89PNG\r\n\x1a\n"


def test_ciro_01_anshan_v02_compile_release_debug_and_adr11(tmp_path: Path) -> None:
    base = generate_base_map(
        scenario_id="ciro_01_anshan",
        width=240,
        height=240,
        biome_profile="montanha_passo",
        out_dir=tmp_path / "base",
        base_seed=559,
        map_spec=CIRO_01_SPEC_PATH,
        max_total_objects=11000,
    )

    # 1. ADR-11: run_rt01=False in release mode yields rt01_pass=None, blocks promotion, preserves prior file
    ir_rel = build_ciro_01_ir(base, build_mode="release")
    rel_out = tmp_path / "out" / "ciro_01_anshan.aoe2scenario"
    rel_out.parent.mkdir(parents=True, exist_ok=True)
    prior_sentinel = b"PRIOR_RELEASE_ARTIFACT_MUST_STAY_UNTOUCHED"
    rel_out.write_bytes(prior_sentinel)

    skipped_res = compile_scenario(
        ir_rel,
        base["npz_path"],
        rel_out,
        run_rt01=False,
        audit_scope="greenfield_strict",
    )
    assert skipped_res["ok"] is True
    assert skipped_res["rt01"]["rt01_pass"] is None
    assert skipped_res["rt01"]["skipped"] is True
    assert skipped_res["release_eligible"] is False
    assert skipped_res["promoted"] is False
    assert rel_out.read_bytes() == prior_sentinel
    assert skipped_res["build_manifest"]["rt01_pass"] is None
    assert skipped_res["build_manifest"]["release_eligible"] is False
    assert skipped_res["build_manifest"]["promoted"] is False

    # 1b. ADR-11: legacy_static must be rejected for release builds without touching prior release
    legacy_res = compile_scenario(
        ir_rel,
        base["npz_path"],
        rel_out,
        run_rt01=True,
        audit_scope="legacy_static",
    )
    assert legacy_res["ok"] is False
    assert legacy_res["promoted"] is False
    assert rel_out.read_bytes() == prior_sentinel

    # 2. Full Release build with RT-01=True promotes atomically and passes all greenfield_strict gates
    rel_res = compile_scenario(
        ir_rel,
        base["npz_path"],
        rel_out,
        run_rt01=True,
        audit_scope="greenfield_strict",
    )
    assert rel_res["ok"] is True, rel_res
    assert rel_res["promoted"] is True
    assert rel_res["release_eligible"] is True
    assert rel_res["rt01"]["rt01_pass"] is True, rel_res["rt01"]
    assert rel_res["report"].failed_hard_gates() == [], rel_res["report"].findings
    assert rel_res["report"].is_release_eligible() is True
    assert not list(rel_out.parent.glob(".staging_*.aoe2scenario"))

    gm = rel_res["report"].gate_map()
    for gid in (
        "L3-H1",
        "L3-H2",
        "L3-H_LAYER",
        "L3-H_OVERLAP",
        "L3-H3",
        "L3-H_BLOCKER",
        "L3-H_RUINS",
        "L4-09",
        "L4-10",
        "L4-11",
        "L4-12",
        "L4-SIGNAL",
        "L4-DIPLOMACY",
        "L4-MANIFEST_PARITY",
    ):
        assert gm[gid].status == GateStatus.PASS, f"{gid} failed: {gm[gid]}"

    # build_manifest.json parity + build_hash/artifact_hash
    bm_path = Path(rel_res["manifest_path"])
    assert bm_path.is_file()
    bm = json.loads(bm_path.read_text(encoding="utf-8"))
    assert bm["release_eligible"] is True
    assert bm["promoted"] is True
    assert bm["rt01_pass"] is True
    assert bm["map_size"] == [240, 240]
    assert bm["artifact_hash"] == bm["build_hash"] == _sha256(rel_out)
    assert len(bm["input_hash"]) == 64
    assert bm["seed_bundle"]["base_seed"] == 559

    audit = rel_res["audit"]
    players_by_id = {int(p["id"]): p for p in audit["players"]}
    # Verify 6-player roster parity + P4 SARACENS-CIV stats
    assert players_by_id[1]["tribe_name"] == "Ciro II (Pérsis)"
    assert resolve_civ_enum_name(str(players_by_id[4]["civilization"])) == "SARACENS"
    assert resolve_civ_enum_name(str(players_by_id[4]["architecture_set"])) == "ACHAEMENIDS"
    assert players_by_id[4]["lock_civ"] is True
    assert players_by_id[2]["population_cap"] == 175

    # Verify embedded .per scripts in PlayerDataTwo.ai_names & player_ai_files survived round-trip
    assert audit["ai_names"][1] == "medes.per"
    medes_per = audit["player_ai_files"][1]
    assert "DIFFICULTY-STANDARD" not in medes_per
    assert "#load-if-defined DIFFICULTY-EASY" in medes_per
    for sym in DIFFICULTY_PER_SYMBOLS.values():
        assert f"#load-if-defined {sym}" in medes_per
    assert "(defconst SIGNAL-ZAGROS-BREACHED 1)" in medes_per
    assert "(event-detected trigger SIGNAL-ZAGROS-BREACHED)" in medes_per

    for slot in (3, 4, 5, 6):
        assert audit["ai_names"][slot - 1] == "immobile_tribe.per"
        per_txt = audit["player_ai_files"][slot - 1]
        assert "Immobile AI" in per_txt
        assert "sn-maximum-attack-group-size 0" in per_txt

    # Verify 03_Desercao_Harpago symmetric diplomacy (P3<->P1 ALLY, P3<->P2 ENEMY) + AI_SCRIPT_GOAL
    desercao = next(tr for tr in audit["triggers"] if tr["name"] == "03_Desercao_Harpago")
    dip_pairs = {
        (eff["source_player"], eff["target_player"]): eff["diplomacy"]
        for eff in desercao["effects"]
        if eff.get("name") == "CHANGE_DIPLOMACY"
    }
    assert dip_pairs[(3, 1)] == 0
    assert dip_pairs[(1, 3)] == 0
    assert dip_pairs[(3, 2)] == 3
    assert dip_pairs[(2, 3)] == 3
    ai_goals = [eff for eff in desercao["effects"] if eff.get("name") == "AI_SCRIPT_GOAL"]
    assert len(ai_goals) == 1 and ai_goals[0]["ai_script_goal"] == 1

    # Verify ruins whitelist in reopened units_detail
    ruins_in_scenario = [u for u in audit["units_detail"] if int(u["unit_const"]) in RUIN_IDS]
    assert all(int(u["unit_const"]) == 2350 for u in ruins_in_scenario)

    # 3. Debug build: fails L4-12 in release mode, passes greenfield_strict in debug mode
    ir_dbg = build_ciro_01_ir(base, build_mode="debug")
    dbg_out = tmp_path / "dbg" / "ciro_01_debug.aoe2scenario"
    dbg_res = compile_scenario(
        ir_dbg,
        base["npz_path"],
        dbg_out,
        run_rt01=False,
        audit_scope="greenfield_strict",
    )
    assert dbg_res["ok"] is True, dbg_res
    assert dbg_res["promoted"] is True
    assert dbg_res["release_eligible"] is False
    assert dbg_res["report"].failed_hard_gates() == []

    manifest = yaml.safe_load(CIRO_MANIFEST_PATH.read_text(encoding="utf-8"))
    map_spec = yaml.safe_load(CIRO_01_SPEC_PATH.read_text(encoding="utf-8"))
    with np.load(base["npz_path"], allow_pickle=False) as _:
        pass
    dbg_as_release = verify_scenario_audit(
        dbg_res["audit"],
        build_mode="release",
        audit_scope="legacy_static",
    )
    l4_12 = next(f for f in dbg_as_release.findings if f.gate_id == "L4-12")
    assert l4_12.status == GateStatus.VIOLACAO_DEMONSTRADA
    assert map_spec["ruins_whitelist"] == [2350]
    assert manifest["campaign_id"] == "ciro_ii"

    # Helper script smoke checks
    assert "#load-if-defined DIFFICULTY-EASY" in generate_medes_per_script("ciro_01_anshan")
    assert "sn-maximum-attack-group-size 0" in generate_immobile_tribe_per("ciro_01_anshan", "P5")


def _minimal_valid_ir_dict() -> dict:
    return {
        "scenario_id": "test_valid_01",
        "width": 144,
        "height": 144,
        "build_mode": "release",
        "max_objects": 5000,
        "players": [
            {"slot": 1, "tribe_name": "P1", "civilization": "ACHAEMENIDS-CIV", "human": True, "starting_age": "FEUDAL_AGE"},
            {"slot": 2, "tribe_name": "P2", "civilization": "PERSIANS-CIV", "human": False, "starting_age": "CASTLE_AGE", "ai_file": "medes.per"},
        ],
        "units": [
            {"player": 1, "unit_const": 109, "x": 20.0, "y": 20.0, "tag": "anshan_tc"},
        ],
        "signals": {"SIGNAL-TEST": 1},
        "ai_scripts": {
            "2": {"name": "medes.per", "per_text": "(defconst SIGNAL-TEST 1)\n"},
        },
        "triggers": [
            {
                "name": "T_Signal",
                "enabled": True,
                "looping": False,
                "conditions": [{"kind": "timer", "params": {"timer": 5}}],
                "effects": [{"kind": "ai_script_goal", "params": {"signal_name": "SIGNAL-TEST"}}],
            }
        ],
        "protected_tags": ["anshan_tc"],
    }


def test_validate_ir_negative_cases() -> None:
    # 1. Disallowed condition/effect kind on dataclasses and validate_ir(dict)
    with pytest.raises(ValueError, match="Unsupported condition kind"):
        ConditionSpec(kind="arbitrary_python_eval")
    with pytest.raises(ValueError, match="Unsupported effect kind"):
        EffectSpec(kind="exec_shell")

    bad_cond = _minimal_valid_ir_dict()
    bad_cond["triggers"][0]["conditions"] = [{"kind": "bogus_cond", "params": {}}]
    with pytest.raises(ValueError, match="disallowed condition kind"):
        validate_ir(bad_cond)

    bad_eff = _minimal_valid_ir_dict()
    bad_eff["triggers"][0]["effects"] = [{"kind": "bogus_eff", "params": {}}]
    with pytest.raises(ValueError, match="disallowed effect kind"):
        validate_ir(bad_eff)

    # 2. Invalid scenario_id
    bad_sid = _minimal_valid_ir_dict()
    bad_sid["scenario_id"] = "Invalid-Scenario!"
    with pytest.raises(ValueError, match="scenario_id"):
        validate_ir(bad_sid)

    # 3. ai_file path traversal
    for bad_ai in ("../medes.per", "subdir/medes.per", r"subdir\medes.per"):
        bad_p = _minimal_valid_ir_dict()
        bad_p["players"][1]["ai_file"] = bad_ai
        with pytest.raises(ValueError, match="path traversal"):
            validate_ir(bad_p)

        bad_ais = _minimal_valid_ir_dict()
        bad_ais["ai_scripts"]["2"]["name"] = bad_ai
        with pytest.raises(ValueError, match="path traversal"):
            validate_ir(bad_ais)

    # 4. Missing signal_name in ai_script_goal
    bad_sig = _minimal_valid_ir_dict()
    bad_sig["triggers"][0]["effects"] = [
        {"kind": "ai_script_goal", "params": {"signal_name": "UNDECLARED-SIG"}}
    ]
    with pytest.raises(ValueError, match="undeclared signal_name"):
        validate_ir(bad_sig)

    bad_sig_empty = _minimal_valid_ir_dict()
    bad_sig_empty["triggers"][0]["effects"] = [{"kind": "ai_script_goal", "params": {}}]
    with pytest.raises(ValueError, match="signal_name"):
        validate_ir(bad_sig_empty)

    # 5. Duplicate unit tag
    bad_tag = _minimal_valid_ir_dict()
    bad_tag["units"].append({"player": 2, "unit_const": 82, "x": 40.0, "y": 40.0, "tag": "anshan_tc"})
    with pytest.raises(ValueError, match="Duplicate unit tag"):
        validate_ir(bad_tag)

    # Baseline valid IR passes cleanly
    ir_obj = ScenarioIR(
        scenario_id="valid_obj",
        width=144,
        height=144,
        players=[PlayerSpec(slot=1, tribe_name="P1", civilization="ACHAEMENIDS-CIV", human=True)],
        units=[UnitPlacement(player=1, unit_const=109, x=20.0, y=20.0, tag="tc1")],
        signals={"SIG-A": 1},
        triggers=[
            TriggerSpec(
                name="TrigA",
                conditions=[ConditionSpec("timer", {"timer": 1})],
                effects=[EffectSpec("ai_script_goal", {"signal_name": "SIG-A"})],
            )
        ],
    )
    validate_ir(deepcopy(ir_obj))
