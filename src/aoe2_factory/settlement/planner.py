"""Escala 3 Settlement Planner: fortified rings, directional gates, urban blocks, and tactical camps."""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from typing import Any, Sequence

import numpy as np

from aoe2_factory.settlement.footprints import (
    BUILDING_NAME_TO_CONST,
    FOOTPRINT_TABLE,
    GATE_STYLE_TO_CONST,
    WALL_STYLE_TO_CONST,
    OccupancyClass,
    anchor_coords,
    footprint_tiles,
)
from aoe2_factory.settlement.occupancy import OccupancyGrid

# Verified Building & Decor Constants
B_TOWN_CENTER = 109
B_CASTLE = 82
B_BARRACKS = 12
B_ARCHERY_RANGE = 87
B_STABLE = 101
B_MARKET = 84
B_MILL = 68
B_HOUSE = 70
B_WATCH_TOWER = 79
B_OUTPOST = 598
B_MONASTERY = 104
B_BLACKSMITH = 103
B_SIEGE_WORKSHOP = 49
B_UNIVERSITY = 209
B_LUMBER_CAMP = 562
B_MINING_CAMP = 584
B_FARM = 50

D_FLOWERS = (332, 333, 334, 335)
D_BUSHES = (709, 710)
D_BARRELS = 1499
D_CRATES = 1500
D_FLAGS = (600, 601, 602, 603, 604)
D_RUBBLE_1X1 = 143


@dataclass
class SettlementPlan:
    """Output of SettlementPlanner.plan shared with terrain Gaia placement and compiler IR."""

    occupancy: OccupancyGrid
    units: list[dict[str, Any]]
    gates: list[dict[str, Any]]
    ring_tiles: dict[str, set[tuple[int, int]]]
    interior_entries: dict[str, tuple[int, int]]


@dataclass(frozen=True)
class _PadNorm:
    pad_id: str
    player_slot: int
    cx: int
    cy: int
    width: int
    height: int
    elevation: int
    fortified: bool
    wall_style: str
    inner_citadel: bool
    style: str
    microdecor: bool
    gate_orientation: Any
    gates_cfg: list[dict[str, Any]]
    blocks: list[dict[str, Any]]
    landmark_tag: str | None


def _get_attr_or_key(obj: Any, key: str, default: Any = None) -> Any:
    if isinstance(obj, dict):
        return obj.get(key, default)
    return getattr(obj, key, default)


def _normalize_pad(
    pad: Any,
    width: int,
    height: int,
    spec_pad: dict[str, Any] | None,
    spec_sett: dict[str, Any] | None,
) -> _PadNorm:
    pad_id = str(_get_attr_or_key(pad, "pad_id", ""))
    if not pad_id and spec_pad:
        pad_id = str(spec_pad.get("pad_id", "pad"))

    raw_slot = _get_attr_or_key(pad, "player_slot", None)
    if raw_slot is None and spec_sett is not None:
        raw_slot = spec_sett.get("player_slot")
    if raw_slot is None and spec_pad is not None:
        raw_slot = spec_pad.get("player_slot")
    player_slot = int(raw_slot if raw_slot is not None else 1)

    if _get_attr_or_key(pad, "cx", None) is not None:
        cx = int(_get_attr_or_key(pad, "cx"))
        cy = int(_get_attr_or_key(pad, "cy"))
    else:
        nx = float(_get_attr_or_key(pad, "x", 0.5))
        ny = float(_get_attr_or_key(pad, "y", 0.5))
        cx = int(np.clip(round(nx * (width - 1)), 0, width - 1))
        cy = int(np.clip(round(ny * (height - 1)), 0, height - 1))

    pw = _get_attr_or_key(pad, "width", None)
    ph = _get_attr_or_key(pad, "height", None)
    if pw is None and spec_pad is not None:
        if "width_tiles" in spec_pad:
            pw = int(round(float(spec_pad["width_tiles"])))
        elif "width_norm" in spec_pad:
            pw = int(round(float(spec_pad["width_norm"]) * width))
    if ph is None and spec_pad is not None:
        if "height_tiles" in spec_pad:
            ph = int(round(float(spec_pad["height_tiles"])))
        elif "height_norm" in spec_pad:
            ph = int(round(float(spec_pad["height_norm"]) * height))
    pw = max(8, int(pw if pw is not None else 16))
    ph = max(8, int(ph if ph is not None else 14))

    elevation = int(_get_attr_or_key(pad, "elevation", 0) or 0)

    style_default = "urban_quarters" if min(pw, ph) >= 16 else "tactical_camp"
    style = str((spec_sett or {}).get("style") or _get_attr_or_key(pad, "style", style_default))

    fortified_val = None
    if spec_sett is not None and "fortified" in spec_sett:
        fortified_val = bool(spec_sett["fortified"])
    elif spec_pad is not None and "fortified" in spec_pad:
        fortified_val = bool(spec_pad["fortified"])
    elif _get_attr_or_key(pad, "fortified", None) is not None:
        fortified_val = bool(_get_attr_or_key(pad, "fortified"))
    else:
        fortified_val = style == "fortified_citadel"

    wall_style = str(
        (spec_sett or {}).get("wall_style")
        or (spec_pad or {}).get("wall_style")
        or _get_attr_or_key(pad, "wall_style", None)
        or ("CITY_WALL" if style == "fortified_citadel" else "STONE_WALL")
    ).upper()
    if wall_style == "NONE":
        fortified_val = False
        wall_style = "STONE_WALL"

    inner_citadel = bool(
        (spec_sett or {}).get("inner_citadel", _get_attr_or_key(pad, "inner_citadel", False))
    )

    if spec_sett is not None and "microdecor" in spec_sett:
        microdecor = bool(spec_sett["microdecor"])
    elif spec_pad is not None and "microdecor" in spec_pad:
        microdecor = bool(spec_pad["microdecor"])
    else:
        microdecor = bool(_get_attr_or_key(pad, "microdecor", False))

    gate_orientation = (spec_pad or {}).get("gate_orientation", "auto")
    gates_cfg = list((spec_pad or {}).get("gates", []) or [])
    blocks = list((spec_sett or {}).get("blocks", []) or [])
    landmark_tag = (spec_sett or {}).get("landmark_tag") or (spec_pad or {}).get("landmark_tag")

    return _PadNorm(
        pad_id=pad_id,
        player_slot=player_slot,
        cx=cx,
        cy=cy,
        width=pw,
        height=ph,
        elevation=elevation,
        fortified=fortified_val,
        wall_style=wall_style,
        inner_citadel=inner_citadel,
        style=style,
        microdecor=microdecor,
        gate_orientation=gate_orientation,
        gates_cfg=gates_cfg,
        blocks=blocks,
        landmark_tag=landmark_tag,
    )


def _pad_bounds(pad: _PadNorm, width: int, height: int) -> tuple[int, int, int, int]:
    x0 = max(2, pad.cx - pad.width // 2)
    x1 = min(width - 2, pad.cx + pad.width // 2)
    y0 = max(2, pad.cy - pad.height // 2)
    y1 = min(height - 2, pad.cy + pad.height // 2)
    return x0, max(x0 + 1, x1 - 1), y0, max(y0 + 1, y1 - 1)


def _resolve_unit_const(spec: dict[str, Any]) -> int | None:
    if "unit_const" in spec and spec["unit_const"] is not None:
        return int(spec["unit_const"])
    bname = spec.get("building") or spec.get("unit_name") or spec.get("kind")
    if isinstance(bname, str):
        key = bname.strip().upper()
        if key in BUILDING_NAME_TO_CONST:
            return BUILDING_NAME_TO_CONST[key]
        aliases = {
            "TC": B_TOWN_CENTER,
            "TOWN_CENTER": B_TOWN_CENTER,
            "CASTLE": B_CASTLE,
            "BARRACKS": B_BARRACKS,
            "RANGE": B_ARCHERY_RANGE,
            "ARCHERY_RANGE": B_ARCHERY_RANGE,
            "STABLE": B_STABLE,
            "MARKET": B_MARKET,
            "MILL": B_MILL,
            "HOUSE": B_HOUSE,
            "TOWER": B_WATCH_TOWER,
            "WATCH_TOWER": B_WATCH_TOWER,
            "OUTPOST": B_OUTPOST,
            "MONASTERY": B_MONASTERY,
            "BLACKSMITH": B_BLACKSMITH,
            "SIEGE_WORKSHOP": B_SIEGE_WORKSHOP,
            "UNIVERSITY": B_UNIVERSITY,
            "FARM": B_FARM,
        }
        return aliases.get(key)
    return None


def _side_from_vector(dx: float, dy: float) -> str:
    if abs(dx) >= abs(dy):
        return "E" if dx >= 0 else "W"
    return "S" if dy >= 0 else "N"


def _orientation_for_side(side: str, requested: str = "auto") -> str:
    req = requested.upper() if requested else "AUTO"
    if req in ("W_E", "N_S", "SW_NE", "NW_SE"):
        return req
    if side in ("N", "S"):
        return "W_E"
    if side in ("W", "E"):
        return "N_S"
    if side in ("NW", "SE"):
        return "SW_NE"
    return "NW_SE"


def _side_for_diagonal(orientation: str, dx: float, dy: float) -> str:
    if orientation == "SW_NE":
        # NW corner (dx <= 0, dy <= 0) or SE corner (dx >= 0, dy >= 0)
        return "NW" if (dx + dy) <= 0 else "SE"
    # NW_SE: NE corner (dx >= 0, dy <= 0) or SW corner (dx <= 0, dy >= 0)
    return "NE" if (dx - dy) >= 0 else "SW"


def _gate_anchor_on_ring(
    side: str,
    orientation: str,
    target_x: int,
    target_y: int,
    x_min: int,
    x_max: int,
    y_min: int,
    y_max: int,
) -> tuple[float, float] | None:
    """Compute a valid parity-aligned gate anchor on a rectangular/chamfered ring."""
    if orientation == "W_E" and side in ("N", "S"):
        if x_max - x_min < 6:
            return None
        bx = int(np.clip(target_x, x_min + 3, x_max - 2))
        by = y_min if side == "N" else y_max
        return (float(bx), float(by) + 0.5)
    if orientation == "N_S" and side in ("W", "E"):
        if y_max - y_min < 6:
            return None
        bx = x_min if side == "W" else x_max
        by = int(np.clip(target_y, y_min + 3, y_max - 2))
        return (float(bx) + 0.5, float(by))
    if orientation == "SW_NE":
        if (x_max - x_min) < 8 or (y_max - y_min) < 8:
            return None
        if side == "NW":
            return (float(x_min + 1) + 0.5, float(y_min + 2) + 0.5)
        if side == "SE":
            return (float(x_max - 2) + 0.5, float(y_max - 1) + 0.5)
    if orientation == "NW_SE":
        if (x_max - x_min) < 8 or (y_max - y_min) < 8:
            return None
        if side == "NE":
            return (float(x_max - 2) + 0.5, float(y_min + 1) + 0.5)
        if side == "SW":
            return (float(x_min + 1) + 0.5, float(y_max - 2) + 0.5)
    return None


def _build_perimeter_tiles(
    x_min: int,
    x_max: int,
    y_min: int,
    y_max: int,
    chamfer_corners: set[str],
) -> set[tuple[int, int]]:
    """Build an 8-closed (and 4-connected on orthogonal edges) perimeter ring."""
    ring: set[tuple[int, int]] = set()
    for x in range(x_min, x_max + 1):
        ring.add((x, y_min))
        ring.add((x, y_max))
    for y in range(y_min, y_max + 1):
        ring.add((x_min, y))
        ring.add((x_max, y))

    if "NW" in chamfer_corners:
        for dx in range(3):
            for dy in range(3 - dx):
                ring.discard((x_min + dx, y_min + dy))
        for k in range(4):
            ring.add((x_min + k, y_min + 3 - k))
    if "SE" in chamfer_corners:
        for dx in range(3):
            for dy in range(3 - dx):
                ring.discard((x_max - dx, y_max - dy))
        for k in range(4):
            ring.add((x_max - 3 + k, y_max - k))
    if "NE" in chamfer_corners:
        for dx in range(3):
            for dy in range(3 - dx):
                ring.discard((x_max - dx, y_min + dy))
        for k in range(4):
            ring.add((x_max - 3 + k, y_min + k))
    if "SW" in chamfer_corners:
        for dx in range(3):
            for dy in range(3 - dx):
                ring.discard((x_min + dx, y_max - dy))
        for k in range(4):
            ring.add((x_min + k, y_max - 3 + k))
    return ring


def _detect_corridor_approaches(
    pad: _PadNorm,
    x_min: int,
    x_max: int,
    y_min: int,
    y_max: int,
    corridor_mask: np.ndarray,
    road_center_mask: np.ndarray,
    map_spec: dict[str, Any] | None,
    width: int,
    height: int,
) -> list[dict[str, Any]]:
    """Determine gate requests aligned with explicit gates_cfg, corridors, or masks."""
    requests: list[dict[str, Any]] = []
    default_orient = "auto"
    if isinstance(pad.gate_orientation, str):
        default_orient = pad.gate_orientation

    # 1. Explicit gates configured on the pad in map_spec
    for idx, gcfg in enumerate(pad.gates_cfg):
        orient_req = str(gcfg.get("orientation") or default_orient)
        side = str(gcfg.get("side") or "").upper()
        corridor_id = gcfg.get("corridor_id")
        tx, ty = pad.cx, pad.cy
        if not side and corridor_id and map_spec:
            for c in map_spec.get("corridors", []):
                if c.get("corridor_id") == corridor_id:
                    wps = c.get("waypoints", [])
                    if len(wps) >= 2:
                        if c.get("from_pad") == pad.pad_id:
                            wp = wps[1]
                        elif c.get("to_pad") == pad.pad_id:
                            wp = wps[-2]
                        else:
                            wp = wps[1]
                        wx = int(round(float(wp[0]) * (width - 1)))
                        wy = int(round(float(wp[1]) * (height - 1)))
                        tx, ty = wx, wy
                        side = _side_from_vector(wx - pad.cx, wy - pad.cy)
                    break
        if not side:
            if orient_req.upper() in ("SW_NE", "NW_SE"):
                side = _side_for_diagonal(orient_req.upper(), (width / 2.0) - pad.cx, (height / 2.0) - pad.cy)
            elif orient_req.upper() == "W_E":
                side = "S" if pad.cy < height // 2 else "N"
            elif orient_req.upper() == "N_S":
                side = "E" if pad.cx < width // 2 else "W"
            else:
                side = _side_from_vector((width / 2.0) - pad.cx, (height / 2.0) - pad.cy)
        orient = _orientation_for_side(side, orient_req)
        if orient in ("SW_NE", "NW_SE") and side in ("N", "S", "W", "E"):
            side = _side_for_diagonal(orient, tx - pad.cx, ty - pad.cy)
        requests.append({
            "side": side,
            "orientation": orient,
            "tx": tx,
            "ty": ty,
            "corridor_id": corridor_id,
            "priority": idx,
        })

    if requests:
        return requests

    # 2. Infer from corridors in map_spec connected to this pad_id
    if map_spec:
        for idx, c in enumerate(map_spec.get("corridors", [])):
            wps = c.get("waypoints", [])
            if len(wps) < 2:
                continue
            if c.get("from_pad") == pad.pad_id:
                wp = wps[1]
            elif c.get("to_pad") == pad.pad_id:
                wp = wps[-2]
            else:
                continue
            wx = int(round(float(wp[0]) * (width - 1)))
            wy = int(round(float(wp[1]) * (height - 1)))
            side = _side_from_vector(wx - pad.cx, wy - pad.cy)
            orient_req = default_orient
            if isinstance(pad.gate_orientation, list) and idx < len(pad.gate_orientation):
                orient_req = str(pad.gate_orientation[idx])
            orient = _orientation_for_side(side, orient_req)
            if orient in ("SW_NE", "NW_SE") and side in ("N", "S", "W", "E"):
                side = _side_for_diagonal(orient, wx - pad.cx, wy - pad.cy)
            # Refine target coordinate along that edge using road_center_mask or corridor_mask
            rx, ry = _find_mask_hit_on_edge(
                side, x_min, x_max, y_min, y_max, road_center_mask, corridor_mask, wx, wy
            )
            requests.append({
                "side": side,
                "orientation": orient,
                "tx": rx,
                "ty": ry,
                "corridor_id": c.get("corridor_id"),
                "priority": idx,
            })

    if requests:
        return requests

    # 3. Infer from road_center_mask / corridor_mask touching perimeter collar
    probe_mask = road_center_mask if np.any(road_center_mask) else corridor_mask
    side_hits: list[tuple[str, int, int, int]] = []
    # Check each edge with a 2-tile outer collar
    edge_slices = {
        "N": (max(0, x_min + 2), min(width, x_max - 1), max(0, y_min - 2), min(height, y_min + 1)),
        "S": (max(0, x_min + 2), min(width, x_max - 1), max(0, y_max), min(height, y_max + 3)),
        "W": (max(0, x_min - 2), min(width, x_min + 1), max(0, y_min + 2), min(height, y_max - 1)),
        "E": (max(0, x_max), min(width, x_max + 3), max(0, y_min + 2), min(height, y_max - 1)),
    }
    for side, (sx0, sx1, sy0, sy1) in edge_slices.items():
        if sx1 <= sx0 or sy1 <= sy0:
            continue
        sub = probe_mask[sy0:sy1, sx0:sx1]
        if not np.any(sub):
            sub = corridor_mask[sy0:sy1, sx0:sx1]
        if np.any(sub):
            ys, xs = np.where(sub)
            mx = int(round(float(np.mean(xs)))) + sx0
            my = int(round(float(np.mean(ys)))) + sy0
            side_hits.append((side, mx, my, int(len(xs))))

    for idx, (side, mx, my, _cnt) in enumerate(side_hits):
        orient = _orientation_for_side(side, default_orient)
        if orient in ("SW_NE", "NW_SE"):
            side = _side_for_diagonal(orient, mx - pad.cx, my - pad.cy)
        requests.append({
            "side": side,
            "orientation": orient,
            "tx": mx,
            "ty": my,
            "corridor_id": None,
            "priority": idx,
        })

    if not requests:
        # Fallback: single gate facing map center
        dx = (width / 2.0) - pad.cx
        dy = (height / 2.0) - pad.cy
        side = _side_from_vector(dx, dy)
        orient = _orientation_for_side(side, default_orient)
        if orient in ("SW_NE", "NW_SE"):
            side = _side_for_diagonal(orient, dx, dy)
        requests.append({
            "side": side,
            "orientation": orient,
            "tx": pad.cx,
            "ty": pad.cy,
            "corridor_id": None,
            "priority": 0,
        })

    return requests


def _find_mask_hit_on_edge(
    side: str,
    x_min: int,
    x_max: int,
    y_min: int,
    y_max: int,
    road_center_mask: np.ndarray,
    corridor_mask: np.ndarray,
    fallback_x: int,
    fallback_y: int,
) -> tuple[int, int]:
    h, w = corridor_mask.shape
    for mask in (road_center_mask, corridor_mask):
        if side == "N":
            y0, y1 = max(0, y_min - 2), min(h, y_min + 1)
            xs = np.where(np.any(mask[y0:y1, max(0, x_min + 2):min(w, x_max - 1)], axis=0))[0]
            if len(xs) > 0:
                return int(round(float(np.mean(xs)))) + max(0, x_min + 2), y_min
        elif side == "S":
            y0, y1 = max(0, y_max), min(h, y_max + 3)
            xs = np.where(np.any(mask[y0:y1, max(0, x_min + 2):min(w, x_max - 1)], axis=0))[0]
            if len(xs) > 0:
                return int(round(float(np.mean(xs)))) + max(0, x_min + 2), y_max
        elif side == "W":
            x0, x1 = max(0, x_min - 2), min(w, x_min + 1)
            ys = np.where(np.any(mask[max(0, y_min + 2):min(h, y_max - 1), x0:x1], axis=1))[0]
            if len(ys) > 0:
                return x_min, int(round(float(np.mean(ys)))) + max(0, y_min + 2)
        elif side == "E":
            x0, x1 = max(0, x_max), min(w, x_max + 3)
            ys = np.where(np.any(mask[max(0, y_min + 2):min(h, y_max - 1), x0:x1], axis=1))[0]
            if len(ys) > 0:
                return x_max, int(round(float(np.mean(ys)))) + max(0, y_min + 2)
    return fallback_x, fallback_y


def _tiles_respect_clearance(
    tiles: list[tuple[int, int]],
    wall_mask: np.ndarray,
    lane_block_mask: np.ndarray,
    ford_mask: np.ndarray,
    clearance: int,
    allow_lane_overlap: bool = False,
) -> bool:
    h, w = wall_mask.shape
    for tx, ty in tiles:
        if ford_mask[ty, tx]:
            return False
        if not allow_lane_overlap and lane_block_mask[ty, tx]:
            return False
        if clearance > 0:
            x0 = max(0, tx - clearance)
            x1 = min(w, tx + clearance + 1)
            y0 = max(0, ty - clearance)
            y1 = min(h, ty + clearance + 1)
            if np.any(wall_mask[y0:y1, x0:x1]):
                return False
    return True


def _gate_inward_lane_tiles(
    gate_tiles: list[tuple[int, int]],
    side: str,
    width: int,
    height: int,
) -> list[tuple[int, int]]:
    """Return 2-tile-deep inward courtyard tiles behind a gate so entrances never clog."""
    dx, dy = {
        "N": (0, 1),
        "S": (0, -1),
        "W": (1, 0),
        "E": (-1, 0),
        "NW": (1, 1),
        "SE": (-1, -1),
        "NE": (-1, 1),
        "SW": (1, -1),
    }.get(side, (0, 0))
    lane: list[tuple[int, int]] = []
    for gx, gy in gate_tiles:
        for step in (1, 2):
            lx, ly = gx + dx * step, gy + dy * step
            if 0 <= lx < width and 0 <= ly < height:
                lane.append((lx, ly))
    return lane


class SettlementPlanner:
    """Deterministic Escala 3 planner for cities, citadels, camps, and landmarks."""

    @classmethod
    def plan(
        cls,
        *,
        width: int,
        height: int,
        pads: Sequence[Any],
        corridor_mask: np.ndarray,
        road_center_mask: np.ndarray,
        river_mask: np.ndarray,
        ford_mask: np.ndarray,
        map_spec: dict[str, Any] | None = None,
        seed: int = 559,
        urban_clearance_tiles: int = 2,
    ) -> SettlementPlan:
        if width <= 0 or height <= 0:
            raise ValueError(f"Invalid dimensions ({width}, {height})")

        rng = np.random.default_rng(int(seed))
        clearance = max(2, int(urban_clearance_tiles))
        if map_spec:
            abs_policy = map_spec.get("scale_policy", {}).get("absolute", {})
            if "urban_clearance_tiles" in abs_policy:
                clearance = max(2, int(abs_policy["urban_clearance_tiles"]))

        occ = OccupancyGrid(width, height)
        occ.reserve_water(river_mask)

        spec_pads_by_id: dict[str, dict[str, Any]] = {}
        spec_setts_by_id: dict[str, dict[str, Any]] = {}
        if map_spec:
            for sp in map_spec.get("pads", []):
                if "pad_id" in sp:
                    spec_pads_by_id[str(sp["pad_id"])] = sp
            for ss in map_spec.get("settlements", []):
                if "pad_id" in ss:
                    spec_setts_by_id[str(ss["pad_id"])] = ss

        norm_pads: list[_PadNorm] = [
            _normalize_pad(
                p,
                width,
                height,
                spec_pads_by_id.get(str(_get_attr_or_key(p, "pad_id", ""))),
                spec_setts_by_id.get(str(_get_attr_or_key(p, "pad_id", ""))),
            )
            for p in pads
        ]

        units: list[dict[str, Any]] = []
        gates: list[dict[str, Any]] = []
        ring_tiles: dict[str, set[tuple[int, int]]] = {}
        interior_entries: dict[str, tuple[int, int]] = {}

        # Global wall/gate & gate-lane protection masks across all pads
        wall_and_gate_mask = np.zeros((height, width), dtype=bool)
        gate_lane_mask = np.zeros((height, width), dtype=bool)
        pad_box_map: dict[str, tuple[int, int, int, int]] = {}
        pad_gate_interior_seeds: dict[str, list[tuple[int, int]]] = {}
        pad_outer_gate_seeds: dict[str, list[tuple[int, int]]] = {}

        # Phase 1: Fortified wall rings (outer + optional inner citadel) and directional gates
        for pad in norm_pads:
            x_min, x_max, y_min, y_max = _pad_bounds(pad, width, height)
            pad_box_map[pad.pad_id] = (x_min, x_max, y_min, y_max)
            ring_tiles[pad.pad_id] = set()
            pad_gate_interior_seeds[pad.pad_id] = []
            pad_outer_gate_seeds[pad.pad_id] = []

            if not pad.fortified or pad.player_slot <= 0:
                continue

            wall_const = WALL_STYLE_TO_CONST.get(pad.wall_style, 117)
            gate_requests = _detect_corridor_approaches(
                pad,
                x_min,
                x_max,
                y_min,
                y_max,
                corridor_mask,
                road_center_mask,
                map_spec,
                width,
                height,
            )

            # Place outer gates first (avoiding overlapping gates on the same side/tiles)
            chamfer_corners: set[str] = set()
            outer_gate_specs: list[tuple[dict[str, Any], int, float, float, list[tuple[int, int]]]] = []
            used_gate_tiles: set[tuple[int, int]] = set()
            used_sides: set[str] = set()

            for req in gate_requests:
                side = req["side"]
                orient = req["orientation"]
                if side in used_sides:
                    continue
                anchor = _gate_anchor_on_ring(
                    side, orient, req["tx"], req["ty"], x_min, x_max, y_min, y_max
                )
                if anchor is None:
                    # Fallback to orthogonal orientation if corner too tight
                    fallback_side = side[0] if len(side) == 2 else side
                    orient = _orientation_for_side(fallback_side, "auto")
                    anchor = _gate_anchor_on_ring(
                        fallback_side, orient, req["tx"], req["ty"], x_min, x_max, y_min, y_max
                    )
                    side = fallback_side
                if anchor is None:
                    continue

                gate_const = GATE_STYLE_TO_CONST.get(
                    (pad.wall_style, orient),
                    GATE_STYLE_TO_CONST[("STONE_WALL", orient)],
                )
                gtiles = footprint_tiles(anchor[0], anchor[1], gate_const)
                if any(not occ.in_bounds(gx, gy) or occ.water_mask[gy, gx] or ford_mask[gy, gx] for gx, gy in gtiles):
                    continue
                if any((gx, gy) in used_gate_tiles for gx, gy in gtiles):
                    continue
                if not occ.can_place(gate_const, anchor[0], anchor[1]):
                    continue

                if side in ("NW", "NE", "SW", "SE"):
                    chamfer_corners.add(side)
                used_sides.add(side)
                used_gate_tiles.update(gtiles)
                outer_gate_specs.append((req | {"side": side, "orientation": orient}, gate_const, anchor[0], anchor[1], gtiles))

            perimeter = _build_perimeter_tiles(x_min, x_max, y_min, y_max, chamfer_corners)

            # Commit outer gates
            for req, gate_const, gx, gy, gtiles in outer_gate_specs:
                if occ.can_place(gate_const, gx, gy):
                    occ.place(gate_const, gx, gy, pad.player_slot)
                    ring_tiles[pad.pad_id].update(gtiles)
                    for tx, ty in gtiles:
                        wall_and_gate_mask[ty, tx] = True
                    lane = _gate_inward_lane_tiles(gtiles, req["side"], width, height)
                    for lx, ly in lane:
                        gate_lane_mask[ly, lx] = True
                    pad_gate_interior_seeds[pad.pad_id].extend(lane)
                    pad_outer_gate_seeds[pad.pad_id].extend(lane)
                    gates.append({
                        "pad_id": pad.pad_id,
                        "player": pad.player_slot,
                        "unit_const": gate_const,
                        "x": float(gx),
                        "y": float(gy),
                        "orientation": req["orientation"],
                        "corridor_id": req.get("corridor_id"),
                    })
                    units.append({
                        "player": pad.player_slot,
                        "unit_const": gate_const,
                        "x": float(gx),
                        "y": float(gy),
                        "rotation": 0.0,
                        "tag": None,
                        "role": "gate",
                    })

            # Commit outer wall tiles (strictly excluding gate tiles to prevent WALLxGATE stacking)
            for wx, wy in sorted(perimeter):
                if (wx, wy) in used_gate_tiles:
                    continue
                if not occ.in_bounds(wx, wy) or occ.water_mask[wy, wx] or ford_mask[wy, wx]:
                    continue
                ax, ay = anchor_coords(wx + 0.5, wy + 0.5, wall_const)
                if occ.can_place(wall_const, ax, ay):
                    occ.place(wall_const, ax, ay, pad.player_slot)
                    ring_tiles[pad.pad_id].add((wx, wy))
                    wall_and_gate_mask[wy, wx] = True
                    units.append({
                        "player": pad.player_slot,
                        "unit_const": wall_const,
                        "x": float(ax),
                        "y": float(ay),
                        "rotation": 0.0,
                        "tag": None,
                        "role": "wall",
                    })

            # Optional inner citadel ring (inset by clearance + 1 so gap >= clearance)
            if pad.inner_citadel:
                inset = clearance + 1
                ix_min = x_min + inset
                ix_max = x_max - inset
                iy_min = y_min + inset
                iy_max = y_max - inset
                # Ensure inner citadel holds at least a 4x4 centerpiece + clearance*2 around it
                min_inner_span = 4 + 2 * clearance + 2
                if (ix_max - ix_min + 1) >= min_inner_span and (iy_max - iy_min + 1) >= min_inner_span:
                    inner_wall_const = WALL_STYLE_TO_CONST.get(
                        "CITY_WALL" if pad.wall_style == "CITY_WALL" else "FORTIFIED_WALL",
                        wall_const,
                    )
                    inner_style = "CITY_WALL" if inner_wall_const == 370 else "FORTIFIED_WALL"
                    # Pick 1-2 inner gates aligned to outer gates
                    inner_sides_seen: set[str] = set()
                    inner_gate_tiles: set[tuple[int, int]] = set()
                    inner_gate_specs: list[tuple[str, str, int, float, float, list[tuple[int, int]]]] = []

                    primary_requests = outer_gate_specs[:2] if outer_gate_specs else []
                    if not primary_requests:
                        primary_requests = [({"side": "S", "orientation": "W_E"}, 0, float(pad.cx), float(iy_max), [])]

                    for req, _, _, _, _ in primary_requests:
                        side = req["side"]
                        if side in ("NW", "NE", "SW", "SE"):
                            side = side[1] if side in ("NW", "SE") else side[0]
                        if side in inner_sides_seen:
                            continue
                        orient = _orientation_for_side(side, "auto")
                        anchor = _gate_anchor_on_ring(
                            side, orient, pad.cx, pad.cy, ix_min, ix_max, iy_min, iy_max
                        )
                        if anchor is None:
                            continue
                        igate_const = GATE_STYLE_TO_CONST[(inner_style, orient)]
                        igtiles = footprint_tiles(anchor[0], anchor[1], igate_const)
                        if any((gx, gy) in inner_gate_tiles for gx, gy in igtiles):
                            continue
                        if not occ.can_place(igate_const, anchor[0], anchor[1]):
                            continue
                        inner_sides_seen.add(side)
                        inner_gate_tiles.update(igtiles)
                        inner_gate_specs.append((side, orient, igate_const, anchor[0], anchor[1], igtiles))

                    inner_perim = _build_perimeter_tiles(ix_min, ix_max, iy_min, iy_max, set())
                    for side, orient, igate_const, gx, gy, igtiles in inner_gate_specs:
                        if occ.can_place(igate_const, gx, gy):
                            occ.place(igate_const, gx, gy, pad.player_slot)
                            for tx, ty in igtiles:
                                wall_and_gate_mask[ty, tx] = True
                            lane = _gate_inward_lane_tiles(igtiles, side, width, height)
                            for lx, ly in lane:
                                gate_lane_mask[ly, lx] = True
                            pad_gate_interior_seeds[pad.pad_id].extend(lane)
                            gates.append({
                                "pad_id": pad.pad_id,
                                "player": pad.player_slot,
                                "unit_const": igate_const,
                                "x": float(gx),
                                "y": float(gy),
                                "orientation": orient,
                                "corridor_id": None,
                            })
                            units.append({
                                "player": pad.player_slot,
                                "unit_const": igate_const,
                                "x": float(gx),
                                "y": float(gy),
                                "rotation": 0.0,
                                "tag": None,
                                "role": "gate",
                            })

                    for wx, wy in sorted(inner_perim):
                        if (wx, wy) in inner_gate_tiles:
                            continue
                        if not occ.in_bounds(wx, wy) or occ.water_mask[wy, wx] or ford_mask[wy, wx]:
                            continue
                        ax, ay = anchor_coords(wx + 0.5, wy + 0.5, inner_wall_const)
                        if occ.can_place(inner_wall_const, ax, ay):
                            occ.place(inner_wall_const, ax, ay, pad.player_slot)
                            wall_and_gate_mask[wy, wx] = True
                            units.append({
                                "player": pad.player_slot,
                                "unit_const": inner_wall_const,
                                "x": float(ax),
                                "y": float(ay),
                                "rotation": 0.0,
                                "tag": None,
                                "role": "wall",
                            })

        # Helper to safely place a building respecting wall clearance, gate lanes, and OccupancyGrid
        def _try_place_building(
            pad: _PadNorm,
            unit_const: int,
            target_x: float,
            target_y: float,
            *,
            owner: int | None = None,
            tag: str | None = None,
            role: str = "building",
            max_search_radius: int = 6,
            allow_near_wall: bool = False,
        ) -> bool:
            pl_owner = pad.player_slot if owner is None else int(owner)
            x_min, x_max, y_min, y_max = pad_box_map[pad.pad_id]
            eff_clear = 0 if allow_near_wall else (clearance if pad.fortified else 1)

            offsets = [
                (dx, dy)
                for dy in range(-max_search_radius, max_search_radius + 1)
                for dx in range(-max_search_radius, max_search_radius + 1)
            ]
            offsets.sort(key=lambda d: (d[0] * d[0] + d[1] * d[1], abs(d[0]) + abs(d[1]), d[1], d[0]))

            for dx, dy in offsets:
                ax, ay = anchor_coords(target_x + dx, target_y + dy, unit_const)
                tiles = footprint_tiles(ax, ay, unit_const)
                if not tiles or any(not occ.in_bounds(tx, ty) for tx, ty in tiles):
                    continue
                if any(tx < x_min or tx > x_max or ty < y_min or ty > y_max for tx, ty in tiles):
                    continue
                if not _tiles_respect_clearance(
                    tiles,
                    wall_and_gate_mask,
                    gate_lane_mask,
                    ford_mask,
                    eff_clear,
                    allow_lane_overlap=(FOOTPRINT_TABLE[unit_const].occupancy_class == OccupancyClass.NON_COLLIDING),
                ):
                    continue
                if occ.can_place(unit_const, ax, ay):
                    occ.place(unit_const, ax, ay, pl_owner, tag=tag)
                    units.append({
                        "player": pl_owner,
                        "unit_const": int(unit_const),
                        "x": float(ax),
                        "y": float(ay),
                        "rotation": 0.0,
                        "tag": tag,
                        "role": role,
                    })
                    return True
            return False

        # Phase 2: Declared landmark blocks & explicit settlement blocks from map_spec
        placed_landmark_pads: set[str] = set()
        for pad in norm_pads:
            if pad.player_slot <= 0 and not pad.blocks:
                continue
            x_min, x_max, y_min, y_max = pad_box_map[pad.pad_id]

            for blk in pad.blocks:
                uc = _resolve_unit_const(blk)
                if uc is None:
                    continue
                blk_owner = int(blk.get("player_slot", blk.get("player", pad.player_slot)))
                blk_tag = blk.get("tag")
                blk_role = str(blk.get("role") or ("landmark" if blk_tag else "building"))
                count = max(1, int(blk.get("count", 1)))

                if "x" in blk and "y" in blk:
                    tx = float(blk["x"]) * (width - 1) if float(blk["x"]) <= 1.0 else float(blk["x"])
                    ty = float(blk["y"]) * (height - 1) if float(blk["y"]) <= 1.0 else float(blk["y"])
                else:
                    tx = float(pad.cx) + float(blk.get("dx", 0.0))
                    ty = float(pad.cy) + float(blk.get("dy", 0.0))

                for k in range(count):
                    step_x = tx + (k % 3) * 3.0
                    step_y = ty + (k // 3) * 3.0
                    placed = _try_place_building(
                        pad,
                        uc,
                        step_x,
                        step_y,
                        owner=blk_owner,
                        tag=blk_tag if k == 0 else None,
                        role=blk_role,
                        max_search_radius=max(6, max(pad.width, pad.height) // 2),
                    )
                    if placed and uc in (B_TOWN_CENTER, B_CASTLE):
                        placed_landmark_pads.add(pad.pad_id)

        # Phase 3: Style-driven urban quarters, citadels, tactical camps, villages, outposts
        for pad in norm_pads:
            if pad.player_slot <= 0:
                continue

            # Centerpiece if not already placed via blocks
            if pad.pad_id not in placed_landmark_pads:
                if pad.style == "fortified_citadel":
                    center_uc = B_CASTLE
                elif pad.style == "tactical_camp":
                    center_uc = B_BARRACKS
                elif pad.style == "outpost":
                    center_uc = B_WATCH_TOWER
                else:
                    center_uc = B_TOWN_CENTER
                _try_place_building(
                    pad,
                    center_uc,
                    pad.cx + 0.5,
                    pad.cy + 0.5,
                    tag=pad.landmark_tag,
                    role="landmark" if pad.landmark_tag else "centerpiece",
                    max_search_radius=4,
                )

            if pad.style == "fortified_citadel":
                candidates = [
                    (B_TOWN_CENTER, -5.0, 1.0, "production"),
                    (B_BARRACKS, 5.0, -2.0, "production"),
                    (B_STABLE, 5.0, 3.0, "production"),
                    (B_ARCHERY_RANGE, -5.0, -4.0, "production"),
                    (B_BLACKSMITH, 0.0, -5.0, "economy"),
                    (B_HOUSE, -3.0, 5.0, "housing"),
                    (B_HOUSE, 0.0, 5.0, "housing"),
                    (B_HOUSE, 3.0, 5.0, "housing"),
                    (B_WATCH_TOWER, -6.0, -5.0, "defense"),
                    (B_WATCH_TOWER, 6.0, -5.0, "defense"),
                ]
                for uc, dx, dy, role in candidates:
                    _try_place_building(pad, uc, pad.cx + dx, pad.cy + dy, role=role, max_search_radius=4)

            elif pad.style == "urban_quarters":
                # Joana d'Arc M5 style aligned quarters separated by >= 2-tile streets
                candidates = [
                    (B_MARKET, 5.0, 0.0, "economy"),
                    (B_BARRACKS, 5.0, -5.0, "production"),
                    (B_ARCHERY_RANGE, -5.0, -4.0, "production"),
                    (B_STABLE, -5.0, 4.0, "production"),
                    (B_MILL, 0.0, 5.0, "economy"),
                    (B_HOUSE, -6.0, 0.0, "housing"),
                    (B_HOUSE, -6.0, 2.0, "housing"),
                    (B_HOUSE, 6.0, 4.0, "housing"),
                    (B_HOUSE, 6.0, 6.0, "housing"),
                    (B_FARM, 0.0, -5.0, "farm"),
                    (B_FARM, -3.0, 5.0, "farm"),
                ]
                for uc, dx, dy, role in candidates:
                    _try_place_building(pad, uc, pad.cx + dx, pad.cy + dy, role=role, max_search_radius=4)

            elif pad.style == "tactical_camp":
                # Kotyan M3 style camp with deterministic jitter
                camp_slots = [
                    (B_WATCH_TOWER, 3.5, 2.5, "defense"),
                    (B_STABLE, 4.5, -1.5, "production"),
                    (B_HOUSE, -3.5, 2.5, "housing"),
                    (B_HOUSE, -3.5, -2.5, "housing"),
                    (B_HOUSE, 0.5, -4.0, "housing"),
                ]
                for uc, dx, dy, role in camp_slots:
                    jx = float(rng.integers(-1, 2))
                    jy = float(rng.integers(-1, 2))
                    _try_place_building(pad, uc, pad.cx + dx + jx, pad.cy + dy + jy, role=role, max_search_radius=3)

            elif pad.style == "village":
                village_slots = [
                    (B_MARKET, 4.5, 0.5, "economy"),
                    (B_MILL, -4.5, 0.5, "economy"),
                    (B_HOUSE, -4.0, -3.0, "housing"),
                    (B_HOUSE, -4.0, 3.0, "housing"),
                    (B_HOUSE, 4.0, 3.5, "housing"),
                    (B_FARM, 0.0, -4.5, "farm"),
                    (B_FARM, 0.0, 4.5, "farm"),
                ]
                for uc, dx, dy, role in village_slots:
                    _try_place_building(pad, uc, pad.cx + dx, pad.cy + dy, role=role, max_search_radius=4)

            elif pad.style == "outpost":
                for uc, dx, dy, role in (
                    (B_BARRACKS, 2.5, 0.5, "production"),
                    (B_HOUSE, -2.5, 1.5, "housing"),
                ):
                    _try_place_building(pad, uc, pad.cx + dx, pad.cy + dy, role=role, max_search_radius=3)

            # Optional NON_COLLIDING microdecoration (Escala 4) without obstructing lanes
            if pad.microdecor:
                x_min, x_max, y_min, y_max = pad_box_map[pad.pad_id]
                decor_pool = (D_BARRELS, D_CRATES, D_FLAGS[0], D_FLOWERS[0], D_BUSHES[0], D_RUBBLE_1X1)
                decor_budget = max(3, min(8, (pad.width * pad.height) // 45))
                placed_decor = 0
                attempts = 0
                while placed_decor < decor_budget and attempts < decor_budget * 8:
                    attempts += 1
                    dx = int(rng.integers(x_min + 1, max(x_min + 2, x_max)))
                    dy = int(rng.integers(y_min + 1, max(y_min + 2, y_max)))
                    if wall_and_gate_mask[dy, dx] or gate_lane_mask[dy, dx] or ford_mask[dy, dx]:
                        continue
                    duc = int(decor_pool[int(rng.integers(0, len(decor_pool)))])
                    ax, ay = anchor_coords(dx + 0.5, dy + 0.5, duc)
                    if occ.can_place(duc, ax, ay):
                        occ.place(duc, ax, ay, pad.player_slot)
                        units.append({
                            "player": pad.player_slot,
                            "unit_const": duc,
                            "x": float(ax),
                            "y": float(ay),
                            "rotation": 0.0,
                            "tag": None,
                            "role": "microdecor",
                        })
                        placed_decor += 1

        # Phase 4: Guarantee walkable interior_entries[pad_id] inside each pad
        for pad in norm_pads:
            x_min, x_max, y_min, y_max = pad_box_map[pad.pad_id]
            if pad.fortified:
                in_x0, in_x1 = min(x_max, x_min + 1), max(x_min, x_max - 1)
                in_y0, in_y1 = min(y_max, y_min + 1), max(y_min, y_max - 1)
            else:
                in_x0, in_x1 = x_min, x_max
                in_y0, in_y1 = y_min, y_max

            def _is_walkable_interior(tx: int, ty: int) -> bool:
                if not occ.in_bounds(tx, ty):
                    return False
                if tx < in_x0 or tx > in_x1 or ty < in_y0 or ty > in_y1:
                    return False
                if occ.water_mask[ty, tx] or ford_mask[ty, tx]:
                    return False
                return int(occ.kind[ty, tx]) in (OccupancyClass.FREE, OccupancyClass.NON_COLLIDING)

            chosen: tuple[int, int] | None = None
            raw_seeds = pad_outer_gate_seeds.get(pad.pad_id) or pad_gate_interior_seeds.get(pad.pad_id, [])
            seeds_list = [s for s in raw_seeds if _is_walkable_interior(s[0], s[1])]
            if seeds_list:
                # BFS inside pad interior from gate lane seeds with corner rule
                visited: set[tuple[int, int]] = set(seeds_list)
                queue: deque[tuple[int, int]] = deque(seeds_list)
                while queue:
                    qx, qy = queue.popleft()
                    for dx in (-1, 0, 1):
                        for dy in (-1, 0, 1):
                            if dx == 0 and dy == 0:
                                continue
                            nx, ny = qx + dx, qy + dy
                            if (nx, ny) in visited or not _is_walkable_interior(nx, ny):
                                continue
                            if dx != 0 and dy != 0:
                                if not (_is_walkable_interior(qx + dx, qy) and _is_walkable_interior(qx, qy + dy)):
                                    continue
                            visited.add((nx, ny))
                            queue.append((nx, ny))
                if visited:
                    chosen = min(
                        visited,
                        key=lambda p: ((p[0] - pad.cx) ** 2 + (p[1] - pad.cy) ** 2, p[1], p[0]),
                    )

            if chosen is None:
                # Fallback radial scan strictly within interior bounds
                best_d2 = 10**9
                for ty in range(in_y0, in_y1 + 1):
                    for tx in range(in_x0, in_x1 + 1):
                        if _is_walkable_interior(tx, ty):
                            d2 = (tx - pad.cx) ** 2 + (ty - pad.cy) ** 2
                            if d2 < best_d2:
                                best_d2 = d2
                                chosen = (tx, ty)

            if chosen is None:
                ft = occ.find_free_tile(pad.cx, pad.cy, max_radius=max(pad.width, pad.height))
                chosen = ft if ft is not None else (pad.cx, pad.cy)

            interior_entries[pad.pad_id] = chosen

        return SettlementPlan(
            occupancy=occ,
            units=units,
            gates=gates,
            ring_tiles=ring_tiles,
            interior_entries=interior_entries,
        )
