"""Track A Typed IR compiler for AoE2 DE 1.59/5.0 scenarios (Phase 3 / v0.3)."""

from aoe2_factory.compiler.ai_per import (
    DIFFICULTY_ORDER,
    DIFFICULTY_PER_SYMBOLS,
    expand_difficulty_matrix,
    generate_immobile_tribe_per,
    generate_medes_per_script,
)
from aoe2_factory.compiler.ciro_01_anshan import build_ciro_01_ir
from aoe2_factory.compiler.emitter import compile_scenario
from aoe2_factory.compiler.ir import (
    ALLOWED_CONDITION_KINDS,
    ALLOWED_EFFECT_KINDS,
    CIV_ALIAS_MAP,
    VALID_MAP_SIZES,
    ConditionSpec,
    EffectSpec,
    PlayerSpec,
    ScenarioIR,
    TriggerSpec,
    UnitPlacement,
    resolve_civ_enum_name,
    serialize_ir,
    validate_ir,
)

__all__ = [
    "ALLOWED_CONDITION_KINDS",
    "ALLOWED_EFFECT_KINDS",
    "CIV_ALIAS_MAP",
    "ConditionSpec",
    "DIFFICULTY_ORDER",
    "DIFFICULTY_PER_SYMBOLS",
    "EffectSpec",
    "PlayerSpec",
    "ScenarioIR",
    "TriggerSpec",
    "UnitPlacement",
    "VALID_MAP_SIZES",
    "build_ciro_01_ir",
    "compile_scenario",
    "expand_difficulty_matrix",
    "generate_immobile_tribe_per",
    "generate_medes_per_script",
    "resolve_civ_enum_name",
    "serialize_ir",
    "validate_ir",
]
