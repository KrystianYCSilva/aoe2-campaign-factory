"""Shared OccupancyGrid enforcing v0.3 collision rules across terrain, settlement, and Gaia."""

from __future__ import annotations

import math
from typing import Any, Iterable

import numpy as np

from aoe2_factory.settlement.footprints import (
    FOOTPRINT_TABLE,
    OccupancyClass,
    anchor_coords,
    footprint_tiles,
)

CHAIN_SUBTYPE_NONE = 0
CHAIN_SUBTYPE_WALL = 1
CHAIN_SUBTYPE_GATE = 2
CHAIN_SUBTYPE_CLIFF = 3

CHAIN_SUBTYPE_MAP: dict[str | None, int] = {
    None: CHAIN_SUBTYPE_NONE,
    "wall": CHAIN_SUBTYPE_WALL,
    "gate": CHAIN_SUBTYPE_GATE,
    "cliff": CHAIN_SUBTYPE_CLIFF,
}


class OccupancyGrid:
    """2D tile occupancy grid tracking OccupancyClass, owner, chainable subtype, and water."""

    def __init__(self, width: int, height: int) -> None:
        if width <= 0 or height <= 0:
            raise ValueError(f"OccupancyGrid dimensions must be positive, got ({width}, {height})")
        self.width = int(width)
        self.height = int(height)
        self.kind = np.zeros((self.height, self.width), dtype=np.uint8)
        self.owner = np.full((self.height, self.width), -1, dtype=np.int16)
        self.chain_subtype = np.zeros((self.height, self.width), dtype=np.uint8)
        self.water_mask = np.zeros((self.height, self.width), dtype=bool)
        self._static_object_mask = np.zeros((self.height, self.width), dtype=bool)
        self._farm_mask = np.zeros((self.height, self.width), dtype=bool)
        self.mobile_mask = np.zeros((self.height, self.width), dtype=bool)
        self.placements: list[dict[str, Any]] = []

    def in_bounds(self, x: int, y: int) -> bool:
        """Return True iff integer tile (x, y) lies inside grid bounds."""
        return 0 <= x < self.width and 0 <= y < self.height

    def reserve_water(self, water_mask: np.ndarray) -> None:
        """Mark impassable water tiles as COLLIDING_STATIC water reservations."""
        mask = np.asarray(water_mask, dtype=bool)
        if mask.shape != (self.height, self.width):
            raise ValueError(
                f"water_mask shape {mask.shape} does not match grid ({self.height}, {self.width})"
            )
        self.water_mask |= mask
        self.kind[mask] = np.uint8(OccupancyClass.COLLIDING_STATIC)
        unowned_water = mask & (self.owner < 0)
        self.owner[unowned_water] = np.int16(0)

    def can_place(
        self,
        unit_const: int,
        x: float,
        y: float,
        *,
        allow_water: bool = False,
    ) -> bool:
        """Check whether placing unit_const at (x, y) obeys the v0.3 collision matrix."""
        spec = FOOTPRINT_TABLE.get(int(unit_const))
        if spec is None:
            # Mobile unit: 1x1 tile, must be FREE or NON_COLLIDING and not water
            tx = math.floor(x)
            ty = math.floor(y)
            if not self.in_bounds(tx, ty):
                return False
            if self.water_mask[ty, tx] and not allow_water:
                return False
            return int(self.kind[ty, tx]) in (
                OccupancyClass.FREE,
                OccupancyClass.NON_COLLIDING,
            )

        tiles = footprint_tiles(x, y, int(unit_const))
        if not tiles or any(not self.in_bounds(tx, ty) for tx, ty in tiles):
            return False

        if spec.occupancy_class == OccupancyClass.COLLIDING_STATIC:
            if spec.is_aquatic:
                if int(unit_const) == 45:  # DOCK: shore/water, at least one water tile unless allow_water
                    has_water = False
                    for tx, ty in tiles:
                        if self._static_object_mask[ty, tx] or self.chain_subtype[ty, tx] != 0:
                            return False
                        if self.water_mask[ty, tx]:
                            has_water = True
                        elif int(self.kind[ty, tx]) != OccupancyClass.FREE:
                            return False
                    return has_water or allow_water
                # Aquatic Gaia (FISH_*, SHORE_FISH, BOX_TURTLES) requires water
                for tx, ty in tiles:
                    if not self.water_mask[ty, tx] and not allow_water:
                        return False
                    if self._static_object_mask[ty, tx] or self.chain_subtype[ty, tx] != 0:
                        return False
                return True

            for tx, ty in tiles:
                if self.water_mask[ty, tx]:
                    if not allow_water:
                        return False
                    if self._static_object_mask[ty, tx] or self.chain_subtype[ty, tx] != 0:
                        return False
                else:
                    if int(self.kind[ty, tx]) != OccupancyClass.FREE:
                        return False
            return True

        if spec.occupancy_class == OccupancyClass.CHAINABLE:
            for tx, ty in tiles:
                if self.water_mask[ty, tx] and not allow_water:
                    return False
                if self._static_object_mask[ty, tx]:
                    return False
                if self.chain_subtype[ty, tx] != CHAIN_SUBTYPE_NONE:
                    # Forbids WALLxWALL, GATExGATE, WALLxGATE, CLIFFxCLIFF, WALL/GATExCLIFF
                    return False
                if int(self.kind[ty, tx]) != OccupancyClass.FREE:
                    if not (allow_water and self.water_mask[ty, tx]):
                        return False
            return True

        # OccupancyClass.NON_COLLIDING
        for tx, ty in tiles:
            if self.water_mask[ty, tx] and not allow_water:
                return False
            if int(self.kind[ty, tx]) not in (
                OccupancyClass.FREE,
                OccupancyClass.NON_COLLIDING,
            ):
                return False
            if int(unit_const) == 50 and self._farm_mask[ty, tx]:
                return False
        return True

    def place(
        self,
        unit_const: int,
        x: float,
        y: float,
        owner: int,
        *,
        tag: str | None = None,
        allow_water: bool = False,
    ) -> list[tuple[int, int]]:
        """Validate and commit placement of unit_const at (x, y) into the grid."""
        if not self.can_place(unit_const, x, y, allow_water=allow_water):
            raise ValueError(
                f"Cannot place unit_const={unit_const} at ({x}, {y}): collision or out of bounds"
            )

        spec = FOOTPRINT_TABLE.get(int(unit_const))
        if spec is None:
            tx = math.floor(x)
            ty = math.floor(y)
            tiles = [(tx, ty)]
            self.mobile_mask[ty, tx] = True
            self.placements.append({
                "unit_const": int(unit_const),
                "x": float(x),
                "y": float(y),
                "owner": int(owner),
                "tag": tag,
                "tiles": tiles,
            })
            return tiles

        tiles = footprint_tiles(x, y, int(unit_const))
        if spec.occupancy_class == OccupancyClass.COLLIDING_STATIC:
            for tx, ty in tiles:
                self.kind[ty, tx] = np.uint8(OccupancyClass.COLLIDING_STATIC)
                self.owner[ty, tx] = np.int16(owner)
                self._static_object_mask[ty, tx] = True
        elif spec.occupancy_class == OccupancyClass.CHAINABLE:
            sub = CHAIN_SUBTYPE_MAP.get(spec.chain_subtype, CHAIN_SUBTYPE_NONE)
            for tx, ty in tiles:
                self.kind[ty, tx] = np.uint8(OccupancyClass.CHAINABLE)
                self.owner[ty, tx] = np.int16(owner)
                self.chain_subtype[ty, tx] = np.uint8(sub)
        else:  # OccupancyClass.NON_COLLIDING
            for tx, ty in tiles:
                self.kind[ty, tx] = np.uint8(OccupancyClass.NON_COLLIDING)
                if self.owner[ty, tx] < 0:
                    self.owner[ty, tx] = np.int16(owner)
                if int(unit_const) == 50:
                    self._farm_mask[ty, tx] = True

        self.placements.append({
            "unit_const": int(unit_const),
            "x": float(x),
            "y": float(y),
            "owner": int(owner),
            "tag": tag,
            "tiles": tiles,
        })
        return tiles

    def find_free_tile(
        self,
        cx: float,
        cy: float,
        *,
        max_radius: int = 12,
        require_kind_in: Iterable[int] = (OccupancyClass.FREE, OccupancyClass.NON_COLLIDING),
        avoid_mobile: bool = True,
    ) -> tuple[int, int] | None:
        """Find nearest valid walkable tile (tx, ty) within max_radius of (cx, cy)."""
        allowed = frozenset(int(k) for k in require_kind_in)
        ix = math.floor(cx)
        iy = math.floor(cy)

        offsets = [
            (dx, dy)
            for dy in range(-max_radius, max_radius + 1)
            for dx in range(-max_radius, max_radius + 1)
        ]
        offsets.sort(key=lambda d: (d[0] * d[0] + d[1] * d[1], abs(d[0]) + abs(d[1]), d[1], d[0]))

        for dx, dy in offsets:
            tx = ix + dx
            ty = iy + dy
            if not self.in_bounds(tx, ty):
                continue
            if self.water_mask[ty, tx]:
                continue
            if int(self.kind[ty, tx]) not in allowed:
                continue
            if avoid_mobile and self.mobile_mask[ty, tx]:
                continue
            return (tx, ty)
        return None

    def find_free_footprint(
        self,
        unit_const: int,
        cx: float,
        cy: float,
        *,
        max_radius: int = 12,
        allow_water: bool = False,
    ) -> tuple[float, float] | None:
        """Find nearest parity-anchored (ax, ay) where unit_const can be placed without collision."""
        offsets = [
            (dx, dy)
            for dy in range(-max_radius, max_radius + 1)
            for dx in range(-max_radius, max_radius + 1)
        ]
        offsets.sort(key=lambda d: (d[0] * d[0] + d[1] * d[1], abs(d[0]) + abs(d[1]), d[1], d[0]))

        for dx, dy in offsets:
            ax, ay = anchor_coords(cx + dx, cy + dy, int(unit_const))
            if self.can_place(unit_const, ax, ay, allow_water=allow_water):
                return (ax, ay)
        return None

    def to_npz_arrays(self) -> dict[str, np.ndarray]:
        """Return occupancy_kind (uint8) and footprint_owner (int16) arrays for .npz export."""
        return {
            "occupancy_kind": self.kind.astype(np.uint8, copy=True),
            "footprint_owner": self.owner.astype(np.int16, copy=True),
        }
