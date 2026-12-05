"""Track A biome renderer: Tactical Skeleton -> Elevation -> SettlementPlanner -> Gaia Ecology + L3 metrics."""

from __future__ import annotations

import hashlib
import json
from collections import deque
from functools import lru_cache
from pathlib import Path
from typing import Any

import jsonschema
import numpy as np
import yaml

from aoe2_factory.settlement import (
    BLOCKER_IDS,
    CLIFF_IDS,
    FOOTPRINT_TABLE,
    MICRODECOR_IDS,
    RUIN_IDS,
    OccupancyClass,
    OccupancyGrid,
    SettlementPlan,
    SettlementPlanner,
    anchor_coords,
    footprint_tiles,
    get_footprint_spec,
)
from aoe2_factory.terrain.noise import derive_seeds, fbm_2d, scale_wavelength, warped_fbm_2d
from aoe2_factory.terrain.preview import render_minimap_png
from aoe2_factory.terrain.skeleton import (
    PadSpec,
    TacticalSkeleton,
    build_skeleton_from_spec,
    distance_field_chamfer,
    validate_map_dimensions,
)

# Verified TerrainId integers (AoE2ScenarioParser 0.9.1)
T_GRASS_1 = 0
T_WATER_SHALLOW = 1
T_BEACH = 2
T_DIRT_3 = 3
T_SHALLOWS = 4
T_DIRT_1 = 6
T_GRASS_3 = 9
T_FOREST_OAK = 10
T_DIRT_2 = 11
T_GRASS_2 = 12
T_DESERT_SAND = 14
T_FOREST_PINE = 19
T_WATER_MEDIUM = 23
T_ROAD = 24
T_ROAD_BROKEN = 25
T_ROCK_1 = 40
T_DIRT_SAVANNAH = 41
T_DIRT_4 = 42
T_DESERT_CRACKED = 45
T_FOREST_ACACIA = 50
T_GRASS_JUNGLE = 60
T_DIRT_MUD = 76
T_ROAD_GRAVEL = 78
T_FOREST_MEDITERRANEAN = 88
T_GRASS_DRY = 100

# Verified Gaia unit IDs
TREE_SPECIES = [1347, 1349, 1348, 411, 350, 1250]  # Cypress, Olive, Italian Pine, Oak, Pine, Dead
CLIFF_DEFAULT_IDS = [264, 265, 266, 267, 268, 269, 270, 271, 272]
CLIFF_DESERT_IDS = [1849, 1850, 1851, 1852, 1853, 1854, 1855, 1856]
ROCK_DECOR_IDS = [623, 1323]
MICRODECOR_NATURE_IDS = [332, 333, 334, 335, 709, 710, 1360, 1361, 1362, 1363]
U_GOLD = 66
U_STONE = 102
U_FORAGE = 59
U_RELIC = 285
U_BLOCKER = 1776
U_FISH_PERCH = 53
U_SHORE_FISH = 69
U_STONE_WALL = 117


def _repo_root() -> Path:
    return Path(__file__).resolve().parents[3]


@lru_cache(maxsize=1)
def _load_enum_snapshot() -> dict[str, Any]:
    path = _repo_root() / "schemas" / "enum_snapshot_0.9.1.json"
    return json.loads(path.read_text(encoding="utf-8"))


def _water_terrain_ids() -> frozenset[int]:
    snap = _load_enum_snapshot()
    return frozenset(int(x) for x in snap["enums"]["WATER_TERRAIN_IDS"])


def _impassable_water_ids() -> frozenset[int]:
    snap = _load_enum_snapshot()
    return frozenset(int(x) for x in snap["enums"]["WATER_IMPASSABLE_IDS"])


def _valid_terrain_ids() -> frozenset[int]:
    snap = _load_enum_snapshot()
    return frozenset(int(v) for v in snap["enums"]["TerrainId"].values())


def _ruin_name_to_const() -> dict[str, int]:
    snap = _load_enum_snapshot()
    return {str(k).upper(): int(v) for k, v in snap["enums"]["RuinIds"].items()}


def load_biome_profile(profile_id: str) -> dict[str, Any]:
    """Load a biome profile YAML from profiles/<profile_id>.yaml."""
    path = _repo_root() / "profiles" / f"{profile_id}.yaml"
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def _compute_water_land_steps_bad(elevation: np.ndarray, water_mask: np.ndarray) -> int:
    bad = 0
    horiz = water_mask[:, :-1] != water_mask[:, 1:]
    bad += int(np.sum(horiz & (elevation[:, :-1] != elevation[:, 1:])))
    vert = water_mask[:-1, :] != water_mask[1:, :]
    bad += int(np.sum(vert & (elevation[:-1, :] != elevation[1:, :])))
    return bad


def _check_pads_bfs_connected_real(
    water_mask: np.ndarray,
    settlement_plan: SettlementPlan,
    gaia_units: list[dict[str, Any]],
    pads: list[PadSpec],
) -> bool:
    """Verify pad-to-pad connectivity using 8-connected corner-rule BFS on real footprints."""
    if len(pads) <= 1:
        return True
    h, w = water_mask.shape
    passable = ~water_mask

    for u in settlement_plan.units:
        uc = int(u["unit_const"])
        spec = FOOTPRINT_TABLE.get(uc)
        if spec is None or spec.walkable_in_bfs:
            continue
        # Gates are passable for friendly pathing check
        if spec.chain_subtype == "gate":
            continue
        for tx, ty in footprint_tiles(u["x"], u["y"], uc):
            if 0 <= tx < w and 0 <= ty < h:
                passable[ty, tx] = False

    for g in gaia_units:
        uc = int(g["unit_const"])
        spec = FOOTPRINT_TABLE.get(uc)
        if spec is None or spec.walkable_in_bfs:
            continue
        for tx, ty in footprint_tiles(g["x"], g["y"], uc):
            if 0 <= tx < w and 0 <= ty < h:
                passable[ty, tx] = False

    targets: list[tuple[int, int]] = []
    for p in pads:
        pt = settlement_plan.interior_entries.get(p.pad_id, (p.cx, p.cy))
        if not (0 <= pt[0] < w and 0 <= pt[1] < h) or not passable[pt[1], pt[0]]:
            return False
        targets.append(pt)

    start = targets[0]
    visited = np.zeros((h, w), dtype=bool)
    visited[start[1], start[0]] = True
    queue: deque[tuple[int, int]] = deque([start])

    while queue:
        cx, cy = queue.popleft()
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

    return all(bool(visited[ty, tx]) for tx, ty in targets)


def _build_elevation(
    skeleton: TacticalSkeleton,
    profile: dict[str, Any],
    seed_relief: int,
) -> np.ndarray:
    h, w = skeleton.height, skeleton.width
    max_elev = min(16, int(profile["elevation"]["max"]))

    policy = skeleton.scale_policy or {}
    ref_size = int(policy.get("reference_size", 240))
    scale_ratio = float(policy.get("scale_ratio", w / 240.0))
    fbm_floor = float(policy.get("relative", {}).get("fbm_floor_scale", 6.0))
    valley_flat = int(policy.get("clamped", {}).get("valley_flat_tiles", 4))
    shore_lock_tiles = int(policy.get("absolute", {}).get("shore_lock_tiles", 3))

    wl = scale_wavelength(46.0, w, reference_size=ref_size, floor_scale=fbm_floor)
    warp_s = max(4.0, 14.0 * scale_ratio)
    ridge_noise = warped_fbm_2d(h, w, base_scale=wl, octaves=4, warp_strength=warp_s, seed=seed_relief)

    # Distance from playable valley (pads + corridors + river + fords)
    valley_mask = skeleton.pad_mask | skeleton.corridor_mask | skeleton.river_mask | skeleton.ford_mask
    dist_valley = distance_field_chamfer(valley_mask).astype(np.float64)

    rise_dist = max(14.0, 26.0 * scale_ratio)
    mountain_factor = np.clip((dist_valley - float(valley_flat)) / rise_dist, 0.0, 1.0)

    # Boost elevation smoothly along declared ridge/cliff barriers
    ridge_barrier_mask = np.zeros((h, w), dtype=bool)
    for rec in skeleton.barrier_records:
        if rec.get("kind") in ("ridge", "cliff"):
            ridge_barrier_mask |= rec["mask"]
    if np.any(ridge_barrier_mask):
        d_rb = distance_field_chamfer(ridge_barrier_mask).astype(np.float64)
        rb_reach = max(5.0, 11.0 * scale_ratio)
        rb_boost = np.clip(1.0 - d_rb / rb_reach, 0.0, 1.0) * 0.88
        mountain_factor = np.maximum(mountain_factor, rb_boost)

    base_score = (ridge_noise ** 1.15) * mountain_factor

    # Calibrate elev == 0 fraction smoothly toward profile diagnostic_ranges.elev_0_pct
    all_water = skeleton.river_mask | skeleton.ford_mask
    dist_water = distance_field_chamfer(all_water)
    shore_lock = all_water | (dist_water <= float(shore_lock_tiles))

    elevated_pad_mask = np.zeros((h, w), dtype=bool)
    for pad in skeleton.pads:
        if pad.elevation > 0:
            pm = skeleton.per_pad_masks.get(pad.pad_id)
            if pm is None:
                pm = np.zeros((h, w), dtype=bool)
                x0 = max(2, pad.cx - pad.width // 2)
                x1 = min(w - 2, pad.cx + pad.width // 2)
                y0 = max(2, pad.cy - pad.height // 2)
                y1 = min(h - 2, pad.cy + pad.height // 2)
                pm[y0:y1, x0:x1] = True
            elevated_pad_mask |= pm

    forced_flat = shore_lock | (dist_valley <= float(valley_flat)) | (skeleton.pad_mask & (~elevated_pad_mask))
    hill_candidates = (~forced_flat) & (~elevated_pad_mask)

    elev_0_range = profile.get("diagnostic_ranges", {}).get("elev_0_pct", [35.0, 60.0])
    target_elev_0 = 0.5 * (float(elev_0_range[0]) + float(elev_0_range[1])) / 100.0
    forced_flat_frac = float(np.mean(forced_flat))
    hill_frac = float(np.mean(hill_candidates))

    if max_elev <= 0 or hill_frac <= 1e-6:
        elev = np.zeros((h, w), dtype=np.int32)
    else:
        extra_flat_needed = max(0.0, target_elev_0 - forced_flat_frac)
        q = float(np.clip(extra_flat_needed / hill_frac, 0.05, 0.92))
        thresh = float(np.quantile(base_score[hill_candidates], q))
        # Ensure ridge barriers always get non-zero elevation outside valleys/shores
        effective_score = base_score.copy()
        if np.any(ridge_barrier_mask):
            effective_score[ridge_barrier_mask] = np.maximum(
                effective_score[ridge_barrier_mask],
                min(0.95, thresh + 0.35),
            )
        hill_norm = np.clip((effective_score - thresh) / max(1e-6, 1.0 - thresh), 0.0, 1.0)
        elev = np.round((hill_norm ** 0.85) * max_elev).astype(np.int32)
        elev[forced_flat] = 0
        if np.any(ridge_barrier_mask):
            # Ridge tips anchored into a valley margin keep a short ramp (+1 per tile, max 2) instead of
            # sitting flat under their cliffs; water shores and pads stay flat.
            ramp_zone = ridge_barrier_mask & forced_flat & (~shore_lock) & (~skeleton.pad_mask)
            ramp = np.clip(np.round(dist_valley), 0, 2).astype(np.int32)
            elev[ramp_zone] = np.maximum(elev[ramp_zone], ramp[ramp_zone])

    # Stamp organic flat pads with smooth 3-4 chamfer feathering
    for pad in skeleton.pads:
        if pad.elevation <= 0:
            continue
        single_pad = skeleton.per_pad_masks.get(pad.pad_id)
        if single_pad is None:
            single_pad = np.zeros((h, w), dtype=bool)
            x0 = max(2, pad.cx - pad.width // 2)
            x1 = min(w - 2, pad.cx + pad.width // 2)
            y0 = max(2, pad.cy - pad.height // 2)
            y1 = min(h - 2, pad.cy + pad.height // 2)
            single_pad[y0:y1, x0:x1] = True
        d_pad = distance_field_chamfer(single_pad).astype(np.float64)
        feather = np.clip(1.0 - d_pad / 4.0, 0.0, 1.0)
        pad_elev = np.round(pad.elevation * feather).astype(np.int32)
        elev = np.maximum(elev, pad_elev)
        elev[single_pad] = pad.elevation

    # Enforce strict 0-step water-to-land contact (ADR / Engine Truth #5 / L3-H2)
    elev[shore_lock] = 0

    return np.clip(elev, 0, max_elev).astype(np.uint8)


def _paint_terrain_and_layer(
    skeleton: TacticalSkeleton,
    elevation: np.ndarray,
    profile: dict[str, Any],
    seed_biome: int,
) -> tuple[np.ndarray, np.ndarray]:
    h, w = skeleton.height, skeleton.width
    policy = skeleton.scale_policy or {}
    ref_size = int(policy.get("reference_size", 240))
    scale_ratio = float(policy.get("scale_ratio", w / 240.0))
    fbm_floor = float(policy.get("relative", {}).get("fbm_floor_scale", 6.0))

    biome_n = warped_fbm_2d(
        h,
        w,
        base_scale=scale_wavelength(34.0, w, reference_size=ref_size, floor_scale=fbm_floor),
        octaves=4,
        warp_strength=max(3.0, 10.0 * scale_ratio),
        seed=seed_biome,
    )
    detail_n = warped_fbm_2d(
        h,
        w,
        base_scale=scale_wavelength(16.0, w, reference_size=ref_size, floor_scale=fbm_floor),
        octaves=3,
        warp_strength=max(2.0, 6.0 * scale_ratio),
        seed=seed_biome + 53,
    )
    layer_n = warped_fbm_2d(
        h,
        w,
        base_scale=scale_wavelength(24.0, w, reference_size=ref_size, floor_scale=fbm_floor),
        octaves=3,
        warp_strength=max(2.5, 8.0 * scale_ratio),
        seed=seed_biome + 97,
    )

    profile_id = str(profile.get("profile_id", "montanha_passo"))
    if profile_id == "vale_fluvial_oasis":
        base_pal = (T_GRASS_DRY, T_DESERT_SAND, T_DIRT_SAVANNAH, T_DIRT_1, T_DESERT_CRACKED, T_ROCK_1)
    elif profile_id == "planicie_estepe":
        base_pal = (T_GRASS_3, T_GRASS_DRY, T_DIRT_SAVANNAH, T_DIRT_1, T_DIRT_4, T_ROCK_1)
    elif profile_id == "costeiro_naval":
        base_pal = (T_GRASS_1, T_GRASS_3, T_GRASS_DRY, T_BEACH, T_DIRT_1, T_ROCK_1)
    elif profile_id == "cerco_urbano":
        base_pal = (T_GRASS_1, T_GRASS_DRY, T_DIRT_1, T_DIRT_SAVANNAH, T_DIRT_4, T_ROCK_1)
    else:
        base_pal = (T_GRASS_3, T_GRASS_DRY, T_DIRT_SAVANNAH, T_DIRT_1, T_DIRT_4, T_ROCK_1)

    terrain = np.full((h, w), base_pal[1], dtype=np.int16)

    # Organic valley & highland mix (NO 1:1 elevation -> terrain_id coupling)
    score = biome_n * 0.65 + detail_n * 0.35 + (elevation.astype(np.float64) / 28.0)
    terrain[score < 0.38] = base_pal[0]
    terrain[(score >= 0.38) & (score < 0.52)] = base_pal[1]
    terrain[(score >= 0.52) & (score < 0.64)] = base_pal[2]
    terrain[(score >= 0.64) & (score < 0.76)] = base_pal[3]
    terrain[(score >= 0.76) & (score < 0.88)] = base_pal[4]
    terrain[score >= 0.88] = base_pal[5]

    # Highland rocky crags where both elevation and noise are high
    crag = (elevation >= 6) & (detail_n > 0.52)
    terrain[crag] = T_ROCK_1
    cracked = (elevation >= 4) & (elevation < 7) & (biome_n > 0.58)
    terrain[cracked] = T_DESERT_CRACKED

    # Subtle dirt wear inside corridors (NOT solid road), and crisp 1-2 tile road surface ONLY on road_center_mask
    all_water = skeleton.river_mask | skeleton.ford_mask
    corridor_dirt = skeleton.corridor_mask & (~skeleton.road_center_mask) & (~all_water) & (detail_n > 0.54)
    terrain[corridor_dirt] = T_DIRT_1

    road_tiles = skeleton.road_center_mask & (~all_water)
    terrain[road_tiles & (detail_n > 0.38)] = T_ROAD_GRAVEL
    terrain[road_tiles & (detail_n <= 0.38)] = T_ROAD_BROKEN

    # River & fords
    terrain[skeleton.river_mask] = T_WATER_SHALLOW
    land_dist = distance_field_chamfer(~skeleton.river_mask)
    terrain[skeleton.river_mask & (land_dist >= 2.0)] = T_WATER_MEDIUM
    terrain[skeleton.ford_mask] = T_SHALLOWS

    # Free Visual Chaos + secondary trails in layer (-1 or VALID_TERRAIN_IDS)
    layer = np.full((h, w), -1, dtype=np.int16)
    non_water = ~all_water
    layer_cfg = profile.get("layer", {})
    cov_range = profile.get("diagnostic_ranges", {}).get("layer_coverage_pct", [25.0, 50.0])
    target_cov = 0.5 * (float(cov_range[0]) + float(cov_range[1])) / 100.0

    # Forced contextual overlays: secondary trails & shore mud
    trail_overlay = np.zeros((h, w), dtype=bool)
    if bool(layer_cfg.get("road_overlay_enabled", True)):
        if np.any(skeleton.trail_mask):
            trail_overlay = non_water & skeleton.trail_mask & (detail_n > 0.36)
        else:
            trail_overlay = non_water & skeleton.corridor_mask & (~skeleton.road_center_mask) & (detail_n > 0.58)
        layer[trail_overlay & (detail_n > 0.55)] = T_ROAD_BROKEN
        layer[trail_overlay & (detail_n <= 0.55)] = T_DIRT_3

    mud_overlay = np.zeros((h, w), dtype=bool)
    if bool(layer_cfg.get("shore_mud_enabled", True)):
        mud_overlay = non_water & (skeleton.dist_river <= 2.2) & (detail_n > 0.48)
        layer[mud_overlay] = T_DIRT_MUD

    # Calibrate organic ground layer patches on remaining non-water tiles to stay inside diagnostic_ranges
    available_layer = non_water & (~trail_overlay) & (~mud_overlay) & (~skeleton.road_center_mask)
    existing_cov = float(np.count_nonzero(layer >= 0)) / float(h * w)
    avail_frac = float(np.count_nonzero(available_layer)) / float(h * w)
    if avail_frac > 1e-6:
        needed_frac = max(0.02, target_cov - existing_cov)
        q_layer = float(np.clip(1.0 - (needed_frac / avail_frac), 0.15, 0.92))
        l_thresh = float(np.quantile(layer_n[available_layer], q_layer))
        span = max(0.05, 1.0 - l_thresh)
        m1 = available_layer & (layer_n > l_thresh) & (layer_n <= l_thresh + 0.34 * span)
        m2 = available_layer & (layer_n > l_thresh + 0.34 * span) & (layer_n <= l_thresh + 0.68 * span)
        m3 = available_layer & (layer_n > l_thresh + 0.68 * span)
        layer[m1] = T_GRASS_3
        layer[m2] = T_DIRT_SAVANNAH
        layer[m3] = T_DIRT_1

    return terrain, layer


def _resolve_ruins_whitelist(map_spec: dict[str, Any] | None) -> list[int]:
    if not map_spec:
        return []
    raw_wl = map_spec.get("ruins_whitelist") or []
    name_map = _ruin_name_to_const()
    resolved: list[int] = []
    for item in raw_wl:
        if isinstance(item, int) and not isinstance(item, bool):
            if item in RUIN_IDS and item not in resolved:
                resolved.append(int(item))
        elif isinstance(item, str):
            key = item.strip().upper()
            if key in name_map and name_map[key] not in resolved:
                resolved.append(name_map[key])
            elif key.isdigit() and int(key) in RUIN_IDS and int(key) not in resolved:
                resolved.append(int(key))
    return resolved


def _trace_4connected_chain(pts: list[tuple[float, float]], width: int, height: int) -> list[tuple[int, int, float, float]]:
    """Convert dense float polyline points into a 4-connected tile chain with tangent (dx, dy)."""
    chain: list[tuple[int, int, float, float]] = []
    seen: set[tuple[int, int]] = set()
    prev_tx: int | None = None
    prev_ty: int | None = None

    for idx, (px, py) in enumerate(pts):
        tx = int(np.clip(round(px), 0, width - 1))
        ty = int(np.clip(round(py), 0, height - 1))
        nxt = pts[min(idx + 1, len(pts) - 1)]
        prv = pts[max(idx - 1, 0)]
        tdx = float(nxt[0] - prv[0])
        tdy = float(nxt[1] - prv[1])

        if prev_tx is not None and prev_ty is not None:
            # Fill orthogonal step if jumping diagonally or skipping a tile
            cx, cy = prev_tx, prev_ty
            while cx != tx or cy != ty:
                if abs(tx - cx) >= abs(ty - cy):
                    cx += 1 if tx > cx else -1
                else:
                    cy += 1 if ty > cy else -1
                if (cx, cy) not in seen:
                    seen.add((cx, cy))
                    chain.append((cx, cy, tdx, tdy))
        elif (tx, ty) not in seen:
            seen.add((tx, ty))
            chain.append((tx, ty, tdx, tdy))
        prev_tx, prev_ty = tx, ty
    return chain


def _cliff_sprite_for_tangent(dx: float, dy: float, cliff_pool: list[int], idx: int) -> int:
    angle = float(np.arctan2(dy, dx))
    bucket = int(round(((angle + np.pi) / (2.0 * np.pi)) * len(cliff_pool))) % len(cliff_pool)
    return int(cliff_pool[(bucket + (idx % 2)) % len(cliff_pool)])


def _place_gaia_ecology(
    skeleton: TacticalSkeleton,
    terrain: np.ndarray,
    elevation: np.ndarray,
    profile: dict[str, Any],
    seed_groves: int,
    occupancy: OccupancyGrid,
    *,
    map_spec: dict[str, Any] | None = None,
    max_total_objects: int = 20000,
    ir_units_est: int = 250,
    settlement_count: int = 0,
) -> tuple[list[dict[str, Any]], dict[str, int]]:
    h, w = skeleton.height, skeleton.width
    rng = np.random.default_rng(int(seed_groves))
    policy = skeleton.scale_policy or {}
    ref_size = int(policy.get("reference_size", 240))
    scale_ratio = float(policy.get("scale_ratio", w / 240.0))
    fbm_floor = float(policy.get("relative", {}).get("fbm_floor_scale", 6.0))

    grove_n = warped_fbm_2d(
        h,
        w,
        base_scale=scale_wavelength(26.0, w, reference_size=ref_size, floor_scale=fbm_floor),
        octaves=3,
        warp_strength=max(2.5, 8.0 * scale_ratio),
        seed=seed_groves,
    )

    all_water = skeleton.river_mask | skeleton.ford_mask
    profile_id = str(profile.get("profile_id", "montanha_passo"))
    cliff_pool = CLIFF_DESERT_IDS if profile_id == "vale_fluvial_oasis" else CLIFF_DEFAULT_IDS

    gaia: list[dict[str, Any]] = []

    def _commit(uc: int, x: float, y: float, *, rot: float = 0.0, frame: int = 0, allow_water: bool = False) -> bool:
        if not occupancy.can_place(uc, x, y, allow_water=allow_water):
            return False
        occupancy.place(uc, x, y, owner=0, allow_water=allow_water)
        gaia.append({
            "unit_const": int(uc),
            "x": float(x),
            "y": float(y),
            "rotation": float(rot),
            "frame": int(frame),
        })
        return True

    # 1. Barrier sealing & continuous barrier-anchored cliff polylines
    for rec in skeleton.barrier_records:
        kind = str(rec.get("kind", "ridge"))
        b_mask = rec["mask"]
        pts = rec["polyline_pts"]
        use_blockers = bool(rec.get("use_visual_blockers", False))

        valid_barrier = b_mask & (~skeleton.pad_mask) & (~skeleton.corridor_mask) & (~all_water)
        if not np.any(valid_barrier):
            continue

        if kind in ("cliff", "ridge"):
            chain = _trace_4connected_chain(pts, w, h)
            # Place continuous 4-connected cliff polyline along barrier crest
            for idx, (tx, ty, tdx, tdy) in enumerate(chain):
                if not valid_barrier[ty, tx]:
                    continue
                uc = _cliff_sprite_for_tangent(tdx, tdy, cliff_pool, idx)
                ax, ay = anchor_coords(tx + 0.5, ty + 0.5, uc)
                _commit(uc, ax, ay, rot=float(rng.uniform(0.0, 6.283)), frame=int(rng.integers(0, 4)))

            # Reinforce barrier core (within ~1.5 tiles of crest) so corner-rule BFS cannot leak
            crest_mask = np.zeros((h, w), dtype=bool)
            for tx, ty, _, _ in chain:
                if valid_barrier[ty, tx]:
                    crest_mask[ty, tx] = True
            if np.any(crest_mask):
                d_crest = distance_field_chamfer(crest_mask)
                core_band = valid_barrier & (d_crest <= 1.5) & (occupancy.kind == OccupancyClass.FREE)
                by_c, bx_c = np.where(core_band)
                for idx in range(len(bx_c)):
                    tx, ty = int(bx_c[idx]), int(by_c[idx])
                    if use_blockers:
                        _commit(U_BLOCKER, tx + 0.5, ty + 0.5)
                    else:
                        uc = int(ROCK_DECOR_IDS[idx % len(ROCK_DECOR_IDS)])
                        _commit(uc, tx + 0.5, ty + 0.5, rot=float(rng.uniform(0.0, 6.283)))

        elif kind == "forest_wall":
            by_f, bx_f = np.where(valid_barrier & (occupancy.kind == OccupancyClass.FREE))
            for idx in range(len(bx_f)):
                tx, ty = int(bx_f[idx]), int(by_f[idx])
                terrain[ty, tx] = T_FOREST_PINE if elevation[ty, tx] >= 3 else T_FOREST_OAK
                uc = int(TREE_SPECIES[idx % len(TREE_SPECIES)])
                _commit(uc, tx + 0.5, ty + 0.5, rot=float(rng.uniform(0.0, 6.283)), frame=int(rng.integers(0, 4)))
            if use_blockers:
                chain = _trace_4connected_chain(pts, w, h)
                for tx, ty, _, _ in chain:
                    if valid_barrier[ty, tx] and occupancy.kind[ty, tx] == OccupancyClass.FREE:
                        _commit(U_BLOCKER, tx + 0.5, ty + 0.5)

        elif kind == "rock":
            by_r, bx_r = np.where(valid_barrier & (occupancy.kind == OccupancyClass.FREE))
            for idx in range(len(bx_r)):
                tx, ty = int(bx_r[idx]), int(by_r[idx])
                uc = int(ROCK_DECOR_IDS[idx % len(ROCK_DECOR_IDS)])
                _commit(uc, tx + 0.5, ty + 0.5, rot=float(rng.uniform(0.0, 6.283)))
            if use_blockers:
                chain = _trace_4connected_chain(pts, w, h)
                for tx, ty, _, _ in chain:
                    if valid_barrier[ty, tx] and occupancy.kind[ty, tx] == OccupancyClass.FREE:
                        _commit(U_BLOCKER, tx + 0.5, ty + 0.5)

        elif kind == "wall":
            chain = _trace_4connected_chain(pts, w, h)
            for tx, ty, _, _ in chain:
                if valid_barrier[ty, tx]:
                    _commit(U_STONE_WALL, tx + 0.5, ty + 0.5)

    # 2. Continuous slope-gradient cliff polylines (no 3x3 exclusion)
    gy_e, gx_e = np.gradient(elevation.astype(np.float32))
    slope = np.hypot(gx_e, gy_e)
    steep_mask = (
        (~skeleton.pad_mask)
        & (~skeleton.corridor_mask)
        & (~all_water)
        & (~skeleton.barrier_mask)
        & (occupancy.kind == OccupancyClass.FREE)
        & (slope >= 1.15)
        & (elevation >= 3)
    )
    sy_s, sx_s = np.where(steep_mask)
    if len(sx_s) > 0:
        slope_cliff_cap = max(24, min(360, int(max_total_objects * 0.025)))
        visited_steep = np.zeros((h, w), dtype=bool)
        placed_slope_cliffs = 0
        # Sort by steepest gradient first deterministically
        scores = slope[sy_s, sx_s]
        order = np.argsort(-scores, kind="mergesort")
        for idx in order:
            if placed_slope_cliffs >= slope_cliff_cap:
                break
            sx0, sy0 = int(sx_s[idx]), int(sy_s[idx])
            if visited_steep[sy0, sx0] or not steep_mask[sy0, sx0]:
                continue
            # Walk a connected contour polyline along steep neighbors
            cx, cy = sx0, sy0
            chain_len = 0
            while chain_len < 16 and placed_slope_cliffs < slope_cliff_cap:
                if visited_steep[cy, cx]:
                    break
                visited_steep[cy, cx] = True
                if not steep_mask[cy, cx]:
                    break
                # Tangent perpendicular to elevation gradient (contour direction)
                tdx = float(-gy_e[cy, cx])
                tdy = float(gx_e[cy, cx])
                uc = _cliff_sprite_for_tangent(tdx, tdy, cliff_pool, chain_len)
                ax, ay = anchor_coords(cx + 0.5, cy + 0.5, uc)
                if _commit(uc, ax, ay, rot=float(rng.uniform(0.0, 6.283)), frame=int(rng.integers(0, 4))):
                    placed_slope_cliffs += 1
                    chain_len += 1
                # Pick best adjacent unvisited steep neighbor aligned with contour
                best_nxt: tuple[int, int] | None = None
                best_score = -1.0
                for dx in (-1, 0, 1):
                    for dy in (-1, 0, 1):
                        if dx == 0 and dy == 0:
                            continue
                        nx, ny = cx + dx, cy + dy
                        if 0 <= nx < w and 0 <= ny < h and not visited_steep[ny, nx] and steep_mask[ny, nx]:
                            align = (dx * tdx + dy * tdy) / max(1e-5, float(np.hypot(dx, dy)))
                            sc_val = float(slope[ny, nx]) + max(0.0, align) * 0.5
                            if sc_val > best_score:
                                best_score = sc_val
                                best_nxt = (nx, ny)
                if best_nxt is None:
                    break
                cx, cy = best_nxt

    # 3. Cultural ruins_whitelist (ONLY place whitelisted ruins; 0 if empty)
    allowed_ruins = _resolve_ruins_whitelist(map_spec)
    if allowed_ruins:
        landmark_coords: list[tuple[float, float]] = []
        if map_spec and map_spec.get("resource_zones", {}).get("exploration"):
            for ez in map_spec["resource_zones"]["exploration"][:3]:
                if "x" in ez and "y" in ez:
                    landmark_coords.append((
                        float(ez["x"]) * (w - 1) + 3.0,
                        float(ez["y"]) * (h - 1) + 3.0,
                    ))
        if not landmark_coords:
            landmark_coords = [
                (0.35 * (w - 1), 0.45 * (h - 1)),
                (0.65 * (w - 1), 0.30 * (h - 1)),
                (0.25 * (w - 1), 0.55 * (h - 1)),
            ]
        for i, (lx, ly) in enumerate(landmark_coords[:3]):
            ruin_uc = int(allowed_ruins[i % len(allowed_ruins)])
            pos = occupancy.find_free_footprint(ruin_uc, lx, ly, max_radius=10)
            if pos is not None:
                tiles = footprint_tiles(pos[0], pos[1], ruin_uc)
                if all(
                    0 <= tx < w and 0 <= ty < h
                    and not all_water[ty, tx]
                    and not skeleton.pad_mask[ty, tx]
                    and not skeleton.road_center_mask[ty, tx]
                    for tx, ty in tiles
                ):
                    _commit(ruin_uc, pos[0], pos[1], rot=float(rng.uniform(0.0, 6.283)))

    # 4. Two-layer Resources (starter near pads outside footprints; exploration outside pads)
    res_kind_map = {
        "gold": U_GOLD,
        "stone": U_STONE,
        "forage": U_FORAGE,
        "relic": U_RELIC,
        "fish": U_SHORE_FISH,
    }
    pad_by_id = {p.pad_id: p for p in skeleton.pads}
    starter_placed = 0
    exploration_placed = 0
    exploration_outside_pads = 0
    # Settlement influence radius: resources farther than this from every pad demand exploration.
    influence_radius = float(np.clip(round(12.0 * scale_ratio), 8, 20))
    resources_far = 0

    def _place_resource_cluster(
        uc: int,
        cx: float,
        cy: float,
        count: int,
        radius: int,
        *,
        forbid_pad_mask: bool,
    ) -> tuple[int, int]:
        nonlocal resources_far
        placed_here = 0
        outside_here = 0
        is_aquatic = uc in (U_FISH_PERCH, U_SHORE_FISH)
        offsets = [
            (dx, dy)
            for dy in range(-radius, radius + 1)
            for dx in range(-radius, radius + 1)
        ]
        offsets.sort(key=lambda d: (d[0] * d[0] + d[1] * d[1], abs(d[0]) + abs(d[1])))
        ix, iy = int(round(cx)), int(round(cy))
        for dx, dy in offsets:
            if placed_here >= count:
                break
            tx = ix + dx
            ty = iy + dy
            if not (2 <= tx < w - 2 and 2 <= ty < h - 2):
                continue
            if is_aquatic:
                if not skeleton.river_mask[ty, tx]:
                    continue
                if _commit(uc, tx + 0.5, ty + 0.5, allow_water=True):
                    placed_here += 1
                    if not skeleton.pad_mask[ty, tx]:
                        outside_here += 1
                    if skeleton.dist_pad[ty, tx] > influence_radius:
                        resources_far += 1
                continue
            if all_water[ty, tx] or skeleton.road_center_mask[ty, tx] or skeleton.barrier_mask[ty, tx]:
                continue
            if forbid_pad_mask and skeleton.pad_mask[ty, tx]:
                continue
            ax, ay = anchor_coords(tx + 0.5, ty + 0.5, uc)
            if _commit(uc, ax, ay):
                placed_here += 1
                if not skeleton.pad_mask[ty, tx]:
                    outside_here += 1
                if skeleton.dist_pad[ty, tx] > influence_radius:
                    resources_far += 1
        return placed_here, outside_here

    res_zones = (map_spec or {}).get("resource_zones") or {}
    if res_zones:
        for s_idx, sz in enumerate(res_zones.get("starter") or []):
            kind = str(sz.get("kind", "gold")).lower()
            if kind == "wood":
                continue
            uc = res_kind_map.get(kind)
            if uc is None:
                continue
            count = int(sz.get("count", 5))
            radius = max(3, int(round(float(sz.get("radius_tiles", 6)))))
            if "x" in sz and "y" in sz:
                rx = float(sz["x"]) * (w - 1)
                ry = float(sz["y"]) * (h - 1)
            elif sz.get("pad_id") in pad_by_id:
                p = pad_by_id[sz["pad_id"]]
                # Offset outside fortified walls / inner building cluster
                ang = (s_idx * 2.1 + p.player_slot) % (2.0 * np.pi)
                off_r = max(p.width, p.height) * 0.5 + 2.0
                rx = float(np.clip(p.cx + np.cos(ang) * off_r, 3, w - 4))
                ry = float(np.clip(p.cy + np.sin(ang) * off_r, 3, h - 4))
            else:
                continue
            pl_cnt, _ = _place_resource_cluster(uc, rx, ry, count, radius, forbid_pad_mask=False)
            starter_placed += pl_cnt

        for ez in res_zones.get("exploration") or []:
            kind = str(ez.get("kind", "gold")).lower()
            if kind == "wood":
                continue
            uc = res_kind_map.get(kind)
            if uc is None:
                continue
            count = int(ez.get("count", 5))
            radius = max(4, int(round(float(ez.get("radius_tiles", 8)))))
            if "x" in ez and "y" in ez:
                rx = float(ez["x"]) * (w - 1)
                ry = float(ez["y"]) * (h - 1)
            else:
                rx = 0.5 * (w - 1)
                ry = 0.5 * (h - 1)
            pl_cnt, out_cnt = _place_resource_cluster(uc, rx, ry, count, radius, forbid_pad_mask=True)
            exploration_placed += pl_cnt
            exploration_outside_pads += out_cnt
    else:
        # Synthesize balanced starter + exploration layers when map_spec omits resource_zones
        for pad in skeleton.pads:
            if pad.player_slot <= 0:
                continue
            off_x = pad.width // 2 + 2
            off_y = pad.height // 2 + 2
            for uc, dx, dy, cnt in (
                (U_GOLD, -off_x, 0, 5),
                (U_STONE, off_x, 0, 4),
                (U_FORAGE, 0, off_y, 4),
            ):
                rx = float(np.clip(pad.cx + dx, 3, w - 4))
                ry = float(np.clip(pad.cy + dy, 3, h - 4))
                pl_cnt, _ = _place_resource_cluster(uc, rx, ry, cnt, 6, forbid_pad_mask=False)
                starter_placed += pl_cnt

        # Exploration pockets strictly outside pad_mask along valleys/flanks
        exploration_spots = [
            (U_GOLD, 0.28, 0.42, 6),
            (U_GOLD, 0.72, 0.58, 6),
            (U_STONE, 0.45, 0.28, 5),
            (U_STONE, 0.55, 0.74, 5),
            (U_FORAGE, 0.36, 0.68, 5),
            (U_RELIC, 0.64, 0.32, 1),
            (U_RELIC, 0.24, 0.36, 1),
        ]
        for uc, fx, fy, cnt in exploration_spots:
            pl_cnt, out_cnt = _place_resource_cluster(
                uc, fx * (w - 1), fy * (h - 1), cnt, 10, forbid_pad_mask=True
            )
            exploration_placed += pl_cnt
            exploration_outside_pads += out_cnt

    # 5. Scalable residual gaia_optional_budget (Trees + NON_COLLIDING Microdecoration)
    placed_required_gaia = len(gaia)
    safety_margin = 64
    reserved = int(ir_units_est) + int(settlement_count) + placed_required_gaia + safety_margin
    available_cap = max(0, int(max_total_objects) - reserved)

    water_buf = float(
        policy.get("absolute", {}).get(
            "water_tree_buffer_tiles",
            profile["gaia"].get("water_tree_buffer_tiles", 3.0),
        )
    )
    dist_all_water = distance_field_chamfer(all_water)
    can_forest = (
        (~skeleton.pad_mask)
        & (~skeleton.corridor_mask)
        & (~all_water)
        & (~skeleton.barrier_mask)
        & (dist_all_water >= water_buf)
        & (skeleton.dist_corridor >= 1.5)
        & (elevation <= 7)
        & (occupancy.kind == OccupancyClass.FREE)
    )
    free_tiles = int(np.count_nonzero(can_forest))
    dens_range = profile.get("diagnostic_ranges", {}).get("gaia_density_per_tile", [0.10, 0.20])
    target_density = float(0.5 * (float(dens_range[0]) + float(dens_range[1])))
    gaia_optional_budget = max(0, min(available_cap, int(round(target_density * free_tiles))))

    tree_budget = int(round(gaia_optional_budget * 0.85))
    decor_budget = gaia_optional_budget - tree_budget

    # Coherent forest grove clusters (prefer high grove_n, expand threshold if needed)
    if tree_budget > 0 and free_tiles > 0:
        dense_forest = can_forest & (grove_n > 0.56)
        ys_d, xs_d = np.where(dense_forest)
        if len(xs_d) < tree_budget:
            extra_forest = can_forest & (grove_n > 0.45) & (~dense_forest)
            ys_e, xs_e = np.where(extra_forest)
            ord_d = rng.permutation(len(xs_d))
            ord_e = rng.permutation(len(xs_e))
            cand_x = np.concatenate([xs_d[ord_d], xs_e[ord_e]])
            cand_y = np.concatenate([ys_d[ord_d], ys_e[ord_e]])
        else:
            ord_d = rng.permutation(len(xs_d))
            cand_x = xs_d[ord_d]
            cand_y = ys_d[ord_d]

        placed_trees = 0
        for idx in range(len(cand_x)):
            if placed_trees >= tree_budget:
                break
            gx, gy = int(cand_x[idx]), int(cand_y[idx])
            if occupancy.kind[gy, gx] != OccupancyClass.FREE:
                continue
            if elevation[gy, gx] >= 4:
                species = int(rng.choice([1348, 350, 1347]))
                fterr = T_FOREST_PINE
            elif grove_n[gy, gx] > 0.68:
                species = int(rng.choice(TREE_SPECIES[:4]))
                fterr = T_FOREST_MEDITERRANEAN
            else:
                species = int(rng.choice(TREE_SPECIES))
                fterr = T_FOREST_OAK
            tx_f = gx + float(rng.uniform(0.25, 0.75))
            ty_f = gy + float(rng.uniform(0.25, 0.75))
            if _commit(species, tx_f, ty_f, rot=float(rng.uniform(0.0, 6.283)), frame=int(rng.integers(0, 4))):
                terrain[gy, gx] = fterr
                placed_trees += 1

    # Subtle NON_COLLIDING microdecoration outside corridors, settlements, and water
    if decor_budget > 0:
        can_decor = (
            (~skeleton.pad_mask)
            & (~skeleton.corridor_mask)
            & (~all_water)
            & (~skeleton.barrier_mask)
            & (occupancy.kind == OccupancyClass.FREE)
        )
        dy_m, dx_m = np.where(can_decor)
        if len(dx_m) > 0:
            d_order = rng.permutation(len(dx_m))
            placed_decor = 0
            for idx in d_order:
                if placed_decor >= decor_budget:
                    break
                mx, my = int(dx_m[idx]), int(dy_m[idx])
                duc = int(MICRODECOR_NATURE_IDS[int(rng.integers(0, len(MICRODECOR_NATURE_IDS)))])
                ax, ay = anchor_coords(mx + 0.5, my + 0.5, duc)
                if _commit(duc, ax, ay, rot=float(rng.uniform(0.0, 6.283))):
                    placed_decor += 1

    stats = {
        "starter_resources": starter_placed,
        "exploration_resources": exploration_placed,
        "exploration_outside_pads": exploration_outside_pads,
        "resources_total": starter_placed + exploration_placed,
        "resources_far_from_pads": resources_far,
        "influence_radius_tiles": influence_radius,
        # Share of ALL placed resources (starter + exploration) beyond the settlement influence radius.
        # 0.0 when nothing was placed: an empty map must not look perfectly spread out.
        "exploration_outside_pads_pct": (
            round(resources_far / float(starter_placed + exploration_placed) * 100.0, 2)
            if (starter_placed + exploration_placed) > 0
            else 0.0
        ),
    }
    return gaia, stats


def _validate_map_spec(map_spec: dict[str, Any]) -> None:
    schema_path = _repo_root() / "schemas" / "map_spec.schema.json"
    schema = json.loads(schema_path.read_text(encoding="utf-8"))
    jsonschema.validate(instance=map_spec, schema=schema)


def _evaluate_diagnostic_ranges(
    profile: dict[str, Any],
    metrics: dict[str, Any],
) -> dict[str, dict[str, Any]]:
    diag_cfg = profile.get("diagnostic_ranges", {})
    out: dict[str, dict[str, Any]] = {}
    for key in ("elev_0_pct", "layer_coverage_pct", "gaia_density_per_tile"):
        if key in diag_cfg and key in metrics:
            lo, hi = float(diag_cfg[key][0]), float(diag_cfg[key][1])
            val = float(metrics[key])
            out[key] = {
                "value": val,
                "range": [lo, hi],
                "in_range": lo <= val <= hi,
            }
    if "exploration_outside_pads_min_pct" in diag_cfg and "exploration_outside_pads_pct" in metrics:
        min_pct = float(diag_cfg["exploration_outside_pads_min_pct"])
        val = float(metrics["exploration_outside_pads_pct"])
        out["exploration_outside_pads_min_pct"] = {
            "value": val,
            "range": [min_pct, 100.0],
            "in_range": val >= min_pct,
        }
    return out


def generate_base_map(
    scenario_id: str,
    width: int,
    height: int,
    biome_profile: str,
    out_dir: Path,
    *,
    base_seed: int = 559,
    skeleton: TacticalSkeleton | None = None,
    map_spec: dict[str, Any] | Path | str | None = None,
    max_total_objects: int = 20000,
    ir_units_est: int = 250,
) -> dict[str, Any]:
    """Generate canonical .npz base map, map_manifest.yaml, SettlementPlan, and PNG preview."""
    validate_map_dimensions(width, height)
    if map_spec is None and skeleton is None:
        raise ValueError(
            "generate_base_map requires either map_spec or an explicit skeleton; "
            "silent fallback to build_anshan_skeleton is disabled."
        )

    map_spec_path_str: str | None = None
    spec_dict: dict[str, Any] | None = None
    if map_spec is not None:
        if isinstance(map_spec, (str, Path)):
            ms_path = Path(map_spec)
            map_spec_path_str = str(ms_path)
            spec_dict = yaml.safe_load(ms_path.read_text(encoding="utf-8"))
        elif isinstance(map_spec, dict):
            spec_dict = dict(map_spec)
        else:
            raise TypeError(f"Unsupported map_spec type: {type(map_spec).__name__}")
        _validate_map_spec(spec_dict)
        spec_profile = spec_dict.get("biome_profile")
        if spec_profile and str(spec_profile) != str(biome_profile):
            raise ValueError(
                f"biome_profile {biome_profile!r} differs from map_spec.biome_profile {spec_profile!r}; "
                "the verifier rebuilds geometry from map_spec, so both must match"
            )

    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    profile = load_biome_profile(biome_profile)
    seeds = derive_seeds(base_seed)
    seed_settlement = (seeds["seed_groves"] ^ 0x4A3C2B1) & 0x7FFFFFFF

    if skeleton is None:
        assert spec_dict is not None
        skeleton = build_skeleton_from_spec(
            spec_dict,
            width,
            height,
            profile,
            seed_hydro=seeds["seed_hydro"],
        )

    elevation = _build_elevation(skeleton, profile, seeds["seed_relief"])
    terrain, layer = _paint_terrain_and_layer(skeleton, elevation, profile, seeds["seed_biome"])

    urban_clearance = max(
        2,
        int(
            (skeleton.scale_policy.get("absolute") or {}).get(
                "urban_clearance_tiles",
                profile.get("navigation", {}).get("urban_clearance_tiles", 2),
            )
        ),
    )

    settlement_plan = SettlementPlanner.plan(
        width=width,
        height=height,
        pads=skeleton.pads,
        corridor_mask=skeleton.corridor_mask,
        road_center_mask=skeleton.road_center_mask,
        river_mask=skeleton.river_mask,
        ford_mask=skeleton.ford_mask,
        map_spec=spec_dict,
        seed=seed_settlement,
        urban_clearance_tiles=urban_clearance,
    )
    occupancy = settlement_plan.occupancy

    gaia_units, res_stats = _place_gaia_ecology(
        skeleton,
        terrain,
        elevation,
        profile,
        seeds["seed_groves"],
        occupancy,
        map_spec=spec_dict,
        max_total_objects=int(max_total_objects),
        ir_units_est=int(ir_units_est),
        settlement_count=len(settlement_plan.units),
    )

    # Compute L3 verification metrics against enum_snapshot_0.9.1.json
    water_ids = _water_terrain_ids()
    impassable_water_ids = _impassable_water_ids()
    valid_tids = _valid_terrain_ids()
    actual_water_mask = np.isin(terrain, list(water_ids))
    impassable_water_mask = np.isin(terrain, list(impassable_water_ids))
    water_land_steps_bad = _compute_water_land_steps_bad(elevation, actual_water_mask)
    bfs_connected = _check_pads_bfs_connected_real(
        impassable_water_mask,
        settlement_plan,
        gaia_units,
        skeleton.pads,
    )
    layer_coverage_pct = round(float(np.mean(layer >= 0) * 100.0), 2)
    elev_0_pct = round(float(np.mean(elevation == 0) * 100.0), 2)
    blocker_count = sum(1 for g in gaia_units if int(g["unit_const"]) in BLOCKER_IDS)
    invalid_elev_count = int(np.count_nonzero((elevation < 0) | (elevation > 16)))
    invalid_layer_count = int(np.count_nonzero((layer != -1) & (~np.isin(layer, list(valid_tids)))))
    total_units = len(gaia_units) + len(settlement_plan.units)
    gaia_density = round(len(gaia_units) / float(width * height), 4)

    occ_arrays = occupancy.to_npz_arrays()
    npz_path = out_dir / f"{scenario_id}_base.npz"
    gaia_const = np.array([int(g["unit_const"]) for g in gaia_units], dtype=np.int32)
    gaia_xy = (
        np.array([[float(g["x"]), float(g["y"])] for g in gaia_units], dtype=np.float32)
        if gaia_units
        else np.zeros((0, 2), dtype=np.float32)
    )
    gaia_rot = np.array([float(g["rotation"]) for g in gaia_units], dtype=np.float32)
    gaia_frame = np.array([int(g["frame"]) for g in gaia_units], dtype=np.int16)

    np.savez_compressed(
        npz_path,
        terrain_id=terrain.astype(np.int16, copy=False),
        elevation=elevation.astype(np.uint8, copy=False),
        layer=layer.astype(np.int16, copy=False),
        gaia_const=gaia_const,
        gaia_xy=gaia_xy,
        gaia_rot=gaia_rot,
        gaia_frame=gaia_frame,
        occupancy_kind=occ_arrays["occupancy_kind"],
        footprint_owner=occ_arrays["footprint_owner"],
        map_size=np.array([int(width), int(height)], dtype=np.int32),
        schema_version=np.array(b"0.3"),
    )

    preview_path = render_minimap_png(
        terrain,
        elevation,
        layer,
        gaia_units,
        skeleton.pads,
        out_dir / f"{scenario_id}_preview.png",
        scale=2 if width <= 240 else 1,
        settlement_units=settlement_plan.units,
        road_center_mask=skeleton.road_center_mask,
    )

    hash_payload = json.dumps(
        {
            "scenario_id": scenario_id,
            "width": int(width),
            "height": int(height),
            "biome_profile": biome_profile,
            "base_seed": int(base_seed),
            "map_spec": spec_dict,
        },
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    input_hash = hashlib.sha256(hash_payload).hexdigest()

    # Compute real tile-level overlap count from occupancy & placed units
    seen_static_tiles: set[tuple[int, int]] = set()
    real_overlaps = 0
    for u in [*settlement_plan.units, *gaia_units]:
        uconst = int(u["unit_const"])
        spec = get_footprint_spec(uconst)
        if spec is None or spec.occupancy_class not in (OccupancyClass.COLLIDING_STATIC, OccupancyClass.CHAINABLE):
            continue
        for tx, ty in footprint_tiles(float(u["x"]), float(u["y"]), uconst):
            if (tx, ty) in seen_static_tiles:
                real_overlaps += 1
            else:
                seen_static_tiles.add((tx, ty))

    l3_metrics: dict[str, Any] = {
        "water_land_steps_bad": int(water_land_steps_bad),
        "bfs_connected": bool(bfs_connected),
        "layer_coverage_pct": layer_coverage_pct,
        "elev_0_pct": elev_0_pct,
        "gaia_count": len(gaia_units),
        "blocker_count": int(blocker_count),
        "invalid_elev_count": invalid_elev_count,
        "invalid_layer_count": invalid_layer_count,
        "overlap_count": int(real_overlaps),
        "total_units": int(total_units),
        "gaia_density_per_tile": gaia_density,
        "exploration_resource_count": int(res_stats["exploration_outside_pads"]),
    }
    diag_eval = _evaluate_diagnostic_ranges(
        profile,
        {**l3_metrics, "exploration_outside_pads_pct": res_stats["exploration_outside_pads_pct"]},
    )
    l3_metrics["diagnostic_ranges"] = diag_eval

    manifest: dict[str, Any] = {
        "schema_version": "0.3",
        "scenario_id": scenario_id,
        "width": int(width),
        "height": int(height),
        "biome_profile": biome_profile,
        "npz_path": str(npz_path),
        "preview_scenario_path": str(preview_path),
        "input_hash": input_hash,
        "scale_policy": skeleton.scale_policy,
        "seeds": {
            "base_seed": int(base_seed),
            **seeds,
        },
        "l3_metrics": l3_metrics,
    }
    if map_spec_path_str is not None:
        manifest["map_spec_path"] = map_spec_path_str

    schema_path = _repo_root() / "schemas" / "map_manifest.schema.json"
    schema = json.loads(schema_path.read_text(encoding="utf-8"))
    jsonschema.validate(instance=manifest, schema=schema)

    manifest_path = out_dir / "map_manifest.yaml"
    manifest_path.write_text(yaml.safe_dump(manifest, sort_keys=False), encoding="utf-8")

    return {
        "manifest": manifest,
        "manifest_path": manifest_path,
        "npz_path": npz_path,
        "preview_path": preview_path,
        "skeleton": skeleton,
        "settlement_plan": settlement_plan,
        "occupancy": occupancy,
        "map_spec": spec_dict,
    }
