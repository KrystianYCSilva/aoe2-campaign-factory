"""Vertical slice IR builder for ciro_01_anshan (O Leao de Anshan)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

from aoe2_factory.compiler.ir import PlayerSpec, ScenarioIR, TriggerSpec, UnitPlacement
from aoe2_factory.terrain.skeleton import PadSpec, TacticalSkeleton

# Verified BuildingInfo & UnitInfo IDs (AoE2ScenarioParser 0.9.1)
B_TOWN_CENTER = 109
B_CASTLE = 82
B_BARRACKS = 12
B_ARCHERY_RANGE = 87
B_STABLE = 101
B_MARKET = 84
B_MILL = 68
B_HOUSE = 70
B_WATCH_TOWER = 79
B_MONASTERY = 104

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


def _repo_root() -> Path:
    return Path(__file__).resolve().parents[3]


def _load_ciro_01_manifest() -> dict[str, Any]:
    path = _repo_root() / "campaigns" / "ciro_ii" / "campaign_manifest.yaml"
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    for scen in data["scenarios"]:
        if scen["scenario_id"] == "ciro_01_anshan":
            return scen
    raise KeyError("ciro_01_anshan not found in campaign_manifest.yaml")


def _pad_map(skeleton: TacticalSkeleton) -> dict[int, PadSpec]:
    return {p.player_slot: p for p in skeleton.pads}


def build_ciro_01_ir(
    base_map_result: dict[str, Any],
    *,
    build_mode: str = "release",
) -> ScenarioIR:
    """Build the complete Typed IR for ciro_01_anshan from its skeleton and manifest."""
    if build_mode not in ("release", "debug"):
        raise ValueError(f"Invalid build_mode: {build_mode!r}")

    scen_cfg = _load_ciro_01_manifest()
    skeleton: TacticalSkeleton = base_map_result["skeleton"]
    pads = _pad_map(skeleton)

    players = [
        PlayerSpec(
            slot=1,
            tribe_name="Ciro II (Anshan)",
            civilization="ACHAEMENIDS-CIV",
            human=True,
            starting_age="FEUDAL_AGE",
            lock_civ=True,
            population_cap=150,
            color="BLUE",
            food=550,
            wood=550,
            gold=350,
            stone=200,
            diplomacy={2: "ENEMY", 3: "NEUTRAL", 4: "NEUTRAL", 5: "NEUTRAL", 6: "ALLY"},
        ),
        PlayerSpec(
            slot=2,
            tribe_name="Astíages (Média)",
            civilization="PERSIANS-CIV",
            human=False,
            starting_age="CASTLE_AGE",
            lock_civ=True,
            population_cap=130,
            color="RED",
            food=600,
            wood=600,
            gold=450,
            stone=300,
            diplomacy={1: "ENEMY", 3: "ALLY", 4: "NEUTRAL", 5: "ALLY", 6: "NEUTRAL"},
        ),
        PlayerSpec(
            slot=3,
            tribe_name="Hárpago (Nobreza Meda)",
            civilization="ACHAEMENIDS-CIV",
            human=False,
            starting_age="FEUDAL_AGE",
            lock_civ=True,
            population_cap=100,
            color="YELLOW",
            diplomacy={1: "NEUTRAL", 2: "ALLY", 4: "NEUTRAL", 5: "NEUTRAL", 6: "NEUTRAL"},
        ),
        PlayerSpec(
            slot=4,
            tribe_name="Tribos Elamitas de Susiana",
            civilization="SARACENS-CIV",
            architecture_set="ACHAEMENIDS",
            human=False,
            starting_age="FEUDAL_AGE",
            lock_civ=True,
            population_cap=60,
            color="AQUA",
            diplomacy={1: "NEUTRAL", 2: "NEUTRAL", 3: "NEUTRAL", 5: "NEUTRAL", 6: "ALLY"},
        ),
        PlayerSpec(
            slot=5,
            tribe_name="Clãs dos Zagros",
            civilization="PERSIANS-CIV",
            human=False,
            starting_age="FEUDAL_AGE",
            lock_civ=True,
            population_cap=60,
            color="ORANGE",
            diplomacy={1: "NEUTRAL", 2: "ALLY", 3: "NEUTRAL", 4: "NEUTRAL", 6: "NEUTRAL"},
        ),
        PlayerSpec(
            slot=6,
            tribe_name="Mercadores de Pasárgada",
            civilization="ACHAEMENIDS-CIV",
            human=False,
            starting_age="FEUDAL_AGE",
            lock_civ=True,
            population_cap=60,
            color="GREEN",
            diplomacy={1: "ALLY", 2: "NEUTRAL", 3: "NEUTRAL", 4: "ALLY", 5: "NEUTRAL"},
        ),
    ]

    units: list[UnitPlacement] = []

    # P1: Anshan
    p1 = pads[1]
    units.extend([
        UnitPlacement(1, B_TOWN_CENTER, p1.cx + 0.5, p1.cy + 0.5, tag="anshan_tc"),
        UnitPlacement(1, B_BARRACKS, p1.cx + 4.5, p1.cy - 2.5),
        UnitPlacement(1, B_ARCHERY_RANGE, p1.cx - 4.5, p1.cy - 2.5),
        UnitPlacement(1, B_STABLE, p1.cx + 4.5, p1.cy + 3.5),
        UnitPlacement(1, B_MILL, p1.cx - 4.5, p1.cy + 3.5),
        UnitPlacement(1, B_HOUSE, p1.cx - 6.5, p1.cy + 0.5),
        UnitPlacement(1, B_HOUSE, p1.cx - 6.5, p1.cy + 2.5),
        UnitPlacement(1, B_HOUSE, p1.cx + 6.5, p1.cy + 0.5),
        UnitPlacement(1, B_HOUSE, p1.cx + 6.5, p1.cy + 2.5),
        UnitPlacement(1, U_DARIUS_HERO, p1.cx + 0.5, p1.cy - 3.5, tag="ciro_ii_hero"),
    ])
    for i in range(4):
        units.append(UnitPlacement(1, U_IMMORTAL_MELEE, p1.cx - 1.5 + i, p1.cy - 4.5))
    for i in range(6):
        units.append(UnitPlacement(1, U_SPARABARA, p1.cx - 2.5 + i, p1.cy - 5.5))
    for i in range(6):
        units.append(UnitPlacement(1, U_VILLAGER_MALE, p1.cx - 2.5 + i, p1.cy + 3.5))
    for i in range(2):
        units.append(UnitPlacement(1, U_SCOUT_CAVALRY, p1.cx + 2.5 + i, p1.cy - 4.5))

    # P2: Ecbatana + Zagros pass tower
    p2 = pads[2]
    units.extend([
        UnitPlacement(2, B_CASTLE, p2.cx + 0.5, p2.cy + 0.5, tag="ecbatana_castle"),
        UnitPlacement(2, B_TOWN_CENTER, p2.cx - 5.5, p2.cy + 1.5),
        UnitPlacement(2, B_BARRACKS, p2.cx + 5.5, p2.cy - 2.5),
        UnitPlacement(2, B_STABLE, p2.cx + 5.5, p2.cy + 3.5),
        UnitPlacement(2, B_WATCH_TOWER, p2.cx - 6.5, p2.cy - 4.5),
        UnitPlacement(2, B_WATCH_TOWER, p2.cx + 6.5, p2.cy - 4.5),
        UnitPlacement(2, B_WATCH_TOWER, p2.cx - 6.5, p2.cy + 5.5),
        UnitPlacement(2, B_WATCH_TOWER, p2.cx + 6.5, p2.cy + 5.5),
        UnitPlacement(2, B_HOUSE, p2.cx - 2.5, p2.cy + 5.5),
        UnitPlacement(2, B_HOUSE, p2.cx + 0.5, p2.cy + 5.5),
        UnitPlacement(2, B_HOUSE, p2.cx + 3.5, p2.cy + 5.5),
        UnitPlacement(2, B_WATCH_TOWER, pads[5].cx - 3.5, pads[5].cy - 2.5, tag="zagros_pass_tower"),
    ])
    for i in range(4):
        units.append(UnitPlacement(2, U_KNIGHT, p2.cx - 2.5 + i, p2.cy - 3.5))
        units.append(UnitPlacement(2, U_CAVALRY_ARCHER, p2.cx - 2.5 + i, p2.cy - 4.5))
        units.append(UnitPlacement(2, U_SPEARMAN, p2.cx - 2.5 + i, p2.cy + 3.5))

    # P3: Harpago
    p3 = pads[3]
    units.extend([
        UnitPlacement(3, B_TOWN_CENTER, p3.cx + 0.5, p3.cy + 0.5),
        UnitPlacement(3, B_STABLE, p3.cx + 4.5, p3.cy + 1.5),
        UnitPlacement(3, B_HOUSE, p3.cx - 4.5, p3.cy + 2.5),
        UnitPlacement(3, B_HOUSE, p3.cx - 4.5, p3.cy - 2.5),
    ])
    for i in range(4):
        units.append(UnitPlacement(3, U_IMMORTAL_MELEE, p3.cx - 1.5 + i, p3.cy - 3.5))
        units.append(UnitPlacement(3, U_CAVALRY_ARCHER, p3.cx - 1.5 + i, p3.cy + 3.5))

    # P4: Susiana (Elam) with ACHAEMENIDS architecture_set
    p4 = pads[4]
    units.extend([
        UnitPlacement(4, B_TOWN_CENTER, p4.cx + 0.5, p4.cy + 0.5),
        UnitPlacement(4, B_MARKET, p4.cx + 4.5, p4.cy - 1.5),
        UnitPlacement(4, B_MONASTERY, p4.cx - 4.5, p4.cy - 1.5),
        UnitPlacement(4, B_HOUSE, p4.cx - 3.5, p4.cy + 3.5),
        UnitPlacement(4, B_HOUSE, p4.cx + 3.5, p4.cy + 3.5),
    ])
    for i in range(4):
        units.append(UnitPlacement(4, U_ARCHER, p4.cx - 1.5 + i, p4.cy - 3.5))

    # P5: Zagros Clans
    p5 = pads[5]
    units.extend([
        UnitPlacement(5, B_BARRACKS, p5.cx + 0.5, p5.cy + 0.5),
        UnitPlacement(5, B_WATCH_TOWER, p5.cx + 3.5, p5.cy + 2.5),
        UnitPlacement(5, B_HOUSE, p5.cx - 3.5, p5.cy + 2.5),
        UnitPlacement(5, B_HOUSE, p5.cx - 3.5, p5.cy - 2.5),
    ])
    for i in range(4):
        units.append(UnitPlacement(5, U_SKIRMISHER, p5.cx - 1.5 + i, p5.cy - 3.5))
        units.append(UnitPlacement(5, U_SPEARMAN, p5.cx - 1.5 + i, p5.cy + 3.5))

    # P6: Pasargadae Merchants
    p6 = pads[6]
    units.extend([
        UnitPlacement(6, B_TOWN_CENTER, p6.cx + 0.5, p6.cy + 0.5),
        UnitPlacement(6, B_MARKET, p6.cx + 4.5, p6.cy + 0.5),
        UnitPlacement(6, B_HOUSE, p6.cx - 4.5, p6.cy + 2.5),
        UnitPlacement(6, B_HOUSE, p6.cx - 4.5, p6.cy - 2.5),
    ])
    for i in range(4):
        units.append(UnitPlacement(6, U_VILLAGER_MALE, p6.cx - 1.5 + i, p6.cy + 3.5))

    triggers = [
        TriggerSpec(
            name="01_Abertura_Anshan",
            enabled=True,
            conditions=[{"kind": "timer", "params": {"timer": 3}}],
            effects=[
                {"kind": "change_object_name", "params": {"unit_tag": "ciro_ii_hero", "message": "Ciro II"}},
                {"kind": "display_instructions", "params": {"object_list_unit_id": U_DARIUS_HERO, "source_player": 1, "display_time": 14, "message": "Ciro II: Reuna os persas em Anshan, tome os passos dos Zagros e conquiste Ecbatana."}},
                {"kind": "activate_trigger", "params": {"activate_trigger_name": "02_Passos_dos_Zagros"}},
            ],
        ),
        TriggerSpec(
            name="02_Passos_dos_Zagros",
            enabled=False,
            conditions=[{"kind": "destroy_object", "params": {"unit_tag": "zagros_pass_tower"}}],
            effects=[
                {"kind": "tribute", "params": {"source_player": 0, "target_player": 1, "attribute": "GOLD_STORAGE", "quantity": 400}},
                {"kind": "display_instructions", "params": {"object_list_unit_id": U_DARIUS_HERO, "source_player": 1, "display_time": 12, "message": "Passos dos Zagros abertos! Hárpago prepara a deserção para o lado persa."}},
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
                {"kind": "display_instructions", "params": {"object_list_unit_id": U_DARIUS_HERO, "source_player": 1, "display_time": 12, "message": "Hárpago e a nobreza meda desertaram! Marche agora sobre Ecbatana."}},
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
    )
