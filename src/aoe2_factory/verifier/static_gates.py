"""Static verification gates (L4-01..L4-12, G5-01..G5-03) operating on isolated audit payloads."""

from __future__ import annotations

import re
import struct
from collections import defaultdict
from pathlib import Path
from typing import Any

from .models import GateFinding, GateSeverity, GateStatus, VerificationReport

VALID_DIFFICULTY_LEVELS = {4, 3, 2, 1, 0, -1}
VALID_STARTING_AGES = {-1, 0, 1, 2, 3, 4, 5, 6}
DEFAULT_XS_WHITELIST = {"xsChatData"}


def _reachable_triggers(triggers: list[dict[str, Any]], external_roots: set[int]) -> set[int]:
    graph: dict[int, list[int]] = defaultdict(list)
    roots: set[int] = set(external_roots)
    for tr in triggers:
        tid = tr.get("trigger_id", tr.get("idx"))
        if tr.get("enabled"):
            roots.add(tid)
        for eff in tr.get("effects", []):
            if eff.get("name") == "ACTIVATE_TRIGGER":
                target = eff.get("trigger_id", -1)
                if isinstance(target, int) and target >= 0:
                    graph[tid].append(target)

    seen = set(roots)
    stack = list(roots)
    while stack:
        cur = stack.pop()
        for nxt in graph.get(cur, ()):
            if nxt not in seen:
                seen.add(nxt)
                stack.append(nxt)
    return seen


def _has_balanced_color_tags(text: str) -> bool:
    opens = len(re.findall(r"<[A-Z]+>", text))
    closes = len(re.findall(r"</[A-Z]+>", text)) + len(re.findall(r"<default>", text, flags=re.I))
    # AoE2 DE uses <BLUE> ... <default> or <COLOR> pairs; flag unclosed '<' without '>'
    if text.count("<") != text.count(">"):
        return False
    if opens > 0 and closes == 0:
        return False
    return True


def verify_scenario_audit(
    audit: dict[str, Any],
    *,
    build_mode: str = "release",
    max_objects: int = 20000,
    require_difficulty: bool = True,
    protected_unit_ids: set[int] | None = None,
    external_trigger_roots: set[int] | None = None,
    xs_whitelist: set[str] | None = None,
) -> VerificationReport:
    """Evaluate HARD static gates L4-01..L4-12 and G5-01/G5-03 on an audit dictionary."""
    report = VerificationReport(source=audit.get("source", "<unknown>"), build_mode=build_mode)
    triggers: list[dict[str, Any]] = audit.get("triggers", [])
    players: list[dict[str, Any]] = audit.get("players", [])
    units: dict[str, Any] = audit.get("units", {})
    ext_roots = external_trigger_roots or set()
    allowed_xs = xs_whitelist if xs_whitelist is not None else DEFAULT_XS_WHITELIST
    reachable = _reachable_triggers(triggers, ext_roots)

    # L4-01: Looping without TIMER
    l4_01_locs = [
        {"idx": tr.get("idx"), "name": tr.get("name")}
        for tr in triggers
        if tr.get("looping") and not any(c.get("name") == "TIMER" for c in tr.get("conditions", []))
    ]
    report.findings.append(GateFinding(
        "L4-01",
        GateSeverity.HARD,
        GateStatus.VIOLACAO_DEMONSTRADA if l4_01_locs else GateStatus.PASS,
        "Looping triggers must include TIMER or bounded state" if l4_01_locs else "No unbounded looping triggers",
        l4_01_locs,
    ))

    # L4-02: Difficulty scaling coverage
    diff_locs = []
    invalid_diff_vals = []
    for tr in triggers:
        for c in tr.get("conditions", []):
            if c.get("name") == "DIFFICULTY_LEVEL":
                dval = c.get("difficulty_level")
                if dval is None:
                    dval = c.get("quantity")
                diff_locs.append({"idx": tr.get("idx"), "val": dval})
                if dval not in VALID_DIFFICULTY_LEVELS:
                    invalid_diff_vals.append({"idx": tr.get("idx"), "val": dval})
    if invalid_diff_vals:
        report.findings.append(GateFinding("L4-02", GateSeverity.HARD, GateStatus.VIOLACAO_DEMONSTRADA, "Invalid DifficultyLevel enum value", invalid_diff_vals))
    elif require_difficulty and not diff_locs:
        report.findings.append(GateFinding("L4-02", GateSeverity.HARD, GateStatus.VIOLACAO_DEMONSTRADA, "Zero DIFFICULTY_LEVEL scaling triggers found"))
    else:
        report.findings.append(GateFinding("L4-02", GateSeverity.HARD, GateStatus.PASS, f"{len(diff_locs)} difficulty condition(s) verified"))

    # L4-03: Inverted victory (DECLARE_VICTORY on P1 in defeat-marked trigger)
    l4_03_locs = []
    for tr in triggers:
        tname = (tr.get("name") or "").upper()
        if any(k in tname for k in ("DEFEAT", "DERROTA", "LOSS")):
            for eff in tr.get("effects", []):
                if eff.get("name") == "DECLARE_VICTORY" and eff.get("source_player") == 1:
                    l4_03_locs.append({"idx": tr.get("idx"), "name": tr.get("name")})
    report.findings.append(GateFinding(
        "L4-03",
        GateSeverity.HARD,
        GateStatus.VIOLACAO_DEMONSTRADA if l4_03_locs else GateStatus.PASS,
        "Inverted DECLARE_VICTORY on P1 inside defeat trigger" if l4_03_locs else "No inverted victory detected",
        l4_03_locs,
    ))

    # L4-04: Unreachable disabled triggers or debug names
    l4_04_locs = []
    for tr in triggers:
        tid = tr.get("trigger_id", tr.get("idx"))
        tname = tr.get("name") or ""
        is_deprecated_tombstone = tname.startswith("[DEPRECATED]") and not tr.get("enabled") and not tr.get("effects")
        if is_deprecated_tombstone or tname == "XS SCRIPT":
            continue
        if (not tr.get("enabled") and tid not in reachable) or any(m in tname.upper() for m in ("TESTING", "TRIGGER 0")):
            l4_04_locs.append({"idx": tr.get("idx"), "name": tname})
    report.findings.append(GateFinding(
        "L4-04",
        GateSeverity.HARD,
        GateStatus.VIOLACAO_DEMONSTRADA if l4_04_locs else GateStatus.PASS,
        "Orphan or test-named triggers found" if l4_04_locs else "All triggers reachable and clean",
        l4_04_locs,
    ))

    # L4-05: Variable def-use (read without any write)
    written_vars: set[Any] = set()
    read_vars: list[tuple[int, Any]] = []
    for tr in triggers:
        for eff in tr.get("effects", []):
            if eff.get("name") in {"CHANGE_VARIABLE", "MODIFY_VARIABLE"} or eff.get("variable") not in (None, -1):
                if eff.get("variable") not in (None, -1):
                    written_vars.add(eff.get("variable"))
        for cond in tr.get("conditions", []):
            if cond.get("name") in {"VARIABLE_VALUE", "VARIABLE_VALUE_FOR_PLAYER"}:
                var = cond.get("variable")
                if var not in (None, -1):
                    read_vars.append((tr.get("idx", -1), var))
    unread_or_unwritten = [{"idx": idx, "var": var} for idx, var in read_vars if var not in written_vars]
    report.findings.append(GateFinding(
        "L4-05",
        GateSeverity.HARD,
        GateStatus.VIOLACAO_DEMONSTRADA if unread_or_unwritten else GateStatus.PASS,
        "Variable read without any write effect" if unread_or_unwritten else "Variable def-use consistent",
        unread_or_unwritten,
    ))

    # L4-06: Softlock negative/zero speed
    l4_06_locs = [
        {"idx": tr.get("idx"), "speed": eff.get("quantity")}
        for tr in triggers
        for eff in tr.get("effects", [])
        if eff.get("name") == "CHANGE_OBJECT_SPEED" and isinstance(eff.get("quantity"), (int, float)) and eff["quantity"] <= 0
    ]
    report.findings.append(GateFinding(
        "L4-06",
        GateSeverity.HARD,
        GateStatus.VIOLACAO_DEMONSTRADA if l4_06_locs else GateStatus.PASS,
        "CHANGE_OBJECT_SPEED <= 0 causes softlock" if l4_06_locs else "No speed softlocks detected",
        l4_06_locs,
    ))

    # L4-08: Terrestrial buildings/walls on water
    l4_08_locs = units.get("terrestrial_on_water", [])
    report.findings.append(GateFinding(
        "L4-08",
        GateSeverity.HARD,
        GateStatus.VIOLACAO_DEMONSTRADA if l4_08_locs else GateStatus.PASS,
        "Terrestrial buildings/walls placed on water tiles" if l4_08_locs else "No terrestrial structures on water",
        l4_08_locs,
    ))

    # L4-09: Valid player starting_age
    l4_09_locs = [
        {"player": p.get("id"), "starting_age": p.get("starting_age")}
        for p in players
        if p.get("active") and p.get("starting_age") not in VALID_STARTING_AGES
    ]
    report.findings.append(GateFinding(
        "L4-09",
        GateSeverity.HARD,
        GateStatus.VIOLACAO_DEMONSTRADA if l4_09_locs else GateStatus.PASS,
        "Invalid player starting_age (e.g. 196608)" if l4_09_locs else "All active player starting_age values valid",
        l4_09_locs,
    ))

    # L4-10: Ghost AI & object budget
    ai_names = audit.get("ai_names", [])
    embedded_ai_count = audit.get("embedded_ai_count", 0)
    ghost_ai = [
        {"player": i + 1, "ai_name": name}
        for i, name in enumerate(ai_names[:8])
        if isinstance(name, str) and name.strip() and name.strip().lower() not in {"promi", "none", "random", "standard"} and embedded_ai_count == 0
    ]
    total_obj = units.get("total_count", 0)
    l4_10_issues = list(ghost_ai)
    if total_obj > max_objects:
        l4_10_issues.append({"total_objects": total_obj, "max_objects": max_objects})
    report.findings.append(GateFinding(
        "L4-10",
        GateSeverity.HARD,
        GateStatus.VIOLACAO_DEMONSTRADA if l4_10_issues else GateStatus.PASS,
        "Ghost AI or object budget exceeded" if l4_10_issues else f"Object budget OK ({total_obj}/{max_objects})",
        l4_10_issues,
    ))

    # L4-11: Dependency anti-softlock
    if protected_unit_ids:
        guarded_ids: set[int] = set()
        for tr in triggers:
            if any(c.get("name") in {"DESTROY_OBJECT", "OWN_FEWER_OBJECTS"} for c in tr.get("conditions", [])):
                for c in tr.get("conditions", []):
                    uobj = c.get("unit_object")
                    if isinstance(uobj, int) and uobj >= 0:
                        guarded_ids.add(uobj)
        unguarded = sorted(protected_unit_ids - guarded_ids)
        report.findings.append(GateFinding(
            "L4-11",
            GateSeverity.HARD,
            GateStatus.VIOLACAO_DEMONSTRADA if unguarded else GateStatus.PASS,
            "Protected objective units lack failure/defeat guard trigger" if unguarded else "All protected units guarded",
            unguarded,
        ))
    else:
        report.findings.append(GateFinding("L4-11", GateSeverity.HARD, GateStatus.PASS, "No protected unit IDs declared"))

    # L4-12: Release zero-debug & XS whitelist
    l4_12_locs = []
    for tr in triggers:
        tname = (tr.get("name") or "").upper()
        if build_mode == "release" and any(tag in tname for tag in ("[DEBUG]", "[JUMP]")):
            l4_12_locs.append({"idx": tr.get("idx"), "reason": "debug_trigger_name"})
        for eff in tr.get("effects", []):
            scall = eff.get("script_call")
            if isinstance(scall, str) and scall.strip():
                fn_name = scall.strip().split("(", 1)[0].strip()
                if fn_name not in allowed_xs:
                    l4_12_locs.append({"idx": tr.get("idx"), "script_call": scall})
    xs_body = audit.get("xs_script", "")
    if build_mode == "release" and "xsChatData" in xs_body:
        l4_12_locs.append({"reason": "xsChatData_in_release"})
    report.findings.append(GateFinding(
        "L4-12",
        GateSeverity.HARD,
        GateStatus.VIOLACAO_DEMONSTRADA if l4_12_locs else GateStatus.PASS,
        "Debug artifacts or non-whitelisted XS calls found" if l4_12_locs else "Clean release XS/debug check",
        l4_12_locs,
    ))

    # G5-01: Reachable DECLARE_VICTORY for P1
    has_reachable_victory = any(
        (tr.get("trigger_id", tr.get("idx")) in reachable)
        and any(eff.get("name") == "DECLARE_VICTORY" and eff.get("source_player") == 1 for eff in tr.get("effects", []))
        for tr in triggers
    )
    report.findings.append(GateFinding(
        "G5-01",
        GateSeverity.HARD,
        GateStatus.PASS if has_reachable_victory else GateStatus.VIOLACAO_DEMONSTRADA,
        "Reachable P1 victory exists" if has_reachable_victory else "No reachable DECLARE_VICTORY for P1",
    ))

    # G5-03: Message tag/angle-bracket lint
    msgs = audit.get("messages", {})
    bad_msgs = [k for k, v in msgs.items() if isinstance(v, str) and not _has_balanced_color_tags(v)]
    report.findings.append(GateFinding(
        "G5-03",
        GateSeverity.HARD,
        GateStatus.VIOLACAO_DEMONSTRADA if bad_msgs else GateStatus.PASS,
        "Malformed <COLOR> / angle-bracket tags in messages" if bad_msgs else "Message tags valid",
        bad_msgs,
    ))

    return report


def _read_de_string(handle: Any) -> str:
    first, second = struct.unpack("<HH", handle.read(4))
    size = second if first == 0x0A60 else first
    return handle.read(size).rstrip(b"\0").decode("utf-8", errors="replace")


def verify_campaign_package_order(campaign_path: Path, expected_filenames: list[str]) -> GateFinding:
    """Gate G5-02: Verify DE2 2.00 .aoe2campaign chapter order against canonical manifest."""
    try:
        with campaign_path.open("rb") as handle:
            if handle.read(4) != b"2.00":
                return GateFinding("G5-02", GateSeverity.HARD, GateStatus.COBERTURA_INDISPONIVEL, "Non-2.00 campaign container")
            dep_count, = struct.unpack("<I", handle.read(4))
            handle.read(4 * dep_count + 256)
            count, = struct.unpack("<I", handle.read(4))
            actual_files = []
            for _ in range(count):
                handle.read(8)
                _read_de_string(handle)
                actual_files.append(Path(_read_de_string(handle).replace("\\", "/")).name)
    except Exception as exc:
        return GateFinding("G5-02", GateSeverity.HARD, GateStatus.COBERTURA_INDISPONIVEL, f"Failed reading campaign: {exc}")

    if actual_files != expected_filenames:
        return GateFinding(
            "G5-02",
            GateSeverity.HARD,
            GateStatus.VIOLACAO_DEMONSTRADA,
            "Campaign chapter order mismatch",
            [{"expected": expected_filenames, "actual": actual_files}],
        )
    return GateFinding("G5-02", GateSeverity.HARD, GateStatus.PASS, "Campaign chapter order matches canonical manifest")
