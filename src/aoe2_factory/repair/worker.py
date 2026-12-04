"""Disposable subprocess worker that applies a transactional repair patch via AoE2ScenarioParser."""

from __future__ import annotations

import argparse
import io
import json
import sys
import warnings
from contextlib import redirect_stdout
from pathlib import Path
from typing import Any


class PatchValidationError(ValueError):
    """Raised when an operation's expected_before precondition does not match."""


def _get_trigger(scenario: Any, target: dict[str, Any]) -> Any:
    triggers = scenario.trigger_manager.triggers
    if "trigger_idx" in target:
        idx = int(target["trigger_idx"])
        if idx < 0 or idx >= len(triggers):
            raise PatchValidationError(f"trigger_idx {idx} out of range (0..{len(triggers) - 1})")
        return triggers[idx]
    if "trigger_id" in target:
        tid = int(target["trigger_id"])
        for trig in triggers:
            if getattr(trig, "trigger_id", None) == tid:
                return trig
        raise PatchValidationError(f"trigger_id {tid} not found")
    raise PatchValidationError("Trigger target must specify trigger_idx or trigger_id")


def _assert_expected(actual: Any, expected: Any, label: str) -> None:
    if actual != expected:
        raise PatchValidationError(f"Precondition failed for {label}: expected {expected!r}, got {actual!r}")


def _op_neutralize_trigger(scenario: Any, op: dict[str, Any]) -> str:
    trig = _get_trigger(scenario, op["target"])
    expected = op.get("expected_before") or {}
    if "enabled" in expected:
        _assert_expected(bool(trig.enabled), bool(expected["enabled"]), "trigger.enabled")
    if "name" in expected:
        _assert_expected(trig.name, expected["name"], "trigger.name")
    if "name_contains" in expected and expected["name_contains"] not in (trig.name or ""):
        raise PatchValidationError(f"Expected {expected['name_contains']!r} in trigger.name {trig.name!r}")

    desired = op.get("desired_after") or {}
    trig.enabled = False
    trig.looping = False
    if desired.get("clear_effects", True):
        trig.effects.clear()
    prefix = desired.get("name_prefix", "[DEPRECATED] ")
    if not (trig.name or "").startswith(prefix):
        trig.name = f"{prefix}{trig.name}"
    return op["op_id"]


def _op_patch_trigger_field(scenario: Any, op: dict[str, Any]) -> str:
    target = op["target"]
    trig = _get_trigger(scenario, target)
    obj: Any = trig
    if "effect_idx" in target:
        eidx = int(target["effect_idx"])
        if eidx < 0 or eidx >= len(trig.effects):
            raise PatchValidationError(f"effect_idx {eidx} out of range")
        obj = trig.effects[eidx]
    elif "condition_idx" in target:
        cidx = int(target["condition_idx"])
        if cidx < 0 or cidx >= len(trig.conditions):
            raise PatchValidationError(f"condition_idx {cidx} out of range")
        obj = trig.conditions[cidx]

    for key, exp_val in (op.get("expected_before") or {}).items():
        _assert_expected(getattr(obj, key), exp_val, key)
    for key, new_val in (op.get("desired_after") or {}).items():
        setattr(obj, key, new_val)
    return op["op_id"]


def _op_append_trigger(scenario: Any, op: dict[str, Any]) -> str:
    desired = op["desired_after"]
    trig = scenario.trigger_manager.add_trigger(
        name=str(desired["name"]),
        enabled=bool(desired.get("enabled", True)),
        looping=bool(desired.get("looping", False)),
    )
    for cond_spec in desired.get("conditions", []):
        ctype = cond_spec["kind"]
        params = dict(cond_spec.get("params") or {})
        getattr(trig.new_condition, ctype)(**params)
    for eff_spec in desired.get("effects", []):
        etype = eff_spec["kind"]
        params = dict(eff_spec.get("params") or {})
        getattr(trig.new_effect, etype)(**params)
    return op["op_id"]


def _op_inject_difficulty_matrix(scenario: Any, op: dict[str, Any]) -> str:
    from AoE2ScenarioParser.datasets.trigger_lists import Attribute, DifficultyLevel, Operation

    target = op["target"]
    player_id = int(target.get("player_id", 2))
    matrix = (op.get("desired_after") or {}).get("matrix") or {}
    for diff_name, cfg in matrix.items():
        diff_enum = DifficultyLevel[diff_name]
        trig = scenario.trigger_manager.add_trigger(
            name=f"Difficulty_{diff_enum.name}_P{player_id}",
            enabled=True,
            looping=False,
        )
        trig.new_condition.difficulty_level(quantity=diff_enum.value)
        food_bonus = int(cfg.get("bonus_food", 0))
        if food_bonus:
            trig.new_effect.modify_resource(
                source_player=player_id,
                tribute_list=Attribute.FOOD_STORAGE.value,
                quantity=food_bonus,
                operation=Operation.ADD.value,
            )
    return op["op_id"]


def _op_patch_player_field(scenario: Any, op: dict[str, Any]) -> str:
    pid = int(op["target"]["player_id"])
    player = scenario.player_manager.players[pid]
    for key, exp_val in (op.get("expected_before") or {}).items():
        _assert_expected(getattr(player, key), exp_val, f"player[{pid}].{key}")
    for key, new_val in (op.get("desired_after") or {}).items():
        setattr(player, key, new_val)
    return op["op_id"]


def _op_polish_layer_outside_mask(scenario: Any, op: dict[str, Any]) -> str:
    target = op["target"]
    desired = op["desired_after"]
    protected = {(int(x), int(y)) for x, y in target.get("protected_coords", [])}
    from_terrain = target.get("from_terrain")
    new_layer = int(desired["layer"])
    for tile in scenario.map_manager.terrain:
        if (tile.x, tile.y) in protected:
            continue
        if from_terrain is not None and tile.terrain_id != int(from_terrain):
            continue
        tile.layer = new_layer
    return op["op_id"]


_HANDLERS = {
    "neutralize_trigger": _op_neutralize_trigger,
    "patch_trigger_field": _op_patch_trigger_field,
    "append_trigger": _op_append_trigger,
    "inject_difficulty_matrix": _op_inject_difficulty_matrix,
    "patch_player_field": _op_patch_player_field,
    "polish_layer_outside_mask": _op_polish_layer_outside_mask,
}


def apply_operations_in_process(input_path: Path, output_path: Path, patch_spec: dict[str, Any]) -> dict[str, Any]:
    """Load scenario, apply operations atomically in memory, and write output_path."""
    warnings.filterwarnings("ignore", category=SyntaxWarning)
    from AoE2ScenarioParser.scenarios.aoe2_de_scenario import AoE2DEScenario

    buf = io.StringIO()
    with redirect_stdout(buf):
        scenario = AoE2DEScenario.from_file(str(input_path))
        applied: list[str] = []
        for op in patch_spec.get("operations", []):
            kind = op["kind"]
            handler = _HANDLERS.get(kind)
            if handler is None:
                raise PatchValidationError(f"Unsupported operation kind: {kind}")
            applied.append(handler(scenario, op))
        output_path.parent.mkdir(parents=True, exist_ok=True)
        scenario.write_to_file(str(output_path))
        unit_ids = sorted(u.reference_id for u in scenario.unit_manager.get_all_units())
    return {
        "ok": True,
        "applied_ops": applied,
        "unit_reference_ids_sorted": unit_ids,
    }


def _main() -> int:
    parser = argparse.ArgumentParser(description="Transactional AoE2 scenario repair worker")
    parser.add_argument("--input", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--patch", required=True, type=Path)
    args = parser.parse_args()

    try:
        patch_spec = json.loads(args.patch.read_text(encoding="utf-8"))
        result = apply_operations_in_process(args.input, args.output, patch_spec)
        sys.stdout.write(json.dumps(result))
        return 0
    except Exception as exc:
        sys.stdout.write(json.dumps({"ok": False, "error": f"{type(exc).__name__}: {exc}"}))
        return 1


if __name__ == "__main__":
    raise SystemExit(_main())
