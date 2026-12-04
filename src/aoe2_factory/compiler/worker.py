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

from aoe2_factory.compiler.ir import resolve_civ_enum_name


def _apply_terrain_from_npz(scenario: Any, npz_path: Path, width: int, height: int) -> np.ndarray:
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
            p.architecture_set = Civilization[resolve_civ_enum_name(arch)]
        else:
            p.architecture_set = p.civilization
        p.starting_age = StartingAge[str(p_ir["starting_age"])]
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
        if tag:
            tagged_ids[str(tag)] = int(u.reference_id)
    return tagged_ids


def _emit_triggers(
    scenario: Any,
    triggers_ir: list[dict[str, Any]],
    tagged_ids: dict[str, int],
) -> None:
    from AoE2ScenarioParser.datasets.trigger_lists import (
        Attribute,
        DifficultyLevel,
        DiplomacyState,
        Operation,
    )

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
            kind = cond["kind"]
            params = dict(cond.get("params") or {})
            if "unit_tag" in params:
                params["unit_object"] = tagged_ids[params.pop("unit_tag")]
            if "difficulty" in params:
                params["quantity"] = DifficultyLevel[params.pop("difficulty")].value
            getattr(trig.new_condition, kind)(**params)

        for eff in t_ir.get("effects", []):
            kind = eff["kind"]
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
            getattr(trig.new_effect, kind)(**params)


def compile_in_process(npz_path: Path, ir: dict[str, Any], output_path: Path) -> dict[str, Any]:
    """Build a fresh AoE2DEScenario from .npz + IR and write output_path."""
    warnings.filterwarnings("ignore", category=SyntaxWarning)
    from AoE2ScenarioParser.scenarios.aoe2_de_scenario import AoE2DEScenario

    buf = io.StringIO()
    with redirect_stdout(buf):
        scenario = AoE2DEScenario.from_default()
        gaia_arrays = _apply_terrain_from_npz(scenario, npz_path, int(ir["width"]), int(ir["height"]))
        _configure_players(scenario, ir.get("players", []))
        tagged_ids = _place_units(scenario, gaia_arrays, ir.get("units", []))
        _emit_triggers(scenario, ir.get("triggers", []), tagged_ids)

        msgs = ir.get("messages") or {}
        mm = scenario.message_manager
        for field in ("instructions", "hints", "scouts", "history", "victory", "loss"):
            if field in msgs and msgs[field] is not None:
                setattr(mm, field, str(msgs[field]))

        xs_script = (ir.get("xs_script") or "").strip()
        if xs_script:
            scenario.xs_manager.add_script(xs_string=xs_script)

        output_path.parent.mkdir(parents=True, exist_ok=True)
        scenario.write_to_file(str(output_path))
        total_units = len(scenario.unit_manager.get_all_units())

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
