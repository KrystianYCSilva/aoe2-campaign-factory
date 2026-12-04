"""Tactical Skeleton (ADR-04) and multi-source 2D BFS distance fields."""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from typing import Sequence

import numpy as np


@dataclass(frozen=True)
class PadSpec:
    """Flat buildable plateau/pad for a faction base or landmark."""

    pad_id: str
    player_slot: int
    cx: int
    cy: int
    width: int
    height: int
    elevation: int


@dataclass
class TacticalSkeleton:
    """Spatial skeleton computed before terrain chaos: pads, corridors, rivers, fords."""

    width: int
    height: int
    pads: list[PadSpec]
    pad_mask: np.ndarray
    corridor_mask: np.ndarray
    river_mask: np.ndarray
    ford_mask: np.ndarray
    dist_river: np.ndarray
    dist_corridor: np.ndarray
    dist_pad: np.ndarray


def distance_field_bfs(mask: np.ndarray) -> np.ndarray:
    """Compute exact 4-neighbor Manhattan distance from all True cells in ``mask``."""
    h, w = mask.shape
    dist = np.full((h, w), 9999, dtype=np.int32)
    queue: deque[tuple[int, int]] = deque()
    ys, xs = np.where(mask)
    for y, x in zip(ys.tolist(), xs.tolist()):
        dist[y, x] = 0
        queue.append((x, y))

    while queue:
        cx, cy = queue.popleft()
        nd = dist[cy, cx] + 1
        if cx > 0 and dist[cy, cx - 1] > nd:
            dist[cy, cx - 1] = nd
            queue.append((cx - 1, cy))
        if cx + 1 < w and dist[cy, cx + 1] > nd:
            dist[cy, cx + 1] = nd
            queue.append((cx + 1, cy))
        if cy > 0 and dist[cy - 1, cx] > nd:
            dist[cy - 1, cx] = nd
            queue.append((cx, cy - 1))
        if cy + 1 < h and dist[cy + 1, cx] > nd:
            dist[cy + 1, cx] = nd
            queue.append((cx, cy + 1))
    return dist


def rasterize_curved_path(
    height: int,
    width: int,
    waypoints: Sequence[tuple[float, float]],
    half_width: float,
    *,
    wobble_amp: float = 4.0,
    wobble_freq: float = 2.0,
    seed: int = 102,
) -> np.ndarray:
    """Rasterize a smooth, non-orthogonal curved path between waypoints."""
    rng = np.random.default_rng(int(seed))
    phase = float(rng.uniform(0.0, 2.0 * np.pi))
    pts: list[tuple[float, float]] = []

    for i in range(len(waypoints) - 1):
        x0, y0 = waypoints[i]
        x1, y1 = waypoints[i + 1]
        dx, dy = x1 - x0, y1 - y0
        seg_len = max(1.0, float(np.hypot(dx, dy)))
        nx, ny = -dy / seg_len, dx / seg_len
        steps = max(12, int(seg_len * 2))
        for s in range(steps + 1):
            t = s / steps
            envelope = float(np.sin(np.pi * t))
            offset = wobble_amp * envelope * float(np.sin(wobble_freq * np.pi * t + phase + i))
            px = x0 + dx * t + nx * offset
            py = y0 + dy * t + ny * offset
            pts.append((px, py))

    yy, xx = np.mgrid[0:height, 0:width].astype(np.float32)
    mask = np.zeros((height, width), dtype=bool)
    r2 = float(half_width * half_width)
    # Bounding-box stamp per sample point for fast rasterization
    pad = int(np.ceil(half_width)) + 1
    for px, py in pts:
        x_lo = max(0, int(px) - pad)
        x_hi = min(width, int(px) + pad + 1)
        y_lo = max(0, int(py) - pad)
        y_hi = min(height, int(py) + pad + 1)
        d2 = (xx[y_lo:y_hi, x_lo:x_hi] - px) ** 2 + (yy[y_lo:y_hi, x_lo:x_hi] - py) ** 2
        mask[y_lo:y_hi, x_lo:x_hi] |= d2 <= r2
    return mask


def build_anshan_skeleton(
    width: int = 240,
    height: int = 240,
    *,
    seed_hydro: int = 102,
) -> TacticalSkeleton:
    """Build the 6-faction Tactical Skeleton for ciro_01_anshan (O Leao de Anshan)."""
    sx = width / 240.0
    sy = height / 240.0

    def _pt(x: float, y: float) -> tuple[int, int]:
        return int(round(x * sx)), int(round(y * sy))

    pw = max(14, int(round(22 * sx)))
    ph = max(12, int(round(18 * sy)))

    pads = [
        PadSpec("anshan", 1, *_pt(44, 196), pw, ph, 1),
        PadSpec("ecbatana", 2, *_pt(196, 44), pw, ph, 3),
        PadSpec("harpago", 3, *_pt(74, 54), max(12, int(round(18 * sx))), max(11, int(round(16 * sy))), 2),
        PadSpec("susiana", 4, *_pt(34, 134), max(12, int(round(16 * sx))), max(10, int(round(14 * sy))), 0),
        PadSpec("zagros_clans", 5, *_pt(178, 138), max(12, int(round(16 * sx))), max(10, int(round(14 * sy))), 2),
        PadSpec("pasargadae", 6, *_pt(126, 200), max(12, int(round(18 * sx))), max(10, int(round(14 * sy))), 0),
    ]

    pad_mask = np.zeros((height, width), dtype=bool)
    for p in pads:
        x0 = max(2, p.cx - p.width // 2)
        x1 = min(width - 2, p.cx + p.width // 2)
        y0 = max(2, p.cy - p.height // 2)
        y1 = min(height - 2, p.cy + p.height // 2)
        pad_mask[y0:y1, x0:x1] = True

    c_half = max(3.5, 4.5 * min(sx, sy))
    wobble = max(3.0, 5.5 * min(sx, sy))

    # Two main Zagros passes + Susiana branch
    west_pass = rasterize_curved_path(
        height,
        width,
        [(pads[0].cx, pads[0].cy), _pt(66, 130), (pads[2].cx, pads[2].cy), _pt(128, 56), (pads[1].cx, pads[1].cy)],
        c_half,
        wobble_amp=wobble,
        seed=seed_hydro + 11,
    )
    east_pass = rasterize_curved_path(
        height,
        width,
        [(pads[0].cx, pads[0].cy), (pads[5].cx, pads[5].cy), (pads[4].cx, pads[4].cy), _pt(194, 92), (pads[1].cx, pads[1].cy)],
        c_half,
        wobble_amp=wobble,
        seed=seed_hydro + 23,
    )
    susiana_branch = rasterize_curved_path(
        height,
        width,
        [(pads[0].cx, pads[0].cy), (pads[3].cx, pads[3].cy), (pads[2].cx, pads[2].cy)],
        max(3.0, c_half * 0.85),
        wobble_amp=wobble * 0.7,
        seed=seed_hydro + 37,
    )
    corridor_mask = west_pass | east_pass | susiana_branch

    # Meandering Kur / Polvar river cutting NW -> SE across the valley
    r_half = max(1.6, 2.2 * min(sx, sy))
    river_mask = rasterize_curved_path(
        height,
        width,
        [_pt(4, 16), _pt(78, 96), _pt(124, 146), _pt(168, 198), _pt(226, 236)],
        r_half,
        wobble_amp=max(4.0, 7.0 * min(sx, sy)),
        wobble_freq=2.5,
        seed=seed_hydro,
    )

    # Wide fords wherever corridors cross the river (dilated slightly for clean pathing)
    ford_core = river_mask & corridor_mask
    ford_mask = np.zeros_like(river_mask)
    if np.any(ford_core):
        dist_ford = distance_field_bfs(ford_core)
        ford_mask = river_mask & (dist_ford <= 2)
    # Ensure river_mask excludes fords and player pads
    pure_river_mask = river_mask & (~ford_mask) & (~pad_mask)

    dist_river = distance_field_bfs(pure_river_mask)
    dist_corridor = distance_field_bfs(corridor_mask)
    dist_pad = distance_field_bfs(pad_mask)

    return TacticalSkeleton(
        width=width,
        height=height,
        pads=pads,
        pad_mask=pad_mask,
        corridor_mask=corridor_mask,
        river_mask=pure_river_mask,
        ford_mask=ford_mask,
        dist_river=dist_river,
        dist_corridor=dist_corridor,
        dist_pad=dist_pad,
    )
