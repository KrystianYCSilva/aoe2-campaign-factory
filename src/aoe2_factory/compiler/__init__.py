"""Track A Typed IR compiler for AoE2 DE 1.59/5.0 scenarios (Phase 3)."""

from aoe2_factory.compiler.ai_per import generate_medes_per_script
from aoe2_factory.compiler.ciro_01_anshan import build_ciro_01_ir
from aoe2_factory.compiler.emitter import compile_scenario
from aoe2_factory.compiler.ir import (
    CIV_ALIAS_MAP,
    PlayerSpec,
    ScenarioIR,
    TriggerSpec,
    UnitPlacement,
    resolve_civ_enum_name,
    serialize_ir,
)

__all__ = [
    "CIV_ALIAS_MAP",
    "PlayerSpec",
    "ScenarioIR",
    "TriggerSpec",
    "UnitPlacement",
    "build_ciro_01_ir",
    "compile_scenario",
    "generate_medes_per_script",
    "resolve_civ_enum_name",
    "serialize_ir",
]
