"""Comprehensive v0.3 unit and negative-regression tests for static_gates.py."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np

from aoe2_factory.verifier import (
    DIFFICULTY_PER_SYMBOLS,
    GateStatus,
    verify_scenario_audit,
)


def _build_per_from_matrix(matrix: dict[str, dict[str, int]], *, include_signal: bool = True) -> str:
    lines = ["; medes.per test"]
    if include_signal:
        lines.append("(defconst SIGNAL-ZAGROS-BREACHED 1)")
    for key, sym in DIFFICULTY_PER_SYMBOLS.items():
        cfg = matrix[key]
        lines.extend([
            f"#load-if-defined {sym}",
            f"(defconst AI-POP-CAP {cfg['ai_pop_cap']})",
            "(defrule",
            f"    (game-time > {cfg['first_attack_sec']})",
            "=>",
            # Contract: sn-maximum-attack-group-size = max(6, round(16 * wave_size_scale))
            f"    (set-strategic-number sn-maximum-attack-group-size {max(6, round(16 * float(cfg['wave_size_scale'])))})",
            "    (attack-now)",
            "    (disable-self)",
            ")",
            "#end-if",
        ])
    lines.extend([
        "(defrule",
        "    (population < AI-POP-CAP)",
        "    (can-train villager)",
        "=>",
        "    (train villager)",
        ")",
    ])
    if include_signal:
        lines.extend([
            "(defrule",
            "    (event-detected trigger SIGNAL-ZAGROS-BREACHED)",
            "=>",
            "    (attack-now)",
            "    (disable-self)",
            ")",
        ])
    return "\n".join(lines) + "\n"


def _make_v03_fixture(tmp_path: Path) -> tuple[dict[str, Any], Path, dict[str, Any], dict[str, Any]]:
    w, h = 40, 40
    terrain_id = np.zeros((h, w), dtype=np.int16)
    elevation = np.zeros((h, w), dtype=np.uint8)
    layer = np.full((h, w), -1, dtype=np.int16)

    npz_path = tmp_path / "reopened.npz"
    np.savez_compressed(npz_path, terrain_id=terrain_id, elevation=elevation, layer=layer)

    units_detail: list[dict[str, Any]] = [
        # P1 Town Center (4x4) at (10.0, 20.0) -> x in 8..11, y in 18..21
        {"player": 1, "unit_const": 109, "x": 10.0, "y": 20.0, "reference_id": 1},
        # P1 Hero mobile unit on free land inside ring
        {"player": 1, "unit_const": 2347, "x": 12.5, "y": 20.5, "reference_id": 2},
        # P2 Castle (4x4) at (29.0, 8.0) -> x in 27..30, y in 6..9
        {"player": 2, "unit_const": 82, "x": 29.0, "y": 8.0, "reference_id": 3},
        # P3 House (2x2) at (29.0, 20.0) -> x in 28..29, y in 19..20
        {"player": 3, "unit_const": 70, "x": 29.0, "y": 20.0, "reference_id": 4},
        # P1 East gate N_S (1x4) at (14.5, 20.0) -> (14, 18..21)
        {"player": 1, "unit_const": 667, "x": 14.5, "y": 20.0, "reference_id": 5},
    ]
    # P1 8-closed stone wall ring on x in 5..14, y in 15..24 excluding gate tiles (14, 18..21)
    gate_tiles = {(14, 18), (14, 19), (14, 20), (14, 21)}
    ref = 100
    for y in range(15, 25):
        for x in range(5, 15):
            if x in (5, 14) or y in (15, 24):
                if (x, y) in gate_tiles:
                    continue
                units_detail.append({"player": 1, "unit_const": 117, "x": x + 0.5, "y": y + 0.5, "reference_id": ref})
                ref += 1

    expanded_matrix = {
        "EASIEST": {"first_attack_sec": 540, "wave_size_scale": 0.6, "ai_pop_cap": 80},
        "STANDARD": {"first_attack_sec": 480, "wave_size_scale": 0.75, "ai_pop_cap": 100},
        "MODERATE": {"first_attack_sec": 360, "wave_size_scale": 1.0, "ai_pop_cap": 130},
        "HARD": {"first_attack_sec": 270, "wave_size_scale": 1.35, "ai_pop_cap": 175},
        "HARDEST": {"first_attack_sec": 210, "wave_size_scale": 1.55, "ai_pop_cap": 175},
        "EXTREME": {"first_attack_sec": 180, "wave_size_scale": 1.75, "ai_pop_cap": 175},
    }
    medes_per = _build_per_from_matrix(expanded_matrix)
    immobile_per = "(defrule (true) => (disable-self))\n"

    map_spec: dict[str, Any] = {
        "schema_version": "0.3",
        "scenario_id": "ciro_01_anshan",
        "reference_size": 240,
        "scale_policy": {
            "relative": {"fbm_floor_scale": 6.0},
            "absolute": {"road_width_tiles": 2, "gate_width_tiles": 4, "shore_lock_tiles": 2, "urban_clearance_tiles": 2},
            "clamped": {"corridor_width": {"base": 9, "min": 7, "max": 11}},
        },
        "pads": [
            {"pad_id": "pad_p1", "player_slot": 1, "x": 10 / 39.0, "y": 20 / 39.0, "width_tiles": 10, "height_tiles": 10, "fortified": True},
            {"pad_id": "pad_p2", "player_slot": 2, "x": 29 / 39.0, "y": 8 / 39.0, "width_tiles": 8, "height_tiles": 8, "fortified": False},
            {"pad_id": "pad_p3", "player_slot": 3, "x": 29 / 39.0, "y": 20 / 39.0, "width_tiles": 10, "height_tiles": 10, "fortified": False},
        ],
        "corridors": [
            {
                "corridor_id": "corr_p1_p3",
                "from_pad": "pad_p1",
                "to_pad": "pad_p3",
                "waypoints": [[10 / 39.0, 20 / 39.0], [20 / 39.0, 20 / 39.0], [29 / 39.0, 20 / 39.0]],
                "width_tiles": 7,
                "passable_for": [1],
            }
        ],
        "barriers": [],
        "ruins_whitelist": [2350],
    }

    campaign_manifest: dict[str, Any] = {
        "schema_version": "0.3",
        "campaign_id": "ciro_ii",
        "title": "Ciro II",
        "target_format": {"scenario_version": "1.59", "trigger_version": 5.0},
        "scenarios": [
            {
                "scenario_id": "ciro_01_anshan",
                "order": 1,
                "title": "O Leão de Anshan",
                "map_size": 40,  # synthetic 40x40 fixture: declared size must match the reopened binary
                "biome_profile": "montanha_passo",
                "mission_card": {"hook": "h", "core_mechanic": "m", "tension_curve": "t", "failure_condition": "f", "narrative_reward": "r"},
                "beat_graph": {
                    "beats": [
                        {"beat_id": "b01_harpago_defection", "role": "optional", "runtime": "per", "next_beats": [], "signals": ["SIGNAL-ZAGROS-BREACHED"]},
                    ]
                },
                "difficulty_matrix": {
                    "STANDARD": expanded_matrix["STANDARD"],
                    "MODERATE": expanded_matrix["MODERATE"],
                    "HARD": expanded_matrix["HARD"],
                },
                "object_budget": {"max_total_objects": 11000},
                "players": [
                    {"slot": 1, "name": "Ciro II (Pérsis)", "civilization": "ACHAEMENIDS-CIV", "role": "human", "diplomacy_with_p1": "ally"},
                    {"slot": 2, "name": "Astíages (Média)", "civilization": "PERSIANS-CIV", "role": "primary_enemy", "diplomacy_with_p1": "enemy", "ai_file": "medes.per"},
                    {"slot": 3, "name": "Hárpago (Nobreza Meda)", "civilization": "ACHAEMENIDS-CIV", "role": "ally", "diplomacy_with_p1": "neutral", "ai_file": "immobile_tribe.per"},
                ],
            }
        ],
    }

    audit: dict[str, Any] = {
        "source": "ciro_01_anshan.aoe2scenario",
        "map_size": [w, h],
        "players": [
            {
                "id": 1, "active": True, "human": True,
                "tribe_name": "Ciro II (Pérsis)", "civilization": "ACHAEMENIDS-CIV", "architecture_set": "ACHAEMENIDS-CIV",
                "starting_age": 3, "lock_civ": True, "population_cap": 150,
                "diplomacy": [0, 3, 1, 1, 1, 1, 1, 1],
            },
            {
                "id": 2, "active": True, "human": False,
                "tribe_name": "Astíages (Média)", "civilization": "PERSIAN-CIV", "architecture_set": "PERSIAN-CIV",
                "starting_age": 4, "lock_civ": True, "population_cap": 175,
                "diplomacy": [3, 0, 0, 1, 1, 1, 1, 1],
            },
            {
                "id": 3, "active": True, "human": False,
                "tribe_name": "Hárpago (Nobreza Meda)", "civilization": "ACHAEMENIDS-CIV", "architecture_set": "ACHAEMENIDS-CIV",
                "starting_age": 3, "lock_civ": True, "population_cap": 100,
                "diplomacy": [1, 0, 0, 1, 1, 1, 1, 1],
            },
        ],
        "ai_names": ["", "medes.per", "immobile_tribe.per", "", "", "", "", ""],
        "player_ai_files": ["", medes_per, immobile_per, "", "", "", "", ""],
        "embedded_ai_count": 2,
        "units": {"total_count": len(units_detail), "terrestrial_on_water": []},
        "units_detail": units_detail,
        "triggers": [
            {
                "idx": 0, "trigger_id": 0, "name": "Difficulty Hard", "enabled": True, "looping": False,
                "conditions": [{"name": "DIFFICULTY_LEVEL", "difficulty_level": 1}],
                "effects": [{"name": "DECLARE_VICTORY", "source_player": 1, "trigger_id": -1}],
            },
            {
                "idx": 1, "trigger_id": 1, "name": "TC Guard", "enabled": True, "looping": False,
                "conditions": [{"name": "DESTROY_OBJECT", "unit_object": 1}],
                "effects": [{"name": "DECLARE_VICTORY", "source_player": 2, "trigger_id": -1}],
            },
            {
                "idx": 2, "trigger_id": 2, "name": "03_Desercao_Harpago", "enabled": True, "looping": False,
                "conditions": [{"name": "TIMER", "timer": 10}],
                "effects": [
                    {"name": "CHANGE_DIPLOMACY", "type": 1, "source_player": 3, "target_player": 1, "diplomacy": 0, "mutual_diplomacy": False},
                    {"name": "CHANGE_DIPLOMACY", "type": 1, "source_player": 1, "target_player": 3, "diplomacy": 0, "mutual_diplomacy": False},
                    {"name": "CHANGE_DIPLOMACY", "type": 1, "source_player": 3, "target_player": 2, "diplomacy": 3, "mutual_diplomacy": False},
                    {"name": "CHANGE_DIPLOMACY", "type": 1, "source_player": 2, "target_player": 3, "diplomacy": 3, "mutual_diplomacy": False},
                    {"name": "AI_SCRIPT_GOAL", "type": 10, "ai_script_goal": 1},
                ],
            },
            {
                "idx": 3, "trigger_id": 3, "name": "XS SCRIPT", "enabled": False, "looping": False,
                "conditions": [],
                "effects": [{"name": "SCRIPT_CALL", "type": 55, "script_call": None}],
            },
        ],
        "messages": {"instructions": "<BLUE>Take Ecbatana<default>", "hints": "", "history": ""},
        "xs_script": "",
    }
    return audit, npz_path, map_spec, campaign_manifest


def test_greenfield_strict_baseline_passes_all_gates(tmp_path: Path) -> None:
    audit, npz_path, map_spec, manifest = _make_v03_fixture(tmp_path)
    report = verify_scenario_audit(
        audit,
        build_mode="release",
        audit_scope="greenfield_strict",
        protected_unit_ids={1},
        npz_path=npz_path,
        map_spec=map_spec,
        campaign_manifest=manifest,
    )
    assert report.failed_hard_gates() == [], report.failed_hard_gates()
    assert report.is_release_eligible() is True


def test_greenfield_strict_missing_evidence_returns_cobertura_indisponivel(tmp_path: Path) -> None:
    audit, npz_path, map_spec, manifest = _make_v03_fixture(tmp_path)

    # Missing npz
    rep_no_npz = verify_scenario_audit(
        audit, audit_scope="greenfield_strict", map_spec=map_spec, campaign_manifest=manifest
    )
    assert rep_no_npz.is_release_eligible() is False
    gm = rep_no_npz.gate_map()
    for gid in ("L3-H1", "L3-H2", "L3-H_LAYER", "L3-H_OVERLAP", "L3-H3"):
        assert gm[gid].status == GateStatus.COBERTURA_INDISPONIVEL

    # Missing map_spec
    rep_no_spec = verify_scenario_audit(
        audit, audit_scope="greenfield_strict", npz_path=npz_path, campaign_manifest=manifest
    )
    assert rep_no_spec.is_release_eligible() is False
    gm_spec = rep_no_spec.gate_map()
    for gid in ("L3-H3", "L3-H_BLOCKER", "L3-H_RUINS"):
        assert gm_spec[gid].status == GateStatus.COBERTURA_INDISPONIVEL

    # Missing campaign_manifest
    rep_no_man = verify_scenario_audit(
        audit, audit_scope="greenfield_strict", npz_path=npz_path, map_spec=map_spec
    )
    assert rep_no_man.is_release_eligible() is False
    gm_man = rep_no_man.gate_map()
    for gid in ("L4-10", "L4-SIGNAL", "L4-DIPLOMACY", "L4-MANIFEST_PARITY"):
        assert gm_man[gid].status == GateStatus.COBERTURA_INDISPONIVEL


def test_l3_h1_h2_and_layer_gates(tmp_path: Path) -> None:
    audit, npz_path, map_spec, manifest = _make_v03_fixture(tmp_path)

    # Valid layers 0 (GRASS_1) and 3 (DIRT_3) must pass
    with np.load(npz_path, allow_pickle=False) as d:
        t = d["terrain_id"].copy()
        e = d["elevation"].copy()
        lay = d["layer"].copy()
    lay[0, 0] = 0
    lay[0, 1] = 3
    np.savez_compressed(npz_path, terrain_id=t, elevation=e, layer=lay)
    rep_ok = verify_scenario_audit(
        audit, audit_scope="greenfield_strict", npz_path=npz_path, map_spec=map_spec, campaign_manifest=manifest
    )
    assert rep_ok.gate_map()["L3-H_LAYER"].status == GateStatus.PASS

    # Break L3-H1 (elev 17), L3-H2 (water-land step), and L3-H_LAYER (999)
    e[2, 2] = 17
    t[35, 35] = 1  # WATER_SHALLOW
    e[35, 35] = 0
    e[35, 36] = 2  # step of 2 at water-land contact
    lay[1, 1] = 999
    np.savez_compressed(npz_path, terrain_id=t, elevation=e, layer=lay)
    rep_bad = verify_scenario_audit(
        audit, audit_scope="greenfield_strict", npz_path=npz_path, map_spec=map_spec, campaign_manifest=manifest
    )
    gm = rep_bad.gate_map()
    assert gm["L3-H1"].status == GateStatus.VIOLACAO_DEMONSTRADA
    assert gm["L3-H2"].status == GateStatus.VIOLACAO_DEMONSTRADA
    assert gm["L3-H_LAYER"].status == GateStatus.VIOLACAO_DEMONSTRADA


def test_l3_h_overlap_rules(tmp_path: Path) -> None:
    # 1. NON_COLLIDING decor + FARM + FISH on water pass
    audit, npz_path, map_spec, manifest = _make_v03_fixture(tmp_path)
    with np.load(npz_path, allow_pickle=False) as d:
        t, e, lay = d["terrain_id"].copy(), d["elevation"].copy(), d["layer"].copy()
    t[2:5, 2:5] = 22  # WATER_DEEP
    np.savez_compressed(npz_path, terrain_id=t, elevation=e, layer=lay)
    audit["units_detail"].extend([
        {"player": 0, "unit_const": 332, "x": 12.5, "y": 20.5, "reference_id": 500},  # FLOWERS_1 under hero
        {"player": 1, "unit_const": 50, "x": 12.5, "y": 21.5, "reference_id": 501},   # FARM
        {"player": 0, "unit_const": 53, "x": 3.5, "y": 3.5, "reference_id": 502},     # FISH_PERCH on water
    ])
    rep_ok = verify_scenario_audit(
        audit, audit_scope="greenfield_strict", npz_path=npz_path, map_spec=map_spec, campaign_manifest=manifest
    )
    assert rep_ok.gate_map()["L3-H_OVERLAP"].status == GateStatus.PASS

    # 2. Building overlap fails
    a_bld, npz_p, ms, cm = _make_v03_fixture(tmp_path)
    a_bld["units_detail"].append({"player": 1, "unit_const": 70, "x": 10.0, "y": 20.0, "reference_id": 900})
    assert verify_scenario_audit(
        a_bld, audit_scope="greenfield_strict", npz_path=npz_p, map_spec=ms, campaign_manifest=cm
    ).gate_map()["L3-H_OVERLAP"].status == GateStatus.VIOLACAO_DEMONSTRADA

    # 3. WALL + GATE same-tile stacking fails
    a_wg, npz_p, ms, cm = _make_v03_fixture(tmp_path)
    a_wg["units_detail"].append({"player": 1, "unit_const": 117, "x": 14.5, "y": 19.5, "reference_id": 901})
    assert verify_scenario_audit(
        a_wg, audit_scope="greenfield_strict", npz_path=npz_p, map_spec=ms, campaign_manifest=cm
    ).gate_map()["L3-H_OVERLAP"].status == GateStatus.VIOLACAO_DEMONSTRADA

    # 4. Mobile unit on wall fails
    a_mw, npz_p, ms, cm = _make_v03_fixture(tmp_path)
    a_mw["units_detail"].append({"player": 1, "unit_const": 74, "x": 5.5, "y": 15.5, "reference_id": 902})
    assert verify_scenario_audit(
        a_mw, audit_scope="greenfield_strict", npz_path=npz_p, map_spec=ms, campaign_manifest=cm
    ).gate_map()["L3-H_OVERLAP"].status == GateStatus.VIOLACAO_DEMONSTRADA

    # 5. Mobile unit on water fails
    step5_dir = tmp_path / "step5"
    step5_dir.mkdir(parents=True, exist_ok=True)
    a_mwat, npz_wat, ms, cm = _make_v03_fixture(step5_dir)
    with np.load(npz_wat, allow_pickle=False) as d:
        tw, ew, layw = d["terrain_id"].copy(), d["elevation"].copy(), d["layer"].copy()
    tw[2:5, 2:5] = 22  # WATER_DEEP
    np.savez_compressed(npz_wat, terrain_id=tw, elevation=ew, layer=layw)
    a_mwat["units_detail"].append({"player": 1, "unit_const": 74, "x": 3.5, "y": 3.5, "reference_id": 903})
    assert verify_scenario_audit(
        a_mwat, audit_scope="greenfield_strict", npz_path=npz_wat, map_spec=ms, campaign_manifest=cm
    ).gate_map()["L3-H_OVERLAP"].status == GateStatus.VIOLACAO_DEMONSTRADA


def test_l3_h3_corner_rule_thin_forest_fortified_and_relic(tmp_path: Path) -> None:
    # 1. RELIC walkable on corridor passes
    audit, npz_path, map_spec, manifest = _make_v03_fixture(tmp_path)
    audit["units_detail"].append({"player": 0, "unit_const": 285, "x": 20.5, "y": 20.5, "reference_id": 700})
    assert verify_scenario_audit(
        audit, audit_scope="greenfield_strict", npz_path=npz_path, map_spec=map_spec, campaign_manifest=manifest
    ).gate_map()["L3-H3"].status == GateStatus.PASS

    # 2. Corner-rule blocks diagonal slip through an 8-closed wall (chamfered corner or wall crossing corridor)
    # Build an 8-closed diagonal wall across corridor at x=20: (20, y) and (21, y-1) -> NO orthogonal passage
    a_diag, npz_p, ms, cm = _make_v03_fixture(tmp_path)
    rid = 800
    for y in range(0, 40):
        a_diag["units_detail"].append({"player": 0, "unit_const": 264, "x": 20.5, "y": y + 0.5, "reference_id": rid})
        rid += 1
    # Replace one tile at y=20 with a diagonal shift? No, leave gap at (20, 20) only? Wait:
    # A staircase wall: remove (20, 20) ONLY if (19, 20) and (20, 21) are open -> no, to test diagonal corner block:
    # Close y=0..39 at x=20 except leave (20, 20) open? No, if (20, 20) is open you walk straight through!
    # Diagonal slip test: block (20, 0..19) and block (21, 20..39) -> (20, 19) is blocked and (21, 20) is blocked!
    # Can you go from (20, 20) to (21, 19) diagonally? Corner rule says NO because (20, 19) and (21, 20) are blocked!
    a_stair, npz_p2, ms2, cm2 = _make_v03_fixture(tmp_path)
    rid = 850
    for y in range(0, 20):
        a_stair["units_detail"].append({"player": 0, "unit_const": 264, "x": 20.5, "y": y + 0.5, "reference_id": rid})
        rid += 1
    for y in range(20, 40):
        a_stair["units_detail"].append({"player": 0, "unit_const": 264, "x": 21.5, "y": y + 0.5, "reference_id": rid})
        rid += 1
    rep_stair = verify_scenario_audit(
        a_stair, audit_scope="greenfield_strict", npz_path=npz_p2, map_spec=ms2, campaign_manifest=cm2
    )
    assert rep_stair.gate_map()["L3-H3"].status == GateStatus.VIOLACAO_DEMONSTRADA

    # 3. Fortified ring breach (remove one wall tile -> leaks outside -> fails)
    a_breach, npz_p3, ms3, cm3 = _make_v03_fixture(tmp_path)
    a_breach["units_detail"] = [
        u for u in a_breach["units_detail"]
        if not (u["unit_const"] == 117 and int(u["x"]) == 5 and int(u["y"]) == 20)
    ]
    assert verify_scenario_audit(
        a_breach, audit_scope="greenfield_strict", npz_path=npz_p3, map_spec=ms3, campaign_manifest=cm3
    ).gate_map()["L3-H3"].status == GateStatus.VIOLACAO_DEMONSTRADA

    # 4. thin_forest_proxy: barrier plugged with only 2 trees (<3) is unsealed -> fails; >=3 trees -> passes
    a_bar, npz_p4, ms4, cm4 = _make_v03_fixture(tmp_path)
    ms4["barriers"] = [
        {
            "barrier_id": "south_ridge",
            "kind": "forest_wall",
            "waypoints": [[0.0, 32 / 39.0], [1.0, 32 / 39.0]],
            "width_tiles": 4.0,
        }
    ]
    # Place dense cliffs along all of y=32, leaving a gap at x=20 plugged by only 2 trees
    rid = 1200
    for x in range(0, 40):
        if x == 20:
            a_bar["units_detail"].append({"player": 0, "unit_const": 349, "x": 20.5, "y": 32.5, "reference_id": rid})
            rid += 1
            a_bar["units_detail"].append({"player": 0, "unit_const": 349, "x": 20.5, "y": 31.5, "reference_id": rid})
            rid += 1
        else:
            a_bar["units_detail"].append({"player": 0, "unit_const": 264, "x": x + 0.5, "y": 32.5, "reference_id": rid})
            rid += 1
    assert verify_scenario_audit(
        a_bar, audit_scope="greenfield_strict", npz_path=npz_p4, map_spec=ms4, campaign_manifest=cm4
    ).gate_map()["L3-H3"].status == GateStatus.VIOLACAO_DEMONSTRADA

    # Adding a 3rd connected tree seals the thin_forest_proxy check -> passes!
    a_bar["units_detail"].append({"player": 0, "unit_const": 349, "x": 20.5, "y": 33.5, "reference_id": 1299})
    assert verify_scenario_audit(
        a_bar, audit_scope="greenfield_strict", npz_path=npz_p4, map_spec=ms4, campaign_manifest=cm4
    ).gate_map()["L3-H3"].status == GateStatus.PASS


def test_l3_h_blocker_and_l3_h_ruins(tmp_path: Path) -> None:
    # Stray blocker fails; cliff-adjacent blocker passes
    audit, npz_path, map_spec, manifest = _make_v03_fixture(tmp_path)
    audit["units_detail"].append({"player": 0, "unit_const": 1776, "x": 35.5, "y": 35.5, "reference_id": 2000})
    assert verify_scenario_audit(
        audit, audit_scope="greenfield_strict", npz_path=npz_path, map_spec=map_spec, campaign_manifest=manifest
    ).gate_map()["L3-H_BLOCKER"].status == GateStatus.VIOLACAO_DEMONSTRADA

    audit["units_detail"].append({"player": 0, "unit_const": 264, "x": 34.5, "y": 35.5, "reference_id": 2001})
    assert verify_scenario_audit(
        audit, audit_scope="greenfield_strict", npz_path=npz_path, map_spec=map_spec, campaign_manifest=manifest
    ).gate_map()["L3-H_BLOCKER"].status == GateStatus.PASS

    # L3-H_RUINS: 1566 rejected when whitelist is [2350]; 2350 accepted
    a_ruin, npz_p, ms, cm = _make_v03_fixture(tmp_path)
    a_ruin["units_detail"].append({"player": 0, "unit_const": 2350, "x": 22.0, "y": 30.0, "reference_id": 2100})
    assert verify_scenario_audit(
        a_ruin, audit_scope="greenfield_strict", npz_path=npz_p, map_spec=ms, campaign_manifest=cm
    ).gate_map()["L3-H_RUINS"].status == GateStatus.PASS

    a_ruin["units_detail"].append({"player": 0, "unit_const": 1566, "x": 32.5, "y": 32.5, "reference_id": 2101})
    assert verify_scenario_audit(
        a_ruin, audit_scope="greenfield_strict", npz_path=npz_p, map_spec=ms, campaign_manifest=cm
    ).gate_map()["L3-H_RUINS"].status == GateStatus.VIOLACAO_DEMONSTRADA


def test_l4_04_xs_signature_and_l4_12_tokenization(tmp_path: Path) -> None:
    # Fake XS SCRIPT with condition fails L4-04
    audit, npz_path, map_spec, manifest = _make_v03_fixture(tmp_path)
    audit["triggers"][3]["conditions"] = [{"name": "TIMER", "timer": 5}]
    assert verify_scenario_audit(
        audit, audit_scope="greenfield_strict", npz_path=npz_path, map_spec=map_spec, campaign_manifest=manifest
    ).gate_map()["L4-04"].status == GateStatus.VIOLACAO_DEMONSTRADA

    # Duplicate XS SCRIPT trigger fails L4-04
    audit2, npz_p, ms, cm = _make_v03_fixture(tmp_path)
    audit2["triggers"].append({
        "idx": 4, "trigger_id": 4, "name": "XS SCRIPT", "enabled": False, "looping": False,
        "conditions": [], "effects": [{"name": "SCRIPT_CALL", "type": 55, "script_call": None}],
    })
    assert verify_scenario_audit(
        audit2, audit_scope="greenfield_strict", npz_path=npz_p, map_spec=ms, campaign_manifest=cm
    ).gate_map()["L4-04"].status == GateStatus.VIOLACAO_DEMONSTRADA

    # L4-12: "xsChatData(); cheattodie()" fails
    audit3, npz_p3, ms3, cm3 = _make_v03_fixture(tmp_path)
    audit3["triggers"][3]["effects"][0]["script_call"] = "xsChatData(); cheattodie()"
    assert verify_scenario_audit(
        audit3, audit_scope="greenfield_strict", npz_path=npz_p3, map_spec=ms3, campaign_manifest=cm3
    ).gate_map()["L4-12"].status == GateStatus.VIOLACAO_DEMONSTRADA


def test_l4_signal_diplomacy_and_manifest_parity(tmp_path: Path) -> None:
    # L4-SIGNAL: unpaired event-detected fails
    a_sig, npz_p, ms, cm = _make_v03_fixture(tmp_path)
    a_sig["triggers"][2]["effects"] = [eff for eff in a_sig["triggers"][2]["effects"] if eff.get("name") != "AI_SCRIPT_GOAL"]
    assert verify_scenario_audit(
        a_sig, audit_scope="greenfield_strict", npz_path=npz_p, map_spec=ms, campaign_manifest=cm
    ).gate_map()["L4-SIGNAL"].status == GateStatus.VIOLACAO_DEMONSTRADA

    # L4-DIPLOMACY: asymmetric P3->P2 without P2->P3 fails
    a_dip, npz_p2, ms2, cm2 = _make_v03_fixture(tmp_path)
    a_dip["triggers"][2]["effects"] = [
        eff for eff in a_dip["triggers"][2]["effects"]
        if not (eff.get("name") == "CHANGE_DIPLOMACY" and eff.get("source_player") == 2 and eff.get("target_player") == 3)
    ]
    assert verify_scenario_audit(
        a_dip, audit_scope="greenfield_strict", npz_path=npz_p2, map_spec=ms2, campaign_manifest=cm2
    ).gate_map()["L4-DIPLOMACY"].status == GateStatus.VIOLACAO_DEMONSTRADA

    # L4-MANIFEST_PARITY: DIFFICULTY-STANDARD in .per, wrong pop_cap, or wrong tribe_name fails
    a_par, npz_p3, ms3, cm3 = _make_v03_fixture(tmp_path)
    a_par["players"][1]["population_cap"] = 130  # expected 175
    a_par["players"][0]["tribe_name"] = "Wrong Name"
    a_par["player_ai_files"][1] = a_par["player_ai_files"][1].replace("DIFFICULTY-EASY", "DIFFICULTY-STANDARD")
    assert verify_scenario_audit(
        a_par, audit_scope="greenfield_strict", npz_path=npz_p3, map_spec=ms3, campaign_manifest=cm3
    ).gate_map()["L4-MANIFEST_PARITY"].status == GateStatus.VIOLACAO_DEMONSTRADA


def test_r2_fixes_l4_11_message_only_and_l3_h3_no_ford_and_npz_mismatch(tmp_path: Path) -> None:
    # 1. L4-11: message-only guard trigger must fail
    (tmp_path / "m1").mkdir(parents=True, exist_ok=True)
    a1, npz1, ms1, cm1 = _make_v03_fixture(tmp_path / "m1")
    a1["triggers"][1]["effects"] = [{"name": "DISPLAY_INSTRUCTIONS", "type": 20, "message": "Only text"}]
    rep1 = verify_scenario_audit(
        a1, audit_scope="greenfield_strict", protected_unit_ids={1}, npz_path=npz1, map_spec=ms1, campaign_manifest=cm1
    )
    assert rep1.gate_map()["L4-11"].status == GateStatus.VIOLACAO_DEMONSTRADA

    # 2. L3-H3: border-to-border river without fords must fail L3-H3 (no detour around edge)
    (tmp_path / "m2").mkdir(parents=True, exist_ok=True)
    a2, npz2, ms2, cm2 = _make_v03_fixture(tmp_path / "m2")
    with np.load(npz2, allow_pickle=False) as d:
        terr = d["terrain_id"].copy()
        elev = d["elevation"].copy()
        lay = d["layer"].copy()
    terr[:, 20] = 1  # WATER_SHALLOW column border-to-border, cutting corr_p1_p3 with no ford
    elev[:, 19:22] = 0
    np.savez_compressed(npz2, terrain_id=terr, elevation=elev, layer=lay)
    rep2 = verify_scenario_audit(
        a2, audit_scope="greenfield_strict", npz_path=npz2, map_spec=ms2, campaign_manifest=cm2
    )
    assert rep2.gate_map()["L3-H3"].status == GateStatus.VIOLACAO_DEMONSTRADA

    # 3. _load_reopened_npz: mismatched map_size returns COBERTURA_INDISPONIVEL
    (tmp_path / "m3").mkdir(parents=True, exist_ok=True)
    a3, npz3, ms3, cm3 = _make_v03_fixture(tmp_path / "m3")
    a3["map_size"] = [144, 144]
    rep3 = verify_scenario_audit(
        a3, audit_scope="greenfield_strict", npz_path=npz3, map_spec=ms3, campaign_manifest=cm3
    )
    assert rep3.gate_map()["L3-H1"].status == GateStatus.COBERTURA_INDISPONIVEL
