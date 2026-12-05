"""Vertical slice IR builder for ciro_01_anshan (O Leao de Anshan, v0.3)."""

from __future__ import annotations

import math
from pathlib import Path
from typing import Any

import yaml

from aoe2_factory.compiler.ai_per import generate_immobile_tribe_per, generate_medes_per_script
from aoe2_factory.compiler.ir import PlayerSpec, ScenarioIR, TriggerSpec, UnitPlacement
from aoe2_factory.settlement import OccupancyClass, OccupancyGrid, SettlementPlan
from aoe2_factory.terrain.skeleton import TacticalSkeleton

# Verified UnitInfo IDs (AoE2ScenarioParser 0.9.1)
U_DARIUS_HERO = 2347
U_IMMORTAL_MELEE = 2101
U_SPARABARA = 2329
U_VILLAGER_MALE = 83
U_SCOUT_CAVALRY = 448
U_KNIGHT = 38
U_CAVALRY_ARCHER = 39
U_SPEARMAN = 93
U_ARCHER = 4
U_SKIRMISHER = 7

B_TOWN_CENTER = 109
B_CASTLE = 82
B_WATCH_TOWER = 79


def _repo_root() -> Path:
    return Path(__file__).resolve().parents[3]


def _campaign_manifest_path() -> Path:
    return _repo_root() / "campaigns" / "ciro_ii" / "campaign_manifest.yaml"


def _map_spec_path() -> Path:
    return _repo_root() / "campaigns" / "ciro_ii" / "scenarios" / "ciro_01_anshan" / "map_spec.yaml"


def _load_campaign_manifest() -> tuple[dict[str, Any], dict[str, Any]]:
    full_manifest = yaml.safe_load(_campaign_manifest_path().read_text(encoding="utf-8"))
    for scen in full_manifest["scenarios"]:
        if scen["scenario_id"] == "ciro_01_anshan":
            return full_manifest, scen
    raise KeyError("ciro_01_anshan not found in campaign_manifest.yaml")


def _load_default_map_spec() -> dict[str, Any]:
    return yaml.safe_load(_map_spec_path().read_text(encoding="utf-8"))


def _find_walkable_mobile_tile(
    occupancy: OccupancyGrid,
    cx: float,
    cy: float,
    used_tiles: set[tuple[int, int]],
    *,
    max_radius: int = 12,
) -> tuple[int, int]:
    ix = math.floor(cx)
    iy = math.floor(cy)
    offsets = [
        (dx, dy)
        for dy in range(-max_radius, max_radius + 1)
        for dx in range(-max_radius, max_radius + 1)
    ]
    offsets.sort(key=lambda d: (d[0] * d[0] + d[1] * d[1], abs(d[0]) + abs(d[1]), d[1], d[0]))

    for dx, dy in offsets:
        tx, ty = ix + dx, iy + dy
        if not occupancy.in_bounds(tx, ty):
            continue
        if occupancy.water_mask[ty, tx]:
            continue
        if int(occupancy.kind[ty, tx]) not in (OccupancyClass.FREE, OccupancyClass.NON_COLLIDING):
            continue
        if occupancy.mobile_mask[ty, tx] or (tx, ty) in used_tiles:
            continue
        return (tx, ty)

    # Fallback allowing sharing a walkable tile with another mobile unit if pad is tiny
    fallback = occupancy.find_free_tile(cx, cy, max_radius=max_radius, avoid_mobile=False)
    if fallback is not None:
        return fallback
    raise RuntimeError(f"No walkable tile found near ({cx}, {cy}) for mobile unit placement")


def build_ciro_01_ir(
    base_map_result: dict[str, Any],
    *,
    build_mode: str = "release",
) -> ScenarioIR:
    """Build the complete Typed IR for ciro_01_anshan from manifest, map_spec, and SettlementPlan."""
    if build_mode not in ("release", "debug"):
        raise ValueError(f"Invalid build_mode: {build_mode!r}")

    full_manifest, scen_cfg = _load_campaign_manifest()
    map_spec = base_map_result.get("map_spec")
    if not isinstance(map_spec, dict):
        raise ValueError("base_map_result must include a validated 'map_spec' dictionary (no silent default fallback)")
    skeleton: TacticalSkeleton = base_map_result["skeleton"]
    settlement_plan: SettlementPlan = base_map_result["settlement_plan"]
    occupancy: OccupancyGrid = base_map_result["occupancy"]

    signals: dict[str, int] = {"SIGNAL-ZAGROS-BREACHED": 1}
    difficulty_matrix = scen_cfg["difficulty_matrix"]
    max_ai_pop_cap = max(int(cfg["ai_pop_cap"]) for cfg in difficulty_matrix.values())

    # Symmetric diplomacy matrix matching campaign_manifest.yaml diplomacy_with_p1
    diplomacy_matrix: dict[int, dict[int, str]] = {
        1: {2: "ENEMY", 3: "NEUTRAL", 4: "NEUTRAL", 5: "NEUTRAL", 6: "ALLY"},
        2: {1: "ENEMY", 3: "ALLY", 4: "NEUTRAL", 5: "ALLY", 6: "NEUTRAL"},
        3: {1: "NEUTRAL", 2: "ALLY", 4: "NEUTRAL", 5: "NEUTRAL", 6: "NEUTRAL"},
        4: {1: "NEUTRAL", 2: "NEUTRAL", 3: "NEUTRAL", 5: "NEUTRAL", 6: "ALLY"},
        5: {1: "NEUTRAL", 2: "ALLY", 3: "NEUTRAL", 4: "NEUTRAL", 6: "NEUTRAL"},
        6: {1: "ALLY", 2: "NEUTRAL", 3: "NEUTRAL", 4: "ALLY", 5: "NEUTRAL"},
    }
    player_colors = {1: "BLUE", 2: "RED", 3: "YELLOW", 4: "AQUA", 5: "ORANGE", 6: "GREEN"}
    player_pop_caps = {1: 150, 2: max_ai_pop_cap, 3: 100, 4: 60, 5: 60, 6: 60}
    player_ages = {1: "FEUDAL_AGE", 2: "CASTLE_AGE", 3: "FEUDAL_AGE", 4: "FEUDAL_AGE", 5: "FEUDAL_AGE", 6: "FEUDAL_AGE"}
    player_resources = {
        1: (550, 550, 350, 200),
        2: (600, 600, 450, 300),
        3: (400, 400, 250, 150),
        4: (400, 400, 250, 150),
        5: (400, 400, 250, 150),
        6: (400, 400, 250, 150),
    }

    players: list[PlayerSpec] = []
    ai_scripts: dict[int, dict[str, str]] = {}
    for mp in scen_cfg["players"]:
        slot = int(mp["slot"])
        is_human = mp.get("role") == "human"
        ai_name: str | None = None
        if not is_human:
            if slot == 2:
                ai_name = str(mp.get("ai_file") or "medes.per")
                ai_scripts[slot] = {
                    "name": ai_name,
                    "per_text": generate_medes_per_script(
                        "ciro_01_anshan",
                        difficulty_matrix=difficulty_matrix,
                        signals=signals,
                    ),
                }
            else:
                ai_name = str(mp.get("ai_file") or "immobile_tribe.per")
                ai_scripts[slot] = {
                    "name": ai_name,
                    "per_text": generate_immobile_tribe_per(
                        "ciro_01_anshan",
                        tribe_label=str(mp["name"]),
                    ),
                }

        food, wood, gold, stone = player_resources.get(slot, (400, 400, 250, 150))
        players.append(
            PlayerSpec(
                slot=slot,
                tribe_name=str(mp["name"]),
                civilization=str(mp["civilization"]),
                architecture_set=mp.get("architecture_set"),
                human=is_human,
                starting_age=player_ages[slot],
                lock_civ=True,
                population_cap=player_pop_caps[slot],
                color=player_colors[slot],
                food=food,
                wood=wood,
                gold=gold,
                stone=stone,
                diplomacy=diplomacy_matrix[slot],
                ai_file=ai_name,
            )
        )

    # Consume buildings, walls, gates, and landmark structures directly from SettlementPlan
    units: list[UnitPlacement] = []
    present_tags: set[str] = set()
    for su in settlement_plan.units:
        tag = su.get("tag")
        if tag:
            present_tags.add(str(tag))
        units.append(
            UnitPlacement(
                player=int(su["player"]),
                unit_const=int(su["unit_const"]),
                x=float(su["x"]),
                y=float(su["y"]),
                rotation=float(su.get("rotation", 0.0)),
                tag=str(tag) if tag else None,
            )
        )

    # Guarantee required objective landmark tags exist (zero-overlap fallback if custom plan omitted)
    pad_by_id = {p.pad_id: p for p in skeleton.pads}
    fallback_landmarks = (
        ("anshan_tc", "anshan", 1, B_TOWN_CENTER),
        ("ecbatana_castle", "ecbatana", 2, B_CASTLE),
        ("zagros_pass_tower", "zagros_clans", 2, B_WATCH_TOWER),
    )
    for tag_name, pad_id, owner_slot, uconst in fallback_landmarks:
        if tag_name not in present_tags and pad_id in pad_by_id:
            pad_obj = pad_by_id[pad_id]
            pos = occupancy.find_free_footprint(uconst, pad_obj.cx, pad_obj.cy, max_radius=12)
            if pos is None:
                raise RuntimeError(f"Could not place landmark {tag_name!r} without collision")
            occupancy.place(uconst, pos[0], pos[1], owner=owner_slot, tag=tag_name)
            units.append(UnitPlacement(owner_slot, uconst, pos[0], pos[1], tag=tag_name))
            present_tags.add(tag_name)

    # Place mobile units safely on FREE/NON_COLLIDING walkable tiles via OccupancyGrid
    used_mobile_tiles: set[tuple[int, int]] = set()

    def _spawn_mobile(
        pad_id: str,
        player: int,
        unit_const: int,
        count: int = 1,
        *,
        tag: str | None = None,
    ) -> None:
        entry = settlement_plan.interior_entries.get(pad_id)
        if entry is None:
            pad_obj = pad_by_id[pad_id]
            entry = (pad_obj.cx, pad_obj.cy)
        for idx in range(count):
            tx, ty = _find_walkable_mobile_tile(
                occupancy,
                entry[0],
                entry[1],
                used_mobile_tiles,
                max_radius=14,
            )
            used_mobile_tiles.add((tx, ty))
            units.append(
                UnitPlacement(
                    player=player,
                    unit_const=unit_const,
                    x=float(tx) + 0.5,
                    y=float(ty) + 0.5,
                    tag=tag if idx == 0 else None,
                )
            )

    # P1: Anshan hero, guards, and villagers
    _spawn_mobile("anshan", 1, U_DARIUS_HERO, 1, tag="ciro_ii_hero")
    _spawn_mobile("anshan", 1, U_IMMORTAL_MELEE, 4)
    _spawn_mobile("anshan", 1, U_SPARABARA, 6)
    _spawn_mobile("anshan", 1, U_VILLAGER_MALE, 6)
    _spawn_mobile("anshan", 1, U_SCOUT_CAVALRY, 2)

    # P2: Ecbatana garrison
    _spawn_mobile("ecbatana", 2, U_KNIGHT, 4)
    _spawn_mobile("ecbatana", 2, U_CAVALRY_ARCHER, 4)
    _spawn_mobile("ecbatana", 2, U_SPEARMAN, 4)

    # P3: Harpago vanguard
    _spawn_mobile("harpago", 3, U_IMMORTAL_MELEE, 4)
    _spawn_mobile("harpago", 3, U_CAVALRY_ARCHER, 4)

    # P4: Susiana defenders
    _spawn_mobile("susiana", 4, U_ARCHER, 4)

    # P5: Zagros clans
    _spawn_mobile("zagros_clans", 5, U_SKIRMISHER, 4)
    _spawn_mobile("zagros_clans", 5, U_SPEARMAN, 4)

    # P6: Pasargadae villagers
    _spawn_mobile("pasargadae", 6, U_VILLAGER_MALE, 4)

    triggers = [
        TriggerSpec(
            name="01_Abertura_Anshan",
            enabled=True,
            conditions=[{"kind": "timer", "params": {"timer": 3}}],
            effects=[
                {"kind": "change_object_name", "params": {"unit_tag": "ciro_ii_hero", "message": "Ciro II"}},
                {
                    "kind": "display_instructions",
                    "params": {
                        "object_list_unit_id": U_DARIUS_HERO,
                        "source_player": 1,
                        "display_time": 14,
                        "message": "Ciro II: Reuna os persas em Anshan, tome os passos dos Zagros e conquiste Ecbatana.",
                    },
                },
                {"kind": "activate_trigger", "params": {"activate_trigger_name": "02_Passos_dos_Zagros"}},
            ],
        ),
        TriggerSpec(
            name="02_Passos_dos_Zagros",
            enabled=False,
            conditions=[{"kind": "destroy_object", "params": {"unit_tag": "zagros_pass_tower"}}],
            effects=[
                {"kind": "tribute", "params": {"source_player": 0, "target_player": 1, "attribute": "GOLD_STORAGE", "quantity": 400}},
                {
                    "kind": "display_instructions",
                    "params": {
                        "object_list_unit_id": U_DARIUS_HERO,
                        "source_player": 1,
                        "display_time": 12,
                        "message": "Passos dos Zagros abertos! Hárpago prepara a deserção para o lado persa.",
                    },
                },
                {"kind": "activate_trigger", "params": {"activate_trigger_name": "03_Desercao_Harpago"}},
            ],
        ),
        TriggerSpec(
            name="03_Desercao_Harpago",
            enabled=False,
            conditions=[{"kind": "timer", "params": {"timer": 5}}],
            effects=[
                {"kind": "change_diplomacy", "params": {"source_player": 3, "target_player": 1, "diplomacy": "ALLY"}},
                {"kind": "change_diplomacy", "params": {"source_player": 1, "target_player": 3, "diplomacy": "ALLY"}},
                {"kind": "change_diplomacy", "params": {"source_player": 3, "target_player": 2, "diplomacy": "ENEMY"}},
                {"kind": "change_diplomacy", "params": {"source_player": 2, "target_player": 3, "diplomacy": "ENEMY"}},
                {"kind": "ai_script_goal", "params": {"signal_name": "SIGNAL-ZAGROS-BREACHED"}},
                {
                    "kind": "display_instructions",
                    "params": {
                        "object_list_unit_id": U_DARIUS_HERO,
                        "source_player": 1,
                        "display_time": 12,
                        "message": "Hárpago e a nobreza meda desertaram! Marche agora sobre Ecbatana.",
                    },
                },
            ],
        ),
        TriggerSpec(
            name="04_Vitoria_Ecbatana",
            enabled=True,
            conditions=[{"kind": "destroy_object", "params": {"unit_tag": "ecbatana_castle"}}],
            effects=[{"kind": "declare_victory", "params": {"source_player": 1}}],
        ),
        TriggerSpec(
            name="05_Guarda_Ciro_Derrota",
            enabled=True,
            conditions=[{"kind": "destroy_object", "params": {"unit_tag": "ciro_ii_hero"}}],
            effects=[{"kind": "declare_victory", "params": {"source_player": 2}}],
        ),
        TriggerSpec(
            name="06_Guarda_Anshan_Derrota",
            enabled=True,
            conditions=[{"kind": "destroy_object", "params": {"unit_tag": "anshan_tc"}}],
            effects=[{"kind": "declare_victory", "params": {"source_player": 2}}],
        ),
        TriggerSpec(
            name="07_Dificuldade_STANDARD",
            enabled=True,
            conditions=[{"kind": "difficulty_level", "params": {"difficulty": "STANDARD"}}],
            effects=[{"kind": "modify_resource", "params": {"source_player": 2, "attribute": "FOOD_STORAGE", "quantity": 100, "operation": "ADD"}}],
        ),
        TriggerSpec(
            name="08_Dificuldade_MODERATE",
            enabled=True,
            conditions=[{"kind": "difficulty_level", "params": {"difficulty": "MODERATE"}}],
            effects=[{"kind": "modify_resource", "params": {"source_player": 2, "attribute": "FOOD_STORAGE", "quantity": 250, "operation": "ADD"}}],
        ),
        TriggerSpec(
            name="09_Dificuldade_HARD",
            enabled=True,
            conditions=[{"kind": "difficulty_level", "params": {"difficulty": "HARD"}}],
            effects=[{"kind": "modify_resource", "params": {"source_player": 2, "attribute": "FOOD_STORAGE", "quantity": 450, "operation": "ADD"}}],
        ),
    ]

    xs_script = ""
    if build_mode == "debug":
        triggers.append(
            TriggerSpec(
                name="[DEBUG] Jump_Ecbatana_Siege",
                enabled=True,
                conditions=[{"kind": "timer", "params": {"timer": 9999}}],
                effects=[{"kind": "tribute", "params": {"source_player": 0, "target_player": 1, "attribute": "GOLD_STORAGE", "quantity": 1000}}],
            )
        )
        xs_script = 'void debug_ping() { xsChatData("DEBUG: ciro_01_anshan"); }\n'

    mc = scen_cfg["mission_card"]
    messages = {
        "instructions": f"{mc['hook']} Objetivo principal: destruir a cidadela de Ecbatana. Mantenha Ciro II e o Centro da Cidade de Anshan vivos.",
        "hints": "Use os vaus do rio Kur e as passagens pelos Montes Zagros. Destrua o posto avançado nos Zagros para ganhar o apoio de Hárpago.",
        "scouts": "Astíages (Vermelho) fortificou Ecbatana a nordeste. Susiana (Ciano) e Pasárgada (Verde) mantêm rotas comerciais locais.",
        "history": "Em 553 a.C., Ciro II de Anshan liderou a revolta persa contra seu avô Astíages da Média, culminando na tomada de Ecbatana.",
        "victory": mc["narrative_reward"],
        "loss": mc["failure_condition"],
    }

    manifest_seeds = dict((base_map_result.get("manifest") or {}).get("seeds") or {})

    return ScenarioIR(
        scenario_id="ciro_01_anshan",
        width=skeleton.width,
        height=skeleton.height,
        build_mode=build_mode,
        max_objects=int(scen_cfg["object_budget"]["max_total_objects"]),
        players=players,
        units=units,
        triggers=triggers,
        protected_tags=["ciro_ii_hero", "anshan_tc"],
        messages=messages,
        xs_script=xs_script,
        signals=signals,
        ai_scripts=ai_scripts,
        seeds=manifest_seeds,
        map_spec=map_spec,
        campaign_manifest=full_manifest,
        map_spec_path=str(_map_spec_path()),
        campaign_manifest_path=str(_campaign_manifest_path()),
    )
