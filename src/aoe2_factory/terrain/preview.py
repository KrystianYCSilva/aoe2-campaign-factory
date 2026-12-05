"""Pure-Python relief-shaded minimap PNG renderer for Track A base maps."""

from __future__ import annotations

import struct
import zlib
from pathlib import Path
from typing import Any, Sequence

import numpy as np

from aoe2_factory.settlement import (
    AQUATIC_GAIA_IDS,
    BLOCKER_IDS,
    CLIFF_IDS,
    FOOTPRINT_TABLE,
    GATE_IDS,
    MICRODECOR_IDS,
    ROCK_IDS,
    RUIN_IDS,
    TREE_IDS,
    WALL_IDS,
    footprint_tiles,
)
from aoe2_factory.terrain.skeleton import PadSpec

# TerrainId -> RGB palette
_TERRAIN_RGB: dict[int, tuple[int, int, int]] = {
    1: (46, 110, 168),     # WATER_SHALLOW
    22: (20, 62, 118),     # WATER_DEEP
    23: (28, 78, 138),     # WATER_MEDIUM
    57: (18, 54, 106),     # WATER_DEEP_OCEAN
    58: (56, 134, 190),    # WATER_AZURE
    95: (42, 108, 112),    # WATER_GREEN
    96: (84, 96, 74),      # WATER_BROWN
    4: (110, 168, 186),    # SHALLOWS (ford)
    2: (208, 188, 138),    # BEACH
    0: (106, 146, 72),     # GRASS_1
    9: (122, 150, 82),     # GRASS_3
    12: (94, 134, 68),     # GRASS_2
    60: (82, 138, 64),     # GRASS_JUNGLE
    100: (158, 162, 92),   # GRASS_DRY
    6: (174, 144, 102),    # DIRT_1
    11: (156, 126, 88),    # DIRT_2
    3: (162, 132, 94),     # DIRT_3
    42: (140, 112, 82),    # DIRT_4
    41: (168, 148, 96),    # DIRT_SAVANNAH
    76: (128, 104, 78),    # DIRT_MUD
    40: (118, 114, 108),   # ROCK_1
    14: (204, 178, 124),   # DESERT_SAND
    45: (184, 158, 116),   # DESERT_CRACKED
    24: (150, 136, 116),   # ROAD
    25: (146, 130, 110),   # ROAD_BROKEN
    78: (142, 134, 122),   # ROAD_GRAVEL
    10: (56, 98, 44),      # FOREST_OAK
    19: (44, 84, 42),      # FOREST_PINE
    88: (64, 104, 48),     # FOREST_MEDITERRANEAN
    50: (72, 106, 50),     # FOREST_ACACIA
}

_PLAYER_COLORS: dict[int, tuple[int, int, int]] = {
    1: (52, 118, 235),
    2: (224, 58, 58),
    3: (238, 212, 54),
    4: (64, 214, 214),
    5: (238, 144, 42),
    6: (56, 186, 74),
    7: (168, 168, 176),
    8: (220, 116, 188),
}


def _png_chunk(tag: bytes, data: bytes) -> bytes:
    crc = zlib.crc32(tag + data) & 0xFFFFFFFF
    return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", crc)


def write_rgb_png(rgb: np.ndarray, output_path: Path) -> None:
    """Write an (H, W, 3) uint8 array to a valid PNG file using stdlib zlib."""
    h, w, _ = rgb.shape
    raw_rows = b"".join(b"\x00" + rgb[y].tobytes() for y in range(h))
    compressed = zlib.compress(raw_rows, level=6)
    ihdr = struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)
    png_bytes = (
        b"\x89PNG\r\n\x1a\n"
        + _png_chunk(b"IHDR", ihdr)
        + _png_chunk(b"IDAT", compressed)
        + _png_chunk(b"IEND", b"")
    )
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_bytes(png_bytes)


def render_minimap_png(
    terrain_id: np.ndarray,
    elevation: np.ndarray,
    layer: np.ndarray,
    gaia_units: Sequence[dict[str, Any]],
    pads: Sequence[PadSpec],
    output_path: Path,
    *,
    scale: int | None = None,
    settlement_units: Sequence[dict[str, Any]] | None = None,
    road_center_mask: np.ndarray | None = None,
) -> Path:
    """Render a relief-shaded topographic PNG preview of the base map and planned settlements."""
    h, w = terrain_id.shape
    eff_scale = (2 if max(h, w) <= 240 else 1) if scale is None else max(1, int(scale))

    rgb = np.full((h, w, 3), (150, 140, 100), dtype=np.float32)

    for tid, col in _TERRAIN_RGB.items():
        m = terrain_id == tid
        if np.any(m):
            rgb[m] = col

    # Subtle blend for overlay layer
    has_layer = layer >= 0
    for tid, col in _TERRAIN_RGB.items():
        m = has_layer & (layer == tid)
        if np.any(m):
            rgb[m] = rgb[m] * 0.65 + np.array(col, dtype=np.float32) * 0.35

    # Highlight road spines gently before hillshading
    if road_center_mask is not None and road_center_mask.shape == (h, w):
        rgb[road_center_mask] = rgb[road_center_mask] * 0.45 + np.array((196, 178, 142), dtype=np.float32) * 0.55

    # Hillshading from elevation gradient (NW light source)
    elev_f = elevation.astype(np.float32)
    gy, gx = np.gradient(elev_f)
    shade = np.clip(1.0 + (-gx - gy) * 0.14, 0.68, 1.24)
    rgb *= shade[..., None]

    # Overlay Gaia units (trees, cliffs, rocks, resources, ruins, blockers, aquatic)
    for u in gaia_units:
        ux = int(np.clip(u["x"], 0, w - 1))
        uy = int(np.clip(u["y"], 0, h - 1))
        uc = int(u["unit_const"])
        if uc in TREE_IDS:
            rgb[uy, ux] = (34, 78, 34)
        elif uc == 66:  # GOLD
            rgb[uy, ux] = (242, 204, 48)
        elif uc == 102:  # STONE
            rgb[uy, ux] = (206, 206, 210)
        elif uc == 59:  # FORAGE
            rgb[uy, ux] = (176, 62, 82)
        elif uc == 285:  # RELIC
            rgb[uy, ux] = (245, 240, 120)
        elif uc in RUIN_IDS:
            for tx, ty in footprint_tiles(u["x"], u["y"], uc):
                if 0 <= tx < w and 0 <= ty < h:
                    rgb[ty, tx] = (214, 118, 208)
        elif uc in CLIFF_IDS or uc in ROCK_IDS:
            rgb[uy, ux] = (86, 78, 74)
        elif uc in BLOCKER_IDS:
            for tx, ty in footprint_tiles(u["x"], u["y"], uc):
                if 0 <= tx < w and 0 <= ty < h:
                    rgb[ty, tx] = (210, 88, 28)
        elif uc in AQUATIC_GAIA_IDS:
            rgb[uy, ux] = (92, 186, 214)
        elif uc in MICRODECOR_IDS:
            rgb[uy, ux] = np.clip(rgb[uy, ux] * 0.8 + np.array((80, 136, 74), dtype=np.float32) * 0.2, 0, 255)

    # Overlay SettlementPlanner buildings, walls, gates in player colors
    if settlement_units:
        for su in settlement_units:
            uc = int(su["unit_const"])
            pl = int(su.get("player", 1))
            base_col = np.array(_PLAYER_COLORS.get(pl, (240, 240, 240)), dtype=np.float32)
            spec = FOOTPRINT_TABLE.get(uc)
            if uc in MICRODECOR_IDS:
                continue
            if uc == 50:  # FARM
                col = base_col * 0.35 + np.array((168, 140, 74), dtype=np.float32) * 0.65
            elif uc in WALL_IDS:
                col = base_col * 0.6 + np.array((96, 96, 102), dtype=np.float32) * 0.4
            elif uc in GATE_IDS:
                col = np.array((250, 232, 130), dtype=np.float32)
            else:
                col = base_col
            tiles = footprint_tiles(su["x"], su["y"], uc) if spec is not None else [(int(su["x"]), int(su["y"]))]
            for tx, ty in tiles:
                if 0 <= tx < w and 0 <= ty < h:
                    rgb[ty, tx] = col

    # Highlight pad centers subtly if no settlement units rendered
    if not settlement_units:
        for pad in pads:
            col = _PLAYER_COLORS.get(pad.player_slot, (255, 255, 255))
            y0 = max(0, pad.cy - 2)
            y1 = min(h, pad.cy + 3)
            x0 = max(0, pad.cx - 2)
            x1 = min(w, pad.cx + 3)
            rgb[y0:y1, x0:x1] = col

    img = np.clip(rgb, 0, 255).astype(np.uint8)
    if eff_scale > 1:
        img = np.repeat(np.repeat(img, eff_scale, axis=0), eff_scale, axis=1)

    write_rgb_png(img, output_path)
    return output_path
