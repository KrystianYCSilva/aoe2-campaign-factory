"""Tactical Skeleton (ADR-04), scale_policy evaluation, and pure-NumPy 3-4 chamfer distance fields."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Sequence

import numpy as np

from aoe2_factory.terrain.noise import fbm_2d, scale_wavelength

VALID_MAP_SIZES: tuple[int, ...] = (120, 144, 168, 200, 220, 240, 480)


def validate_map_dimensions(width: int, height: int) -> None:
    """Validate that (width, height) is a supported square AoE2 DE map size."""
    if isinstance(width, bool) or isinstance(height, bool):
        raise ValueError(f"Map dimensions must be integers, got ({width!r}, {height!r})")
    w = int(width)
    h = int(height)
    if w != h or w not in VALID_MAP_SIZES:
        raise ValueError(
            f"Map dimensions must be square and in {VALID_MAP_SIZES}, got ({width}, {height})"
        )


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
    fortified: bool = False
    wall_style: str = "STONE_WALL"


@dataclass
class TacticalSkeleton:
    """Spatial skeleton computed before terrain chaos: pads, corridors, roads, rivers, fords, barriers."""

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
    road_center_mask: np.ndarray = field(default_factory=lambda: np.zeros((0, 0), dtype=bool))
    trail_mask: np.ndarray = field(default_factory=lambda: np.zeros((0, 0), dtype=bool))
    barrier_mask: np.ndarray = field(default_factory=lambda: np.zeros((0, 0), dtype=bool))
    dist_road: np.ndarray = field(default_factory=lambda: np.zeros((0, 0), dtype=np.float32))
    per_pad_masks: dict[str, np.ndarray] = field(default_factory=dict)
    barrier_records: list[dict[str, Any]] = field(default_factory=list)
    scale_policy: dict[str, Any] = field(default_factory=dict)
    # Per-corridor resolved geometry (mask, curved pts, half width), shared with the verifier
    corridor_records: dict[str, dict[str, Any]] = field(default_factory=dict)

    def __post_init__(self) -> None:
        shape = (self.height, self.width)
        if self.road_center_mask.shape != shape:
            self.road_center_mask = np.zeros(shape, dtype=bool)
        if self.trail_mask.shape != shape:
            self.trail_mask = np.zeros(shape, dtype=bool)
        if self.barrier_mask.shape != shape:
            self.barrier_mask = np.zeros(shape, dtype=bool)
        if self.dist_road.shape != shape:
            self.dist_road = distance_field_chamfer(self.road_center_mask)


def distance_field_chamfer(mask: np.ndarray) -> np.ndarray:
    """Compute fast pure-NumPy 3-4 chamfer distance field (in tile units) from True cells in ``mask``."""
    arr = np.asarray(mask, dtype=bool)
    h, w = arr.shape
    if h == 0 or w == 0:
        return np.zeros((h, w), dtype=np.float32)
    if not np.any(arr):
        return np.full((h, w), 9999.0, dtype=np.float32)

    inf = 1_000_000
    d = np.full((h, w), inf, dtype=np.int32)
    d[arr] = 0
    x3 = 3 * np.arange(w, dtype=np.int32)

    # Forward pass (top-down + bidirectional horizontal sweep)
    for y in range(h):
        row = d[y]
        if y > 0:
            prev = d[y - 1]
            row = np.minimum(row, prev + 3)
            if w > 1:
                row[1:] = np.minimum(row[1:], prev[:-1] + 4)
                row[:-1] = np.minimum(row[:-1], prev[1:] + 4)
        row = np.minimum(row, x3 + np.minimum.accumulate(row - x3))
        row = np.minimum(row, np.minimum.accumulate((row + x3)[::-1])[::-1] - x3)
        d[y] = row

    # Backward pass (bottom-up + bidirectional horizontal sweep)
    for y in range(h - 1, -1, -1):
        row = d[y]
        if y + 1 < h:
            nxt = d[y + 1]
            row = np.minimum(row, nxt + 3)
            if w > 1:
                row[1:] = np.minimum(row[1:], nxt[:-1] + 4)
                row[:-1] = np.minimum(row[:-1], nxt[1:] + 4)
        row = np.minimum(row, x3 + np.minimum.accumulate(row - x3))
        row = np.minimum(row, np.minimum.accumulate((row + x3)[::-1])[::-1] - x3)
        d[y] = row

    return d.astype(np.float32) / np.float32(3.0)


def distance_field_bfs(mask: np.ndarray) -> np.ndarray:
    """Compatibility alias returning the isotropic pure-NumPy 3-4 chamfer distance field."""
    return distance_field_chamfer(mask)


def sample_curved_path_points(
    height: int,
    width: int,
    waypoints: Sequence[tuple[float, float]],
    *,
    wobble_amp: float = 4.0,
    wobble_freq: float = 2.0,
    seed: int = 102,
    clamp_margin: float = 0.0,
) -> list[tuple[float, float]]:
    """Sample dense smooth curved polyline points between waypoints, clamped inside bounds."""
    if len(waypoints) < 2:
        return [(float(x), float(y)) for x, y in waypoints]

    rng = np.random.default_rng(int(seed))
    phase = float(rng.uniform(0.0, 2.0 * np.pi))
    pts: list[tuple[float, float]] = []
    lo_x = float(clamp_margin)
    hi_x = max(lo_x, float(width - 1) - float(clamp_margin))
    lo_y = float(clamp_margin)
    hi_y = max(lo_y, float(height - 1) - float(clamp_margin))

    for i in range(len(waypoints) - 1):
        x0, y0 = float(waypoints[i][0]), float(waypoints[i][1])
        x1, y1 = float(waypoints[i + 1][0]), float(waypoints[i + 1][1])
        dx, dy = x1 - x0, y1 - y0
        seg_len = max(1.0, float(np.hypot(dx, dy)))
        nx, ny = -dy / seg_len, dx / seg_len
        steps = max(12, int(np.ceil(seg_len * 2.0)))
        start_s = 0 if i == 0 else 1
        for s in range(start_s, steps + 1):
            t = s / steps
            envelope = float(np.sin(np.pi * t))
            offset = wobble_amp * envelope * float(np.sin(wobble_freq * np.pi * t + phase + i))
            px = float(np.clip(x0 + dx * t + nx * offset, lo_x, hi_x))
            py = float(np.clip(y0 + dy * t + ny * offset, lo_y, hi_y))
            pts.append((px, py))
    return pts


def rasterize_points_mask(
    height: int,
    width: int,
    pts: Sequence[tuple[float, float]],
    half_width: float,
) -> np.ndarray:
    """Rasterize a dense sequence of (x, y) points with radius ``half_width`` into a bool mask."""
    yy, xx = np.mgrid[0:height, 0:width].astype(np.float32)
    mask = np.zeros((height, width), dtype=bool)
    r2 = float(half_width * half_width)
    pad = int(np.ceil(half_width)) + 1
    for px, py in pts:
        x_lo = max(0, int(px) - pad)
        x_hi = min(width, int(px) + pad + 1)
        y_lo = max(0, int(py) - pad)
        y_hi = min(height, int(py) + pad + 1)
        if x_hi <= x_lo or y_hi <= y_lo:
            continue
        d2 = (xx[y_lo:y_hi, x_lo:x_hi] - px) ** 2 + (yy[y_lo:y_hi, x_lo:x_hi] - py) ** 2
        mask[y_lo:y_hi, x_lo:x_hi] |= d2 <= r2
    return mask


def rasterize_curved_path(
    height: int,
    width: int,
    waypoints: Sequence[tuple[float, float]],
    half_width: float,
    *,
    wobble_amp: float = 4.0,
    wobble_freq: float = 2.0,
    seed: int = 102,
    clamp_margin: float = 0.0,
) -> np.ndarray:
    """Rasterize a smooth, non-orthogonal curved path between waypoints."""
    pts = sample_curved_path_points(
        height,
        width,
        waypoints,
        wobble_amp=wobble_amp,
        wobble_freq=wobble_freq,
        seed=seed,
        clamp_margin=clamp_margin,
    )
    return rasterize_points_mask(height, width, pts, half_width)


def _anchor_barrier_endpoints(
    pts: list[tuple[float, float]],
    stop_mask: np.ndarray,
    width: int,
    height: int,
    max_ext: float,
    *,
    step: float = 0.5,
) -> list[tuple[float, float]]:
    """Extend both ends of a barrier polyline along its local tangent until they reach an
    impassable/declared anchor (corridor, pad, river) or the map edge.

    A barrier that stops short of its anchor leaves a walk-around gap at its tip, which the
    L3-H3 ``barrier_unsealed_leak`` gate correctly rejects. Ends that find no anchor within
    ``max_ext`` tiles are left unchanged so the gate keeps reporting the real gap.
    """
    if len(pts) < 2:
        return list(pts)

    def _walk(tip: tuple[float, float], ref: tuple[float, float]) -> list[tuple[float, float]]:
        dx, dy = tip[0] - ref[0], tip[1] - ref[1]
        norm = float(np.hypot(dx, dy))
        if norm < 1e-6:
            return []
        ux, uy = dx / norm, dy / norm
        out: list[tuple[float, float]] = []
        travelled = 0.0
        while travelled < max_ext:
            travelled += step
            px, py = tip[0] + ux * travelled, tip[1] + uy * travelled
            ix, iy = int(round(px)), int(round(py))
            if not (0 <= ix < width and 0 <= iy < height):
                return out  # reached the map edge: anchored
            out.append((px, py))
            if stop_mask[iy, ix]:
                return out
        return []  # no anchor within reach: keep the original tip

    look = min(6, len(pts) - 1)
    head = _walk(pts[0], pts[look])
    tail = _walk(pts[-1], pts[-1 - look])
    return list(reversed(head)) + list(pts) + tail


def _norm_to_tile(nx: float, ny: float, width: int, height: int) -> tuple[int, int]:
    tx = int(np.clip(round(float(nx) * (width - 1)), 0, width - 1))
    ty = int(np.clip(round(float(ny) * (height - 1)), 0, height - 1))
    return tx, ty


def _clamp_int(val: float, lo: float, hi: float) -> int:
    return int(np.clip(round(val), lo, hi))


def resolve_scale_policy(
    map_spec: dict[str, Any],
    width: int,
    profile: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Evaluate relative, absolute, and clamped scale_policy rules for a target map size."""
    prof = profile or {}
    nav = prof.get("navigation", {})
    gaia_cfg = prof.get("gaia", {})

    ref_size = int(map_spec.get("reference_size", 240))
    scale_ratio = float(width) / float(max(1, ref_size))

    sp_policy = map_spec.get("scale_policy") or {}
    rel_cfg = sp_policy.get("relative") or {}
    abs_cfg = sp_policy.get("absolute") or {}
    clamp_cfg = sp_policy.get("clamped") or {}

    fbm_floor = max(4.0, float(rel_cfg.get("fbm_floor_scale", 6.0)))

    prof_road = nav.get("road_width_tiles", [1, 2])
    default_road_w = int(prof_road[-1]) if isinstance(prof_road, (list, tuple)) and prof_road else 2
    road_width_tiles = int(np.clip(int(abs_cfg.get("road_width_tiles", default_road_w)), 1, 2))
    gate_width_tiles = 4
    shore_lock_tiles = int(np.clip(int(abs_cfg.get("shore_lock_tiles", 3)), 2, 4))
    water_tree_buffer_tiles = max(
        2.0,
        float(abs_cfg.get("water_tree_buffer_tiles", gaia_cfg.get("water_tree_buffer_tiles", 3.0))),
    )
    urban_clearance_tiles = max(
        2,
        int(abs_cfg.get("urban_clearance_tiles", nav.get("urban_clearance_tiles", 2))),
    )

    cw_prof = nav.get("corridor_width_tiles", [7, 11])
    cw_lo = float(cw_prof[0]) if isinstance(cw_prof, (list, tuple)) and len(cw_prof) >= 2 else 7.0
    cw_hi = float(cw_prof[1]) if isinstance(cw_prof, (list, tuple)) and len(cw_prof) >= 2 else 11.0
    cw_spec = clamp_cfg.get("corridor_width_tiles") or clamp_cfg.get("corridor_width") or {}
    cw_base = float(cw_spec.get("base", 0.5 * (cw_lo + cw_hi)))
    cw_min = max(cw_lo, float(cw_spec.get("min", cw_lo)))
    cw_max = min(cw_hi, float(cw_spec.get("max", cw_hi)))
    if cw_min > cw_max:
        cw_min, cw_max = cw_lo, cw_hi
    corridor_width_tiles = _clamp_int(cw_base * scale_ratio, cw_min, cw_max)

    vf_prof = nav.get("valley_flat_tiles", [3, 8])
    vf_lo = float(vf_prof[0]) if isinstance(vf_prof, (list, tuple)) and len(vf_prof) >= 2 else 3.0
    vf_hi = float(vf_prof[1]) if isinstance(vf_prof, (list, tuple)) and len(vf_prof) >= 2 else 8.0
    vf_spec = clamp_cfg.get("valley_flat_tiles") or clamp_cfg.get("valley_flat_margin") or {}
    vf_base = float(vf_spec.get("base", 4.0))
    vf_min = max(vf_lo, float(vf_spec.get("min", vf_lo)))
    vf_max = min(vf_hi, float(vf_spec.get("max", vf_hi)))
    if vf_min > vf_max:
        vf_min, vf_max = vf_lo, vf_hi
    valley_flat_tiles = _clamp_int(vf_base * scale_ratio, vf_min, vf_max)

    pad_min = nav.get("pad_min_tiles", [14, 12])
    pad_max = nav.get("pad_max_tiles", [28, 24])
    city_pad = nav.get("city_pad_tiles", [22, 18])

    return {
        "reference_size": ref_size,
        "scale_ratio": scale_ratio,
        "relative": {
            "fbm_floor_scale": fbm_floor,
        },
        "absolute": {
            "road_width_tiles": road_width_tiles,
            "gate_width_tiles": gate_width_tiles,
            "shore_lock_tiles": shore_lock_tiles,
            "water_tree_buffer_tiles": water_tree_buffer_tiles,
            "urban_clearance_tiles": urban_clearance_tiles,
        },
        "clamped": {
            "corridor_width_tiles": corridor_width_tiles,
            "corridor_width_bounds": [int(cw_min), int(cw_max)],
            "valley_flat_tiles": valley_flat_tiles,
            "valley_flat_bounds": [int(vf_min), int(vf_max)],
            "pad_min_tiles": [int(pad_min[0]), int(pad_min[1])],
            "pad_max_tiles": [int(pad_max[0]), int(pad_max[1])],
            "city_pad_tiles": [int(city_pad[0]), int(city_pad[1])],
        },
    }


def _build_organic_pad_mask(
    width: int,
    height: int,
    pad: PadSpec,
    *,
    scale_ratio: float,
    fbm_floor: float,
    seed: int,
) -> np.ndarray:
    """Build an organic fBm-perturbed pad mask while preserving the inner structural footprint."""
    yy, xx = np.mgrid[0:height, 0:width].astype(np.float32)
    x0 = max(2, pad.cx - pad.width // 2)
    x1 = min(width - 2, pad.cx + pad.width // 2)
    y0 = max(2, pad.cy - pad.height // 2)
    y1 = min(height - 2, pad.cy + pad.height // 2)

    core_box = np.zeros((height, width), dtype=bool)
    core_box[y0:y1, x0:x1] = True

    noise_scale = scale_wavelength(12.0, width, reference_size=width, floor_scale=fbm_floor)
    # Keep noise wavelength relative to reference size 240
    noise_scale = max(fbm_floor, 10.0 * scale_ratio)
    pad_n = fbm_2d(height, width, base_scale=noise_scale, octaves=3, seed=seed)

    if pad.fortified:
        # Fortified wall ring sits on the exact rectangular/chamfered core box;
        # perturb only the outer apron organically so plateau borders are non-rectangular.
        d_box = distance_field_chamfer(core_box)
        apron_reach = 1.2 + 2.6 * np.clip(pad_n - 0.30, 0.0, 0.70)
        return core_box | (d_box <= apron_reach)

    # Non-fortified pads use an organic fBm-perturbed ellipse around the compact inner core
    inner_x0 = max(2, pad.cx - max(3, (pad.width - 4) // 2))
    inner_x1 = min(width - 2, pad.cx + max(3, (pad.width - 4) // 2))
    inner_y0 = max(2, pad.cy - max(3, (pad.height - 4) // 2))
    inner_y1 = min(height - 2, pad.cy + max(3, (pad.height - 4) // 2))
    inner_core = np.zeros((height, width), dtype=bool)
    inner_core[inner_y0:inner_y1, inner_x0:inner_x1] = True

    rx = max(2.5, pad.width * 0.5)
    ry = max(2.5, pad.height * 0.5)
    r_norm = np.sqrt(((xx - float(pad.cx)) / rx) ** 2 + ((yy - float(pad.cy)) / ry) ** 2)
    organic = r_norm <= (1.0 + 0.42 * (pad_n - 0.5))
    return inner_core | organic


def resolve_pad_box(
    sp: dict[str, Any],
    width: int,
    height: int,
    policy: dict[str, Any],
) -> tuple[int, int, int, int]:
    """Resolve (cx, cy, pw, ph) for a pad spec using the canonical scale_policy."""
    scale_ratio = float(policy["scale_ratio"])
    pad_min_w, pad_min_h = policy["clamped"]["pad_min_tiles"]
    pad_max_w, pad_max_h = policy["clamped"]["pad_max_tiles"]
    def_pad_w, def_pad_h = policy["clamped"]["city_pad_tiles"]

    if "width_tiles" in sp and sp["width_tiles"] is not None:
        base_pw = float(sp["width_tiles"])
    elif "width_norm" in sp and sp["width_norm"] is not None:
        base_pw = float(sp["width_norm"]) * float(policy["reference_size"])
    else:
        base_pw = float(def_pad_w)

    if "height_tiles" in sp and sp["height_tiles"] is not None:
        base_ph = float(sp["height_tiles"])
    elif "height_norm" in sp and sp["height_norm"] is not None:
        base_ph = float(sp["height_norm"]) * float(policy["reference_size"])
    else:
        base_ph = float(def_pad_h)

    pw = _clamp_int(base_pw * scale_ratio, pad_min_w, pad_max_w)
    ph = _clamp_int(base_ph * scale_ratio, pad_min_h, pad_max_h)
    pw = min(pw, width - 6)
    ph = min(ph, height - 6)

    raw_cx, raw_cy = _norm_to_tile(float(sp["x"]), float(sp["y"]), width, height)
    cx = int(np.clip(raw_cx, pw // 2 + 2, max(pw // 2 + 2, width - 2 - pw // 2)))
    cy = int(np.clip(raw_cy, ph // 2 + 2, max(ph // 2 + 2, height - 2 - ph // 2)))
    return cx, cy, pw, ph


def build_skeleton_from_spec(
    map_spec: dict[str, Any],
    width: int,
    height: int,
    profile: dict[str, Any] | None = None,
    *,
    seed_hydro: int = 102,
) -> TacticalSkeleton:
    """Build a multi-size TacticalSkeleton strictly from a validated v0.3 map_spec."""
    validate_map_dimensions(width, height)
    if not map_spec or not isinstance(map_spec, dict):
        raise ValueError("map_spec must be a non-empty dictionary")

    policy = resolve_scale_policy(map_spec, width, profile)
    scale_ratio = float(policy["scale_ratio"])
    fbm_floor = float(policy["relative"]["fbm_floor_scale"])
    road_w = int(policy["absolute"]["road_width_tiles"])
    cw_lo, cw_hi = policy["clamped"]["corridor_width_bounds"]
    pad_min_w, pad_min_h = policy["clamped"]["pad_min_tiles"]
    pad_max_w, pad_max_h = policy["clamped"]["pad_max_tiles"]
    def_pad_w, def_pad_h = policy["clamped"]["city_pad_tiles"]

    sett_by_pad = {
        str(s["pad_id"]): s
        for s in (map_spec.get("settlements") or [])
        if "pad_id" in s
    }

    pads: list[PadSpec] = []
    pad_mask = np.zeros((height, width), dtype=bool)
    per_pad_masks: dict[str, np.ndarray] = {}

    for idx, sp in enumerate(map_spec.get("pads") or []):
        pad_id = str(sp["pad_id"])
        ss = sett_by_pad.get(pad_id, {})
        player_slot = int(sp.get("player_slot", ss.get("player_slot", 0)))

        cx, cy, pw, ph = resolve_pad_box(sp, width, height, policy)

        elev = int(sp.get("elevation", 0))
        fortified = bool(ss.get("fortified", sp.get("fortified", False)))
        wall_style = str(ss.get("wall_style", sp.get("wall_style", "STONE_WALL"))).upper()
        if wall_style == "NONE":
            fortified = False

        pad_obj = PadSpec(
            pad_id=pad_id,
            player_slot=player_slot,
            cx=cx,
            cy=cy,
            width=pw,
            height=ph,
            elevation=elev,
            fortified=fortified,
            wall_style=wall_style,
        )
        pads.append(pad_obj)

        single_pad = _build_organic_pad_mask(
            width,
            height,
            pad_obj,
            scale_ratio=scale_ratio,
            fbm_floor=fbm_floor,
            seed=int(seed_hydro) + 503 + idx * 17,
        )
        per_pad_masks[pad_id] = single_pad
        pad_mask |= single_pad

    pad_by_id = {p.pad_id: p for p in pads}

    # Corridors: wide navigable bands clamped to [cw_lo, cw_hi]
    corridor_mask = np.zeros((height, width), dtype=bool)
    corridor_spines: dict[str, dict[str, Any]] = {}
    default_cw = float(policy["clamped"]["corridor_width_tiles"])

    for idx, corr in enumerate(map_spec.get("corridors") or []):
        cid = str(corr["corridor_id"])
        raw_wps = corr.get("waypoints") or []
        wps = [_norm_to_tile(float(wp[0]), float(wp[1]), width, height) for wp in raw_wps]
        # Snap endpoints to pad centers when from_pad/to_pad declared so corridors meet pad interiors cleanly
        if corr.get("from_pad") in pad_by_id and wps:
            p_from = pad_by_id[corr["from_pad"]]
            wps[0] = (p_from.cx, p_from.cy)
        if corr.get("to_pad") in pad_by_id and len(wps) >= 2:
            p_to = pad_by_id[corr["to_pad"]]
            wps[-1] = (p_to.cx, p_to.cy)

        if "width_tiles" in corr:
            cw = _clamp_int(float(corr["width_tiles"]) * scale_ratio, cw_lo, cw_hi)
        else:
            cw = int(round(default_cw))
        c_half = max(2.5, float(cw) * 0.5)
        wobble = float(corr.get("wobble_amp", 4.5)) * scale_ratio
        wobble = min(wobble, max(2.0, width * 0.08))
        c_seed = int(seed_hydro) + 11 + idx * 17

        pts = sample_curved_path_points(
            height,
            width,
            wps,
            wobble_amp=wobble,
            wobble_freq=2.0,
            seed=c_seed,
            clamp_margin=max(2.0, c_half),
        )
        c_mask = rasterize_points_mask(height, width, pts, c_half)
        corridor_mask |= c_mask
        corridor_spines[cid] = {
            "waypoints": raw_wps,
            "pts": pts,
            "wobble_amp": wobble,
            "seed": c_seed,
            "mask": c_mask,
            "half_width": c_half,
            "from_pad": corr.get("from_pad"),
            "to_pad": corr.get("to_pad"),
        }

    # Roads: crisp 1-2 tile ribbons separated from corridor_mask
    road_center_mask = np.zeros((height, width), dtype=bool)
    trail_mask = np.zeros((height, width), dtype=bool)
    roads_cfg = list(map_spec.get("roads") or [])

    if roads_cfg:
        for idx, road in enumerate(roads_cfg):
            rw = int(np.clip(int(road.get("width_tiles", road_w)), 1, 2))
            r_half = 0.55 if rw == 1 else 0.90
            cid = road.get("corridor_id")
            raw_wps = road.get("waypoints") or []
            spine = corridor_spines.get(str(cid)) if cid else None
            if spine is not None and raw_wps == spine["waypoints"]:
                pts = spine["pts"]
            else:
                wps = [_norm_to_tile(float(wp[0]), float(wp[1]), width, height) for wp in raw_wps]
                pts = sample_curved_path_points(
                    height,
                    width,
                    wps,
                    wobble_amp=min(2.5, 2.0 * scale_ratio),
                    wobble_freq=2.0,
                    seed=int(seed_hydro) + 211 + idx * 19,
                    clamp_margin=2.0,
                )
            r_mask = rasterize_points_mask(height, width, pts, r_half)
            road_center_mask |= r_mask
            if bool(road.get("secondary_trails", False)):
                trail_band = rasterize_points_mask(height, width, pts, r_half + 1.8)
                trail_mask |= trail_band & (~r_mask)
    else:
        r_half = 0.55 if road_w == 1 else 0.90
        road_overlay_on = bool((profile or {}).get("layer", {}).get("road_overlay_enabled", True))
        for spine in corridor_spines.values():
            r_mask = rasterize_points_mask(height, width, spine["pts"], r_half)
            road_center_mask |= r_mask
            if road_overlay_on:
                trail_band = rasterize_points_mask(height, width, spine["pts"], r_half + 1.6)
                trail_mask |= trail_band & (~r_mask)

    # Rivers
    river_mask = np.zeros((height, width), dtype=bool)
    for idx, riv in enumerate(map_spec.get("rivers") or []):
        raw_wps = riv.get("waypoints") or []
        wps = [_norm_to_tile(float(wp[0]), float(wp[1]), width, height) for wp in raw_wps]
        if "width_tiles" in riv:
            r_half = max(1.2, 0.5 * float(riv["width_tiles"]) * min(1.5, max(0.75, scale_ratio)))
        elif "half_width_norm" in riv:
            r_half = max(1.2, float(riv["half_width_norm"]) * float(width))
        else:
            r_half = max(1.4, 2.2 * min(1.5, max(0.75, scale_ratio)))
        wobble = max(2.5, min(9.0, 5.5 * scale_ratio))
        riv_m = rasterize_curved_path(
            height,
            width,
            wps,
            r_half,
            wobble_amp=wobble,
            wobble_freq=2.5,
            seed=int(seed_hydro) + idx * 29,
            clamp_margin=0.0,
        )
        river_mask |= riv_m

    # Fords: explicit fords + automatic corridor-river crossings
    ford_mask = np.zeros((height, width), dtype=bool)
    yy, xx = np.mgrid[0:height, 0:width].astype(np.float32)

    for ford in map_spec.get("fords") or []:
        if "position" in ford and isinstance(ford["position"], (list, tuple)) and len(ford["position"]) >= 2:
            nx, ny = float(ford["position"][0]), float(ford["position"][1])
        else:
            nx, ny = float(ford.get("x", 0.5)), float(ford.get("y", 0.5))
        fx, fy = _norm_to_tile(nx, ny, width, height)
        rad = max(2.0, float(ford.get("radius_tiles", 3.5)))
        f_zone = ((xx - fx) ** 2 + (yy - fy) ** 2) <= (rad * rad)
        ford_mask |= river_mask & f_zone

    ford_core = river_mask & (corridor_mask | road_center_mask)
    if np.any(ford_core):
        dist_ford = distance_field_chamfer(ford_core)
        ford_radius = max(2.0, float(road_w) + 1.2)
        ford_mask |= river_mask & (dist_ford <= ford_radius)

    # Pure river excludes fords and pads
    pure_river_mask = river_mask & (~ford_mask) & (~pad_mask)
    ford_mask = ford_mask & (~pad_mask)
    road_center_mask = road_center_mask & (~pure_river_mask) & (~ford_mask)
    trail_mask = trail_mask & (~pure_river_mask) & (~ford_mask) & (~road_center_mask)

    # Barriers
    barrier_mask = np.zeros((height, width), dtype=bool)
    barrier_records: list[dict[str, Any]] = []
    for idx, bar in enumerate(map_spec.get("barriers") or []):
        raw_wps = bar.get("waypoints") or []
        wps = [_norm_to_tile(float(wp[0]), float(wp[1]), width, height) for wp in raw_wps]
        if "width_tiles" in bar:
            b_half = max(1.5, 0.5 * float(bar["width_tiles"]))
        elif "half_width_norm" in bar:
            b_half = max(1.5, float(bar["half_width_norm"]) * float(width))
        else:
            b_half = 2.0

        pts = sample_curved_path_points(
            height,
            width,
            wps,
            wobble_amp=min(3.0, 2.0 * scale_ratio),
            wobble_freq=1.5,
            seed=int(seed_hydro) + 701 + idx * 31,
            clamp_margin=0.0,
        )
        pts = _anchor_barrier_endpoints(
            pts,
            corridor_mask | pad_mask | pure_river_mask | road_center_mask,
            width,
            height,
            max_ext=float(np.ceil(0.06 * float(width))),
        )
        raw_bmask = rasterize_points_mask(height, width, pts, b_half)
        b_mask = (
            raw_bmask & (~corridor_mask) & (~pad_mask) & (~ford_mask) & (~pure_river_mask) & (~road_center_mask)
        )
        barrier_mask |= b_mask
        barrier_records.append({
            "barrier_id": str(bar["barrier_id"]),
            "kind": str(bar.get("kind", "ridge")),
            "mask": b_mask,
            "polyline_pts": pts,
            "half_width": float(b_half),
            "use_visual_blockers": bool(bar.get("use_visual_blockers", False)),
            "blocked_pairs": list(bar.get("blocked_pairs") or []),
        })

    dist_river = distance_field_chamfer(pure_river_mask)
    dist_corridor = distance_field_chamfer(corridor_mask)
    dist_pad = distance_field_chamfer(pad_mask)
    dist_road = distance_field_chamfer(road_center_mask)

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
        road_center_mask=road_center_mask,
        trail_mask=trail_mask,
        barrier_mask=barrier_mask,
        dist_road=dist_road,
        per_pad_masks=per_pad_masks,
        barrier_records=barrier_records,
        scale_policy=policy,
        corridor_records=corridor_spines,
    )


def build_anshan_skeleton(
    width: int = 240,
    height: int = 240,
    *,
    seed_hydro: int = 102,
) -> TacticalSkeleton:
    """Explicit legacy helper constructing an Anshan skeleton via build_skeleton_from_spec.

    Never used as a silent fallback in generate_base_map.
    """
    validate_map_dimensions(width, height)
    legacy_spec: dict[str, Any] = {
        "schema_version": "0.3",
        "scenario_id": "ciro_01_anshan",
        "reference_size": 240,
        "biome_profile": "montanha_passo",
        "scale_policy": {
            "relative": {"fbm_floor_scale": 6.0},
            "absolute": {
                "road_width_tiles": 2,
                "gate_width_tiles": 4,
                "shore_lock_tiles": 3,
                "water_tree_buffer_tiles": 3.0,
                "urban_clearance_tiles": 2,
            },
            "clamped": {
                "corridor_width_tiles": {"base": 9, "min": 7, "max": 11},
                "valley_flat_tiles": {"base": 4, "min": 3, "max": 8},
            },
        },
        "pads": [
            {"pad_id": "anshan", "player_slot": 1, "x": 44 / 239, "y": 196 / 239, "width_tiles": 22, "height_tiles": 18, "elevation": 1, "fortified": True, "wall_style": "STONE_WALL"},
            {"pad_id": "ecbatana", "player_slot": 2, "x": 196 / 239, "y": 44 / 239, "width_tiles": 22, "height_tiles": 18, "elevation": 3, "fortified": True, "wall_style": "CITY_WALL"},
            {"pad_id": "harpago", "player_slot": 3, "x": 74 / 239, "y": 54 / 239, "width_tiles": 18, "height_tiles": 16, "elevation": 2},
            {"pad_id": "susiana", "player_slot": 4, "x": 34 / 239, "y": 134 / 239, "width_tiles": 16, "height_tiles": 14, "elevation": 0},
            {"pad_id": "zagros_clans", "player_slot": 5, "x": 178 / 239, "y": 138 / 239, "width_tiles": 16, "height_tiles": 14, "elevation": 2},
            {"pad_id": "pasargadae", "player_slot": 6, "x": 126 / 239, "y": 200 / 239, "width_tiles": 18, "height_tiles": 14, "elevation": 0},
        ],
        "corridors": [
            {
                "corridor_id": "west_pass",
                "from_pad": "anshan",
                "to_pad": "ecbatana",
                "waypoints": [[44 / 239, 196 / 239], [66 / 239, 130 / 239], [74 / 239, 54 / 239], [128 / 239, 56 / 239], [196 / 239, 44 / 239]],
                "width_tiles": 9,
                "wobble_amp": 5.0,
            },
            {
                "corridor_id": "east_pass",
                "from_pad": "anshan",
                "to_pad": "ecbatana",
                "waypoints": [[44 / 239, 196 / 239], [126 / 239, 200 / 239], [178 / 239, 138 / 239], [194 / 239, 92 / 239], [196 / 239, 44 / 239]],
                "width_tiles": 9,
                "wobble_amp": 5.0,
            },
            {
                "corridor_id": "susiana_branch",
                "from_pad": "anshan",
                "to_pad": "harpago",
                "waypoints": [[44 / 239, 196 / 239], [34 / 239, 134 / 239], [74 / 239, 54 / 239]],
                "width_tiles": 7,
                "wobble_amp": 3.5,
            },
        ],
        "rivers": [
            {
                "river_id": "kur_polvar",
                "waypoints": [[4 / 239, 16 / 239], [78 / 239, 96 / 239], [124 / 239, 146 / 239], [168 / 239, 198 / 239], [226 / 239, 236 / 239]],
                "width_tiles": 4.4,
            }
        ],
    }
    return build_skeleton_from_spec(legacy_spec, width, height, seed_hydro=seed_hydro)
