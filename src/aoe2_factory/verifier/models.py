"""Tripartite gate models for AoE2 DE Campaign Factory verification."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any


class GateStatus(str, Enum):
    PASS = "PASS"
    VIOLACAO_DEMONSTRADA = "VIOLACAO_DEMONSTRADA"
    SUSPEITA = "SUSPEITA"
    COBERTURA_INDISPONIVEL = "COBERTURA_INDISPONIVEL"


class GateSeverity(str, Enum):
    HARD = "HARD"
    SOFT = "SOFT"


@dataclass(frozen=True)
class GateFinding:
    gate_id: str
    severity: GateSeverity
    status: GateStatus
    message: str
    locations: list[Any] = field(default_factory=list)


@dataclass
class VerificationReport:
    source: str
    build_mode: str
    findings: list[GateFinding] = field(default_factory=list)
    l3_metrics: dict[str, Any] = field(default_factory=dict)

    def is_release_eligible(self) -> bool:
        """Any HARD gate with VIOLACAO_DEMONSTRADA or COBERTURA_INDISPONIVEL blocks release."""
        blocking = {GateStatus.VIOLACAO_DEMONSTRADA, GateStatus.COBERTURA_INDISPONIVEL}
        return not any(
            f.severity == GateSeverity.HARD and f.status in blocking
            for f in self.findings
        )

    def failed_hard_gates(self) -> list[GateFinding]:
        blocking = {GateStatus.VIOLACAO_DEMONSTRADA, GateStatus.COBERTURA_INDISPONIVEL}
        return [
            f for f in self.findings
            if f.severity == GateSeverity.HARD and f.status in blocking
        ]

    def gate_map(self) -> dict[str, GateFinding]:
        return {f.gate_id: f for f in self.findings}
