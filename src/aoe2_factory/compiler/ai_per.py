"""AoE2 DE .per AI script generator respecting DifficultyLevel and event-detected boundaries."""

from __future__ import annotations


def generate_medes_per_script(scenario_id: str) -> str:
    """Generate a valid .per AI script for Astiages (P2) with difficulty scaling."""
    return f"""; {scenario_id} — Império Medo (Astíages) AI (.per)
; Separacao Trigger x .per (ADR-07): economia e ondas autonomas por dificuldade.

(defconst GOAL-RAIDS-ACTIVE 1)
(defconst SIGNAL-ZAGROS-BREACHED 1)

(defrule
    (true)
=>
    (set-strategic-number sn-percent-civilian-gatherers 65)
    (set-strategic-number sn-maximum-town-size 22)
    (set-goal GOAL-RAIDS-ACTIVE 0)
    (disable-self)
)

#load-if-defined DIFFICULTY-EASIEST
(defrule
    (game-time > 540)
=>
    (set-strategic-number sn-maximum-attack-group-size 8)
    (set-goal GOAL-RAIDS-ACTIVE 1)
    (disable-self)
)
#end-if

#load-if-defined DIFFICULTY-STANDARD
(defrule
    (game-time > 480)
=>
    (set-strategic-number sn-maximum-attack-group-size 12)
    (set-goal GOAL-RAIDS-ACTIVE 1)
    (disable-self)
)
#end-if

#load-if-defined DIFFICULTY-MODERATE
(defrule
    (game-time > 360)
=>
    (set-strategic-number sn-maximum-attack-group-size 16)
    (set-goal GOAL-RAIDS-ACTIVE 1)
    (disable-self)
)
#end-if

#load-if-defined DIFFICULTY-HARD
(defrule
    (game-time > 270)
=>
    (set-strategic-number sn-maximum-attack-group-size 22)
    (set-goal GOAL-RAIDS-ACTIVE 1)
    (disable-self)
)
#end-if

#load-if-defined DIFFICULTY-HARDEST
(defrule
    (game-time > 210)
=>
    (set-strategic-number sn-maximum-attack-group-size 28)
    (set-goal GOAL-RAIDS-ACTIVE 1)
    (disable-self)
)
#end-if

#load-if-defined DIFFICULTY-EXTREME
(defrule
    (game-time > 180)
=>
    (set-strategic-number sn-maximum-attack-group-size 32)
    (set-goal GOAL-RAIDS-ACTIVE 1)
    (disable-self)
)
#end-if

(defrule
    (event-detected trigger SIGNAL-ZAGROS-BREACHED)
=>
    (set-goal GOAL-RAIDS-ACTIVE 1)
    (attack-now)
    (disable-self)
)

(defrule
    (goal GOAL-RAIDS-ACTIVE 1)
    (military-population >= 10)
=>
    (attack-now)
)
"""
