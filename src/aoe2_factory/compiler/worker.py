"""Disposable subprocess worker that emits a single .aoe2scenario binary from .npz + ScenarioIR."""

from __future__ import annotations

import argparse
import io
import json
import sys
import warnings
from contextlib import redirect_stdout
from pathlib import Path
from typing import Any

import numpy as np

from aoe2_factory.compiler.ir import (
    ALLOWED_CONDITION_KINDS,
    ALLOWED_EFFECT_KINDS,
    resolve_civ_enum_name,
    validate_ir,
)


def _apply_terrain_from_npz(
    scenario: Any,
    npz_path: Path,
    width: int,
    height: int,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    if width != height:
        raise ValueError(f"AoE2 DE maps must be square, got {width}x{height}")
    scenario.map_manager.map_size = width
    with np.load(npz_path, allow_pickle=False) as data:
        terrain_id = data["terrain_id"]
        elevation = data["elevation"]
        layer = data["layer"]
        gaia_const = data["gaia_const"]
        gaia_xy = data["gaia_xy"]
        gaia_rot = data["gaia_rot"]
        gaia_frame = data["gaia_frame"]

    for tile in scenario.map_manager.terrain:
        tx, ty = tile.x, tile.y
        tile.terrain_id = int(terrain_id[ty, tx])
        tile.elevation = int(elevation[ty, tx])
        tile.layer = int(layer[ty, tx])

    return gaia_const, gaia_xy, gaia_rot, gaia_frame


def _resolve_starting_age_value(raw_age: Any, starting_age_enum: Any) -> int:
    if isinstance(raw_age, int) and not isinstance(raw_age, bool):
        return raw_age
    s = str(raw_age).strip().upper()
    if s in ("UNASSIGNED", "-1"):
        return -1
    return int(starting_age_enum[s].value)


def _configure_players(scenario: Any, players_ir: list[dict[str, Any]]) -> None:
    from AoE2ScenarioParser.datasets.object_support import Civilization, StartingAge
    from AoE2ScenarioParser.datasets.players import PlayerColorId, PlayerId
    from AoE2ScenarioParser.datasets.trigger_lists import DiplomacyState

    pm = scenario.player_manager
    if players_ir:
        pm.active_players = max(int(p["slot"]) for p in players_ir)
    for p_ir in players_ir:
        slot = int(p_ir["slot"])
        p = pm.players[slot]
        p.human = bool(p_ir.get("human", False))
        p.tribe_name = str(p_ir["tribe_name"])
        p.civilization = Civilization[resolve_civ_enum_name(p_ir["civilization"])]
        arch = p_ir.get("architecture_set")
        if arch:
            p.architecture_set = Civilization[resolve_civ_enum_name(str(arch))]
        else:
            p.architecture_set = p.civilization
        p.starting_age = _resolve_starting_age_value(
            p_ir.get("starting_age", "FEUDAL_AGE"),
            StartingAge,
        )
        p.lock_civ = bool(p_ir.get("lock_civ", True))
        p.population_cap = int(p_ir.get("population_cap", 125))
        p.color = PlayerColorId[str(p_ir.get("color", "BLUE"))]
        p.food = int(p_ir.get("food", 400))
        p.wood = int(p_ir.get("wood", 400))
        p.gold = int(p_ir.get("gold", 250))
        p.stone = int(p_ir.get("stone", 150))

    # Apply diplomacy after all players are activated
    for p_ir in players_ir:
        slot = int(p_ir["slot"])
        p = pm.players[slot]
        for other_slot_str, state_name in (p_ir.get("diplomacy") or {}).items():
            other_id = PlayerId(int(other_slot_str))
            p.set_player_diplomacy(other_id, DiplomacyState[str(state_name)])


def _embed_ai_scripts(scenario: Any, ai_scripts: dict[Any, dict[str, str]]) -> None:
    if not ai_scripts:
        return
    p2_sec = scenario.sections.get("PlayerDataTwo")
    if p2_sec is None:
        raise RuntimeError("Scenario missing PlayerDataTwo section")
    for raw_slot, cfg in ai_scripts.items():
        slot = int(raw_slot)
        idx = slot - 1
        name = str(cfg.get("name", "")).strip()
        per_text = str(cfg.get("per_text", ""))
        p2_sec.ai_names[idx] = name
        # AIStruct[16] is already present on PlayerDataTwo; NEVER replace with AI2Struct
        # and leave Files.ai_files_present == 0 untouched.
        p2_sec.ai_files[idx].ai_per_file_text = per_text


def _place_units(
    scenario: Any,
    gaia_arrays: tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray],
    units_ir: list[dict[str, Any]],
) -> dict[str, int]:
    from AoE2ScenarioParser.datasets.players import PlayerId

    um = scenario.unit_manager
    gaia_const, gaia_xy, gaia_rot, gaia_frame = gaia_arrays
    for i in range(len(gaia_const)):
        gu = um.add_unit(
            player=PlayerId.GAIA,
            unit_const=int(gaia_const[i]),
            x=float(gaia_xy[i, 0]),
            y=float(gaia_xy[i, 1]),
            rotation=float(gaia_rot[i]),
        )
        gu.initial_animation_frame = int(gaia_frame[i])

    tagged_ids: dict[str, int] = {}
    for u_ir in units_ir:
        u = um.add_unit(
            player=PlayerId(int(u_ir["player"])),
            unit_const=int(u_ir["unit_const"]),
            x=float(u_ir["x"]),
            y=float(u_ir["y"]),
            rotation=float(u_ir.get("rotation", 0.0)),
        )
        tag = u_ir.get("tag")
        if tag is not None:
            tag_str = str(tag)
            if tag_str in tagged_ids:
                raise ValueError(f"Duplicate unit tag: {tag_str!r}")
            tagged_ids[tag_str] = int(u.reference_id)
    return tagged_ids


def _emit_triggers(
    scenario: Any,
    triggers_ir: list[dict[str, Any]],
    tagged_ids: dict[str, int],
    signals: dict[str, int] | None = None,
) -> None:
    from AoE2ScenarioParser.datasets.trigger_lists import (
        Attribute,
        DifficultyLevel,
        DiplomacyState,
        Operation,
    )

    sig_map = signals or {}
    tm = scenario.trigger_manager
    created: list[tuple[Any, dict[str, Any]]] = []
    name_to_id: dict[str, int] = {}
    for t_ir in triggers_ir:
        trig = tm.add_trigger(
            name=str(t_ir["name"]),
            enabled=bool(t_ir.get("enabled", True)),
            looping=bool(t_ir.get("looping", False)),
        )
        name_to_id[str(t_ir["name"])] = int(trig.trigger_id)
        created.append((trig, t_ir))

    for trig, t_ir in created:
        for cond in t_ir.get("conditions", []):
            kind = str(cond["kind"])
            if kind not in ALLOWED_CONDITION_KINDS:
                raise ValueError(f"Disallowed condition kind: {kind!r}")
            params = dict(cond.get("params") or {})
            if "unit_tag" in params:
                params["unit_object"] = tagged_ids[params.pop("unit_tag")]
            if "difficulty" in params:
                params["quantity"] = DifficultyLevel[params.pop("difficulty")].value
            getattr(trig.new_condition, kind)(**params)

        for eff in t_ir.get("effects", []):
            kind = str(eff["kind"])
            if kind not in ALLOWED_EFFECT_KINDS:
                raise ValueError(f"Disallowed effect kind: {kind!r}")
            params = dict(eff.get("params") or {})
            if "unit_tag" in params:
                params["selected_object_ids"] = [tagged_ids[params.pop("unit_tag")]]
            if "activate_trigger_name" in params:
                params["trigger_id"] = name_to_id[params.pop("activate_trigger_name")]
            if "attribute" in params:
                params["tribute_list"] = Attribute[params.pop("attribute")].value
            if "operation" in params:
                params["operation"] = Operation[params.pop("operation")].value
            if "diplomacy" in params:
                params["diplomacy"] = DiplomacyState[params.pop("diplomacy")].value
            if kind == "ai_script_goal" and "signal_name" in params:
                sname = str(params.pop("signal_name"))
                params["ai_script_goal"] = int(sig_map[sname])
            asp_kind = "change_variable" if kind == "modify_variable" else kind
            getattr(trig.new_effect, asp_kind)(**params)


def compile_in_process(npz_path: Path, ir: dict[str, Any], output_path: Path) -> dict[str, Any]:
    """Validate IR and build a fresh AoE2DEScenario from .npz + IR, writing output_path."""
    validate_ir(ir)
    warnings.filterwarnings("ignore", category=SyntaxWarning)
    from AoE2ScenarioParser.scenarios.aoe2_de_scenario import AoE2DEScenario

    max_objects = int(ir.get("max_objects", 20000))
    buf = io.StringIO()
    with redirect_stdout(buf):
        scenario = AoE2DEScenario.from_default()
        gaia_arrays = _apply_terrain_from_npz(scenario, npz_path, int(ir["width"]), int(ir["height"]))
        _configure_players(scenario, ir.get("players", []))
        _embed_ai_scripts(scenario, ir.get("ai_scripts") or {})
        tagged_ids = _place_units(scenario, gaia_arrays, ir.get("units", []))
        total_units = len(scenario.unit_manager.get_all_units())
        if total_units > max_objects:
            raise ValueError(
                f"Total placed units ({total_units}) exceeds max_objects ({max_objects})"
            )
        _emit_triggers(
            scenario,
            ir.get("triggers", []),
            tagged_ids,
            signals=ir.get("signals") or {},
        )

        msgs = ir.get("messages") or {}
        mm = scenario.message_manager
        for field_name in ("instructions", "hints", "scouts", "history", "victory", "loss"):
            if field_name in msgs and msgs[field_name] is not None:
                setattr(mm, field_name, str(msgs[field_name]))

        xs_script = (ir.get("xs_script") or "").strip()
        if xs_script:
            scenario.xs_manager.add_script(xs_string=xs_script)

        output_path.parent.mkdir(parents=True, exist_ok=True)
        scenario.write_to_file(str(output_path))

    return {
        "ok": True,
        "output_path": str(output_path),
        "tagged_unit_ids": tagged_ids,
        "total_units": total_units,
    }


def _main() -> int:
    parser = argparse.ArgumentParser(description="Track A AoE2 scenario compiler worker")
    parser.add_argument("--npz", required=True, type=Path)
    parser.add_argument("--ir", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()

    try:
        ir = json.loads(args.ir.read_text(encoding="utf-8"))
        result = compile_in_process(args.npz, ir, args.output)
        sys.stdout.write(json.dumps(result))
        return 0
    except Exception as exc:
        sys.stdout.write(json.dumps({"ok": False, "error": f"{type(exc).__name__}: {exc}"}))
        return 1


if __name__ == "__main__":
    raise SystemExit(_main())
