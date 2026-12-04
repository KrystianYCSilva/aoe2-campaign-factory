"""Transactional scenario patcher with RT-01 gate, spatial mask, identity check, and debt diff."""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

import jsonschema

from aoe2_factory.parser_isolation import run_isolated_audit, run_roundtrip_gate
from aoe2_factory.repair.mask import build_contractual_mask
from aoe2_factory.verifier import GateStatus, VerificationReport, verify_scenario_audit


def _repo_root() -> Path:
    return Path(__file__).resolve().parents[3]


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _failed_gate_ids(report: VerificationReport) -> set[str]:
    return {f.gate_id for f in report.findings if f.status == GateStatus.VIOLACAO_DEMONSTRADA}


def _enrich_mask_operations(patch_spec: dict[str, Any], mask: dict[str, Any]) -> dict[str, Any]:
    enriched = json.loads(json.dumps(patch_spec))
    coords = sorted([x, y] for x, y in mask["protected"])
    for op in enriched.get("operations", []):
        if op.get("kind") == "polish_layer_outside_mask":
            op.setdefault("target", {})["protected_coords"] = coords
    return enriched


def apply_repair_patch(
    input_path: Path,
    output_path: Path,
    patch_spec: dict[str, Any],
    *,
    enforce_rt01: bool = True,
    timeout_sec: int = 120,
    build_mode: str = "release",
) -> dict[str, Any]:
    """Validate, gate, patch in a disposable subprocess, and diff verification reports."""
    schema_path = _repo_root() / "schemas" / "repair_patch_spec.schema.json"
    schema = json.loads(schema_path.read_text(encoding="utf-8"))
    jsonschema.validate(instance=patch_spec, schema=schema)

    actual_sha = _sha256_file(input_path)
    if actual_sha.lower() != patch_spec["base_sha256"].lower():
        return {
            "status": "rejected_hash_mismatch",
            "expected_sha256": patch_spec["base_sha256"],
            "actual_sha256": actual_sha,
        }

    before_audit = run_isolated_audit(input_path, timeout_sec=timeout_sec)
    before_report = verify_scenario_audit(before_audit, build_mode=build_mode)

    rt01 = run_roundtrip_gate(input_path, timeout_sec=timeout_sec) if enforce_rt01 else {"rt01_pass": True, "skipped": True}
    if enforce_rt01 and not rt01.get("rt01_pass", False):
        return {
            "status": "blocked_rt01",
            "rt01_gate": rt01,
            "before_report": before_report,
            "preexisting_failures": sorted(_failed_gate_ids(before_report)),
        }

    mask = build_contractual_mask(before_audit)
    enriched_patch = _enrich_mask_operations(patch_spec, mask)

    with tempfile.NamedTemporaryFile(mode="w", suffix=".json", encoding="utf-8", delete=False) as tmp:
        json.dump(enriched_patch, tmp)
        patch_file = Path(tmp.name)

    try:
        proc = subprocess.run(
            [
                sys.executable,
                "-W",
                "ignore::SyntaxWarning",
                "-m",
                "aoe2_factory.repair.worker",
                "--input",
                str(input_path),
                "--output",
                str(output_path),
                "--patch",
                str(patch_file),
            ],
            capture_output=True,
            text=True,
            timeout=timeout_sec,
            check=False,
        )
    finally:
        patch_file.unlink(missing_ok=True)

    worker_payload: dict[str, Any] = {}
    if proc.stdout.strip():
        try:
            worker_payload = json.loads(proc.stdout.strip().splitlines()[-1])
        except json.JSONDecodeError:
            worker_payload = {"ok": False, "raw_stdout": proc.stdout}

    if proc.returncode != 0 or not worker_payload.get("ok"):
        return {
            "status": "rejected_worker_error",
            "rt01_gate": rt01,
            "error": worker_payload.get("error") or proc.stderr.strip() or f"exit {proc.returncode}",
            "before_report": before_report,
        }

    after_audit = run_isolated_audit(output_path, timeout_sec=timeout_sec)
    after_report = verify_scenario_audit(after_audit, build_mode=build_mode)

    before_ids = before_audit.get("units", {}).get("reference_ids_sorted", [])
    after_ids = after_audit.get("units", {}).get("reference_ids_sorted", [])
    identity_preserved = before_ids == after_ids

    before_failed = _failed_gate_ids(before_report)
    after_failed = _failed_gate_ids(after_report)

    introduced = sorted(after_failed - before_failed)
    fixed = sorted(before_failed - after_failed)
    preexisting = sorted(before_failed & after_failed)

    status = "applied" if (identity_preserved and not introduced) else "failed_invariant"
    return {
        "status": status,
        "output_path": str(output_path),
        "rt01_gate": rt01,
        "mask_counts": mask["counts"],
        "applied_ops": worker_payload.get("applied_ops", []),
        "identity_preserved": identity_preserved,
        "preexisting_failures": preexisting,
        "fixed_gates": fixed,
        "introduced_regressions": introduced,
        "before_report": before_report,
        "after_report": after_report,
    }
