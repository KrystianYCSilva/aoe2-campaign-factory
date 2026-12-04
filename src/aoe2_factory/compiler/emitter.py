"""Track A scenario emitter: compiles ScenarioIR + .npz in isolation and verifies gates."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

from aoe2_factory.compiler.ir import ScenarioIR, serialize_ir
from aoe2_factory.parser_isolation import run_isolated_audit, run_roundtrip_gate
from aoe2_factory.verifier import verify_scenario_audit


def compile_scenario(
    ir: ScenarioIR,
    npz_path: Path,
    output_path: Path,
    *,
    run_rt01: bool = True,
    timeout_sec: int = 180,
) -> dict[str, Any]:
    """Emit .aoe2scenario in a disposable subprocess, reopen in a fresh process, and verify."""
    ir_dict = serialize_ir(ir)
    with tempfile.NamedTemporaryFile(mode="w", suffix=".json", encoding="utf-8", delete=False) as tmp:
        json.dump(ir_dict, tmp)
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
                str(output_path),
            ],
            capture_output=True,
            text=True,
            timeout=timeout_sec,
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

    if proc.returncode != 0 or not payload.get("ok"):
        return {
            "ok": False,
            "error": payload.get("error") or proc.stderr.strip() or f"exit {proc.returncode}",
        }

    tagged_ids = payload.get("tagged_unit_ids", {})
    protected_ids = {int(tagged_ids[t]) for t in ir.protected_tags if t in tagged_ids}

    audit = run_isolated_audit(output_path, timeout_sec=timeout_sec)
    report = verify_scenario_audit(
        audit,
        build_mode=ir.build_mode,
        max_objects=ir.max_objects,
        protected_unit_ids=protected_ids,
    )
    rt01 = run_roundtrip_gate(output_path, timeout_sec=timeout_sec) if run_rt01 else {"rt01_pass": True, "skipped": True}

    return {
        "ok": True,
        "output_path": str(output_path),
        "tagged_unit_ids": tagged_ids,
        "total_units": payload.get("total_units"),
        "audit": audit,
        "report": report,
        "rt01": rt01,
    }
