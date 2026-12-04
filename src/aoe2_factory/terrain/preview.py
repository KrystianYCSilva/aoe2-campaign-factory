"""Pure-Python relief-shaded minimap PNG renderer for Track A base maps."""

from __future__ import annotations

import struct
import zlib
from pathlib import Path
from typing import Any

import numpy as np

from aoe2_factory.terrain.skeleton import PadSpec

# TerrainId -> RGB palette
_TERRAIN_RGB: dict[int, tuple[int, int, int]] = {
    1: (46, 110, 168),     # WATER_SHALLOW
    23: (28, 78, 138),     # WATER_MEDIUM
    58: (56, 134, 190),    # WATER_AZURE
    4: (110, 168, 186),    # SHALLOWS (ford)
    0: (106, 146, 72),     # GRASS_1
    9: (122, 150, 82),     # GRASS_3
    12: (94, 134, 68),     # GRASS_2
    100: (158, 162, 92),   # GRASS_DRY
    6: (174, 144, 102),    # DIRT_1
    11: (156, 126, 88),    # DIRT_2
    3: (162, 132, 94),     # DIRT_3
    42: (140, 112, 82),    # DIRT_4
    41: (168, 148, 96),    # DIRT_SAVANNAH
    76: (128, 104, 78),    # DIRT_MUD
    40: (118, 114, 108),   # ROCK_1
    45: (184, 158, 116),   # DESERT_CRACKED
    24: (150, 136, 116),   # ROAD
    25: (146, 130, 110),   # ROAD_BROKEN
    78: (142, 134, 122),   # ROAD_GRAVEL
    10: (56, 98, 44),      # FOREST_OAK
    19: (44, 84, 42),      # FOREST_PINE
    88: (64, 104, 48),     # FOREST_MEDITERRANEAN
}

_PLAYER_COLORS: dict[int, tuple[int, int, int]] = {
    1: (52, 118, 235),
    2: (224, 58, 58),
    3: (238, 212, 54),
    4: (64, 214, 214),
    5: (238, 144, 42),
    6: (56, 186, 74),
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
    gaia_units: list[dict[str, Any]],
    pads: list[PadSpec],
    output_path: Path,
    *,
    scale: int = 2,
) -> Path:
    """Render a relief-shaded topographic PNG preview of the base map."""
    h, w = terrain_id.shape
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

    # Hillshading from elevation gradient (NW light source)
    elev_f = elevation.astype(np.float32)
    gy, gx = np.gradient(elev_f)
    shade = np.clip(1.0 + (-gx - gy) * 0.14, 0.68, 1.24)
    rgb *= shade[..., None]

    # Overlay Gaia units (trees, cliffs, gold, stone, ruins)
    for u in gaia_units:
        ux = int(np.clip(u["x"], 0, w - 1))
        uy = int(np.clip(u["y"], 0, h - 1))
        uc = int(u["unit_const"])
        if uc in (1347, 1348, 1349, 411, 350, 1250):  # Trees
            rgb[uy, ux] = (34, 78, 34)
        elif uc in (66,):  # Gold
            rgb[uy, ux] = (242, 204, 48)
        elif uc in (102,):  # Stone
            rgb[uy, ux] = (206, 206, 210)
        elif uc in (59,):  # Forage
            rgb[uy, ux] = (176, 62, 82)
        elif uc in (2350, 1566):  # Ruins
            rgb[uy, ux] = (214, 118, 208)
        elif 1849 <= uc <= 1856 or uc in (623, 1323):  # Cliffs / rocks
            rgb[uy, ux] = (86, 78, 74)

    # Highlight pad centers with player colors
    for pad in pads:
        col = _PLAYER_COLORS.get(pad.player_slot, (255, 255, 255))
        y0 = max(0, pad.cy - 2)
        y1 = min(h, pad.cy + 3)
        x0 = max(0, pad.cx - 2)
        x1 = min(w, pad.cx + 3)
        rgb[y0:y1, x0:x1] = col

    img = np.clip(rgb, 0, 255).astype(np.uint8)
    if scale > 1:
        img = np.repeat(np.repeat(img, scale, axis=0), scale, axis=1)

    write_rgb_png(img, output_path)
    return output_path
