"""Typed Intermediate Representation (IR) and pre-subprocess validation for Track A compilation."""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field
from typing import Any

VALID_MAP_SIZES: tuple[int, ...] = (120, 144, 168, 200, 220, 240, 480)

SCENARIO_ID_RE = re.compile(r"^[a-z0-9_]+$")

ALLOWED_CONDITION_KINDS: frozenset[str] = frozenset({
    "timer",
    "destroy_object",
    "own_fewer_objects",
    "difficulty_level",
    "variable_value",
    "objects_in_area",
    "bring_object_to_area",
    "accumulate_attribute",
    "research_technology",
    "player_defeated",
    "diplomacy_state",
    "and_",
    "or_",
})

ALLOWED_EFFECT_KINDS: frozenset[str] = frozenset({
    "activate_trigger",
    "deactivate_trigger",
    "declare_victory",
    "change_diplomacy",
    "tribute",
    "modify_resource",
    "display_instructions",
    "change_object_name",
    "change_variable",
    "modify_variable",
    "change_object_hp",
    "change_object_attack",
    "change_object_speed",
    "ai_script_goal",
    "send_chat",
    "create_object",
    "kill_object",
    "remove_object",
    "task_object",
    "patrol",
})

STARTING_AGE_MAP: dict[str, int] = {
    "DARK_AGE": 2,
    "FEUDAL_AGE": 3,
    "CASTLE_AGE": 4,
    "IMPERIAL_AGE": 5,
    "POST_IMPERIAL_AGE": 6,
}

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

_SIMPLE_AI_NAME_RE = re.compile(r"^[A-Za-z0-9._-]+$")


def resolve_civ_enum_name(name: str) -> str:
    """Resolve a manifest civilization string to an ASP Civilization enum member name."""
    key = name.strip().upper()
    if key not in CIV_ALIAS_MAP:
        raise KeyError(f"Unsupported civilization alias: {name!r}")
    return CIV_ALIAS_MAP[key]


def _validate_simple_ai_filename(name: str) -> None:
    if not isinstance(name, str) or not name.strip():
        raise ValueError(f"AI filename must be a non-empty string, got {name!r}")
    cleaned = name.strip()
    if "/" in cleaned or "\\" in cleaned or ".." in cleaned:
        raise ValueError(f"AI filename must be a simple name without path traversal: {name!r}")
    if not _SIMPLE_AI_NAME_RE.fullmatch(cleaned):
        raise ValueError(f"Invalid characters in AI filename: {name!r}")


@dataclass
class ConditionSpec:
    """Typed trigger condition specification."""

    kind: str
    params: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if self.kind not in ALLOWED_CONDITION_KINDS:
            raise ValueError(
                f"Unsupported condition kind {self.kind!r}; allowed: {sorted(ALLOWED_CONDITION_KINDS)}"
            )
        self.params = dict(self.params or {})


@dataclass
class EffectSpec:
    """Typed trigger effect specification."""

    kind: str
    params: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if self.kind not in ALLOWED_EFFECT_KINDS:
            raise ValueError(
                f"Unsupported effect kind {self.kind!r}; allowed: {sorted(ALLOWED_EFFECT_KINDS)}"
            )
        self.params = dict(self.params or {})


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
    ai_file: str | None = None


@dataclass
class UnitPlacement:
    """Faction building or unit placement with optional symbolic tag."""

    player: int
    unit_const: int
    x: float
    y: float
    rotation: float = 0.0
    tag: str | None = None


def _normalize_spec_list(
    items: list[Any],
    cls: type[ConditionSpec] | type[EffectSpec],
) -> list[Any]:
    out: list[Any] = []
    for item in items:
        if isinstance(item, cls):
            out.append(item)
        elif isinstance(item, dict):
            if "kind" not in item:
                raise ValueError(f"Missing 'kind' in {cls.__name__} dict: {item!r}")
            out.append(cls(kind=str(item["kind"]), params=dict(item.get("params") or {})))
        else:
            raise TypeError(f"Expected {cls.__name__} or dict, got {type(item).__name__}")
    return out


@dataclass
class TriggerSpec:
    """Typed trigger definition supporting symbolic unit_tag, trigger_name, and signal_name refs."""

    name: str
    enabled: bool = True
    looping: bool = False
    conditions: list[ConditionSpec | dict[str, Any]] = field(default_factory=list)
    effects: list[EffectSpec | dict[str, Any]] = field(default_factory=list)

    def __post_init__(self) -> None:
        self.conditions = _normalize_spec_list(list(self.conditions or []), ConditionSpec)
        self.effects = _normalize_spec_list(list(self.effects or []), EffectSpec)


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
    signals: dict[str, int] = field(default_factory=dict)
    ai_scripts: dict[int, dict[str, str]] = field(default_factory=dict)
    seeds: dict[str, int] = field(default_factory=dict)
    map_spec: dict[str, Any] | None = None
    campaign_manifest: dict[str, Any] | None = None
    map_spec_path: str | None = None
    campaign_manifest_path: str | None = None
    allow_unassigned_starting_age: bool = False


def serialize_ir(ir: ScenarioIR) -> dict[str, Any]:
    """Convert ScenarioIR into a JSON-serializable dictionary."""
    data = asdict(ir)
    # Normalize ai_scripts int keys -> str for deterministic JSON round-trip
    if isinstance(data.get("ai_scripts"), dict):
        data["ai_scripts"] = {str(k): v for k, v in data["ai_scripts"].items()}
    return data


def _field(obj: Any, key: str, default: Any = None) -> Any:
    if isinstance(obj, dict):
        return obj.get(key, default)
    return getattr(obj, key, default)


def _validate_starting_age(raw_age: Any, allow_unassigned: bool) -> None:
    if isinstance(raw_age, bool):
        raise ValueError(f"Invalid starting_age: {raw_age!r}")
    if isinstance(raw_age, int):
        if raw_age in STARTING_AGE_MAP.values():
            return
        if allow_unassigned and raw_age == -1:
            return
        raise ValueError(
            f"Invalid integer starting_age {raw_age!r}; expected 2..6"
            + (" or -1" if allow_unassigned else "")
        )
    s = str(raw_age).strip().upper()
    if s in STARTING_AGE_MAP:
        return
    if allow_unassigned and s in ("UNASSIGNED", "-1"):
        return
    raise ValueError(
        f"Invalid starting_age {raw_age!r}; expected one of {sorted(STARTING_AGE_MAP)}"
        + (" or UNASSIGNED/-1" if allow_unassigned else "")
    )


def validate_ir(ir: ScenarioIR | dict[str, Any]) -> None:
    """Validate ScenarioIR (or serialized IR dict) strictly before invoking subprocess emission."""
    scenario_id = _field(ir, "scenario_id", "")
    if not isinstance(scenario_id, str) or not SCENARIO_ID_RE.fullmatch(scenario_id):
        raise ValueError(
            f"scenario_id must match ^[a-z0-9_]+$, got {scenario_id!r}"
        )

    width = _field(ir, "width")
    height = _field(ir, "height")
    if (
        isinstance(width, bool)
        or isinstance(height, bool)
        or not isinstance(width, int)
        or not isinstance(height, int)
        or width != height
        or width not in VALID_MAP_SIZES
    ):
        raise ValueError(
            f"Scenario dimensions must be square and in {VALID_MAP_SIZES}, got ({width!r}, {height!r})"
        )

    build_mode = _field(ir, "build_mode", "release")
    if build_mode not in ("release", "debug"):
        raise ValueError(f"build_mode must be 'release' or 'debug', got {build_mode!r}")

    max_objects = _field(ir, "max_objects", 11000)
    if isinstance(max_objects, bool) or not isinstance(max_objects, int) or not (1 <= max_objects <= 20000):
        raise ValueError(f"max_objects must be in 1..20000, got {max_objects!r}")

    allow_unassigned = bool(_field(ir, "allow_unassigned_starting_age", False))

    # Players
    players = _field(ir, "players", []) or []
    seen_slots: set[int] = set()
    for p in players:
        slot = _field(p, "slot")
        if isinstance(slot, bool) or not isinstance(slot, int) or not (1 <= slot <= 8):
            raise ValueError(f"Player slot must be int in 1..8, got {slot!r}")
        if slot in seen_slots:
            raise ValueError(f"Duplicate player slot: {slot}")
        seen_slots.add(slot)

        civ = _field(p, "civilization")
        if not isinstance(civ, str) or not civ.strip():
            raise ValueError(f"Player {slot} missing civilization")
        resolve_civ_enum_name(civ)

        arch = _field(p, "architecture_set")
        if arch is not None:
            resolve_civ_enum_name(str(arch))

        _validate_starting_age(_field(p, "starting_age", "FEUDAL_AGE"), allow_unassigned)

        ai_file = _field(p, "ai_file")
        if ai_file is not None:
            _validate_simple_ai_filename(str(ai_file))

    # Signals
    raw_signals = _field(ir, "signals", {}) or {}
    if not isinstance(raw_signals, dict):
        raise ValueError("signals must be a dict mapping signal_name -> int id")
    signals: dict[str, int] = {}
    for sig_name, sig_id in raw_signals.items():
        if not isinstance(sig_name, str) or not sig_name.strip():
            raise ValueError(f"Signal name must be non-empty string, got {sig_name!r}")
        if isinstance(sig_id, bool) or not isinstance(sig_id, int) or sig_id < 0:
            raise ValueError(f"Signal {sig_name!r} ID must be non-negative int, got {sig_id!r}")
        signals[sig_name] = sig_id

    # Embedded AI scripts
    raw_ai = _field(ir, "ai_scripts", {}) or {}
    if not isinstance(raw_ai, dict):
        raise ValueError("ai_scripts must be a dict mapping slot -> {'name': ..., 'per_text': ...}")
    for raw_slot, cfg in raw_ai.items():
        try:
            slot_int = int(raw_slot)
        except (TypeError, ValueError) as exc:
            raise ValueError(f"Invalid ai_scripts slot key: {raw_slot!r}") from exc
        if not (1 <= slot_int <= 8):
            raise ValueError(f"ai_scripts slot must be in 1..8, got {slot_int}")
        if not isinstance(cfg, dict):
            raise ValueError(f"ai_scripts[{slot_int}] must be a dict")
        _validate_simple_ai_filename(str(cfg.get("name", "")))
        per_text = cfg.get("per_text")
        if per_text is not None and not isinstance(per_text, str):
            raise ValueError(f"ai_scripts[{slot_int}]['per_text'] must be a string")

    # Units & unique tags
    units = _field(ir, "units", []) or []
    unit_tags: set[str] = set()
    for u in units:
        ux = float(_field(u, "x", -1.0))
        uy = float(_field(u, "y", -1.0))
        if not (0.0 <= ux < float(width) and 0.0 <= uy < float(height)):
            raise ValueError(
                f"Unit placement ({ux}, {uy}) out of map bounds ({width}x{height})"
            )
        tag = _field(u, "tag")
        if tag is not None:
            if not isinstance(tag, str) or not tag.strip():
                raise ValueError(f"Unit tag must be None or non-empty string, got {tag!r}")
            if tag in unit_tags:
                raise ValueError(f"Duplicate unit tag: {tag!r}")
            unit_tags.add(tag)

    for ptag in _field(ir, "protected_tags", []) or []:
        if ptag not in unit_tags:
            raise ValueError(f"protected_tag {ptag!r} does not match any unit tag")

    # Triggers & references
    triggers = _field(ir, "triggers", []) or []
    trigger_names: set[str] = set()
    for tr in triggers:
        tname = _field(tr, "name", "")
        if not isinstance(tname, str) or not tname.strip():
            raise ValueError(f"Trigger name must be non-empty string, got {tname!r}")
        if tname in trigger_names:
            raise ValueError(f"Duplicate trigger name: {tname!r}")
        trigger_names.add(tname)

    for tr in triggers:
        tname = _field(tr, "name", "")
        for cond in _field(tr, "conditions", []) or []:
            kind = _field(cond, "kind")
            if kind not in ALLOWED_CONDITION_KINDS:
                raise ValueError(
                    f"Trigger {tname!r} uses disallowed condition kind {kind!r}"
                )
            params = _field(cond, "params", {}) or {}
            if "unit_tag" in params and params["unit_tag"] not in unit_tags:
                raise ValueError(
                    f"Trigger {tname!r} condition references unknown unit_tag {params['unit_tag']!r}"
                )

        for eff in _field(tr, "effects", []) or []:
            kind = _field(eff, "kind")
            if kind not in ALLOWED_EFFECT_KINDS:
                raise ValueError(
                    f"Trigger {tname!r} uses disallowed effect kind {kind!r}"
                )
            params = _field(eff, "params", {}) or {}
            if "unit_tag" in params and params["unit_tag"] not in unit_tags:
                raise ValueError(
                    f"Trigger {tname!r} effect references unknown unit_tag {params['unit_tag']!r}"
                )
            if "activate_trigger_name" in params:
                target_tname = params["activate_trigger_name"]
                if target_tname not in trigger_names:
                    raise ValueError(
                        f"Trigger {tname!r} references unknown activate_trigger_name {target_tname!r}"
                    )
            if kind == "ai_script_goal":
                if "signal_name" in params:
                    sname = params["signal_name"]
                    if sname not in signals:
                        raise ValueError(
                            f"Trigger {tname!r} ai_script_goal references undeclared signal_name {sname!r}"
                        )
                elif "ai_script_goal" in params:
                    gval = params["ai_script_goal"]
                    if isinstance(gval, bool) or not isinstance(gval, int) or gval < 0:
                        raise ValueError(
                            f"Trigger {tname!r} ai_script_goal must be non-negative int, got {gval!r}"
                        )
                else:
                    raise ValueError(
                        f"Trigger {tname!r} ai_script_goal effect requires 'signal_name' or 'ai_script_goal'"
                    )
