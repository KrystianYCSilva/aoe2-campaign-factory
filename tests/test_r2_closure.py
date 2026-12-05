"""Regression tests closing Squad Round 2 (fixes re-review): each test pins one confirmed finding."""

from __future__ import annotations

import copy
import zlib
from pathlib import Path

import numpy as np
import pytest
import yaml

from aoe2_factory.compiler import build_ciro_01_ir, compile_scenario
from aoe2_factory.terrain import generate_base_map
from aoe2_factory.terrain.biome import load_biome_profile
from aoe2_factory.terrain.skeleton import resolve_pad_box, resolve_scale_policy
from aoe2_factory.verifier import GateStatus, verify_scenario_audit
from aoe2_factory.verifier.static_gates import _bfs_corner_rule, _pad_geom

from test_verifier_v03 import _make_v03_fixture

REPO_ROOT = Path(__file__).resolve().parent.parent
CIRO_01_SPEC_PATH = REPO_ROOT / "campaigns" / "ciro_ii" / "scenarios" / "ciro_01_anshan" / "map_spec.yaml"


def _verify(audit, npz, ms, cm, **kw):
    return verify_scenario_audit(audit, audit_scope="greenfield_strict", npz_path=npz, map_spec=ms, campaign_manifest=cm, **kw)


# --- L4-11: only "the protected unit's owner loses" counts as a terminal guard ---------------------

@pytest.mark.parametrize(
    "effects, expected",
    [
        ([{"name": "DECLARE_VICTORY", "source_player": 2}], GateStatus.PASS),
        ([{"name": "KILL_OBJECT", "source_player": 1}], GateStatus.VIOLACAO_DEMONSTRADA),
        ([{"name": "REMOVE_OBJECT", "source_player": 2}], GateStatus.VIOLACAO_DEMONSTRADA),
        ([{"name": "CHANGE_OWNERSHIP", "source_player": 1}], GateStatus.VIOLACAO_DEMONSTRADA),
        ([{"name": "DECLARE_VICTORY", "source_player": 1}], GateStatus.VIOLACAO_DEMONSTRADA),
    ],
)
def test_l4_11_terminal_effect_must_end_mission_against_owner(tmp_path: Path, effects, expected) -> None:
    audit, npz, ms, cm = _make_v03_fixture(tmp_path)
    audit["triggers"][1]["effects"] = effects  # TC Guard on reference_id 1 (owned by P1)
    rep = _verify(audit, npz, ms, cm, protected_unit_ids={1})
    assert rep.gate_map()["L4-11"].status == expected


def test_l4_11_activation_chain_requires_unconditional_terminal_trigger(tmp_path: Path) -> None:
    audit, npz, ms, cm = _make_v03_fixture(tmp_path)
    audit["triggers"][1]["effects"] = [{"name": "ACTIVATE_TRIGGER", "trigger_id": 9}]
    defeat = {
        "idx": 9, "trigger_id": 9, "name": "Defeat", "enabled": False, "looping": False,
        "conditions": [],
        "effects": [{"name": "DECLARE_VICTORY", "source_player": 2}],
    }
    audit["triggers"].append(defeat)
    assert _verify(audit, npz, ms, cm, protected_unit_ids={1}).gate_map()["L4-11"].status == GateStatus.PASS

    (tmp_path / "b").mkdir()
    audit2, npz2, ms2, cm2 = _make_v03_fixture(tmp_path / "b")
    audit2["triggers"][1]["effects"] = [{"name": "ACTIVATE_TRIGGER", "trigger_id": 9}]
    gated = copy.deepcopy(defeat)
    gated["conditions"] = [{"name": "OWN_OBJECTS", "quantity": 999}]  # may never hold
    audit2["triggers"].append(gated)
    assert _verify(audit2, npz2, ms2, cm2, protected_unit_ids={1}).gate_map()["L4-11"].status == GateStatus.VIOLACAO_DEMONSTRADA


# --- L3-H3: "reach the exterior" means any exterior tile; no exterior at all is a violation --------

def test_bfs_any_target_vs_all_targets() -> None:
    grid = np.ones((5, 5), dtype=bool)
    grid[:, 3] = False  # wall: column 4 unreachable from column 0
    targets = {(1, 1), (4, 4)}
    assert _bfs_corner_rule(grid, [(0, 0)], targets)[0] is False
    assert _bfs_corner_rule(grid, [(0, 0)], targets, any_target=True)[0] is True


def test_l3_h3_fortified_exterior_without_walkable_tile_is_violation(tmp_path: Path) -> None:
    audit, npz, ms, cm = _make_v03_fixture(tmp_path)
    ms["pads"][1]["fortified"] = True  # pad_p2 (P2) becomes a fortified objective
    with np.load(npz, allow_pickle=False) as d:
        terr, elev, lay = d["terrain_id"].copy(), d["elevation"].copy(), d["layer"].copy()
    # Flood pad_p2's exterior ring (box +- 2, as the gate resolves it) with impassable water
    h, w = terr.shape
    _, _, x0, x1, y0, y1 = _pad_geom(ms["pads"][1], w, h, ms)
    ex0, ex1, ey0, ey1 = max(0, x0 - 2), min(w - 1, x1 + 2), max(0, y0 - 2), min(h - 1, y1 + 2)
    terr[ey0, ex0 : ex1 + 1] = 1
    terr[ey1, ex0 : ex1 + 1] = 1
    terr[ey0 : ey1 + 1, ex0] = 1
    terr[ey0 : ey1 + 1, ex1] = 1
    np.savez_compressed(npz, terrain_id=terr, elevation=elev, layer=lay)
    rep = _verify(audit, npz, ms, cm)
    kinds = {loc.get("kind") for loc in rep.gate_map()["L3-H3"].locations}
    assert "fortified_exterior_no_walkable_tile" in kinds


def test_l3_h3_shallow_ford_inside_corridor_is_walkable(tmp_path: Path) -> None:
    audit, npz, ms, cm = _make_v03_fixture(tmp_path)
    with np.load(npz, allow_pickle=False) as d:
        terr, elev, lay = d["terrain_id"].copy(), d["elevation"].copy(), d["layer"].copy()
    terr[:, 20] = 4  # SHALLOWS column crossing corr_p1_p3: a ford, walkable
    elev[:, 19:22] = 0
    np.savez_compressed(npz, terrain_id=terr, elevation=elev, layer=lay)
    assert _verify(audit, npz, ms, cm).gate_map()["L3-H3"].status == GateStatus.PASS


# --- L4-MANIFEST_PARITY: map size contract and .per wave size ------------------------------------

def test_parity_map_size_contract(tmp_path: Path) -> None:
    audit, npz, ms, cm = _make_v03_fixture(tmp_path)
    reasons = lambda rep: {i.get("reason") for i in rep.gate_map()["L4-MANIFEST_PARITY"].locations}  # noqa: E731

    assert "map_size_build_mismatch" in reasons(_verify(audit, npz, ms, cm, expected_map_size=[44, 44]))

    cm["scenarios"][0]["map_size"] = 240
    assert "map_size_not_declared" in reasons(_verify(audit, npz, ms, cm))
    cm["scenarios"][0]["allowed_map_sizes"] = [40, 240]
    assert "map_size_not_declared" not in reasons(_verify(audit, npz, ms, cm))

    audit480 = copy.deepcopy(audit)
    audit480["map_size"] = [480, 480]
    cm["scenarios"][0]["allowed_map_sizes"] = [480]
    assert "missing_scale_480_justification" in reasons(_verify(audit480, npz, ms, cm))


def test_parity_per_wave_size_and_pop_cap_consumption(tmp_path: Path) -> None:
    audit, npz, ms, cm = _make_v03_fixture(tmp_path)
    per = audit["player_ai_files"][1]
    audit["player_ai_files"][1] = per.replace("sn-maximum-attack-group-size", "sn-minimum-attack-group-size").replace(
        "(population < AI-POP-CAP)", "(population < 200)"
    )
    reasons = {i.get("reason") for i in _verify(audit, npz, ms, cm).gate_map()["L4-MANIFEST_PARITY"].locations}
    assert {"per_wave_size_mismatch", "per_ai_pop_cap_not_consumed"} <= reasons


# --- A1/A8: generator and verifier share the profile; geometry pinned by independent values -------

EXPECTED_BOXES = {
    # (profile, size): {pad: (cx, cy, w, h)} derived by hand from scale_policy (city_pad / pad clamps)
    ("montanha_passo", 144): {"anshan": (26, 117, 14, 12), "ecbatana": (117, 26, 14, 12), "harpago": (44, 32, 14, 12)},
    ("montanha_passo", 240): {"anshan": (44, 196, 22, 18), "ecbatana": (196, 44, 22, 18), "harpago": (74, 54, 18, 16)},
    ("montanha_passo", 480): {"anshan": (88, 393, 28, 24), "ecbatana": (393, 88, 28, 24), "harpago": (148, 108, 28, 24)},
    ("cerco_urbano", 480): {"anshan": (88, 393, 30, 26), "ecbatana": (393, 88, 30, 26), "harpago": (148, 108, 30, 26)},
}


@pytest.mark.parametrize("profile_id, size", sorted(EXPECTED_BOXES))
def test_pad_geometry_fixed_values_and_verifier_parity(profile_id: str, size: int) -> None:
    spec = yaml.safe_load(CIRO_01_SPEC_PATH.read_text(encoding="utf-8"))
    profile = load_biome_profile(profile_id)
    policy = resolve_scale_policy(spec, size, profile)
    for pad in spec["pads"]:
        if pad["pad_id"] not in EXPECTED_BOXES[(profile_id, size)]:
            continue
        cx, cy, pw, ph = resolve_pad_box(pad, size, size, policy)
        assert (cx, cy, pw, ph) == EXPECTED_BOXES[(profile_id, size)][pad["pad_id"]]
        vcx, vcy, x0, x1, y0, y1 = _pad_geom(pad, size, size, spec, profile)
        assert (vcx, vcy, x1 - x0 + 1, y1 - y0 + 1) == (cx, cy, pw, ph)


# --- ADR-11 emitter: determinism, embedded file name, canonical manifest only when promoted -------

def _scenario_body(path: Path) -> bytes:
    raw = path.read_bytes()
    for off in range(8, 400):
        try:
            d = zlib.decompressobj(-15)
            body = d.decompress(raw[off:]) + d.flush()
        except zlib.error:
            continue
        if d.eof and len(body) > 10000:
            return body
    raise AssertionError("scenario body not found")


def test_emitter_deterministic_bytes_embedded_name_and_manifest_on_promotion_only(tmp_path: Path) -> None:
    base = generate_base_map(
        scenario_id="ciro_01_anshan", width=144, height=144, biome_profile="montanha_passo",
        out_dir=tmp_path / "base", base_seed=559, map_spec=CIRO_01_SPEC_PATH, max_total_objects=11000,
    )
    out_a = tmp_path / "a" / "ciro_01_anshan_debug.aoe2scenario"
    out_b = tmp_path / "b" / "ciro_01_anshan_debug.aoe2scenario"
    res_a = compile_scenario(build_ciro_01_ir(base, build_mode="debug"), base["npz_path"], out_a, run_rt01=False)
    res_b = compile_scenario(build_ciro_01_ir(base, build_mode="debug"), base["npz_path"], out_b, run_rt01=False)
    assert res_a["promoted"] and res_b["promoted"]
    assert res_a["artifact_hash"] == res_b["artifact_hash"]
    assert res_a["input_hash"] == res_b["input_hash"]
    body = _scenario_body(out_a)
    assert out_a.name.encode() in body and b".staging_" not in body
    assert not any(p.name.startswith(".staging_") for p in out_a.parent.iterdir())

    # Release without RT-01 is never promoted: neither the binary nor any canonical manifest appears
    explicit_manifest = tmp_path / "rel" / "explicit_manifest.json"
    out_rel = tmp_path / "rel" / "ciro_01_anshan_release.aoe2scenario"
    res_rel = compile_scenario(
        build_ciro_01_ir(base, build_mode="release"), base["npz_path"], out_rel,
        run_rt01=False, manifest_output_path=explicit_manifest,
    )
    assert res_rel["promoted"] is False
    assert not out_rel.exists()
    assert not explicit_manifest.exists()
    assert not (out_rel.parent / "build_manifest.json").exists()
    assert Path(res_rel["candidate_manifest_path"]).is_file()


def test_l3_h3_detects_unanchored_ridge_gap_with_exact_geometry(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Negative control for the anchoring fix: without it the 240 ridge stops short of zagros_to_ecbatana
    and the exact-geometry verifier must report the walk-around gap."""
    import aoe2_factory.terrain.skeleton as skeleton_mod

    monkeypatch.setattr(skeleton_mod, "_anchor_barrier_endpoints", lambda pts, *a, **k: list(pts))
    base = generate_base_map(
        scenario_id="ciro_01_anshan", width=240, height=240, biome_profile="montanha_passo",
        out_dir=tmp_path / "base", base_seed=559, map_spec=CIRO_01_SPEC_PATH, max_total_objects=11000,
    )
    res = compile_scenario(
        build_ciro_01_ir(base, build_mode="debug"), base["npz_path"], tmp_path / "o" / "x.aoe2scenario", run_rt01=False
    )
    report = res["report"]
    assert report.l3_metrics["geometry_source"] == "skeleton_exact"
    kinds = {loc.get("kind") for loc in report.gate_map()["L3-H3"].locations}
    assert "barrier_unsealed_leak" in kinds
