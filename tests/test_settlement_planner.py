"""Unit and integration tests for settlement footprints, OccupancyGrid, and SettlementPlanner."""

from __future__ import annotations

import json
import math
from collections import deque
from pathlib import Path

import numpy as np
import pytest

from aoe2_factory.settlement import (
    FOOTPRINT_TABLE,
    OccupancyClass,
    OccupancyGrid,
    SettlementPlanner,
    anchor_coords,
    footprint_tiles,
    is_mobile_unit_const,
    is_static_unit_const,
)


def _load_enum_snapshot() -> dict:
    root = Path(__file__).resolve().parents[1]
    return json.loads((root / "schemas" / "enum_snapshot_0.9.1.json").read_text(encoding="utf-8"))


def _corner_rule_bfs_reachable(
    passable: np.ndarray,
    starts: list[tuple[int, int]],
    target: tuple[int, int],
) -> bool:
    """8-connected BFS enforcing corner rule: diagonal (dx, dy) needs (x+dx, y) and (x, y+dy) passable."""
    h, w = passable.shape
    visited = np.zeros((h, w), dtype=bool)
    queue: deque[tuple[int, int]] = deque()
    for sx, sy in starts:
        if 0 <= sx < w and 0 <= sy < h and passable[sy, sx] and not visited[sy, sx]:
            visited[sy, sx] = True
            queue.append((sx, sy))

    while queue:
        cx, cy = queue.popleft()
        if (cx, cy) == target:
            return True
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                if dx == 0 and dy == 0:
                    continue
                nx, ny = cx + dx, cy + dy
                if not (0 <= nx < w and 0 <= ny < h) or visited[ny, nx]:
                    continue
                if not passable[ny, nx]:
                    continue
                if dx != 0 and dy != 0:
                    if not (passable[cy, cx + dx] and passable[cy + dy, cx]):
                        continue
                visited[ny, nx] = True
                queue.append((nx, ny))
    return False


def test_footprint_table_covers_enum_snapshot() -> None:
    snap = _load_enum_snapshot()
    enums = snap["enums"]

    for name, uid in enums["WallIds"].items():
        assert uid in FOOTPRINT_TABLE, f"Missing wall {name}={uid}"
        spec = FOOTPRINT_TABLE[uid]
        assert spec.occupancy_class == OccupancyClass.CHAINABLE
        assert spec.chain_subtype == "wall"

    for name, uid in enums["GateIds"].items():
        assert uid in FOOTPRINT_TABLE, f"Missing gate {name}={uid}"
        spec = FOOTPRINT_TABLE[uid]
        assert spec.occupancy_class == OccupancyClass.CHAINABLE
        assert spec.chain_subtype == "gate"

    for name, uid in enums["RuinIds"].items():
        assert uid in FOOTPRINT_TABLE, f"Missing ruin {name}={uid}"
        spec = FOOTPRINT_TABLE[uid]
        assert spec.occupancy_class == OccupancyClass.COLLIDING_STATIC
        assert spec.is_ruin is True
        if uid == 1566:
            assert (spec.width, spec.height) == (3, 3)
        else:
            assert (spec.width, spec.height) == (2, 2)

    assert FOOTPRINT_TABLE[285].walkable_in_bfs is True  # RELIC
    assert FOOTPRINT_TABLE[50].occupancy_class == OccupancyClass.NON_COLLIDING  # FARM
    assert FOOTPRINT_TABLE[50].walkable_in_bfs is True
    assert FOOTPRINT_TABLE[53].is_aquatic is True  # FISH_PERCH
    assert (FOOTPRINT_TABLE[1776].width, FOOTPRINT_TABLE[1776].height) == (1, 1)
    assert (FOOTPRINT_TABLE[2423].width, FOOTPRINT_TABLE[2423].height) == (1, 3)
    assert (FOOTPRINT_TABLE[2424].width, FOOTPRINT_TABLE[2424].height) == (3, 1)

    assert is_static_unit_const(109) is True
    assert is_static_unit_const(349) is True
    assert is_mobile_unit_const(83) is True   # Villager
    assert is_mobile_unit_const(38) is True   # Knight
    assert is_mobile_unit_const(1499) is False  # BARRELS decor is static non-colliding


def test_parity_anchoring_and_gate_footprints() -> None:
    # 4x4 building -> even (.0)
    ax, ay = anchor_coords(20.4, 30.2, 109)
    assert (ax, ay) == (20.0, 30.0)
    tiles_4x4 = footprint_tiles(ax, ay, 109)
    assert len(tiles_4x4) == 16
    assert set(tiles_4x4) == {(x, y) for y in range(28, 32) for x in range(18, 22)}

    # 3x3 building -> odd (.5)
    bx, by = anchor_coords(20.2, 30.8, 12)
    assert (bx, by) == (20.5, 30.5)
    tiles_3x3 = footprint_tiles(bx, by, 12)
    assert len(tiles_3x3) == 9
    assert set(tiles_3x3) == {(x, y) for y in range(29, 32) for x in range(19, 22)}

    # W_E gate (4x1)
    gx, gy = anchor_coords(10.1, 15.7, 659)
    assert (gx, gy) == (10.0, 15.5)
    assert footprint_tiles(gx, gy, 659) == [(8, 15), (9, 15), (10, 15), (11, 15)]

    # N_S gate (1x4)
    gx_ns, gy_ns = anchor_coords(10.7, 15.1, 667)
    assert (gx_ns, gy_ns) == (10.5, 15.0)
    assert footprint_tiles(gx_ns, gy_ns, 667) == [(10, 13), (10, 14), (10, 15), (10, 16)]

    # SW_NE diagonal gate (4 diagonal tiles)
    gx_sw, gy_sw = anchor_coords(10.2, 10.9, 64)
    assert (gx_sw, gy_sw) == (10.5, 10.5)
    assert footprint_tiles(gx_sw, gy_sw, 64) == [(9, 11), (10, 10), (11, 9), (12, 8)]

    # NW_SE diagonal gate (4 diagonal tiles)
    gx_nw, gy_nw = anchor_coords(10.8, 10.1, 88)
    assert (gx_nw, gy_nw) == (10.5, 10.5)
    assert footprint_tiles(gx_nw, gy_nw, 88) == [(9, 9), (10, 10), (11, 11), (12, 12)]


def test_occupancy_grid_collision_matrix() -> None:
    occ = OccupancyGrid(32, 32)
    water = np.zeros((32, 32), dtype=bool)
    water[28:, :] = True
    occ.reserve_water(water)

    # Reject terrestrial building on water, allow FISH on water
    assert occ.can_place(70, 5.0, 30.0) is False
    assert occ.can_place(53, 5.5, 30.5) is True
    occ.place(53, 5.5, 30.5, owner=0)
    assert occ.can_place(53, 5.5, 30.5) is False  # same-tile fish overlap rejected

    # COLLIDING_STATIC x COLLIDING_STATIC rejected
    occ.place(109, 10.0, 10.0, owner=1)  # covers 8..11 x 8..11
    assert occ.can_place(70, 10.0, 10.0) is False
    assert occ.can_place(70, 12.0, 10.0) is False  # touches x=11 (11, 12 ->Wait: 12.0 2x2 covers 11..12!)
    assert occ.can_place(70, 13.0, 10.0) is True   # covers 12..13 -> adjacent, no overlap

    # CHAINABLE chaining vs same-tile stacking
    occ.place(117, 15.5, 20.5, owner=1)  # STONE_WALL at (15, 20)
    assert occ.can_place(117, 15.5, 20.5) is False  # WALL x WALL same tile rejected
    assert occ.can_place(659, 16.0, 20.5) is False  # GATE covering (14..17, 20) overlaps (15, 20)
    assert occ.can_place(117, 16.5, 20.5) is True   # adjacent WALL allowed
    assert occ.can_place(659, 18.0, 20.5) is True   # GATE at (16..19, 20) adjacent to (15, 20)
    occ.place(659, 18.0, 20.5, owner=1)
    assert occ.can_place(659, 18.0, 20.5) is False  # GATE x GATE rejected
    assert occ.can_place(117, 17.5, 20.5) is False  # WALL x GATE rejected

    # CLIFF same-tile rejected, adjacent allowed
    occ.place(264, 5.5, 5.5, owner=0)
    assert occ.can_place(265, 5.5, 5.5) is False
    assert occ.can_place(265, 6.5, 5.5) is True

    # NON_COLLIDING allowed on FREE and NON_COLLIDING, rejected on COLLIDING_STATIC/CHAINABLE/WATER
    assert occ.can_place(1499, 22.5, 22.5) is True
    occ.place(1499, 22.5, 22.5, owner=1)
    assert occ.can_place(332, 22.5, 22.5) is True  # NON_COLLIDING on NON_COLLIDING allowed
    assert occ.can_place(1499, 10.5, 10.5) is False  # on COLLIDING_STATIC rejected
    assert occ.can_place(1499, 15.5, 20.5) is False  # on WALL rejected
    assert occ.can_place(1499, 17.5, 20.5) is False  # on GATE rejected
    assert occ.can_place(1499, 5.5, 29.5) is False   # on WATER rejected

    # Mobile tile finder never returns occupied/water tiles
    free_xy = occ.find_free_tile(10, 10, max_radius=8)
    assert free_xy is not None
    assert occ.kind[free_xy[1], free_xy[0]] in (OccupancyClass.FREE, OccupancyClass.NON_COLLIDING)

    # NPZ array export dtypes
    npz_arrays = occ.to_npz_arrays()
    assert npz_arrays["occupancy_kind"].dtype == np.uint8
    assert npz_arrays["footprint_owner"].dtype == np.int16


@pytest.mark.parametrize("map_size", [144, 240, 480])
def test_settlement_planner_multi_size_fortified_and_deterministic(map_size: int) -> None:
    scale = map_size / 240.0
    p1_cx, p1_cy = int(round(44 * scale)), int(round(196 * scale))
    p2_cx, p2_cy = int(round(196 * scale)), int(round(44 * scale))
    p5_cx, p5_cy = int(round(178 * scale)), int(round(138 * scale))

    pads = [
        {"pad_id": "anshan", "player_slot": 1, "cx": p1_cx, "cy": p1_cy, "width": 22, "height": 18, "elevation": 1},
        {"pad_id": "ecbatana", "player_slot": 2, "cx": p2_cx, "cy": p2_cy, "width": 24, "height": 20, "elevation": 3},
        {"pad_id": "zagros_clans", "player_slot": 5, "cx": p5_cx, "cy": p5_cy, "width": 16, "height": 14, "elevation": 2},
    ]

    corridor_mask = np.zeros((map_size, map_size), dtype=bool)
    road_center_mask = np.zeros((map_size, map_size), dtype=bool)
    river_mask = np.zeros((map_size, map_size), dtype=bool)
    ford_mask = np.zeros((map_size, map_size), dtype=bool)

    # Simple corridor band connecting Anshan -> Ecbatana
    for t in np.linspace(0.0, 1.0, map_size * 2):
        rx = int(round(p1_cx + (p2_cx - p1_cx) * t))
        ry = int(round(p1_cy + (p2_cy - p1_cy) * t))
        corridor_mask[max(0, ry - 4):min(map_size, ry + 5), max(0, rx - 4):min(map_size, rx + 5)] = True
        road_center_mask[ry, rx] = True

    map_spec = {
        "pads": [
            {"pad_id": "anshan", "player_slot": 1, "fortified": True, "wall_style": "STONE_WALL"},
            {"pad_id": "ecbatana", "player_slot": 2, "fortified": True, "wall_style": "CITY_WALL"},
            {"pad_id": "zagros_clans", "player_slot": 5, "fortified": False},
        ],
        "corridors": [
            {
                "corridor_id": "west_pass",
                "from_pad": "anshan",
                "to_pad": "ecbatana",
                "waypoints": [
                    [p1_cx / (map_size - 1), p1_cy / (map_size - 1)],
                    [0.5, 0.5],
                    [p2_cx / (map_size - 1), p2_cy / (map_size - 1)],
                ],
            }
        ],
        "settlements": [
            {
                "settlement_id": "anshan_city",
                "pad_id": "anshan",
                "style": "urban_quarters",
                "fortified": True,
                "microdecor": True,
                "blocks": [
                    {"building": "TOWN_CENTER", "tag": "anshan_tc", "dx": 0.0, "dy": 0.0},
                ],
            },
            {
                "settlement_id": "ecbatana_citadel",
                "pad_id": "ecbatana",
                "style": "fortified_citadel",
                "fortified": True,
                "inner_citadel": True,
                "microdecor": True,
                "blocks": [
                    {"building": "CASTLE", "tag": "ecbatana_castle", "dx": 0.0, "dy": 0.0},
                ],
            },
            {
                "settlement_id": "zagros_camp",
                "pad_id": "zagros_clans",
                "style": "tactical_camp",
                "fortified": False,
                "blocks": [
                    {"building": "WATCH_TOWER", "player_slot": 2, "tag": "zagros_pass_tower", "dx": -3.5, "dy": -2.5},
                ],
            },
        ],
    }

    plan_a = SettlementPlanner.plan(
        width=map_size,
        height=map_size,
        pads=pads,
        corridor_mask=corridor_mask,
        road_center_mask=road_center_mask,
        river_mask=river_mask,
        ford_mask=ford_mask,
        map_spec=map_spec,
        seed=559,
        urban_clearance_tiles=2,
    )
    plan_b = SettlementPlanner.plan(
        width=map_size,
        height=map_size,
        pads=pads,
        corridor_mask=corridor_mask,
        road_center_mask=road_center_mask,
        river_mask=river_mask,
        ford_mask=ford_mask,
        map_spec=map_spec,
        seed=559,
        urban_clearance_tiles=2,
    )

    # Deterministic reproducibility
    assert plan_a.units == plan_b.units
    assert plan_a.gates == plan_b.gates
    assert plan_a.interior_entries == plan_b.interior_entries
    assert np.array_equal(plan_a.occupancy.kind, plan_b.occupancy.kind)

    # Landmarks placed with symbolic tags
    tags = {u["tag"] for u in plan_a.units if u.get("tag")}
    assert {"anshan_tc", "ecbatana_castle", "zagros_pass_tower"}.issubset(tags)

    # Re-verify zero collisions on a fresh OccupancyGrid
    verify_occ = OccupancyGrid(map_size, map_size)
    verify_occ.reserve_water(river_mask)
    for u in plan_a.units:
        assert verify_occ.can_place(u["unit_const"], u["x"], u["y"]) is True, f"Collision on {u}"
        verify_occ.place(u["unit_const"], u["x"], u["y"], owner=u["player"], tag=u["tag"])

    # Verify walkable interior_entries and urban clearance >= 2 inside fortified walls
    for pid in ("anshan", "ecbatana", "zagros_clans"):
        ex, ey = plan_a.interior_entries[pid]
        assert int(plan_a.occupancy.kind[ey, ex]) in (OccupancyClass.FREE, OccupancyClass.NON_COLLIDING)

    # Urban clearance >= 2 between wall/gate tiles and COLLIDING_STATIC buildings
    wall_gate_tiles = {
        (tx, ty)
        for u in plan_a.units
        if u["role"] in ("wall", "gate")
        for tx, ty in footprint_tiles(u["x"], u["y"], u["unit_const"])
    }
    for u in plan_a.units:
        if u["role"] not in ("wall", "gate", "microdecor", "farm"):
            spec = FOOTPRINT_TABLE[u["unit_const"]]
            if spec.occupancy_class == OccupancyClass.COLLIDING_STATIC:
                # Only fortified pads enforce urban_clearance_tiles >= 2 around walls
                for tx, ty in footprint_tiles(u["x"], u["y"], u["unit_const"]):
                    for wx, wy in wall_gate_tiles:
                        if max(abs(tx - wx), abs(ty - wy)) <= 2:
                            pytest.fail(f"Building {u} tile {(tx, ty)} violates clearance >= 2 from wall/gate {(wx, wy)}")

    # Verify 8-closed rings via corner-rule BFS (blocked when gates closed, reachable when open)
    for pid in ("anshan", "ecbatana"):
        assert len(plan_a.ring_tiles[pid]) > 0
        # Build passability with gates CLOSED (walls + gates + colliding_static impassable)
        passable_closed = np.ones((map_size, map_size), dtype=bool)
        for u in plan_a.units:
            spec = FOOTPRINT_TABLE[u["unit_const"]]
            if spec.walkable_in_bfs:
                continue
            for tx, ty in footprint_tiles(u["x"], u["y"], u["unit_const"]):
                passable_closed[ty, tx] = False

        outside_seed = [(1, 1), (map_size - 2, map_size - 2)]
        assert _corner_rule_bfs_reachable(passable_closed, outside_seed, plan_a.interior_entries[pid]) is False

        # Open gates for this pad -> interior_entry MUST be reachable from outside
        passable_open = passable_closed.copy()
        for g in plan_a.gates:
            if g["pad_id"] == pid:
                for tx, ty in footprint_tiles(g["x"], g["y"], g["unit_const"]):
                    passable_open[ty, tx] = True
        assert _corner_rule_bfs_reachable(passable_open, outside_seed, plan_a.interior_entries[pid]) is True


def test_diagonal_gates_8_closed_corner_rule() -> None:
    size = 64
    empty = np.zeros((size, size), dtype=bool)
    pads = [{"pad_id": "diag_fort", "player_slot": 1, "cx": 32, "cy": 32, "width": 20, "height": 20}]
    map_spec = {
        "pads": [
            {
                "pad_id": "diag_fort",
                "player_slot": 1,
                "fortified": True,
                "wall_style": "STONE_WALL",
                "gates": [
                    {"orientation": "SW_NE", "side": "NW"},
                    {"orientation": "NW_SE", "side": "SE"},
                ],
            }
        ],
        "corridors": [],
    }
    # Note: NW_SE goes on NE/SW corners, SW_NE goes on NW/SE corners -> test SW_NE on NW and NW_SE on NE
    map_spec["pads"][0]["gates"][1] = {"orientation": "NW_SE", "side": "NE"}

    plan = SettlementPlanner.plan(
        width=size,
        height=size,
        pads=pads,
        corridor_mask=empty,
        road_center_mask=empty,
        river_mask=empty,
        ford_mask=empty,
        map_spec=map_spec,
        seed=77,
    )
    assert {g["orientation"] for g in plan.gates} == {"SW_NE", "NW_SE"}

    passable_closed = np.ones((size, size), dtype=bool)
    for u in plan.units:
        if FOOTPRINT_TABLE[u["unit_const"]].walkable_in_bfs:
            continue
        for tx, ty in footprint_tiles(u["x"], u["y"], u["unit_const"]):
            passable_closed[ty, tx] = False

    entry = plan.interior_entries["diag_fort"]
    assert _corner_rule_bfs_reachable(passable_closed, [(2, 2)], entry) is False

    passable_open = passable_closed.copy()
    for g in plan.gates:
        for tx, ty in footprint_tiles(g["x"], g["y"], g["unit_const"]):
            passable_open[ty, tx] = True
    assert _corner_rule_bfs_reachable(passable_open, [(2, 2)], entry) is True
