"""Track A scenario emitter (ADR-11): staging compilation, isolated audit, RT-01, and atomic promotion."""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import tempfile
import uuid
from pathlib import Path
from typing import Any

import yaml

from aoe2_factory.compiler.ir import ScenarioIR, serialize_ir, validate_ir
from aoe2_factory.parser_isolation import run_isolated_audit, run_roundtrip_gate
from aoe2_factory.verifier import verify_scenario_audit


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _discard_candidate(candidate_path: Path) -> None:
    """Remove a staging candidate and its private staging directory."""
    candidate_path.unlink(missing_ok=True)
    try:
        candidate_path.parent.rmdir()
    except OSError:
        pass


def _load_yaml_or_json(path: Path) -> dict[str, Any]:
    text = path.read_text(encoding="utf-8")
    if path.suffix.lower() == ".json":
        return json.loads(text)
    return yaml.safe_load(text)


def _compute_input_hash(
    ir_dict: dict[str, Any],
    npz_path: Path,
    map_spec: dict[str, Any] | None,
    campaign_manifest: dict[str, Any] | None,
) -> str:
    digest = hashlib.sha256()
    portable_ir = {k: v for k, v in ir_dict.items() if not str(k).endswith("_path")}
    canonical = json.dumps(
        {
            "ir": portable_ir,
            "map_spec": map_spec,
            "campaign_manifest": campaign_manifest,
        },
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    ).encode("utf-8")
    digest.update(canonical)
    digest.update(b"\x00")
    with npz_path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def compile_scenario(
    ir: ScenarioIR,
    npz_path: Path,
    output_path: Path,
    *,
    run_rt01: bool = True,
    timeout_sec: int = 240,
    audit_scope: str = "greenfield_strict",
    map_spec: dict[str, Any] | None = None,
    campaign_manifest: dict[str, Any] | None = None,
    manifest_output_path: Path | None = None,
) -> dict[str, Any]:
    """Emit .aoe2scenario to staging candidate, verify in isolation, and atomically promote."""
    validate_ir(ir)
    if ir.build_mode == "release" and audit_scope != "greenfield_strict":
        return {
            "ok": False,
            "promoted": False,
            "release_eligible": False,
            "error": f"Release promotion requires audit_scope='greenfield_strict', got {audit_scope!r}",
        }

    npz_path = Path(npz_path)
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    resolved_map_spec = map_spec if map_spec is not None else ir.map_spec
    if resolved_map_spec is None and ir.map_spec_path:
        ms_p = Path(ir.map_spec_path)
        if ms_p.is_file():
            resolved_map_spec = _load_yaml_or_json(ms_p)

    resolved_campaign_manifest = (
        campaign_manifest if campaign_manifest is not None else ir.campaign_manifest
    )
    if resolved_campaign_manifest is None and ir.campaign_manifest_path:
        cm_p = Path(ir.campaign_manifest_path)
        if cm_p.is_file():
            resolved_campaign_manifest = _load_yaml_or_json(cm_p)

    ir_dict = serialize_ir(ir)
    input_hash = _compute_input_hash(
        ir_dict,
        npz_path,
        resolved_map_spec,
        resolved_campaign_manifest,
    )
    effective_timeout = max(int(timeout_sec), 240, 360 if ir.width >= 480 else 240)

    # The parser stores Path(filename).name inside the scenario, so the candidate keeps the final file name
    # in a unique staging directory: deterministic bytes and the right in-game file name.
    candidate_dir = output_path.parent / f".staging_{output_path.stem}_{os.getpid()}_{uuid.uuid4().hex[:8]}"
    candidate_dir.mkdir(parents=True, exist_ok=False)
    candidate_path = candidate_dir / output_path.name

    with tempfile.NamedTemporaryFile(mode="w", suffix=".json", encoding="utf-8", delete=False) as tmp:
        json.dump(ir_dict, tmp, ensure_ascii=False)
        ir_file = Path(tmp.name)

    try:
        proc = subprocess.run(
            [
                sys.executable,
                "-W",
                "ignore::SyntaxWarning",
                "-m",
                "aoe2_factory.compiler.worker",
                "--npz",
                str(npz_path),
                "--ir",
                str(ir_file),
                "--output",
                str(candidate_path),
            ],
            capture_output=True,
            text=True,
            encoding="utf-8",
            env={**os.environ, "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8"},  # child must emit the UTF-8 we decode
            timeout=effective_timeout,
            check=False,
        )
    finally:
        ir_file.unlink(missing_ok=True)

    payload: dict[str, Any] = {}
    if proc.stdout.strip():
        try:
            payload = json.loads(proc.stdout.strip().splitlines()[-1])
        except json.JSONDecodeError:
            payload = {"ok": False, "raw_stdout": proc.stdout}

    if proc.returncode != 0 or not payload.get("ok") or not candidate_path.is_file():
        _discard_candidate(candidate_path)
        return {
            "ok": False,
            "promoted": False,
            "release_eligible": False,
            "input_hash": input_hash,
            "error": payload.get("error") or proc.stderr.strip() or f"exit {proc.returncode}",
        }

    tagged_ids = payload.get("tagged_unit_ids", {})
    missing_protected = [t for t in ir.protected_tags if t not in tagged_ids]
    if missing_protected:
        _discard_candidate(candidate_path)
        return {
            "ok": False,
            "promoted": False,
            "release_eligible": False,
            "input_hash": input_hash,
            "error": f"Protected tags missing from emitted scenario: {missing_protected}",
        }
    protected_ids = {int(tagged_ids[t]) for t in ir.protected_tags}

    promotion_error: str | None = None
    try:
        with tempfile.TemporaryDirectory() as tmpdir:
            reopened_npz_path = Path(tmpdir) / f"{ir.scenario_id}_reopened.npz"
            audit = run_isolated_audit(
                candidate_path,
                timeout_sec=effective_timeout,
                export_npz_path=reopened_npz_path,
            )
            report = verify_scenario_audit(
                audit,
                build_mode=ir.build_mode,
                audit_scope=audit_scope,
                max_objects=ir.max_objects,
                protected_unit_ids=protected_ids,
                npz_path=reopened_npz_path,
                map_spec=resolved_map_spec,
                campaign_manifest=resolved_campaign_manifest,
                allow_unassigned_starting_age=ir.allow_unassigned_starting_age,
                seed_bundle=dict(ir.seeds) if ir.seeds else None,
                expected_map_size=[int(ir.width), int(ir.height)],
            )

        if run_rt01:
            rt01 = run_roundtrip_gate(
                candidate_path,
                timeout_sec=effective_timeout,
                before_audit=audit,
            )
        else:
            rt01 = {
                "rt01_pass": None,
                "skipped": True,
                "status": "COBERTURA_INDISPONIVEL",
            }

        artifact_hash = _sha256_file(candidate_path)
        gates_ok = report.is_release_eligible()
        release_eligible = (
            (ir.build_mode == "release")
            and (audit_scope == "greenfield_strict")
            and gates_ok
            and (rt01.get("rt01_pass") is True)
        )

        promoted = False
        should_promote = release_eligible if ir.build_mode == "release" else (gates_ok and (rt01.get("rt01_pass") is not False))
    except BaseException:
        _discard_candidate(candidate_path)
        raise

    failed_hard_gates = [
        {
            "gate_id": f.gate_id,
            "status": f.status.value,
            "message": f.message,
        }
        for f in report.failed_hard_gates()
    ]
    l3_metrics = dict(report.l3_metrics)

    def _manifest(promoted_flag: bool, error: str | None) -> dict[str, Any]:
        data: dict[str, Any] = {
            "schema_version": "0.3",
            "scenario_id": ir.scenario_id,
            "build_mode": ir.build_mode,
            "audit_scope": audit_scope,
            "map_size": [int(ir.width), int(ir.height)],
            "input_hash": input_hash,
            "artifact_hash": artifact_hash,
            "build_hash": artifact_hash,
            "seed_bundle": dict(ir.seeds),
            "release_eligible": release_eligible,
            "promoted": promoted_flag,
            "rt01_pass": rt01.get("rt01_pass"),
            "l3_metrics": l3_metrics,
            "failed_hard_gates": failed_hard_gates,
            "output_path": output_path.name,
        }
        if error:
            data["promotion_error"] = error
        return data

    def _write_atomic(path: Path, data: dict[str, Any]) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.parent / f".tmp_man_{uuid.uuid4().hex[:8]}.json"
        tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
        os.replace(tmp, path)

    # The canonical manifest describes the published binary only: it is written for a promotion, never
    # for a rejected candidate (explicit manifest_output_path included). It is staged next to its target
    # before the binary swap so publication is two consecutive same-directory renames; its artifact_hash
    # lets readers detect a binary/manifest mismatch if the second rename were ever interrupted.
    canonical_manifest_path: Path | None = None
    if should_promote:
        canonical_manifest_path = Path(manifest_output_path) if manifest_output_path is not None else (
            output_path.parent / "build_manifest.json" if ir.build_mode == "release" else None
        )
    staged_manifest: Path | None = None
    try:
        if canonical_manifest_path is not None:
            canonical_manifest_path.parent.mkdir(parents=True, exist_ok=True)
            staged_manifest = canonical_manifest_path.parent / f".tmp_man_{uuid.uuid4().hex[:8]}.json"
            staged_manifest.write_text(json.dumps(_manifest(True, None), indent=2, ensure_ascii=False), encoding="utf-8")
        if should_promote:
            try:
                os.replace(candidate_path, output_path)
                promoted = True
            except PermissionError as exc:
                promotion_error = f"os.replace failed: {exc}"
        if promoted and staged_manifest is not None and canonical_manifest_path is not None:
            os.replace(staged_manifest, canonical_manifest_path)
            staged_manifest = None
    finally:
        if staged_manifest is not None:
            staged_manifest.unlink(missing_ok=True)
        _discard_candidate(candidate_path)

    build_manifest = _manifest(promoted, promotion_error)
    candidate_manifest_path = output_path.parent / f"build_manifest.{ir.build_mode}.{artifact_hash[:12]}.json"
    _write_atomic(candidate_manifest_path, build_manifest)
    manifest_path = canonical_manifest_path if promoted else None

    return {
        "ok": promotion_error is None,
        "output_path": str(output_path),
        "promoted": promoted,
        "release_eligible": release_eligible,
        "input_hash": input_hash,
        "artifact_hash": artifact_hash,
        "build_hash": artifact_hash,
        "manifest_path": str(manifest_path or candidate_manifest_path),
        "candidate_manifest_path": str(candidate_manifest_path),
        "build_manifest": build_manifest,
        "tagged_unit_ids": tagged_ids,
        "total_units": payload.get("total_units"),
        "audit": audit,
        "report": report,
        "rt01": rt01,
    }
