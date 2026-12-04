"""Phase 2 tests: contractual spatial mask, BFS reachability diff, and transactional repair."""

from __future__ import annotations

import hashlib
import io
import warnings
from contextlib import redirect_stdout
from pathlib import Path

from aoe2_factory.parser_isolation import run_isolated_audit
from aoe2_factory.repair import (
    apply_repair_patch,
    build_contractual_mask,
    verify_bfs_reachability_diff,
)


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _create_broken_synthetic_scenario(path: Path) -> None:
    warnings.filterwarnings("ignore", category=SyntaxWarning)
    from AoE2ScenarioParser.datasets.players import PlayerId
    from AoE2ScenarioParser.datasets.units import UnitInfo
    from AoE2ScenarioParser.scenarios.aoe2_de_scenario import AoE2DEScenario

    buf = io.StringIO()
    with redirect_stdout(buf):
        scen = AoE2DEScenario.from_default()
        scen.player_manager.players[1].lock_civ = False
        scen.unit_manager.add_unit(player=PlayerId.ONE, unit_const=UnitInfo.MILITIA.ID, x=10.5, y=10.5)
        scen.unit_manager.add_unit(player=PlayerId.TWO, unit_const=UnitInfo.ARCHER.ID, x=20.5, y=20.5)

        t0 = scen.trigger_manager.add_trigger(name="DEFEAT", enabled=True, looping=False)
        t0.new_condition.objects_in_area(area_x1=8, area_y1=8, area_x2=12, area_y2=12, source_player=1, quantity=1)
        t0.new_effect.declare_victory(source_player=1)

        t1 = scen.trigger_manager.add_trigger(name="NegativeSpeed", enabled=True, looping=False)
        t1.new_effect.change_object_speed(source_player=1, quantity=-3)

        t2 = scen.trigger_manager.add_trigger(name="LoopNoTimer", enabled=True, looping=True)
        t2.new_effect.change_object_hp(source_player=1, quantity=10)

        t3 = scen.trigger_manager.add_trigger(name="Victory", enabled=True, looping=False)
        t3.new_condition.timer(timer=600)
        t3.new_effect.declare_victory(source_player=1)

        scen.write_to_file(str(path))


def test_contractual_mask_and_bfs_reachability() -> None:
    audit = {
        "map_size": [20, 20],
        "triggers": [
            {"conditions": [{"area": [5, 5, 6, 6]}]},
        ],
    }
    mask = build_contractual_mask(audit, margin=1, extra_points=[(15, 15)])
    assert (5, 5) in mask["protected"]
    assert (4, 4) in mask["protected"]
    assert (15, 15) in mask["protected"]
    assert (14, 14) in mask["protected"]
    assert (0, 0) not in mask["protected"]

    before = [[True] * 5 for _ in range(5)]
    after_ok = [[True] * 5 for _ in range(5)]
    after_ok[2][2] = False
    res_ok = verify_bfs_reachability_diff(before, after_ok, [(0, 0), (4, 4)])
    assert res_ok["ok"] is True

    after_blocked = [[True] * 5 for _ in range(5)]
    for x in range(5):
        after_blocked[2][x] = False
    res_bad = verify_bfs_reachability_diff(before, after_blocked, [(0, 0), (4, 4)])
    assert res_bad["ok"] is False
    assert len(res_bad["broken_pairs"]) == 1


def test_transactional_repair_end_to_end(tmp_path: Path) -> None:
    src = tmp_path / "broken.aoe2scenario"
    dst = tmp_path / "repaired.aoe2scenario"
    _create_broken_synthetic_scenario(src)

    patch_spec = {
        "schema_version": "0.2",
        "scenario_id": "synthetic_broken",
        "base_sha256": _sha256(src),
        "source_version": {"scenario_version": "1.53", "trigger_version": 5.0},
        "strategy": "surgical",
        "operations": [
            {
                "op_id": "fix_l4_01",
                "kind": "neutralize_trigger",
                "target": {"trigger_idx": 0},
                "expected_before": {"enabled": True, "name": "DEFEAT"},
                "desired_after": {"clear_effects": True},
            },
            {
                "op_id": "fix_l4_02",
                "kind": "patch_trigger_field",
                "target": {"trigger_idx": 1, "effect_idx": 0},
                "expected_before": {"quantity": -3},
                "desired_after": {"quantity": 1},
            },
            {
                "op_id": "fix_l4_03",
                "kind": "patch_trigger_field",
                "target": {"trigger_idx": 2},
                "expected_before": {"looping": True},
                "desired_after": {"looping": False},
            },
            {
                "op_id": "fix_l4_06",
                "kind": "inject_difficulty_matrix",
                "target": {"player_id": 2},
                "expected_before": {"difficulty_triggers": 0},
                "desired_after": {
                    "matrix": {
                        "STANDARD": {"bonus_food": 0},
                        "MODERATE": {"bonus_food": 150},
                        "HARD": {"bonus_food": 300},
                    }
                },
            },
            {
                "op_id": "fix_l4_09",
                "kind": "patch_player_field",
                "target": {"player_id": 1},
                "expected_before": {"lock_civ": False},
                "desired_after": {"lock_civ": True},
            },
            {
                "op_id": "polish_layer",
                "kind": "polish_layer_outside_mask",
                "target": {"from_terrain": 0},
                "expected_before": {},
                "desired_after": {"layer": 1},
            },
        ],
    }

    res = apply_repair_patch(src, dst, patch_spec, enforce_rt01=True)
    assert res["status"] == "applied", res
    assert res["identity_preserved"] is True
    assert res["introduced_regressions"] == []
    for gate in ("L4-01", "L4-02", "L4-03", "L4-06"):
        assert gate in res["fixed_gates"], (gate, res["fixed_gates"])

    after_audit = run_isolated_audit(dst)
    assert after_audit["players"][1]["lock_civ"] is True
    t0 = after_audit["triggers"][0]
    assert t0["enabled"] is False
    assert t0["name"].startswith("[DEPRECATED] ")
    assert t0["effects"] == []


def test_repair_rejects_hash_and_expected_before_mismatch(tmp_path: Path) -> None:
    src = tmp_path / "broken.aoe2scenario"
    dst = tmp_path / "out.aoe2scenario"
    _create_broken_synthetic_scenario(src)

    bad_hash_spec = {
        "schema_version": "0.2",
        "scenario_id": "synthetic_broken",
        "base_sha256": "0" * 64,
        "source_version": {"scenario_version": "1.53", "trigger_version": 5.0},
        "strategy": "surgical",
        "operations": [
            {
                "op_id": "noop",
                "kind": "patch_player_field",
                "target": {"player_id": 1},
                "expected_before": {},
                "desired_after": {"lock_civ": True},
            }
        ],
    }
    res_hash = apply_repair_patch(src, dst, bad_hash_spec, enforce_rt01=False)
    assert res_hash["status"] == "rejected_hash_mismatch"
    assert not dst.exists()

    bad_precond_spec = {
        "schema_version": "0.2",
        "scenario_id": "synthetic_broken",
        "base_sha256": _sha256(src),
        "source_version": {"scenario_version": "1.53", "trigger_version": 5.0},
        "strategy": "surgical",
        "operations": [
            {
                "op_id": "bad_op",
                "kind": "patch_trigger_field",
                "target": {"trigger_idx": 1, "effect_idx": 0},
                "expected_before": {"quantity": 999},
                "desired_after": {"quantity": 1},
            }
        ],
    }
    res_pre = apply_repair_patch(src, dst, bad_precond_spec, enforce_rt01=False)
    assert res_pre["status"] == "rejected_worker_error"
    assert "Precondition failed" in res_pre["error"]
