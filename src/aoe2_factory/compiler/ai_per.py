"""AoE2 DE .per AI script generators respecting DifficultyLevel, signals, and Immobile AI."""

from __future__ import annotations

import re
from typing import Any

from aoe2_factory.compiler.ir import SCENARIO_ID_RE

DIFFICULTY_ORDER: tuple[str, ...] = (
    "EASIEST",
    "STANDARD",
    "MODERATE",
    "HARD",
    "HARDEST",
    "EXTREME",
)

# Verified AoE2 DE .per #load-if-defined symbols (NEVER use DIFFICULTY-STANDARD!)
DIFFICULTY_PER_SYMBOLS: dict[str, str] = {
    "EASIEST": "DIFFICULTY-EASIEST",
    "STANDARD": "DIFFICULTY-EASY",
    "MODERATE": "DIFFICULTY-MODERATE",
    "HARD": "DIFFICULTY-HARD",
    "HARDEST": "DIFFICULTY-HARDEST",
    "EXTREME": "DIFFICULTY-EXTREME",
}

DEFAULT_DIFFICULTY_MATRIX: dict[str, dict[str, Any]] = {
    "STANDARD": {"first_attack_sec": 480, "wave_size_scale": 0.75, "ai_pop_cap": 100},
    "MODERATE": {"first_attack_sec": 360, "wave_size_scale": 1.0, "ai_pop_cap": 130},
    "HARD": {"first_attack_sec": 270, "wave_size_scale": 1.35, "ai_pop_cap": 175},
}


def _validate_scenario_id(scenario_id: str) -> None:
    if not isinstance(scenario_id, str) or not SCENARIO_ID_RE.fullmatch(scenario_id):
        raise ValueError(
            f"scenario_id must match ^[a-z0-9_]+$, got {scenario_id!r}"
        )


def expand_difficulty_matrix(matrix: dict[str, dict[str, Any]]) -> dict[str, dict[str, Any]]:
    """Expand a 3-level (STANDARD/MODERATE/HARD) matrix deterministically to all 6 DE difficulty levels."""
    if not isinstance(matrix, dict) or not matrix:
        matrix = DEFAULT_DIFFICULTY_MATRIX

    std = matrix.get("STANDARD") or DEFAULT_DIFFICULTY_MATRIX["STANDARD"]
    mod = matrix.get("MODERATE") or std
    hard = matrix.get("HARD") or mod

    expanded: dict[str, dict[str, Any]] = {}
    for key in DIFFICULTY_ORDER:
        if key in matrix:
            expanded[key] = dict(matrix[key])
        elif key == "EASIEST":
            expanded[key] = {
                "first_attack_sec": int(std.get("first_attack_sec", 480)) + 60,
                "wave_size_scale": round(max(0.4, float(std.get("wave_size_scale", 0.75)) * 0.8), 2),
                "ai_pop_cap": max(25, int(round(int(std.get("ai_pop_cap", 100)) * 0.8))),
            }
        elif key == "HARDEST":
            expanded[key] = {
                "first_attack_sec": max(60, int(hard.get("first_attack_sec", 270)) - 60),
                "wave_size_scale": round(float(hard.get("wave_size_scale", 1.35)) * 1.15, 2),
                "ai_pop_cap": int(hard.get("ai_pop_cap", 175)),
            }
        elif key == "EXTREME":
            expanded[key] = {
                "first_attack_sec": max(60, int(hard.get("first_attack_sec", 270)) - 90),
                "wave_size_scale": round(float(hard.get("wave_size_scale", 1.35)) * 1.3, 2),
                "ai_pop_cap": int(hard.get("ai_pop_cap", 175)),
            }
        else:
            expanded[key] = dict(mod)
    return expanded


def attack_group_size(wave_size_scale: float) -> int:
    """Contract manifest ``wave_size_scale`` -> ``sn-maximum-attack-group-size`` (base 16, floor 6)."""
    return max(6, int(round(16 * float(wave_size_scale))))


def generate_medes_per_script(
    scenario_id: str,
    difficulty_matrix: dict[str, dict[str, Any]] | None = None,
    signals: dict[str, int] | None = None,
) -> str:
    """Generate a valid .per AI script for Astiages (P2) covering all 6 difficulty blocks and signals."""
    _validate_scenario_id(scenario_id)

    expanded = expand_difficulty_matrix(difficulty_matrix or DEFAULT_DIFFICULTY_MATRIX)
    sig_map = (
        dict(signals)
        if signals is not None
        else {"SIGNAL-ZAGROS-BREACHED": 1}
    )

    lines: list[str] = [
        f"; {scenario_id} — Imperio Medo (Astiages) AI (.per)",
        "; Separacao Trigger x .per (ADR-07): economia e ondas autonomas por dificuldade.",
        "",
        "(defconst GOAL-RAIDS-ACTIVE 1)",
    ]

    for sig_name, sig_id in sig_map.items():
        if not re.fullmatch(r"[A-Za-z0-9_-]+", str(sig_name)):
            raise ValueError(f"Invalid .per signal constant name: {sig_name!r}")
        if isinstance(sig_id, bool) or not isinstance(sig_id, int) or sig_id < 0:
            raise ValueError(f"Invalid .per signal ID for {sig_name!r}: {sig_id!r}")
        lines.append(f"(defconst {sig_name} {sig_id})")

    lines.extend([
        "",
        "(defrule",
        "    (true)",
        "=>",
        "    (set-strategic-number sn-percent-civilian-gatherers 65)",
        "    (set-strategic-number sn-maximum-town-size 22)",
        "    (set-goal GOAL-RAIDS-ACTIVE 0)",
        "    (disable-self)",
        ")",
        "",
    ])

    for diff_key in DIFFICULTY_ORDER:
        sym = DIFFICULTY_PER_SYMBOLS[diff_key]
        cfg = expanded[diff_key]
        pop_cap = int(cfg["ai_pop_cap"])
        first_atk = int(cfg["first_attack_sec"])
        wave_scale = float(cfg.get("wave_size_scale", 1.0))
        atk_group = attack_group_size(wave_scale)

        lines.extend([
            f"#load-if-defined {sym}",
            f"(defconst AI-POP-CAP {pop_cap})",
            "(defrule",
            f"    (game-time > {first_atk})",
            "=>",
            f"    (set-strategic-number sn-maximum-attack-group-size {atk_group})",
            "    (set-goal GOAL-RAIDS-ACTIVE 1)",
            "    (disable-self)",
            ")",
            "#end-if",
            "",
        ])

    for sig_name in sig_map:
        lines.extend([
            "(defrule",
            f"    (event-detected trigger {sig_name})",
            "=>",
            "    (set-goal GOAL-RAIDS-ACTIVE 1)",
            "    (attack-now)",
            "    (disable-self)",
            ")",
            "",
        ])

    lines.extend([
        "(defrule",
        "    (population < AI-POP-CAP)",
        "    (civilian-population < 24)",
        "    (can-train villager)",
        "=>",
        "    (train villager)",
        ")",
        "",
        "(defrule",
        "    (population < AI-POP-CAP)",
        "    (can-train knight)",
        "=>",
        "    (train knight)",
        ")",
        "",
        "(defrule",
        "    (population < AI-POP-CAP)",
        "    (can-train cavalry-archer)",
        "=>",
        "    (train cavalry-archer)",
        ")",
        "",
        "(defrule",
        "    (population < AI-POP-CAP)",
        "    (can-train spearman)",
        "=>",
        "    (train spearman)",
        ")",
        "",
        "(defrule",
        "    (goal GOAL-RAIDS-ACTIVE 1)",
        "    (military-population >= 10)",
        "=>",
        "    (attack-now)",
        "    (enable-timer 1 90)",
        "    (set-goal GOAL-RAIDS-ACTIVE 2)",
        ")",
        "",
        "(defrule",
        "    (goal GOAL-RAIDS-ACTIVE 2)",
        "    (timer-triggered 1)",
        "=>",
        "    (set-goal GOAL-RAIDS-ACTIVE 1)",
        ")",
    ])
    return "\n".join(lines) + "\n"


def generate_immobile_tribe_per(
    scenario_id: str,
    tribe_label: str = "tribe",
) -> str:
    """Generate a clean embedded passive/defensive .per script (Immobile AI, zero stray attacks)."""
    _validate_scenario_id(scenario_id)
    safe_label = re.sub(r"[\r\n]+", " ", str(tribe_label or "tribe")).strip()

    return (
        f"; {scenario_id} — Immobile AI ({safe_label})\n"
        "; Economia local e defesa de perimetro sem ataques autonomos.\n\n"
        "(defrule\n"
        "    (true)\n"
        "=>\n"
        "    (set-strategic-number sn-percent-civilian-gatherers 80)\n"
        "    (set-strategic-number sn-maximum-town-size 14)\n"
        "    (set-strategic-number sn-maximum-attack-group-size 0)\n"
        "    (set-strategic-number sn-minimum-attack-group-size 999)\n"
        "    (set-strategic-number sn-percent-attack-soldiers 0)\n"
        "    (set-strategic-number sn-defend-important-group-members 1)\n"
        "    (set-strategic-number sn-sentry-distance 8)\n"
        "    (disable-self)\n"
        ")\n"
    )
