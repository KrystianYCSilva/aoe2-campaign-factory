"""Versioned FOOTPRINT_TABLE and parity-aware tile footprint utilities (v0.3 single source of truth)."""

from __future__ import annotations

import math
from dataclasses import dataclass
from enum import IntEnum


class OccupancyClass(IntEnum):
    """Shared tile occupancy classes for terrain, settlement, and verifier."""

    FREE = 0
    COLLIDING_STATIC = 1
    CHAINABLE = 2
    NON_COLLIDING = 3


@dataclass(frozen=True)
class FootprintSpec:
    """Canonical footprint and collision metadata for a static/Gaia unit_const."""

    unit_const: int
    name: str
    width: int
    height: int
    occupancy_class: OccupancyClass
    chain_subtype: str | None = None
    walkable_in_bfs: bool = False
    gate_orientation: str | None = None
    custom_offsets: tuple[tuple[int, int], ...] | None = None
    is_aquatic: bool = False
    is_ruin: bool = False
    is_blocker: bool = False
    is_tree: bool = False


_SW_NE_OFFSETS: tuple[tuple[int, int], ...] = ((-1, 1), (0, 0), (1, -1), (2, -2))
_NW_SE_OFFSETS: tuple[tuple[int, int], ...] = ((-1, -1), (0, 0), (1, 1), (2, 2))


def _build_footprint_table() -> dict[int, FootprintSpec]:
    specs: list[FootprintSpec] = [
        # --- Buildings 4x4 (COLLIDING_STATIC) ---
        FootprintSpec(109, "TOWN_CENTER", 4, 4, OccupancyClass.COLLIDING_STATIC),
        FootprintSpec(82, "CASTLE", 4, 4, OccupancyClass.COLLIDING_STATIC),
        FootprintSpec(84, "MARKET", 4, 4, OccupancyClass.COLLIDING_STATIC),
        FootprintSpec(209, "UNIVERSITY", 4, 4, OccupancyClass.COLLIDING_STATIC),
        # --- Buildings 3x3 (COLLIDING_STATIC) ---
        FootprintSpec(12, "BARRACKS", 3, 3, OccupancyClass.COLLIDING_STATIC),
        FootprintSpec(87, "ARCHERY_RANGE", 3, 3, OccupancyClass.COLLIDING_STATIC),
        FootprintSpec(101, "STABLE", 3, 3, OccupancyClass.COLLIDING_STATIC),
        FootprintSpec(104, "MONASTERY", 3, 3, OccupancyClass.COLLIDING_STATIC),
        FootprintSpec(103, "BLACKSMITH", 3, 3, OccupancyClass.COLLIDING_STATIC),
        FootprintSpec(49, "SIEGE_WORKSHOP", 3, 3, OccupancyClass.COLLIDING_STATIC),
        FootprintSpec(45, "DOCK", 3, 3, OccupancyClass.COLLIDING_STATIC, is_aquatic=True),
        # --- Buildings 3x3 (NON_COLLIDING, passable ground) ---
        FootprintSpec(50, "FARM", 3, 3, OccupancyClass.NON_COLLIDING, walkable_in_bfs=True),
        # --- Buildings 5x5 (COLLIDING_STATIC) ---
        FootprintSpec(276, "WONDER", 5, 5, OccupancyClass.COLLIDING_STATIC),
        # --- Buildings 2x2 (COLLIDING_STATIC) ---
        FootprintSpec(68, "MILL", 2, 2, OccupancyClass.COLLIDING_STATIC),
        FootprintSpec(70, "HOUSE", 2, 2, OccupancyClass.COLLIDING_STATIC),
        FootprintSpec(562, "LUMBER_CAMP", 2, 2, OccupancyClass.COLLIDING_STATIC),
        FootprintSpec(584, "MINING_CAMP", 2, 2, OccupancyClass.COLLIDING_STATIC),
        # --- Buildings 1x1 (COLLIDING_STATIC) ---
        FootprintSpec(79, "WATCH_TOWER", 1, 1, OccupancyClass.COLLIDING_STATIC),
        FootprintSpec(234, "GUARD_TOWER", 1, 1, OccupancyClass.COLLIDING_STATIC),
        FootprintSpec(235, "KEEP", 1, 1, OccupancyClass.COLLIDING_STATIC),
        FootprintSpec(236, "BOMBARD_TOWER", 1, 1, OccupancyClass.COLLIDING_STATIC),
        FootprintSpec(598, "OUTPOST", 1, 1, OccupancyClass.COLLIDING_STATIC),
        # --- Walls 1x1 (CHAINABLE, chain_subtype="wall") ---
        FootprintSpec(117, "STONE_WALL", 1, 1, OccupancyClass.CHAINABLE, chain_subtype="wall"),
        FootprintSpec(155, "FORTIFIED_WALL", 1, 1, OccupancyClass.CHAINABLE, chain_subtype="wall"),
        FootprintSpec(370, "CITY_WALL", 1, 1, OccupancyClass.CHAINABLE, chain_subtype="wall"),
        FootprintSpec(72, "PALISADE_WALL", 1, 1, OccupancyClass.CHAINABLE, chain_subtype="wall"),
        FootprintSpec(119, "FORTIFIED_PALISADE_WALL", 1, 1, OccupancyClass.CHAINABLE, chain_subtype="wall"),
        FootprintSpec(788, "SEA_WALL", 1, 1, OccupancyClass.CHAINABLE, chain_subtype="wall"),
        FootprintSpec(2678, "FORT_WALL", 1, 1, OccupancyClass.CHAINABLE, chain_subtype="wall"),
        # --- Directional Gates: W_E (4x1, CHAINABLE) ---
        FootprintSpec(659, "GATE_WEST_TO_EAST", 4, 1, OccupancyClass.CHAINABLE, chain_subtype="gate", gate_orientation="W_E"),
        FootprintSpec(1587, "CITY_GATE_WEST_TO_EAST", 4, 1, OccupancyClass.CHAINABLE, chain_subtype="gate", gate_orientation="W_E"),
        FootprintSpec(797, "PALISADE_GATE_WEST_TO_EAST", 4, 1, OccupancyClass.CHAINABLE, chain_subtype="gate", gate_orientation="W_E"),
        FootprintSpec(660, "FORTIFIED_GATE_WEST_TO_EAST", 4, 1, OccupancyClass.CHAINABLE, chain_subtype="gate", gate_orientation="W_E"),
        FootprintSpec(1387, "SEA_GATE_WEST_TO_EAST", 4, 1, OccupancyClass.CHAINABLE, chain_subtype="gate", gate_orientation="W_E"),
        FootprintSpec(2687, "FORT_GATE_WEST_TO_EAST", 4, 1, OccupancyClass.CHAINABLE, chain_subtype="gate", gate_orientation="W_E"),
        # --- Directional Gates: N_S (1x4, CHAINABLE) ---
        FootprintSpec(667, "GATE_NORTH_TO_SOUTH", 1, 4, OccupancyClass.CHAINABLE, chain_subtype="gate", gate_orientation="N_S"),
        FootprintSpec(1591, "CITY_GATE_NORTH_TO_SOUTH", 1, 4, OccupancyClass.CHAINABLE, chain_subtype="gate", gate_orientation="N_S"),
        FootprintSpec(801, "PALISADE_GATE_NORTH_TO_SOUTH", 1, 4, OccupancyClass.CHAINABLE, chain_subtype="gate", gate_orientation="N_S"),
        FootprintSpec(668, "FORTIFIED_GATE_NORTH_TO_SOUTH", 1, 4, OccupancyClass.CHAINABLE, chain_subtype="gate", gate_orientation="N_S"),
        FootprintSpec(1391, "SEA_GATE_NORTH_TO_SOUTH", 1, 4, OccupancyClass.CHAINABLE, chain_subtype="gate", gate_orientation="N_S"),
        FootprintSpec(2691, "FORT_GATE_NORTH_TO_SOUTH", 1, 4, OccupancyClass.CHAINABLE, chain_subtype="gate", gate_orientation="N_S"),
        # --- Directional Gates: SW_NE (diagonal 4 tiles, CHAINABLE) ---
        FootprintSpec(64, "GATE_SOUTHWEST_TO_NORTHEAST", 1, 1, OccupancyClass.CHAINABLE, chain_subtype="gate", gate_orientation="SW_NE", custom_offsets=_SW_NE_OFFSETS),
        FootprintSpec(1579, "CITY_GATE_SOUTHWEST_TO_NORTHEAST", 1, 1, OccupancyClass.CHAINABLE, chain_subtype="gate", gate_orientation="SW_NE", custom_offsets=_SW_NE_OFFSETS),
        FootprintSpec(789, "PALISADE_GATE_SOUTHWEST_TO_NORTHEAST", 1, 1, OccupancyClass.CHAINABLE, chain_subtype="gate", gate_orientation="SW_NE", custom_offsets=_SW_NE_OFFSETS),
        FootprintSpec(63, "FORTIFIED_GATE_SOUTHWEST_TO_NORTHEAST", 1, 1, OccupancyClass.CHAINABLE, chain_subtype="gate", gate_orientation="SW_NE", custom_offsets=_SW_NE_OFFSETS),
        FootprintSpec(1379, "SEA_GATE_SOUTHWEST_TO_NORTHEAST", 1, 1, OccupancyClass.CHAINABLE, chain_subtype="gate", gate_orientation="SW_NE", custom_offsets=_SW_NE_OFFSETS),
        FootprintSpec(2679, "FORT_GATE_SOUTHWEST_TO_NORTHEAST", 1, 1, OccupancyClass.CHAINABLE, chain_subtype="gate", gate_orientation="SW_NE", custom_offsets=_SW_NE_OFFSETS),
        # --- Directional Gates: NW_SE (diagonal 4 tiles, CHAINABLE) ---
        FootprintSpec(88, "GATE_NORTHWEST_TO_SOUTHEAST", 1, 1, OccupancyClass.CHAINABLE, chain_subtype="gate", gate_orientation="NW_SE", custom_offsets=_NW_SE_OFFSETS),
        FootprintSpec(1583, "CITY_GATE_NORTHWEST_TO_SOUTHEAST", 1, 1, OccupancyClass.CHAINABLE, chain_subtype="gate", gate_orientation="NW_SE", custom_offsets=_NW_SE_OFFSETS),
        FootprintSpec(793, "PALISADE_GATE_NORTHWEST_TO_SOUTHEAST", 1, 1, OccupancyClass.CHAINABLE, chain_subtype="gate", gate_orientation="NW_SE", custom_offsets=_NW_SE_OFFSETS),
        FootprintSpec(85, "FORTIFIED_GATE_NORTHWEST_TO_SOUTHEAST", 1, 1, OccupancyClass.CHAINABLE, chain_subtype="gate", gate_orientation="NW_SE", custom_offsets=_NW_SE_OFFSETS),
        FootprintSpec(1383, "SEA_GATE_NORTHWEST_TO_SOUTHEAST", 1, 1, OccupancyClass.CHAINABLE, chain_subtype="gate", gate_orientation="NW_SE", custom_offsets=_NW_SE_OFFSETS),
        FootprintSpec(2683, "FORT_GATE_NORTHWEST_TO_SOUTHEAST", 1, 1, OccupancyClass.CHAINABLE, chain_subtype="gate", gate_orientation="NW_SE", custom_offsets=_NW_SE_OFFSETS),
        # --- Generic Unoriented Gates (1x1, CHAINABLE) ---
        FootprintSpec(487, "GATE", 1, 1, OccupancyClass.CHAINABLE, chain_subtype="gate", gate_orientation="GENERIC"),
        FootprintSpec(792, "PALISADE_GATE", 1, 1, OccupancyClass.CHAINABLE, chain_subtype="gate", gate_orientation="GENERIC"),
        FootprintSpec(488, "FORTIFIED_GATE", 1, 1, OccupancyClass.CHAINABLE, chain_subtype="gate", gate_orientation="GENERIC"),
        # --- Gaia Trees 1x1 (COLLIDING_STATIC) ---
        FootprintSpec(348, "TREE_BAMBOO", 1, 1, OccupancyClass.COLLIDING_STATIC, is_tree=True),
        FootprintSpec(349, "TREE_OAK", 1, 1, OccupancyClass.COLLIDING_STATIC, is_tree=True),
        FootprintSpec(350, "TREE_PINE", 1, 1, OccupancyClass.COLLIDING_STATIC, is_tree=True),
        FootprintSpec(351, "TREE_PALM_FOREST", 1, 1, OccupancyClass.COLLIDING_STATIC, is_tree=True),
        FootprintSpec(411, "TREE_FOREST_OAK", 1, 1, OccupancyClass.COLLIDING_STATIC, is_tree=True),
        FootprintSpec(1250, "TREE_DEAD", 1, 1, OccupancyClass.COLLIDING_STATIC, is_tree=True),
        FootprintSpec(1347, "TREE_CYPRESS", 1, 1, OccupancyClass.COLLIDING_STATIC, is_tree=True),
        FootprintSpec(1348, "TREE_ITALIAN_PINE", 1, 1, OccupancyClass.COLLIDING_STATIC, is_tree=True),
        FootprintSpec(1349, "TREE_OLIVE", 1, 1, OccupancyClass.COLLIDING_STATIC, is_tree=True),
        # --- Gaia Resources 1x1 (COLLIDING_STATIC; RELIC walkable_in_bfs=True) ---
        FootprintSpec(66, "GOLD", 1, 1, OccupancyClass.COLLIDING_STATIC),
        FootprintSpec(102, "STONE", 1, 1, OccupancyClass.COLLIDING_STATIC),
        FootprintSpec(59, "FORAGE", 1, 1, OccupancyClass.COLLIDING_STATIC),
        FootprintSpec(285, "RELIC", 1, 1, OccupancyClass.COLLIDING_STATIC, walkable_in_bfs=True),
        # --- Aquatic Gaia 1x1 (COLLIDING_STATIC, is_aquatic=True) ---
        FootprintSpec(53, "FISH_PERCH", 1, 1, OccupancyClass.COLLIDING_STATIC, is_aquatic=True),
        FootprintSpec(69, "SHORE_FISH", 1, 1, OccupancyClass.COLLIDING_STATIC, is_aquatic=True),
        FootprintSpec(450, "MARLIN_1", 1, 1, OccupancyClass.COLLIDING_STATIC, is_aquatic=True),
        FootprintSpec(451, "MARLIN_2", 1, 1, OccupancyClass.COLLIDING_STATIC, is_aquatic=True),
        FootprintSpec(455, "FISH_DORADO", 1, 1, OccupancyClass.COLLIDING_STATIC, is_aquatic=True),
        FootprintSpec(456, "FISH_SALMON", 1, 1, OccupancyClass.COLLIDING_STATIC, is_aquatic=True),
        FootprintSpec(457, "FISH_TUNA", 1, 1, OccupancyClass.COLLIDING_STATIC, is_aquatic=True),
        FootprintSpec(458, "FISH_SNAPPER", 1, 1, OccupancyClass.COLLIDING_STATIC, is_aquatic=True),
        FootprintSpec(1141, "BOX_TURTLES", 1, 1, OccupancyClass.COLLIDING_STATIC, is_aquatic=True),
        # --- Cliffs 1x1 (CHAINABLE, chain_subtype="cliff") ---
        *[
            FootprintSpec(264 + idx, f"CLIFF_DEFAULT_{idx + 1}", 1, 1, OccupancyClass.CHAINABLE, chain_subtype="cliff")
            for idx in range(9)
        ],
        *[
            FootprintSpec(1849 + idx, f"CLIFF_DESERT_{idx + 1}", 1, 1, OccupancyClass.CHAINABLE, chain_subtype="cliff")
            for idx in range(8)
        ],
        # --- Rocks 1x1 (COLLIDING_STATIC) ---
        FootprintSpec(623, "ROCK_1", 1, 1, OccupancyClass.COLLIDING_STATIC),
        FootprintSpec(1323, "ROCK_2", 1, 1, OccupancyClass.COLLIDING_STATIC),
        # --- Blockers (COLLIDING_STATIC, is_blocker=True) ---
        FootprintSpec(1776, "BLOCKER", 1, 1, OccupancyClass.COLLIDING_STATIC, is_blocker=True),
        FootprintSpec(2423, "BLOCKER_1X3", 1, 3, OccupancyClass.COLLIDING_STATIC, is_blocker=True),
        FootprintSpec(2424, "BLOCKER_3X1", 3, 1, OccupancyClass.COLLIDING_STATIC, is_blocker=True),
        # --- Ruins (COLLIDING_STATIC, is_ruin=True) ---
        FootprintSpec(2350, "MESOPOTAMIAN_RUINS", 2, 2, OccupancyClass.COLLIDING_STATIC, is_ruin=True),
        FootprintSpec(1566, "TEMPLE_RUIN", 3, 3, OccupancyClass.COLLIDING_STATIC, is_ruin=True),
        FootprintSpec(856, "ROMAN_RUINS", 2, 2, OccupancyClass.COLLIDING_STATIC, is_ruin=True),
        FootprintSpec(1784, "INDIAN_RUINS", 2, 2, OccupancyClass.COLLIDING_STATIC, is_ruin=True),
        FootprintSpec(2234, "MEDITERRANEAN_RUINS", 2, 2, OccupancyClass.COLLIDING_STATIC, is_ruin=True),
        FootprintSpec(345, "RUINS", 2, 2, OccupancyClass.COLLIDING_STATIC, is_ruin=True),
        FootprintSpec(1837, "CASTLE_RUINS", 2, 2, OccupancyClass.COLLIDING_STATIC, is_ruin=True),
        FootprintSpec(1838, "CHURCH_RUINS", 2, 2, OccupancyClass.COLLIDING_STATIC, is_ruin=True),
        FootprintSpec(1987, "CHINESE_RUINS", 2, 2, OccupancyClass.COLLIDING_STATIC, is_ruin=True),
        FootprintSpec(2514, "PURU_RUINS", 2, 2, OccupancyClass.COLLIDING_STATIC, is_ruin=True),
        FootprintSpec(2611, "ANDEAN_RUINS", 2, 2, OccupancyClass.COLLIDING_STATIC, is_ruin=True),
        # --- Microdecoration (NON_COLLIDING, walkable_in_bfs=True) ---
        *[
            FootprintSpec(332 + idx, f"FLOWERS_{idx + 1}", 1, 1, OccupancyClass.NON_COLLIDING, walkable_in_bfs=True)
            for idx in range(4)
        ],
        FootprintSpec(709, "BUSH_A", 1, 1, OccupancyClass.NON_COLLIDING, walkable_in_bfs=True),
        FootprintSpec(710, "BUSH_B", 1, 1, OccupancyClass.NON_COLLIDING, walkable_in_bfs=True),
        FootprintSpec(855, "OLD_STONE_HEAD", 1, 1, OccupancyClass.NON_COLLIDING, walkable_in_bfs=True),
        FootprintSpec(859, "FLOWER_BED", 1, 1, OccupancyClass.NON_COLLIDING, walkable_in_bfs=True),
        FootprintSpec(863, "RUBBLE_1X1_X", 1, 1, OccupancyClass.NON_COLLIDING, walkable_in_bfs=True),
        FootprintSpec(1091, "ANIMAL_SKELETON", 1, 1, OccupancyClass.NON_COLLIDING, walkable_in_bfs=True),
        *[
            FootprintSpec(1360 + idx, f"PLANT_{idx + 1}", 1, 1, OccupancyClass.NON_COLLIDING, walkable_in_bfs=True)
            for idx in range(7)
        ],
        FootprintSpec(1499, "BARRELS", 1, 1, OccupancyClass.NON_COLLIDING, walkable_in_bfs=True),
        FootprintSpec(1500, "CRATES", 1, 1, OccupancyClass.NON_COLLIDING, walkable_in_bfs=True),
        *[
            FootprintSpec(600 + idx, f"FLAG_{chr(65 + idx)}", 1, 1, OccupancyClass.NON_COLLIDING, walkable_in_bfs=True)
            for idx in range(5)
        ],
        FootprintSpec(143, "RUBBLE_1X1", 1, 1, OccupancyClass.NON_COLLIDING, walkable_in_bfs=True),
        FootprintSpec(144, "RUBBLE_2X2", 2, 2, OccupancyClass.NON_COLLIDING, walkable_in_bfs=True),
        FootprintSpec(145, "RUBBLE_3X3", 3, 3, OccupancyClass.NON_COLLIDING, walkable_in_bfs=True),
    ]
    return {s.unit_const: s for s in specs}


FOOTPRINT_TABLE: dict[int, FootprintSpec] = _build_footprint_table()

WALL_IDS: frozenset[int] = frozenset(
    k for k, v in FOOTPRINT_TABLE.items() if v.chain_subtype == "wall"
)
GATE_IDS: frozenset[int] = frozenset(
    k for k, v in FOOTPRINT_TABLE.items() if v.chain_subtype == "gate"
)
CLIFF_IDS: frozenset[int] = frozenset(
    k for k, v in FOOTPRINT_TABLE.items() if v.chain_subtype == "cliff"
)
RUIN_IDS: frozenset[int] = frozenset(
    k for k, v in FOOTPRINT_TABLE.items() if v.is_ruin
)
BLOCKER_IDS: frozenset[int] = frozenset(
    k for k, v in FOOTPRINT_TABLE.items() if v.is_blocker
)
TREE_IDS: frozenset[int] = frozenset(
    k for k, v in FOOTPRINT_TABLE.items() if v.is_tree
)
AQUATIC_GAIA_IDS: frozenset[int] = frozenset(
    k for k, v in FOOTPRINT_TABLE.items() if v.is_aquatic and k != 45
)
ROCK_IDS: frozenset[int] = frozenset({623, 1323})
RESOURCE_IDS: frozenset[int] = frozenset({66, 102, 59, 285})
MICRODECOR_IDS: frozenset[int] = frozenset(
    k for k, v in FOOTPRINT_TABLE.items() if v.occupancy_class == OccupancyClass.NON_COLLIDING and k != 50
)

BUILDING_NAME_TO_CONST: dict[str, int] = {
    spec.name: spec.unit_const
    for spec in FOOTPRINT_TABLE.values()
    if spec.occupancy_class in (OccupancyClass.COLLIDING_STATIC, OccupancyClass.NON_COLLIDING)
    and not spec.is_tree
    and not spec.is_ruin
    and not spec.is_blocker
    and spec.unit_const not in ROCK_IDS
    and spec.unit_const not in RESOURCE_IDS
    and spec.unit_const not in AQUATIC_GAIA_IDS
    and spec.unit_const not in MICRODECOR_IDS
}

WALL_STYLE_TO_CONST: dict[str, int] = {
    "STONE_WALL": 117,
    "FORTIFIED_WALL": 155,
    "CITY_WALL": 370,
    "PALISADE_WALL": 72,
    "FORTIFIED_PALISADE_WALL": 119,
    "SEA_WALL": 788,
    "FORT_WALL": 2678,
}

GATE_STYLE_TO_CONST: dict[tuple[str, str], int] = {
    ("STONE_WALL", "W_E"): 659,
    ("STONE_WALL", "N_S"): 667,
    ("STONE_WALL", "SW_NE"): 64,
    ("STONE_WALL", "NW_SE"): 88,
    ("FORTIFIED_WALL", "W_E"): 660,
    ("FORTIFIED_WALL", "N_S"): 668,
    ("FORTIFIED_WALL", "SW_NE"): 63,
    ("FORTIFIED_WALL", "NW_SE"): 85,
    ("CITY_WALL", "W_E"): 1587,
    ("CITY_WALL", "N_S"): 1591,
    ("CITY_WALL", "SW_NE"): 1579,
    ("CITY_WALL", "NW_SE"): 1583,
    ("PALISADE_WALL", "W_E"): 797,
    ("PALISADE_WALL", "N_S"): 801,
    ("PALISADE_WALL", "SW_NE"): 789,
    ("PALISADE_WALL", "NW_SE"): 793,
    ("FORTIFIED_PALISADE_WALL", "W_E"): 797,
    ("FORTIFIED_PALISADE_WALL", "N_S"): 801,
    ("FORTIFIED_PALISADE_WALL", "SW_NE"): 789,
    ("FORTIFIED_PALISADE_WALL", "NW_SE"): 793,
    ("SEA_WALL", "W_E"): 1387,
    ("SEA_WALL", "N_S"): 1391,
    ("SEA_WALL", "SW_NE"): 1379,
    ("SEA_WALL", "NW_SE"): 1383,
    ("FORT_WALL", "W_E"): 2687,
    ("FORT_WALL", "N_S"): 2691,
    ("FORT_WALL", "SW_NE"): 2679,
    ("FORT_WALL", "NW_SE"): 2683,
}


def get_footprint_spec(unit_const: int, *, unit_name: str | None = None) -> FootprintSpec | None:
    """Look up a FootprintSpec by unit_const, falling back to TREE_* heuristic if name given."""
    spec = FOOTPRINT_TABLE.get(int(unit_const))
    if spec is not None:
        return spec
    if unit_name and unit_name.upper().startswith("TREE_"):
        return FootprintSpec(
            int(unit_const),
            unit_name.upper(),
            1,
            1,
            OccupancyClass.COLLIDING_STATIC,
            is_tree=True,
        )
    return None


def is_static_unit_const(unit_const: int, *, unit_name: str | None = None) -> bool:
    """Return True if unit_const represents a static building, wall, gate, cliff, Gaia, or decor."""
    return get_footprint_spec(unit_const, unit_name=unit_name) is not None


def is_mobile_unit_const(unit_const: int, *, unit_name: str | None = None) -> bool:
    """Return True if unit_const is a mobile unit (not in static FOOTPRINT_TABLE)."""
    return not is_static_unit_const(unit_const, unit_name=unit_name)


def anchor_coords(
    cx: float,
    cy: float,
    unit_const: int | None = None,
    *,
    width: int | None = None,
    height: int | None = None,
) -> tuple[float, float]:
    """Compute AoE2 DE placement anchor (x, y) from desired center using axis parity rules.

    For axis size S:
      - S % 2 == 0 -> float(round(c))
      - S % 2 == 1 -> math.floor(c) + 0.5
    Diagonal gates (SW_NE / NW_SE) anchor at (math.floor(cx) + 0.5, math.floor(cy) + 0.5).
    """
    spec = FOOTPRINT_TABLE.get(int(unit_const)) if unit_const is not None else None
    if spec is not None and spec.custom_offsets is not None:
        return (math.floor(cx) + 0.5, math.floor(cy) + 0.5)

    w = int(width) if width is not None else (spec.width if spec is not None else 1)
    h = int(height) if height is not None else (spec.height if spec is not None else 1)

    ax = float(round(cx)) if w % 2 == 0 else (math.floor(cx) + 0.5)
    ay = float(round(cy)) if h % 2 == 0 else (math.floor(cy) + 0.5)
    return (ax, ay)


def footprint_tiles(
    x: float,
    y: float,
    unit_const: int | None = None,
    width: int | None = None,
    height: int | None = None,
) -> list[tuple[int, int]]:
    """Return all covered (tx, ty) tile coordinates for an object placed at (x, y)."""
    spec = FOOTPRINT_TABLE.get(int(unit_const)) if unit_const is not None else None
    if spec is not None and spec.custom_offsets is not None and width is None and height is None:
        bx = math.floor(x)
        by = math.floor(y)
        return [(bx + dx, by + dy) for dx, dy in spec.custom_offsets]

    w = int(width) if width is not None else (spec.width if spec is not None else 1)
    h = int(height) if height is not None else (spec.height if spec is not None else 1)

    if w % 2 == 0:
        bx = int(round(x))
        xs = range(bx - w // 2, bx + w // 2)
    else:
        bx = math.floor(x)
        xs = range(bx - w // 2, bx + w // 2 + 1)

    if h % 2 == 0:
        by = int(round(y))
        ys = range(by - h // 2, by + h // 2)
    else:
        by = math.floor(y)
        ys = range(by - h // 2, by + h // 2 + 1)

    return [(tx, ty) for ty in ys for tx in xs]
