"""Track A biome renderer: Tactical Skeleton -> Distance Field -> Organic Chaos + L3 metrics."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import jsonschema
import numpy as np
import yaml

from aoe2_factory.terrain.noise import derive_seeds, warped_fbm_2d
from aoe2_factory.terrain.preview import render_minimap_png
from aoe2_factory.terrain.skeleton import (
    PadSpec,
    TacticalSkeleton,
    build_anshan_skeleton,
    distance_field_bfs,
)

# Verified TerrainId integers (AoE2ScenarioParser 0.9.1)
T_GRASS_1 = 0
T_DIRT_3 = 3
T_SHALLOWS = 4
T_DIRT_1 = 6
T_GRASS_3 = 9
T_FOREST_OAK = 10
T_DIRT_2 = 11
T_WATER_SHALLOW = 1
T_FOREST_PINE = 19
T_WATER_MEDIUM = 23
T_ROAD_BROKEN = 25
T_ROCK_1 = 40
T_DIRT_SAVANNAH = 41
T_DIRT_4 = 42
T_DESERT_CRACKED = 45
T_DIRT_MUD = 76
T_ROAD_GRAVEL = 78
T_FOREST_MEDITERRANEAN = 88
T_GRASS_DRY = 100

# Verified Gaia unit IDs
TREE_SPECIES = [1347, 1349, 1348, 411, 350, 1250]  # Cypress, Olive, Italian Pine, Oak, Pine, Dead
CLIFF_DESERT_IDS = [1849, 1850, 1851, 1852, 1853, 1854, 1855, 1856]
ROCK_DECOR_IDS = [623, 1323]
RUIN_IDS = [2350, 1566]  # MESOPOTAMIAN_RUINS, TEMPLE_RUIN
U_GOLD = 66
U_STONE = 102
U_FORAGE = 59
U_RELIC = 285


def _repo_root() -> Path:
    return Path(__file__).resolve().parents[3]


def load_biome_profile(profile_id: str) -> dict[str, Any]:
    """Load a biome profile YAML from profiles/<profile_id>.yaml."""
    path = _repo_root() / "profiles" / f"{profile_id}.yaml"
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def _compute_water_land_steps_bad(elevation: np.ndarray, water_mask: np.ndarray) -> int:
    bad = 0
    # Horizontal neighbors
    horiz = water_mask[:, :-1] != water_mask[:, 1:]
    bad += int(np.sum(horiz & (elevation[:, :-1] != elevation[:, 1:])))
    # Vertical neighbors
    vert = water_mask[:-1, :] != water_mask[1:, :]
    bad += int(np.sum(vert & (elevation[:-1, :] != elevation[1:, :])))
    return bad


def _check_pads_bfs_connected(
    passable: np.ndarray,
    pads: list[PadSpec],
) -> bool:
    if not pads:
        return True
    h, w = passable.shape
    start = (pads[0].cx, pads[0].cy)
    if not passable[start[1], start[0]]:
        return False
    visited = np.zeros((h, w), dtype=bool)
    visited[start[1], start[0]] = True
    stack = [start]
    while stack:
        cx, cy = stack.pop()
        for nx, ny in ((cx + 1, cy), (cx - 1, cy), (cx, cy + 1), (cx, cy - 1)):
            if 0 <= nx < w and 0 <= ny < h and not visited[ny, nx] and passable[ny, nx]:
                visited[ny, nx] = True
                stack.append((nx, ny))
    return all(bool(visited[p.cy, p.cx]) for p in pads)


def _build_elevation(
    skeleton: TacticalSkeleton,
    profile: dict[str, Any],
    seed_relief: int,
) -> np.ndarray:
    h, w = skeleton.height, skeleton.width
    max_elev = int(profile["elevation"]["max"])
    ridge_noise = warped_fbm_2d(h, w, base_scale=46.0, octaves=4, warp_strength=14.0, seed=seed_relief)

    # Distance from playable valley (pads + corridors + river)
    valley_mask = skeleton.pad_mask | skeleton.corridor_mask | skeleton.river_mask | skeleton.ford_mask
    dist_valley = distance_field_bfs(valley_mask).astype(np.float64)

    # Mountains rise outside valley; keep ~45% of map at elev 0 for montanha_passo
    mountain_factor = np.clip((dist_valley - 5.0) / 26.0, 0.0, 1.0)
    raw_elev = np.round((ridge_noise ** 1.15) * max_elev * mountain_factor).astype(np.int32)

    # Keep valley floor & low foothills mostly at 0..2
    elev = raw_elev.copy()
    elev[dist_valley <= 4] = 0

    # Stamp flat pads with smooth 3-tile feathering
    for pad in skeleton.pads:
        if pad.elevation <= 0:
            continue
        single_pad = np.zeros((h, w), dtype=bool)
        x0 = max(2, pad.cx - pad.width // 2)
        x1 = min(w - 2, pad.cx + pad.width // 2)
        y0 = max(2, pad.cy - pad.height // 2)
        y1 = min(h - 2, pad.cy + pad.height // 2)
        single_pad[y0:y1, x0:x1] = True
        d_pad = distance_field_bfs(single_pad).astype(np.float64)
        feather = np.clip(1.0 - d_pad / 4.0, 0.0, 1.0)
        pad_elev = np.round(pad.elevation * feather).astype(np.int32)
        elev = np.maximum(elev, pad_elev)
        elev[single_pad] = pad.elevation

    # Enforce strict 0-step water-to-land contact (ADR / Engine Truth #5)
    shore_lock = skeleton.river_mask | skeleton.ford_mask | (skeleton.dist_river <= 3)
    elev[shore_lock] = 0

    # Clamp to [0, max_elev]
    return np.clip(elev, 0, max_elev).astype(np.uint8)


def _paint_terrain_and_layer(
    skeleton: TacticalSkeleton,
    elevation: np.ndarray,
    seed_biome: int,
) -> tuple[np.ndarray, np.ndarray]:
    h, w = skeleton.height, skeleton.width
    biome_n = warped_fbm_2d(h, w, base_scale=34.0, octaves=4, warp_strength=10.0, seed=seed_biome)
    detail_n = warped_fbm_2d(h, w, base_scale=16.0, octaves=3, warp_strength=6.0, seed=seed_biome + 53)
    layer_n = warped_fbm_2d(h, w, base_scale=24.0, octaves=3, warp_strength=8.0, seed=seed_biome + 97)

    terrain = np.full((h, w), T_GRASS_DRY, dtype=np.int16)

    # Organic valley & highland mix (NO 1:1 elevation -> terrain_id coupling)
    score = biome_n * 0.65 + detail_n * 0.35 + (elevation.astype(np.float64) / 28.0)
    terrain[score < 0.38] = T_GRASS_3
    terrain[(score >= 0.38) & (score < 0.52)] = T_GRASS_DRY
    terrain[(score >= 0.52) & (score < 0.64)] = T_DIRT_SAVANNAH
    terrain[(score >= 0.64) & (score < 0.76)] = T_DIRT_1
    terrain[(score >= 0.76) & (score < 0.88)] = T_DIRT_4
    terrain[score >= 0.88] = T_ROCK_1

    # Highland rocky crags where both elevation and noise are high
    crag = (elevation >= 6) & (detail_n > 0.52)
    terrain[crag] = T_ROCK_1
    cracked = (elevation >= 4) & (elevation < 7) & (biome_n > 0.58)
    terrain[cracked] = T_DESERT_CRACKED

    # Organic roads inside corridors (broken/gravel modulated by noise, never solid straight stripe)
    road_core = skeleton.corridor_mask & (skeleton.dist_corridor == 0)
    road_inner = skeleton.corridor_mask & (detail_n > 0.48)
    terrain[road_inner] = T_DIRT_1
    terrain[road_core & (detail_n > 0.42)] = T_ROAD_GRAVEL
    terrain[road_core & (detail_n <= 0.42)] = T_ROAD_BROKEN

    # River & fords
    terrain[skeleton.river_mask] = T_WATER_SHALLOW
    # Deepen center of river where distance from land >= 2
    land_dist = distance_field_bfs(~skeleton.river_mask)
    terrain[skeleton.river_mask & (land_dist >= 2)] = T_WATER_MEDIUM
    terrain[skeleton.ford_mask] = T_SHALLOWS

    # Free Visual Chaos: tile.layer = -1 or valid TerrainId (targeting ~35-45% coverage)
    layer = np.full((h, w), -1, dtype=np.int16)
    non_water = (~skeleton.river_mask) & (~skeleton.ford_mask)
    m1 = non_water & (layer_n > 0.54) & (layer_n <= 0.64)
    m2 = non_water & (layer_n > 0.64) & (layer_n <= 0.76)
    m3 = non_water & (layer_n > 0.76)
    layer[m1] = T_GRASS_3
    layer[m2] = T_DIRT_SAVANNAH
    layer[m3] = T_DIRT_1
    layer[non_water & skeleton.corridor_mask & (detail_n > 0.62)] = T_ROAD_GRAVEL
    layer[non_water & (skeleton.dist_river <= 2) & (detail_n > 0.50)] = T_DIRT_MUD

    return terrain, layer


def _place_gaia_ecology(
    skeleton: TacticalSkeleton,
    terrain: np.ndarray,
    elevation: np.ndarray,
    profile: dict[str, Any],
    seed_groves: int,
) -> tuple[list[dict[str, Any]], np.ndarray]:
    h, w = skeleton.height, skeleton.width
    rng = np.random.default_rng(int(seed_groves))
    grove_n = warped_fbm_2d(h, w, base_scale=26.0, octaves=3, warp_strength=8.0, seed=seed_groves)

    water_buf = float(profile["gaia"].get("water_tree_buffer_tiles", 3.0))
    can_forest = (
        (~skeleton.pad_mask)
        & (~skeleton.corridor_mask)
        & (~skeleton.river_mask)
        & (~skeleton.ford_mask)
        & (skeleton.dist_river >= int(np.ceil(water_buf)))
        & (elevation <= 7)
    )

    # Target ~12% Gaia density (inside 0.10..0.20 SOFT budget)
    target_total = int(round(0.125 * h * w))
    tree_budget = int(target_total * 0.84)

    gaia: list[dict[str, Any]] = []
    occupied = np.zeros((h, w), dtype=bool)

    # Anchor forest terrain under dense grove pockets
    forest_mask = can_forest & (grove_n > 0.56)
    ys, xs = np.where(forest_mask)
    if len(xs) > 0:
        order = rng.permutation(len(xs))
        for idx in order[:tree_budget]:
            gx, gy = int(xs[idx]), int(ys[idx])
            if occupied[gy, gx]:
                continue
            occupied[gy, gx] = True
            # Anchor forest ground
            if elevation[gy, gx] >= 4:
                terrain[gy, gx] = T_FOREST_PINE
                species = int(rng.choice([1348, 350, 1347]))
            elif grove_n[gy, gx] > 0.68:
                terrain[gy, gx] = T_FOREST_MEDITERRANEAN
                species = int(rng.choice(TREE_SPECIES[:4]))
            else:
                terrain[gy, gx] = T_FOREST_OAK
                species = int(rng.choice(TREE_SPECIES))
            gaia.append({
                "unit_const": species,
                "x": gx + float(rng.uniform(0.25, 0.75)),
                "y": gy + float(rng.uniform(0.25, 0.75)),
                "rotation": float(rng.uniform(0.0, 6.283)),
                "frame": int(rng.integers(0, 4)),
            })

    # Cliffs and rocky outcrops on steep non-corridor slopes
    steep_mask = (
        (~skeleton.pad_mask)
        & (~skeleton.corridor_mask)
        & (~skeleton.river_mask)
        & (~occupied)
        & (elevation >= 5)
    )
    sy_c, sx_c = np.where(steep_mask)
    if len(sx_c) > 0:
        cliff_budget = min(int(target_total * 0.08), len(sx_c))
        c_order = rng.permutation(len(sx_c))
        placed_cliffs = 0
        for idx in c_order:
            if placed_cliffs >= cliff_budget:
                break
            cx, cy = int(sx_c[idx]), int(sy_c[idx])
            if np.any(occupied[max(0, cy - 1):min(h, cy + 2), max(0, cx - 1):min(w, cx + 2)]):
                continue
            occupied[cy, cx] = True
            placed_cliffs += 1
            uc = int(rng.choice(CLIFF_DESERT_IDS if placed_cliffs % 3 != 0 else ROCK_DECOR_IDS))
            gaia.append({
                "unit_const": uc,
                "x": cx + 0.5,
                "y": cy + 0.5,
                "rotation": float(rng.uniform(0.0, 6.283)),
                "frame": int(rng.integers(0, 4)),
            })

    # Strategic resources (Gold, Stone, Forage) near each pad edge
    for pad in skeleton.pads:
        for res_const, dx, dy, count in (
            (U_GOLD, -pad.width // 2 + 2, -pad.height // 2 + 2, 5),
            (U_STONE, pad.width // 2 - 3, -pad.height // 2 + 2, 4),
            (U_FORAGE, -pad.width // 2 + 2, pad.height // 2 - 3, 4),
        ):
            for k in range(count):
                rx = int(np.clip(pad.cx + dx + (k % 3), 2, w - 3))
                ry = int(np.clip(pad.cy + dy + (k // 3), 2, h - 3))
                if not skeleton.river_mask[ry, rx] and not skeleton.ford_mask[ry, rx] and not occupied[ry, rx]:
                    occupied[ry, rx] = True
                    gaia.append({"unit_const": res_const, "x": rx + 0.5, "y": ry + 0.5, "rotation": 0.0, "frame": 0})

    # Relics & Ancient Ruins in pass clearings / landmarks
    landmark_offsets = [(0.35, 0.45), (0.65, 0.30), (0.20, 0.55), (0.72, 0.65)]
    for i, (fx, fy) in enumerate(landmark_offsets):
        lx = int(np.clip(round(fx * w), 4, w - 5))
        ly = int(np.clip(round(fy * h), 4, h - 5))
        if not skeleton.river_mask[ly, lx] and not occupied[ly, lx]:
            occupied[ly, lx] = True
            uc = RUIN_IDS[i % len(RUIN_IDS)] if i < 3 else U_RELIC
            gaia.append({"unit_const": uc, "x": lx + 0.5, "y": ly + 0.5, "rotation": float(rng.uniform(0, 6.28)), "frame": 0})

    return gaia, occupied


def generate_base_map(
    scenario_id: str,
    width: int,
    height: int,
    biome_profile: str,
    out_dir: Path,
    *,
    base_seed: int = 559,
    skeleton: TacticalSkeleton | None = None,
) -> dict[str, Any]:
    """Generate canonical .npz base map, map_manifest.yaml, and PNG minimap preview."""
    out_dir.mkdir(parents=True, exist_ok=True)
    profile = load_biome_profile(biome_profile)
    seeds = derive_seeds(base_seed)

    if skeleton is None:
        skeleton = build_anshan_skeleton(width, height, seed_hydro=seeds["seed_hydro"])

    elevation = _build_elevation(skeleton, profile, seeds["seed_relief"])
    terrain, layer = _paint_terrain_and_layer(skeleton, elevation, seeds["seed_biome"])
    gaia_units, occupied = _place_gaia_ecology(skeleton, terrain, elevation, profile, seeds["seed_groves"])

    # Compute L3 verification metrics
    water_land_steps_bad = _compute_water_land_steps_bad(elevation, skeleton.river_mask)
    passable = (~skeleton.river_mask) & (~occupied)
    for pad in skeleton.pads:
        passable[pad.cy, pad.cx] = True
    bfs_connected = _check_pads_bfs_connected(passable, skeleton.pads)
    layer_coverage_pct = round(float(np.mean(layer >= 0) * 100.0), 2)
    elev_0_pct = round(float(np.mean(elevation == 0) * 100.0), 2)

    npz_path = out_dir / f"{scenario_id}_base.npz"
    gaia_const = np.array([int(g["unit_const"]) for g in gaia_units], dtype=np.int32)
    gaia_xy = np.array([[float(g["x"]), float(g["y"])] for g in gaia_units], dtype=np.float32) if gaia_units else np.zeros((0, 2), dtype=np.float32)
    gaia_rot = np.array([float(g["rotation"]) for g in gaia_units], dtype=np.float32)
    gaia_frame = np.array([int(g["frame"]) for g in gaia_units], dtype=np.int16)

    np.savez_compressed(
        npz_path,
        terrain_id=terrain,
        elevation=elevation,
        layer=layer,
        gaia_const=gaia_const,
        gaia_xy=gaia_xy,
        gaia_rot=gaia_rot,
        gaia_frame=gaia_frame,
    )

    preview_path = render_minimap_png(
        terrain,
        elevation,
        layer,
        gaia_units,
        skeleton.pads,
        out_dir / f"{scenario_id}_preview.png",
        scale=2,
    )

    manifest = {
        "schema_version": "0.2",
        "scenario_id": scenario_id,
        "width": int(width),
        "height": int(height),
        "biome_profile": biome_profile,
        "npz_path": str(npz_path),
        "preview_scenario_path": str(preview_path),
        "seeds": seeds,
        "l3_metrics": {
            "water_land_steps_bad": int(water_land_steps_bad),
            "bfs_connected": bool(bfs_connected),
            "layer_coverage_pct": layer_coverage_pct,
            "elev_0_pct": elev_0_pct,
            "gaia_count": len(gaia_units),
            "blocker_count": 0,
        },
    }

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
    }
