"""Phase 1 tests: isolated RT-01 round-trip, Patch Canary, and static verification gates."""

from __future__ import annotations

import io
from contextlib import redirect_stdout
from pathlib import Path

from AoE2ScenarioParser.scenarios.aoe2_de_scenario import AoE2DEScenario

from aoe2_factory.parser_isolation import run_patch_canary, run_roundtrip_gate
from aoe2_factory.verifier import GateStatus, verify_scenario_audit

REPO_ROOT = Path(__file__).resolve().parent.parent


def _clean_audit() -> dict:
    return {
        "source": "synthetic_clean.aoe2scenario",
        "players": [
            {"id": 1, "active": True, "starting_age": 2},
            {"id": 2, "active": True, "starting_age": 3},
        ],
        "ai_names": ["Promi", "Promi"],
        "embedded_ai_count": 0,
        "units": {"total_count": 120, "terrestrial_on_water": []},
        "triggers": [
            {
                "idx": 0,
                "trigger_id": 0,
                "name": "Win on Hard",
                "enabled": True,
                "looping": False,
                "conditions": [
                    {"name": "DIFFICULTY_LEVEL", "difficulty_level": 1},
                    {"name": "VARIABLE_VALUE", "variable": 0},
                ],
                "effects": [
                    {"name": "DECLARE_VICTORY", "source_player": 1, "trigger_id": -1},
                ],
            },
            {
                "idx": 1,
                "trigger_id": 1,
                "name": "Init Var",
                "enabled": True,
                "looping": True,
                "conditions": [{"name": "TIMER", "timer": 10}],
                "effects": [{"name": "CHANGE_VARIABLE", "variable": 0, "trigger_id": -1}],
            },
            {
                "idx": 2,
                "trigger_id": 2,
                "name": "Hero Guard",
                "enabled": True,
                "looping": False,
                "conditions": [{"name": "DESTROY_OBJECT", "unit_object": 999}],
                "effects": [{"name": "DECLARE_VICTORY", "source_player": 2, "trigger_id": -1}],
            },
        ],
        "messages": {"instructions": "<BLUE>Capture Ecbatana<default>", "hints": "", "history": ""},
        "xs_script": "",
    }


def _gate_map(report) -> dict:
    return {f.gate_id: f for f in report.findings}


def test_patch_canary_matches_snapshot() -> None:
    snap = REPO_ROOT / "schemas" / "enum_snapshot_0.9.1.json"
    res = run_patch_canary(snap)
    assert res["canary_pass"] is True, f"Canary drifts: {res['drifts']}"
    assert res["snapshot"]["enums"]["DifficultyLevel"] == {
        "EASIEST": 4,
        "STANDARD": 3,
        "MODERATE": 2,
        "HARD": 1,
        "HARDEST": 0,
        "EXTREME": -1,
    }


def test_roundtrip_gate_rt01_on_default_scenario(tmp_path: Path) -> None:
    sc_path = tmp_path / "synthetic_rt01.aoe2scenario"
    with redirect_stdout(io.StringIO()):
        sc = AoE2DEScenario.from_default()
        sc.write_to_file(str(sc_path))

    res = run_roundtrip_gate(sc_path)
    assert res["rt01_pass"] is True, f"RT-01 diffs found: {res['diffs']}"


def test_static_gates_clean_payload_passes() -> None:
    report = verify_scenario_audit(_clean_audit(), build_mode="release", protected_unit_ids={999})
    assert report.is_release_eligible() is True, f"Unexpected failures: {report.failed_hard_gates()}"


def test_static_gates_catch_kod_and_anshan_regressions() -> None:
    audit = _clean_audit()
    # L4-01: loop without timer
    audit["triggers"][1]["conditions"] = []
    # L4-02: missing difficulty
    audit["triggers"][0]["conditions"] = [{"name": "VARIABLE_VALUE", "variable": 5}]
    # L4-03: inverted victory in defeat trigger
    audit["triggers"].append({
        "idx": 3, "trigger_id": 3, "name": "DEFEAT 1", "enabled": True, "looping": False,
        "conditions": [], "effects": [{"name": "DECLARE_VICTORY", "source_player": 1, "trigger_id": -1}],
    })
    # L4-04: orphan testing trigger
    audit["triggers"].append({
        "idx": 4, "trigger_id": 4, "name": "Kill Kushluk (TESTING REASONS)", "enabled": False, "looping": False,
        "conditions": [], "effects": [],
    })
    # L4-06: speed <= 0
    audit["triggers"][0]["effects"].append({"name": "CHANGE_OBJECT_SPEED", "quantity": -3, "trigger_id": -1})
    # L4-08: wall on water
    audit["units"]["terrestrial_on_water"] = [{"player": 5, "unit_const": 117, "x": 10, "y": 10}]
    # L4-09: starting_age 196608
    audit["players"][0]["starting_age"] = 196608
    # L4-10: ghost AI
    audit["ai_names"] = ["CustomGhostAI", "Promi"]
    # L4-12: cheattodie()
    audit["triggers"][0]["effects"].append({"name": "SCRIPT_CALL", "script_call": "cheattodie()", "trigger_id": -1})
    # G5-03: unclosed tag
    audit["messages"]["instructions"] = "<RED>Broken"

    report = verify_scenario_audit(audit, build_mode="release", protected_unit_ids={999, 1000})
    assert report.is_release_eligible() is False
    gm = _gate_map(report)
    for gid in ("L4-01", "L4-02", "L4-03", "L4-04", "L4-05", "L4-06", "L4-08", "L4-09", "L4-10", "L4-11", "L4-12", "G5-03"):
        assert gm[gid].status == GateStatus.VIOLACAO_DEMONSTRADA, f"Expected {gid} to fail"


def test_l4_09_rejects_invalid_starting_ages_and_allows_unassigned_only_when_configured() -> None:
    for bad_age in (0, 1, 196608):
        audit = _clean_audit()
        audit["players"][0]["starting_age"] = bad_age
        report = verify_scenario_audit(audit, build_mode="release", protected_unit_ids={999})
        gm = _gate_map(report)
        assert gm["L4-09"].status == GateStatus.VIOLACAO_DEMONSTRADA, f"StartingAge={bad_age} must fail L4-09"
        assert report.is_release_eligible() is False

    # -1 fails by default, passes only when allow_unassigned_starting_age=True
    audit_neg1 = _clean_audit()
    audit_neg1["players"][0]["starting_age"] = -1
    rep_default = verify_scenario_audit(audit_neg1, build_mode="release", protected_unit_ids={999})
    assert _gate_map(rep_default)["L4-09"].status == GateStatus.VIOLACAO_DEMONSTRADA

    rep_allowed = verify_scenario_audit(
        audit_neg1,
        build_mode="release",
        protected_unit_ids={999},
        allow_unassigned_starting_age=True,
    )
    assert _gate_map(rep_allowed)["L4-09"].status == GateStatus.PASS


def test_l4_11_rejects_empty_effect_or_unreachable_guard() -> None:
    audit = _clean_audit()
    audit["triggers"][2]["effects"] = []
    report = verify_scenario_audit(audit, build_mode="release", protected_unit_ids={999})
    assert _gate_map(report)["L4-11"].status == GateStatus.VIOLACAO_DEMONSTRADA
    assert report.is_release_eligible() is False

    audit_unreach = _clean_audit()
    audit_unreach["triggers"][2]["enabled"] = False
    report_unreach = verify_scenario_audit(audit_unreach, build_mode="release", protected_unit_ids={999})
    assert _gate_map(report_unreach)["L4-11"].status == GateStatus.VIOLACAO_DEMONSTRADA
    assert report_unreach.is_release_eligible() is False
