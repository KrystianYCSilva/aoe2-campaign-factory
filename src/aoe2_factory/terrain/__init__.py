"""Track A terrain/biome generator: Tactical Skeleton -> Chamfer Distance Field -> Settlement -> Organic Chaos (v0.3)."""

from aoe2_factory.terrain.biome import generate_base_map, load_biome_profile
from aoe2_factory.terrain.noise import (
    derive_seeds,
    fbm_2d,
    scale_wavelength,
    value_noise_2d,
    warped_fbm_2d,
)
from aoe2_factory.terrain.preview import render_minimap_png
from aoe2_factory.terrain.skeleton import (
    VALID_MAP_SIZES,
    PadSpec,
    TacticalSkeleton,
    build_anshan_skeleton,
    build_skeleton_from_spec,
    distance_field_bfs,
    distance_field_chamfer,
    rasterize_curved_path,
    resolve_scale_policy,
    validate_map_dimensions,
)

__all__ = [
    "PadSpec",
    "TacticalSkeleton",
    "VALID_MAP_SIZES",
    "build_anshan_skeleton",
    "build_skeleton_from_spec",
    "derive_seeds",
    "distance_field_bfs",
    "distance_field_chamfer",
    "fbm_2d",
    "generate_base_map",
    "load_biome_profile",
    "rasterize_curved_path",
    "render_minimap_png",
    "resolve_scale_policy",
    "scale_wavelength",
    "validate_map_dimensions",
    "value_noise_2d",
    "warped_fbm_2d",
]
