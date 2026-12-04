"""Typed Intermediate Representation (IR) for Track A scenario compilation."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any

# Verified mapping from campaign manifest names -> AoE2ScenarioParser Civilization enum member names
CIV_ALIAS_MAP: dict[str, str] = {
    "ACHAEMENIDS": "ACHAEMENIDS",
    "ACHAEMENIDS-CIV": "ACHAEMENIDS",
    "PERSIANS": "PERSIANS",
    "PERSIANS-CIV": "PERSIANS",
    "PERSIAN-CIV": "PERSIANS",
    "SARACENS": "SARACENS",
    "SARACENS-CIV": "SARACENS",
    "SARACEN-CIV": "SARACENS",
    "PURU": "PURU",
    "PURU-CIV": "PURU",
    "HINDUSTANIS": "HINDUSTANIS",
    "HINDUSTANIS-CIV": "HINDUSTANIS",
    "INDIAN-CIV": "HINDUSTANIS",
    "BYZANTINES": "BYZANTINES",
    "BYZANTINES-CIV": "BYZANTINES",
    "BYZANTINE-CIV": "BYZANTINES",
    "ATHENIANS": "ATHENIANS",
    "ATHENIANS-CIV": "ATHENIANS",
    "CUMANS": "CUMANS",
    "CUMANS-CIV": "CUMANS",
    "TATARS": "TATARS",
    "TATARS-CIV": "TATARS",
    "ARMENIANS": "ARMENIANS",
    "ARMENIANS-CIV": "ARMENIANS",
    "GEORGIANS": "GEORGIANS",
    "GEORGIANS-CIV": "GEORGIANS",
    "MONGOLS": "MONGOLS",
    "MONGOLS-CIV": "MONGOLS",
    "MONGOL-CIV": "MONGOLS",
}


def resolve_civ_enum_name(name: str) -> str:
    """Resolve a manifest civilization string to an ASP Civilization enum member name."""
    key = name.strip().upper()
    if key not in CIV_ALIAS_MAP:
        raise KeyError(f"Unsupported civilization alias: {name!r}")
    return CIV_ALIAS_MAP[key]


@dataclass
class PlayerSpec:
    """Player configuration in the compiled scenario."""

    slot: int
    tribe_name: str
    civilization: str
    architecture_set: str | None = None
    human: bool = False
    active: bool = True
    starting_age: str = "FEUDAL_AGE"
    lock_civ: bool = True
    population_cap: int = 125
    color: str = "BLUE"
    food: int = 400
    wood: int = 400
    gold: int = 250
    stone: int = 150
    diplomacy: dict[int, str] = field(default_factory=dict)


@dataclass
class UnitPlacement:
    """Faction building or unit placement with optional symbolic tag."""

    player: int
    unit_const: int
    x: float
    y: float
    rotation: float = 0.0
    tag: str | None = None


@dataclass
class TriggerSpec:
    """Typed trigger definition supporting symbolic unit_tag and trigger_name refs."""

    name: str
    enabled: bool = True
    looping: bool = False
    conditions: list[dict[str, Any]] = field(default_factory=list)
    effects: list[dict[str, Any]] = field(default_factory=list)


@dataclass
class ScenarioIR:
    """Complete self-contained IR for single-pass binary emission."""

    scenario_id: str
    width: int
    height: int
    build_mode: str = "release"
    max_objects: int = 11000
    players: list[PlayerSpec] = field(default_factory=list)
    units: list[UnitPlacement] = field(default_factory=list)
    triggers: list[TriggerSpec] = field(default_factory=list)
    protected_tags: list[str] = field(default_factory=list)
    messages: dict[str, str] = field(default_factory=dict)
    xs_script: str = ""


def serialize_ir(ir: ScenarioIR) -> dict[str, Any]:
    """Convert ScenarioIR into a JSON-serializable dictionary."""
    return asdict(ir)
