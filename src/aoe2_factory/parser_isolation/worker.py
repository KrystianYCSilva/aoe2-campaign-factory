"""Disposable subprocess worker for isolated AoE2ScenarioParser operations."""

from __future__ import annotations

import hashlib
import io
import json
import sys
import tempfile
import warnings
from contextlib import redirect_stdout
from pathlib import Path
from typing import Any

import numpy as np

warnings.filterwarnings("ignore", category=SyntaxWarning)


def safe_get(obj: Any, attr: str, default: Any = None) -> Any:
    """Safely read version-gated AoE2ScenarioParser attributes."""
    try:
        return getattr(obj, attr)
    except Exception:
        return default


def _as_basic(val: Any) -> Any:
    if isinstance(val, (int, float, bool, str, type(None))):
        return val
    if isinstance(val, (list, tuple)):
        return [_as_basic(x) for x in val]
    if hasattr(val, "value"):
        return _as_basic(val.value)
    return str(val)


def _enum_name(enum_cls: Any, val: Any) -> str:
    try:
        return enum_cls(val).name
    except Exception:
        return f"ID_{val}"


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _build_audit_dict(
    sc: Any,
    source_label: str,
    *,
    export_npz_path: str | Path | None = None,
    include_units_detail: bool = True,
) -> dict[str, Any]:
    from AoE2ScenarioParser.datasets.buildings import BuildingInfo
    from AoE2ScenarioParser.datasets.conditions import ConditionId
    from AoE2ScenarioParser.datasets.effects import EffectId
    from AoE2ScenarioParser.datasets.terrains import TerrainId

    mm = sc.map_manager
    tm = sc.trigger_manager
    um = sc.unit_manager
    pm = sc.player_manager
    msg = safe_get(sc, "message_manager")
    xs = safe_get(sc, "xs_manager")
    files_sec = sc.sections.get("Files")
    p2_sec = sc.sections.get("PlayerDataTwo")
    trig_sec = sc.sections.get("Triggers")

    water_ids = {
        t.value
        for t in TerrainId
        if ("WATER" in t.name or "SHALLOW" in t.name) and "BRIDGE" not in t.name
    }
    terrestrial_building_ids = {
        b.ID
        for b in BuildingInfo
        if not any(k in b.name for k in ("DOCK", "HARBOR", "PORT", "FISH_TRAP", "SEA_"))
    }

    w = int(safe_get(mm, "map_width", 0) or 0)
    h = int(safe_get(mm, "map_height", 0) or 0)
    tiles = mm.terrain
    total_tiles = len(tiles)

    if w <= 0 or h <= 0:
        inferred = int(round(total_tiles ** 0.5)) if total_tiles else 0
        w = h = inferred

    terrain_arr = np.zeros((h, w), dtype=np.int16)
    elev_arr = np.zeros((h, w), dtype=np.uint8)
    layer_arr = np.full((h, w), -1, dtype=np.int16)

    for t in tiles:
        tx = int(safe_get(t, "x", 0))
        ty = int(safe_get(t, "y", 0))
        if 0 <= tx < w and 0 <= ty < h:
            terrain_arr[ty, tx] = int(safe_get(t, "terrain_id", 0))
            elev_arr[ty, tx] = int(np.clip(int(safe_get(t, "elevation", 0)), 0, 255))
            lay = safe_get(t, "layer", -1)
            layer_arr[ty, tx] = -1 if lay is None else int(lay)

    if export_npz_path is not None:
        npz_out = Path(export_npz_path)
        npz_out.parent.mkdir(parents=True, exist_ok=True)
        np.savez_compressed(
            npz_out,
            terrain_id=terrain_arr,
            elevation=elev_arr,
            layer=layer_arr,
        )

    elev_vals, elev_cnts = np.unique(elev_arr, return_counts=True)
    elev_counts = {str(int(k)): int(v) for k, v in zip(elev_vals.tolist(), elev_cnts.tolist())}
    terr_vals, terr_cnts = np.unique(terrain_arr, return_counts=True)
    terrain_counts = {str(int(k)): int(v) for k, v in zip(terr_vals.tolist(), terr_cnts.tolist())}
    layer_non_empty = int(np.count_nonzero(layer_arr >= 0))

    array_hashes = {
        "terrain_id": _sha256_bytes(terrain_arr.tobytes()),
        "elevation": _sha256_bytes(elev_arr.tobytes()),
        "layer": _sha256_bytes(layer_arr.tobytes()),
    }

    water_lut = np.zeros(max(int(terrain_arr.max()) + 1 if terrain_arr.size else 1, max(water_ids) + 1), dtype=bool)
    for wid in water_ids:
        if 0 <= wid < len(water_lut):
            water_lut[wid] = True
    water_mask = water_lut[np.clip(terrain_arr, 0, len(water_lut) - 1)] if terrain_arr.size else np.zeros((0, 0), dtype=bool)

    by_player: dict[str, int] = {}
    reference_ids: list[int] = []
    terrestrial_on_water: list[dict[str, Any]] = []
    units_detail: list[dict[str, Any]] = []
    total_units = 0
    for p_id, plist in enumerate(um.units):
        by_player[str(p_id)] = len(plist)
        total_units += len(plist)
        for u in plist:
            ref_id = safe_get(u, "reference_id")
            if isinstance(ref_id, int):
                reference_ids.append(ref_id)
            uconst = safe_get(u, "unit_const")
            ux_f = float(safe_get(u, "x", -1.0))
            uy_f = float(safe_get(u, "y", -1.0))
            ux, uy = int(ux_f), int(uy_f)
            units_detail.append({
                "player": p_id,
                "unit_const": int(uconst) if uconst is not None else -1,
                "x": round(ux_f, 4),
                "y": round(uy_f, 4),
                "rotation": round(float(safe_get(u, "rotation", 0.0) or 0.0), 4),
                "initial_animation_frame": int(safe_get(u, "initial_animation_frame", 0) or 0),
                "reference_id": ref_id,
            })
            if p_id != 0 and uconst in terrestrial_building_ids:
                if 0 <= ux < w and 0 <= uy < h and bool(water_mask[uy, ux]):
                    terrestrial_on_water.append({
                        "player": p_id,
                        "unit_const": uconst,
                        "x": ux,
                        "y": uy,
                        "ref_id": ref_id,
                    })

    units_detail_hash = _sha256_bytes(
        json.dumps(units_detail, sort_keys=True, separators=(",", ":")).encode("utf-8")
    )

    triggers_out = []
    for i, tr in enumerate(tm.triggers or []):
        conds_out = []
        for c in safe_get(tr, "conditions", []) or []:
            ctype = safe_get(c, "condition_type")
            conds_out.append({
                "type": ctype,
                "name": _enum_name(ConditionId, ctype),
                "difficulty_level": _as_basic(safe_get(c, "difficulty_level")),
                "timer": safe_get(c, "timer"),
                "quantity": safe_get(c, "quantity"),
                "variable": safe_get(c, "variable"),
                "unit_object": safe_get(c, "unit_object"),
                "area": [safe_get(c, "area_x1"), safe_get(c, "area_y1"), safe_get(c, "area_x2"), safe_get(c, "area_y2")],
            })
        effs_out = []
        for e in safe_get(tr, "effects", []) or []:
            etype = safe_get(e, "effect_type")
            msg_val = safe_get(e, "message")
            effs_out.append({
                "type": etype,
                "name": _enum_name(EffectId, etype),
                "trigger_id": safe_get(e, "trigger_id", -1),
                "source_player": safe_get(e, "source_player"),
                "target_player": safe_get(e, "target_player"),
                "diplomacy": _as_basic(safe_get(e, "diplomacy")),
                "mutual_diplomacy": _as_basic(safe_get(e, "mutual_diplomacy")),
                "ai_script_goal": _as_basic(safe_get(e, "ai_script_goal")),
                "quantity": safe_get(e, "quantity"),
                "variable": safe_get(e, "variable"),
                "selected_object_ids": list(safe_get(e, "selected_object_ids", []) or []),
                "script_call": safe_get(e, "script_call"),
                "message": msg_val if isinstance(msg_val, str) else None,
            })
        triggers_out.append({
            "idx": i,
            "trigger_id": safe_get(tr, "trigger_id", i),
            "name": safe_get(tr, "name", ""),
            "enabled": bool(safe_get(tr, "enabled", False)),
            "looping": bool(safe_get(tr, "looping", False)),
            "conditions": conds_out,
            "effects": effs_out,
        })

    variables_out = []
    for v in safe_get(tm, "variables", []) or []:
        variables_out.append({
            "variable_id": safe_get(v, "variable_id"),
            "name": safe_get(v, "name"),
        })

    players_out = []
    for p in pm.players:
        raw_dip = safe_get(p, "diplomacy", None)
        dip_list = [int(_as_basic(x)) for x in raw_dip[:8]] if raw_dip else []
        players_out.append({
            "id": safe_get(p, "player_id"),
            "active": bool(safe_get(p, "active", False)),
            "human": bool(safe_get(p, "human", False)),
            "civilization": _as_basic(safe_get(p, "civilization")),
            "architecture_set": _as_basic(safe_get(p, "architecture_set")),
            "starting_age": _as_basic(safe_get(p, "starting_age")),
            "population_cap": safe_get(p, "population_cap"),
            "resources": [safe_get(p, "food"), safe_get(p, "wood"), safe_get(p, "gold"), safe_get(p, "stone")],
            "lock_civ": safe_get(p, "lock_civ"),
            "tribe_name": safe_get(p, "tribe_name"),
            "diplomacy": dip_list,
        })

    ai_names_raw = list(safe_get(p2_sec, "ai_names", []) or []) if p2_sec else []
    ai_names = [_as_basic(x) for x in ai_names_raw[:8]]
    ai_files_raw = list(safe_get(p2_sec, "ai_files", []) or []) if p2_sec else []
    player_ai_files = [
        str(safe_get(entry, "ai_per_file_text", "") or "")
        for entry in ai_files_raw[:8]
    ]
    files_ai_count = len(safe_get(files_sec, "ai_files", []) or []) if files_sec else 0
    embedded_ai_count = max(files_ai_count, sum(1 for txt in player_ai_files if txt.strip()))

    out: dict[str, Any] = {
        "source": source_label,
        "scenario_version": safe_get(sc, "scenario_version"),
        "trigger_version": safe_get(trig_sec, "trigger_version") if trig_sec else None,
        "map_size": [w, h],
        "array_hashes": array_hashes,
        "elevation_dist": elev_counts,
        "terrain_counts": terrain_counts,
        "layer_coverage_pct": round((layer_non_empty / total_tiles) * 100, 2) if total_tiles else 0.0,
        "players": players_out,
        "ai_names": ai_names,
        "player_ai_files": player_ai_files,
        "embedded_ai_count": embedded_ai_count,
        "units": {
            "total_count": total_units,
            "by_player": by_player,
            "reference_ids_sorted": sorted(reference_ids),
            "terrestrial_on_water": terrestrial_on_water,
        },
        "units_detail_hash": units_detail_hash,
        "triggers": triggers_out,
        "variables": variables_out,
        "messages": {
            "instructions": (safe_get(msg, "instructions", "") or "") if msg else "",
            "hints": (safe_get(msg, "hints", "") or "") if msg else "",
            "history": (safe_get(msg, "history", "") or "") if msg else "",
        },
        "xs_script": (safe_get(xs, "xs_string", "") or "") if xs else "",
    }
    if export_npz_path is not None:
        out["export_npz_path"] = str(export_npz_path)
    if include_units_detail:
        out["units_detail"] = units_detail
    return out


def op_audit(payload: dict[str, Any]) -> dict[str, Any]:
    from AoE2ScenarioParser.scenarios.aoe2_de_scenario import AoE2DEScenario

    path = Path(payload["path"])
    export_npz_path = payload.get("export_npz_path")
    include_units_detail = bool(payload.get("include_units_detail", True))
    with redirect_stdout(io.StringIO()):
        sc = AoE2DEScenario.from_file(str(path))
    return _build_audit_dict(
        sc,
        str(path),
        export_npz_path=export_npz_path,
        include_units_detail=include_units_detail,
    )


def op_roundtrip(payload: dict[str, Any]) -> dict[str, Any]:
    from AoE2ScenarioParser.scenarios.aoe2_de_scenario import AoE2DEScenario

    src = Path(payload["src"])
    dst = Path(payload["dst"])
    with redirect_stdout(io.StringIO()):
        sc = AoE2DEScenario.from_file(str(src))
        sc.write_to_file(str(dst))
    return {"written": str(dst), "size_bytes": dst.stat().st_size}


def op_canary(_payload: dict[str, Any]) -> dict[str, Any]:
    import AoE2ScenarioParser
    from AoE2ScenarioParser.datasets.buildings import BuildingInfo
    from AoE2ScenarioParser.datasets.conditions import ConditionId
    from AoE2ScenarioParser.datasets.effects import EffectId
    from AoE2ScenarioParser.datasets.object_support import StartingAge
    from AoE2ScenarioParser.datasets.other import OtherInfo
    from AoE2ScenarioParser.datasets.terrains import TerrainId
    from AoE2ScenarioParser.datasets.trigger_lists import DifficultyLevel
    from AoE2ScenarioParser.scenarios.aoe2_de_scenario import AoE2DEScenario

    with tempfile.TemporaryDirectory() as tmpdir:
        tmp_sc = Path(tmpdir) / "canary.aoe2scenario"
        with redirect_stdout(io.StringIO()):
            sc = AoE2DEScenario.from_default()
            sc.write_to_file(str(tmp_sc))
            sc2 = AoE2DEScenario.from_file(str(tmp_sc))

    water_ids = sorted(
        t.value
        for t in TerrainId
        if ("WATER" in t.name or "SHALLOW" in t.name) and "BRIDGE" not in t.name
    )
    shallow_walkable_ids = sorted(
        t.value
        for t in TerrainId
        if t.name.startswith("SHALLOWS") or "_SHALLOWS" in t.name
    )
    water_impassable_ids = sorted(set(water_ids) - set(shallow_walkable_ids))
    ruin_ids = {o.name: o.ID for o in OtherInfo if "RUIN" in o.name}
    for b in BuildingInfo:
        if "RUIN" in b.name:
            ruin_ids[b.name] = b.ID

    return {
        "asp_version": getattr(AoE2ScenarioParser, "__version__", "0.9.1"),
        "default_scenario_version": safe_get(sc2, "scenario_version"),
        "enums": {
            "DifficultyLevel": {d.name: d.value for d in DifficultyLevel},
            "StartingAge": {a.name: a.value for a in StartingAge},
            "TerrainId": {t.name: t.value for t in TerrainId},
            "WATER_TERRAIN_IDS": water_ids,
            "SHALLOW_WALKABLE_IDS": shallow_walkable_ids,
            "WATER_IMPASSABLE_IDS": water_impassable_ids,
            "WallIds": {b.name: b.ID for b in BuildingInfo if "WALL" in b.name},
            "GateIds": {b.name: b.ID for b in BuildingInfo if "GATE" in b.name},
            "RuinIds": ruin_ids,
            "TerrainId_count": len(list(TerrainId)),
            "ConditionId_count": len(list(ConditionId)),
            "EffectId_count": len(list(EffectId)),
            "ConditionId_key": {
                "TIMER": ConditionId.TIMER.value,
                "DIFFICULTY_LEVEL": ConditionId.DIFFICULTY_LEVEL.value,
            },
            "EffectId_key": {
                "ACTIVATE_TRIGGER": EffectId.ACTIVATE_TRIGGER.value,
                "DEACTIVATE_TRIGGER": EffectId.DEACTIVATE_TRIGGER.value,
                "DECLARE_VICTORY": EffectId.DECLARE_VICTORY.value,
                "CHANGE_OBJECT_SPEED": EffectId.CHANGE_OBJECT_SPEED.value,
                "CHANGE_DIPLOMACY": EffectId.CHANGE_DIPLOMACY.value,
                "AI_SCRIPT_GOAL": EffectId.AI_SCRIPT_GOAL.value,
            },
            "OtherInfo_key": {
                "CLIFF_DEFAULT_1": OtherInfo.CLIFF_DEFAULT_1.ID,
                "ROCK_2": OtherInfo.ROCK_2.ID,
                "TREE_OAK": OtherInfo.TREE_OAK.ID,
            },
        },
    }


def main() -> None:
    op = sys.argv[1]
    payload = json.loads(sys.argv[2])
    handlers = {
        "audit": op_audit,
        "roundtrip": op_roundtrip,
        "canary": op_canary,
    }
    if op not in handlers:
        raise SystemExit(f"Unsupported worker op: {op}")
    result = handlers[op](payload)
    sys.stdout.write(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    main()
