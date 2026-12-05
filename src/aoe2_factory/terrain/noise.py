"""Deterministic, tile-coherent 2D value noise, fBM, and domain warping using NumPy."""

from __future__ import annotations

import numpy as np


def derive_seeds(base_seed: int) -> dict[str, int]:
    """Derive independent component seeds from a single base seed."""
    rng = np.random.default_rng(int(base_seed))
    vals = rng.integers(1000, 2**31 - 1, size=4, dtype=np.int64)
    return {
        "seed_relief": int(vals[0]),
        "seed_hydro": int(vals[1]),
        "seed_biome": int(vals[2]),
        "seed_groves": int(vals[3]),
    }


def scale_wavelength(
    base_scale: float,
    width: int,
    *,
    reference_size: int = 240,
    floor_scale: float = 6.0,
) -> float:
    """Scale a noise wavelength relatively to reference_size with a minimum floor."""
    ref = max(1, int(reference_size))
    floor = max(4.0, float(floor_scale))
    return max(floor, float(base_scale) * (float(width) / float(ref)))


def _smoothstep(t: np.ndarray) -> np.ndarray:
    return t * t * (3.0 - 2.0 * t)


def value_noise_2d(
    height: int,
    width: int,
    scale: float,
    seed: int,
    *,
    x_coords: np.ndarray | None = None,
    y_coords: np.ndarray | None = None,
) -> np.ndarray:
    """Generate smooth 2D value noise in [0.0, 1.0] without per-tile random.seed()."""
    scale = max(1.0, float(scale))
    rng = np.random.default_rng(int(seed))
    gw = int(np.ceil(width / scale)) + 4
    gh = int(np.ceil(height / scale)) + 4
    grid = rng.random((gh, gw), dtype=np.float64)

    if x_coords is None or y_coords is None:
        yy, xx = np.mgrid[0:height, 0:width].astype(np.float64)
    else:
        xx = x_coords
        yy = y_coords

    gx = np.clip(xx / scale, 0.0, gw - 2.0001)
    gy = np.clip(yy / scale, 0.0, gh - 2.0001)

    x0 = np.floor(gx).astype(np.int32)
    y0 = np.floor(gy).astype(np.int32)
    tx = _smoothstep(gx - x0)
    ty = _smoothstep(gy - y0)

    v00 = grid[y0, x0]
    v10 = grid[y0, x0 + 1]
    v01 = grid[y0 + 1, x0]
    v11 = grid[y0 + 1, x0 + 1]

    nx0 = v00 * (1.0 - tx) + v10 * tx
    nx1 = v01 * (1.0 - tx) + v11 * tx
    return nx0 * (1.0 - ty) + nx1 * ty


def fbm_2d(
    height: int,
    width: int,
    *,
    base_scale: float = 40.0,
    octaves: int = 4,
    persistence: float = 0.5,
    lacunarity: float = 2.0,
    seed: int = 42,
    x_coords: np.ndarray | None = None,
    y_coords: np.ndarray | None = None,
) -> np.ndarray:
    """Multi-octave fractal Brownian motion normalized to [0.0, 1.0]."""
    total = np.zeros((height, width), dtype=np.float64)
    amp = 1.0
    norm = 0.0
    scale = float(base_scale)
    for idx in range(octaves):
        total += amp * value_noise_2d(
            height,
            width,
            scale=max(2.0, scale),
            seed=int(seed) + idx * 1013,
            x_coords=x_coords,
            y_coords=y_coords,
        )
        norm += amp
        amp *= persistence
        scale /= lacunarity
    return total / max(norm, 1e-9)


def warped_fbm_2d(
    height: int,
    width: int,
    *,
    base_scale: float = 42.0,
    octaves: int = 4,
    warp_strength: float = 12.0,
    seed: int = 42,
) -> np.ndarray:
    """Domain-warped 2D fBM in [0.0, 1.0] for organic mountain/biome contours."""
    yy, xx = np.mgrid[0:height, 0:width].astype(np.float64)
    wx = fbm_2d(height, width, base_scale=base_scale * 1.15, octaves=3, seed=seed + 31) - 0.5
    wy = fbm_2d(height, width, base_scale=base_scale * 1.15, octaves=3, seed=seed + 67) - 0.5
    warped_x = np.clip(xx + wx * warp_strength, 0.0, width - 1.0001)
    warped_y = np.clip(yy + wy * warp_strength, 0.0, height - 1.0001)
    return fbm_2d(
        height,
        width,
        base_scale=base_scale,
        octaves=octaves,
        seed=seed + 131,
        x_coords=warped_x,
        y_coords=warped_y,
    )
