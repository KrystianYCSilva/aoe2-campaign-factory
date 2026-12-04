"""Public subprocess-isolated API for AoE2ScenarioParser audit, RT-01 round-trip, and Patch Canary."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any


def _invoke_worker(op: str, payload: dict[str, Any], timeout_sec: int = 120) -> dict[str, Any]:
    proc = subprocess.run(
        [sys.executable, "-m", "aoe2_factory.parser_isolation.worker", op, json.dumps(payload)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=timeout_sec,
        check=False,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"Worker '{op}' failed (rc={proc.returncode}): {proc.stderr.strip()}")
    return json.loads(proc.stdout)


def run_isolated_audit(path: Path, timeout_sec: int = 120) -> dict[str, Any]:
    """Read and audit a .aoe2scenario file inside a fresh disposable subprocess."""
    return _invoke_worker("audit", {"path": str(path)}, timeout_sec=timeout_sec)


def run_roundtrip_gate(path: Path, timeout_sec: int = 120) -> dict[str, Any]:
    """Execute Gate RT-01: audit source -> write unchanged copy -> reopen in fresh process -> semantic diff."""
    before = run_isolated_audit(path, timeout_sec=timeout_sec)
    with tempfile.TemporaryDirectory() as tmpdir:
        staged = Path(tmpdir) / path.name
        _invoke_worker("roundtrip", {"src": str(path), "dst": str(staged)}, timeout_sec=timeout_sec)
        after = run_isolated_audit(staged, timeout_sec=timeout_sec)

    compare_keys = (
        "scenario_version",
        "trigger_version",
        "map_size",
        "elevation_dist",
        "terrain_counts",
        "layer_coverage_pct",
        "players",
        "units",
        "triggers",
        "variables",
        "messages",
        "xs_script",
    )
    diffs: list[str] = []
    for key in compare_keys:
        if before.get(key) != after.get(key):
            diffs.append(key)

    return {
        "rt01_pass": len(diffs) == 0,
        "diffs": diffs,
        "scenario_version": before.get("scenario_version"),
        "trigger_version": before.get("trigger_version"),
    }


def run_patch_canary(snapshot_path: Path | None = None, timeout_sec: int = 120) -> dict[str, Any]:
    """Run Patch Canary in an isolated subprocess and optionally compare against a saved enum snapshot."""
    current = _invoke_worker("canary", {}, timeout_sec=timeout_sec)
    if snapshot_path is None:
        return {"canary_pass": True, "drifts": [], "snapshot": current}

    expected = json.loads(snapshot_path.read_text(encoding="utf-8"))
    drifts: list[str] = []
    if current.get("default_scenario_version") != expected.get("default_scenario_version"):
        drifts.append("default_scenario_version")
    if current.get("enums") != expected.get("enums"):
        drifts.append("enums")
    return {"canary_pass": len(drifts) == 0, "drifts": drifts, "snapshot": current}
