"""Static verification gates (L3-H*, L4-01..L4-12, L4-SIGNAL, L4-DIPLOMACY, L4-MANIFEST_PARITY, G5-01..G5-03)."""

from __future__ import annotations

import importlib
import json
import math
import re
import struct
from collections import defaultdict, deque
from functools import lru_cache
from pathlib import Path
from typing import Any

import numpy as np

from aoe2_factory.settlement import (
    BLOCKER_IDS,
    CLIFF_IDS,
    ROCK_IDS,
    RUIN_IDS,
    OccupancyClass,
    footprint_tiles,
    get_footprint_spec,
)

from .models import GateFinding, GateSeverity, GateStatus, VerificationReport

VALID_DIFFICULTY_LEVELS = {4, 3, 2, 1, 0, -1}
DEFAULT_XS_WHITELIST = {"xsChatData"}
VALID_AUDIT_SCOPES = {"legacy_static", "greenfield_strict"}

# Flying Gaia birds that never collide with ground/water tiles
_FLYING_BIRD_IDS = frozenset({96, 816, 1056, 1305})

DIFFICULTY_ORDER = ("EASIEST", "STANDARD", "MODERATE", "HARD", "HARDEST", "EXTREME")
DIFFICULTY_PER_SYMBOLS: dict[str, str] = {
    "EASIEST": "DIFFICULTY-EASIEST",
    "STANDARD": "DIFFICULTY-EASY",
    "MODERATE": "DIFFICULTY-MODERATE",
    "HARD": "DIFFICULTY-HARD",
    "HARDEST": "DIFFICULTY-HARDEST",
    "EXTREME": "DIFFICULTY-EXTREME",
}

_FALLBACK_CIV_ALIAS_MAP: dict[str, str] = {
    "ACHAEMENIDS": "ACHAEMENIDS",
    "ACHAEMENIDS-CIV": "ACHAEMENIDS",
    "PERSIANS": "PERSIANS",
    "PERSIANS-CIV": "PERSIANS",
    "PERSIAN-CIV": "PERSIANS",
    "SARACENS": "SARACENS",
    "SARACENS-CIV": "SARACENS",
    "SARACEN-CIV": "SARACENS",
    "PURU": "PURU",
    "PURU-CIV": "PURU",
    "HINDUSTANIS": "HINDUSTANIS",
    "HINDUSTANIS-CIV": "HINDUSTANIS",
    "INDIAN-CIV": "HINDUSTANIS",
    "BYZANTINES": "BYZANTINES",
    "BYZANTINES-CIV": "BYZANTINES",
    "BYZANTINE-CIV": "BYZANTINES",
    "ATHENIANS": "ATHENIANS",
    "ATHENIANS-CIV": "ATHENIANS",
    "CUMANS": "CUMANS",
    "CUMANS-CIV": "CUMANS",
    "TATARS": "TATARS",
    "TATARS-CIV": "TATARS",
    "ARMENIANS": "ARMENIANS",
    "ARMENIANS-CIV": "ARMENIANS",
    "GEORGIANS": "GEORGIANS",
    "GEORGIANS-CIV": "GEORGIANS",
    "MONGOLS": "MONGOLS",
    "MONGOLS-CIV": "MONGOLS",
    "MONGOL-CIV": "MONGOLS",
}

_DIP_STR_TO_INT: dict[str, int] = {
    "ally": 0,
    "neutral": 1,
    "enemy": 3,
}

_XS_KEYWORDS = frozenset({"if", "else", "while", "for", "switch", "case", "return", "breakpoint"})


def _repo_root() -> Path:
    return Path(__file__).resolve().parents[3]


@lru_cache(maxsize=1)
def load_default_enum_snapshot() -> dict[str, Any]:
    """Load the canonical enum snapshot JSON from schemas/enum_snapshot_0.9.1.json."""
    snap_path = _repo_root() / "schemas" / "enum_snapshot_0.9.1.json"
    return json.loads(snap_path.read_text(encoding="utf-8"))


@lru_cache(maxsize=None)
def _effect_id(name: str, fallback: int) -> int:
    """EffectId value from the canonical enum snapshot (fallback only if the snapshot lacks it)."""
    keys = load_default_enum_snapshot().get("enums", {}).get("EffectId_key") or {}
    return int(keys.get(name, fallback))


def _resolve_civ_canonical(name: Any) -> str | None:
    if name is None:
        return None
    raw = str(name).strip().upper()
    if not raw:
        return None
    try:
        ir_mod = importlib.import_module("aoe2_factory.compiler.ir")
        alias_map = getattr(ir_mod, "CIV_ALIAS_MAP", _FALLBACK_CIV_ALIAS_MAP)
    except Exception:
        alias_map = _FALLBACK_CIV_ALIAS_MAP
    if raw in alias_map:
        return alias_map[raw]
    if raw.endswith("-CIV"):
        stripped = raw[:-4]
        return alias_map.get(stripped, stripped)
    return raw


def _expand_difficulty_matrix(matrix: dict[str, dict[str, Any]]) -> dict[str, dict[str, Any]]:
    try:
        ai_per_mod = importlib.import_module("aoe2_factory.compiler.ai_per")
        fn = getattr(ai_per_mod, "expand_difficulty_matrix", None)
        if callable(fn):
            return fn(matrix)
    except Exception:
        pass

    std = matrix.get("STANDARD") or {}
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


def _reachable_triggers(triggers: list[dict[str, Any]], external_roots: set[int]) -> set[int]:
    graph: dict[int, list[int]] = defaultdict(list)
    roots: set[int] = set(external_roots)
    for tr in triggers:
        tid = tr.get("trigger_id", tr.get("idx"))
        if tr.get("enabled"):
            roots.add(tid)
        for eff in tr.get("effects", []) or []:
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
    if text.count("<") != text.count(">"):
        return False
    if opens > 0 and closes == 0:
        return False
    return True


def _strip_string_literals(code: str) -> str:
    return re.sub(r'"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\'', '""', code)


def _has_balanced_parens(expr: str) -> bool:
    depth = 0
    for ch in expr:
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
            if depth < 0:
                return False
    return depth == 0


def _validate_script_call(scall: str, allowed_xs: set[str]) -> list[str]:
    """Return list of failure reasons for a trigger script_call string, or [] if valid."""
    cleaned = _strip_string_literals(scall).strip()
    if not cleaned:
        return []

    calls = re.findall(r"([A-Za-z_][A-Za-z0-9_]*)\s*\(", cleaned)
    if not calls:
        return ["no_function_call_in_script_call"]

    disallowed = [fn for fn in calls if fn not in allowed_xs]
    if disallowed:
        return [f"non_whitelisted_call:{fn}" for fn in disallowed]

    stmts = [s.strip() for s in cleaned.split(";") if s.strip()]
    if not stmts:
        return ["empty_statements"]

    reasons: list[str] = []
    for stmt in stmts:
        m = re.fullmatch(r"([A-Za-z_][A-Za-z0-9_]*)\s*\((.*)\)", stmt, flags=re.DOTALL)
        if not m:
            reasons.append(f"non_call_statement:{stmt}")
            continue
        fn_name = m.group(1)
        if fn_name not in allowed_xs:
            reasons.append(f"non_whitelisted_call:{fn_name}")
            continue
        if not _has_balanced_parens(stmt):
            reasons.append(f"unbalanced_parens:{stmt}")
            continue
        # Ensure stmt is a single call (no trailing ") otherCall(" inside outer parens)
        inner = m.group(2)
        depth = 1
        for idx, ch in enumerate(inner):
            if ch == "(":
                depth += 1
            elif ch == ")":
                depth -= 1
                if depth == 0 and idx < len(inner) - 1:
                    reasons.append(f"multi_call_without_semicolon:{stmt}")
                    break
    return reasons


def _validate_xs_script_body(xs_body: str, allowed_xs: set[str], build_mode: str) -> list[dict[str, Any]]:
    issues: list[dict[str, Any]] = []
    if build_mode == "release" and "xsChatData" in xs_body:
        issues.append({"reason": "xsChatData_in_release"})
    no_comments = re.sub(r"//[^\n]*|/\*.*?\*/", "", xs_body, flags=re.DOTALL)
    cleaned = _strip_string_literals(no_comments)
    declared_fns = set(
        re.findall(
            r"\b(?:void|int|float|bool|string|vector)\s+([A-Za-z_][A-Za-z0-9_]*)\s*\(",
            cleaned,
        )
    )
    allowed_with_local = allowed_xs | declared_fns | _XS_KEYWORDS
    for m in re.finditer(r"([A-Za-z_][A-Za-z0-9_]*)\s*\(", cleaned):
        fn = m.group(1)
        if fn not in allowed_with_local:
            issues.append({"reason": "non_whitelisted_xs_body_call", "function": fn})
    return issues


def _resolve_scenario_manifest(
    campaign_manifest: dict[str, Any] | None,
    map_spec: dict[str, Any] | None,
    audit: dict[str, Any],
) -> dict[str, Any] | None:
    if not isinstance(campaign_manifest, dict):
        return None
    scenarios = campaign_manifest.get("scenarios")
    if not isinstance(scenarios, list):
        return campaign_manifest

    target_id = (map_spec or {}).get("scenario_id") or audit.get("scenario_id")
    if target_id:
        for scen in scenarios:
            if isinstance(scen, dict) and scen.get("scenario_id") == target_id:
                return scen
        return None

    source_stem = Path(str(audit.get("source", ""))).stem.lower()
    if source_stem:
        for scen in scenarios:
            sid = str(scen.get("scenario_id", "")).lower()
            if sid and sid in source_stem:
                return scen

    if len(scenarios) == 1 and isinstance(scenarios[0], dict):
        return scenarios[0]
    return None


def _load_reopened_npz(
    npz_path: Path | str | None,
    expected_shape: tuple[int, int] | None = None,
) -> tuple[dict[str, np.ndarray] | None, str | None]:
    if npz_path is None:
        return None, "npz_path not provided"
    p = Path(npz_path)
    if not p.is_file():
        return None, f"npz_path does not exist: {p}"
    try:
        with np.load(p, allow_pickle=False) as data:
            required = ("terrain_id", "elevation", "layer")
            missing = [k for k in required if k not in data]
            if missing:
                return None, f"npz missing required arrays: {missing}"
            arrays = {
                "terrain_id": np.asarray(data["terrain_id"]),
                "elevation": np.asarray(data["elevation"]),
                "layer": np.asarray(data["layer"]),
            }
            if arrays["terrain_id"].ndim != 2:
                return None, "terrain_id must be 2D"
            if arrays["terrain_id"].shape[0] <= 0 or arrays["terrain_id"].shape[1] <= 0:
                return None, f"npz has empty shape {arrays['terrain_id'].shape}"
            if expected_shape is not None and tuple(arrays["terrain_id"].shape) != tuple(expected_shape):
                return None, f"npz shape {arrays['terrain_id'].shape} != audit map_size {expected_shape}"
            if arrays["elevation"].shape != arrays["terrain_id"].shape or arrays["layer"].shape != arrays["terrain_id"].shape:
                return None, "npz array shapes mismatch"
            return arrays, None
    except Exception as exc:
        return None, f"failed loading npz: {exc}"


def _dilate_chebyshev_1(mask: np.ndarray) -> np.ndarray:
    h, w = mask.shape
    out = mask.copy()
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            if dx == 0 and dy == 0:
                continue
            y0_dst, y1_dst = max(0, dy), h + min(0, dy)
            x0_dst, x1_dst = max(0, dx), w + min(0, dx)
            y0_src, y1_src = max(0, -dy), h + min(0, -dy)
            x0_src, x1_src = max(0, -dx), w + min(0, -dx)
            out[y0_dst:y1_dst, x0_dst:x1_dst] |= mask[y0_src:y1_src, x0_src:x1_src]
    return out


def _rasterize_polyline(
    waypoints: list[Any],
    width: int,
    height: int,
    radius: float,
) -> np.ndarray:
    mask = np.zeros((height, width), dtype=bool)
    if len(waypoints) < 2:
        return mask
    r2 = radius * radius
    pts = [
        (float(wp[0]) * (width - 1), float(wp[1]) * (height - 1))
        for wp in waypoints
    ]
    for i in range(len(pts) - 1):
        x0, y0 = pts[i]
        x1, y1 = pts[i + 1]
        bx0 = max(0, int(math.floor(min(x0, x1) - radius - 1)))
        bx1 = min(width - 1, int(math.ceil(max(x0, x1) + radius + 1)))
        by0 = max(0, int(math.floor(min(y0, y1) - radius - 1)))
        by1 = min(height - 1, int(math.ceil(max(y0, y1) + radius + 1)))
        if bx1 < bx0 or by1 < by0:
            continue
        dx = x1 - x0
        dy = y1 - y0
        seg_len2 = dx * dx + dy * dy
        xs = np.arange(bx0, bx1 + 1, dtype=np.float64)[None, :]
        ys = np.arange(by0, by1 + 1, dtype=np.float64)[:, None]
        if seg_len2 <= 1e-9:
            dist2 = (xs - x0) ** 2 + (ys - y0) ** 2
        else:
            t = np.clip(((xs - x0) * dx + (ys - y0) * dy) / seg_len2, 0.0, 1.0)
            px = x0 + t * dx
            py = y0 + t * dy
            dist2 = (xs - px) ** 2 + (ys - py) ** 2
        mask[by0 : by1 + 1, bx0 : bx1 + 1] |= dist2 <= r2
    return mask


def _bfs_corner_rule(
    passable: np.ndarray,
    starts: list[tuple[int, int]],
    targets: set[tuple[int, int]] | None = None,
    *,
    bbox: tuple[int, int, int, int] | None = None,
    stop_outside_bbox: tuple[int, int, int, int] | None = None,
    any_target: bool = False,
) -> tuple[bool, set[tuple[int, int]]]:
    """8-connected BFS enforcing corner rule: diagonal (dx, dy) requires (x+dx, y) and (x, y+dy) passable.

    With ``targets``, success means reaching *all* targets, or *any* target when ``any_target`` is set.
    """
    h, w = passable.shape
    if bbox is not None:
        x0, x1, y0, y1 = max(0, bbox[0]), min(w - 1, bbox[1]), max(0, bbox[2]), min(h - 1, bbox[3])
    else:
        x0, x1, y0, y1 = 0, w - 1, 0, h - 1

    visited = bytearray(w * h)
    q: deque[tuple[int, int]] = deque()
    for sx, sy in starts:
        if x0 <= sx <= x1 and y0 <= sy <= y1 and passable[sy, sx]:
            idx = sy * w + sx
            if not visited[idx]:
                visited[idx] = 1
                q.append((sx, sy))

    if not q:
        return False, set()

    remaining = set(targets) if targets is not None else None
    if remaining is not None:
        n_before = len(remaining)
        for sx, sy in list(q):
            remaining.discard((sx, sy))
        if not remaining or (any_target and len(remaining) < n_before):
            return True, set(q)

    dirs = (
        (1, 0), (-1, 0), (0, 1), (0, -1),
        (1, 1), (1, -1), (-1, 1), (-1, -1),
    )

    while q:
        x, y = q.popleft()
        if stop_outside_bbox is not None:
            ox0, ox1, oy0, oy1 = stop_outside_bbox
            if x < ox0 or x > ox1 or y < oy0 or y > oy1:
                return True, set()
        for dx, dy in dirs:
            nx, ny = x + dx, y + dy
            if nx < x0 or nx > x1 or ny < y0 or ny > y1:
                continue
            if not passable[ny, nx]:
                continue
            if dx != 0 and dy != 0:
                if not (passable[y, nx] and passable[ny, x]):
                    continue
            nidx = ny * w + nx
            if visited[nidx]:
                continue
            visited[nidx] = 1
            if remaining is not None and (nx, ny) in remaining:
                remaining.discard((nx, ny))
                if any_target or not remaining:
                    return True, set()
            q.append((nx, ny))

    if remaining is not None:
        return len(remaining) == 0, set()
    return False, set()


def _flood_corner_rule(passable: np.ndarray, start: tuple[int, int]) -> np.ndarray:
    """Full-map corner-rule flood fill from ``start``; returns the visited mask."""
    h, w = passable.shape
    seen = np.zeros((h, w), dtype=bool)
    sx, sy = start
    if not (0 <= sx < w and 0 <= sy < h and passable[sy, sx]):
        return seen
    seen[sy, sx] = True
    q: deque[tuple[int, int]] = deque([start])
    dirs = ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1))
    while q:
        x, y = q.popleft()
        for dx, dy in dirs:
            nx, ny = x + dx, y + dy
            if 0 <= nx < w and 0 <= ny < h and passable[ny, nx] and not seen[ny, nx]:
                if dx and dy and not (passable[y, nx] and passable[ny, x]):
                    continue
                seen[ny, nx] = True
                q.append((nx, ny))
    return seen


def _resolve_biome_profile(
    biome_profile: dict[str, Any] | str | None,
    map_spec: dict[str, Any] | None,
) -> dict[str, Any] | None:
    """Profile dict used by the generator's scale policy (explicit dict/id, else map_spec.biome_profile)."""
    if isinstance(biome_profile, dict):
        return biome_profile
    profile_id = biome_profile or ((map_spec or {}).get("biome_profile") if isinstance(map_spec, dict) else None)
    if not profile_id:
        return None
    from aoe2_factory.terrain.biome import load_biome_profile

    try:
        return load_biome_profile(str(profile_id))
    except FileNotFoundError:
        return None


def _box_from_center(cx: int, cy: int, pw: int, ph: int, width: int, height: int) -> tuple[int, int, int, int, int, int]:
    x_min = max(0, cx - pw // 2)
    x_max = min(width - 1, cx + pw // 2 - 1)
    y_min = max(0, cy - ph // 2)
    y_max = min(height - 1, cy + ph // 2 - 1)
    return cx, cy, x_min, max(x_min, x_max), y_min, max(y_min, y_max)


def _resample_polyline(pts: list[tuple[float, float]], step: float) -> list[tuple[float, float, float, float]]:
    """Samples (x, y, tx, ty) every ``step`` tiles of arc length, with the local unit tangent."""
    out: list[tuple[float, float, float, float]] = []
    if len(pts) < 2:
        return out
    carry = step
    for i in range(len(pts) - 1):
        x0, y0 = pts[i]
        x1, y1 = pts[i + 1]
        seg = math.hypot(x1 - x0, y1 - y0)
        if seg < 1e-9:
            continue
        tx, ty = (x1 - x0) / seg, (y1 - y0) / seg
        pos = carry
        while pos <= seg:
            out.append((x0 + tx * pos, y0 + ty * pos, tx, ty))
            pos += step
        carry = pos - seg
    return out


def _pad_geom(
    pad: dict[str, Any],
    width: int,
    height: int,
    map_spec: dict[str, Any],
    profile: dict[str, Any] | None = None,
) -> tuple[int, int, int, int, int, int]:
    from aoe2_factory.terrain.skeleton import resolve_pad_box, resolve_scale_policy

    policy = resolve_scale_policy(map_spec, width, profile)
    cx, cy, pw, ph = resolve_pad_box(pad, width, height, policy)
    return _box_from_center(cx, cy, pw, ph, width, height)


def _select_walkable_pad_entry(
    passable: np.ndarray,
    cx: int,
    cy: int,
    x_min: int,
    x_max: int,
    y_min: int,
    y_max: int,
) -> tuple[int, int] | None:
    """Select nearest walkable tile inside pad interior, avoiding 4x4 center footprint directly."""
    ix0, ix1 = min(x_max, x_min + 1), max(x_min, x_max - 1)
    iy0, iy1 = min(y_max, y_min + 1), max(y_min, y_max - 1)
    candidates: list[tuple[int, int, int]] = []
    for y in range(iy0, iy1 + 1):
        for x in range(ix0, ix1 + 1):
            if passable[y, x]:
                d2 = (x - cx) ** 2 + (y - cy) ** 2
                candidates.append((d2, x, y))
    if not candidates:
        for y in range(y_min, y_max + 1):
            for x in range(x_min, x_max + 1):
                if passable[y, x]:
                    d2 = (x - cx) ** 2 + (y - cy) ** 2
                    candidates.append((d2, x, y))
    if not candidates:
        return None
    candidates.sort(key=lambda item: (item[0], item[2], item[1]))
    _, best_x, best_y = candidates[0]
    return (best_x, best_y)


def _nearest_walkable_near_point(
    passable: np.ndarray,
    tx: int,
    ty: int,
    radius: int = 4,
) -> tuple[int, int] | None:
    h, w = passable.shape
    cands: list[tuple[int, int, int]] = []
    for dy in range(-radius, radius + 1):
        for dx in range(-radius, radius + 1):
            nx, ny = tx + dx, ty + dy
            if 0 <= nx < w and 0 <= ny < h and passable[ny, nx]:
                cands.append((dx * dx + dy * dy, nx, ny))
    if not cands:
        return None
    cands.sort(key=lambda item: (item[0], item[2], item[1]))
    return (cands[0][1], cands[0][2])


def _thin_forest_passable_grid(
    base_no_trees: np.ndarray,
    tree_tiles: set[tuple[int, int]],
) -> np.ndarray:
    """Mark 8-connected tree components with < 3 tiles as passable (thin_forest_proxy)."""
    grid = base_no_trees.copy()
    if not tree_tiles:
        return grid

    visited: set[tuple[int, int]] = set()
    h, w = grid.shape
    for start in tree_tiles:
        if start in visited:
            continue
        comp: list[tuple[int, int]] = []
        q: deque[tuple[int, int]] = deque([start])
        visited.add(start)
        while q:
            x, y = q.popleft()
            comp.append((x, y))
            for dy in (-1, 0, 1):
                for dx in (-1, 0, 1):
                    if dx == 0 and dy == 0:
                        continue
                    nb = (x + dx, y + dy)
                    if nb in tree_tiles and nb not in visited:
                        visited.add(nb)
                        q.append(nb)
        if len(comp) >= 3:
            for tx, ty in comp:
                if 0 <= tx < w and 0 <= ty < h:
                    grid[ty, tx] = False
    return grid


def _build_diplomacy_snapshots(
    audit: dict[str, Any],
    triggers: list[dict[str, Any]],
    reachable: set[int],
) -> list[dict[int, dict[int, int]]]:
    init_dip: dict[int, dict[int, int]] = defaultdict(dict)
    for p in audit.get("players", []) or []:
        pid = int(p.get("id", 0) or 0)
        if pid <= 0:
            continue
        dip_list = p.get("diplomacy") or []
        for idx, state in enumerate(dip_list[:8]):
            init_dip[pid][idx + 1] = int(state)
        init_dip[pid][pid] = 0

    snapshots: list[dict[int, dict[int, int]]] = [init_dip]
    cumulative = {k: dict(v) for k, v in init_dip.items()}
    changed_any = False

    for tr in triggers:
        tid = tr.get("trigger_id", tr.get("idx"))
        if tid not in reachable:
            continue
        dip_effs = [
            eff
            for eff in (tr.get("effects") or [])
            if eff.get("name") == "CHANGE_DIPLOMACY" or eff.get("type") == _effect_id("CHANGE_DIPLOMACY", 1)
        ]
        if not dip_effs:
            continue
        changed_any = True
        beat_snap = {k: dict(v) for k, v in init_dip.items()}
        for eff in dip_effs:
            src = eff.get("source_player")
            tgt = eff.get("target_player")
            dval = eff.get("diplomacy")
            if isinstance(src, int) and isinstance(tgt, int) and isinstance(dval, int):
                beat_snap.setdefault(src, {})[tgt] = dval
                cumulative.setdefault(src, {})[tgt] = dval
                if eff.get("mutual_diplomacy"):
                    beat_snap.setdefault(tgt, {})[src] = dval
                    cumulative.setdefault(tgt, {})[src] = dval
        snapshots.append(beat_snap)

    if changed_any:
        snapshots.append(cumulative)
    return snapshots


def _evaluate_l3_gates(
    *,
    report: VerificationReport,
    audit: dict[str, Any],
    npz_path: Path | str | None,
    map_spec: dict[str, Any] | None,
    enums: dict[str, Any],
    triggers: list[dict[str, Any]],
    reachable: set[int],
    biome_profile: dict[str, Any] | str | None = None,
    seed_bundle: dict[str, int] | None = None,
) -> None:
    msize = audit.get("map_size") or [0, 0]
    exp_shape = (int(msize[1]), int(msize[0])) if len(msize) == 2 and int(msize[0]) > 0 and int(msize[1]) > 0 else None
    arrays, npz_err = _load_reopened_npz(npz_path, expected_shape=exp_shape)
    units_detail = audit.get("units_detail")
    has_units_detail = isinstance(units_detail, list)
    has_map_spec = isinstance(map_spec, dict) and isinstance(map_spec.get("pads"), list)

    # Geometry: rebuild the generator's exact skeleton (same spec, size, profile, seed_hydro) when the
    # build's seed bundle is known; otherwise fall back to a declared-geometry approximation.
    profile_dict = _resolve_biome_profile(biome_profile, map_spec) if has_map_spec else None
    skel = None
    geometry_error: str | None = None
    if arrays is not None and has_map_spec and isinstance(seed_bundle, dict) and "seed_hydro" in seed_bundle:
        from aoe2_factory.terrain.skeleton import build_skeleton_from_spec

        g_h, g_w = arrays["terrain_id"].shape
        try:
            skel = build_skeleton_from_spec(map_spec, g_w, g_h, profile_dict, seed_hydro=int(seed_bundle["seed_hydro"]))
        except (ValueError, KeyError) as exc:
            geometry_error = f"{type(exc).__name__}: {exc}"
    report.l3_metrics["geometry_source"] = "skeleton_exact" if skel is not None else "declared_approx"

    water_ids = {int(x) for x in enums.get("WATER_TERRAIN_IDS", [])}
    shallow_ids = {int(x) for x in enums.get("SHALLOW_WALKABLE_IDS", [4, 54, 59, 90, 93, 94, 111, 115])}
    impassable_water_ids = {int(x) for x in enums.get("WATER_IMPASSABLE_IDS", [])} or (water_ids - shallow_ids)
    valid_terrain_ids = {int(v) for v in (enums.get("TerrainId") or {}).values()}

    # --- L3-H1: Elevation 0..16 ---
    if arrays is None:
        report.findings.append(GateFinding(
            "L3-H1", GateSeverity.HARD, GateStatus.COBERTURA_INDISPONIVEL,
            f"Missing reopened .npz for L3-H1: {npz_err}",
        ))
    else:
        elev = arrays["elevation"]
        bad_elev = np.argwhere((elev < 0) | (elev > 16))
        locs = [
            {"x": int(x), "y": int(y), "elevation": int(elev[y, x])}
            for y, x in bad_elev[:50].tolist()
        ]
        report.l3_metrics["invalid_elev_count"] = int(bad_elev.shape[0])
        report.findings.append(GateFinding(
            "L3-H1", GateSeverity.HARD,
            GateStatus.VIOLACAO_DEMONSTRADA if locs else GateStatus.PASS,
            f"{bad_elev.shape[0]} tile(s) with elevation outside 0..16" if locs else "All elevations within 0..16",
            locs,
        ))

    # --- L3-H2: Water-land orthogonal elevation step == 0 ---
    if arrays is None:
        report.findings.append(GateFinding(
            "L3-H2", GateSeverity.HARD, GateStatus.COBERTURA_INDISPONIVEL,
            f"Missing reopened .npz for L3-H2: {npz_err}",
        ))
    else:
        terr = arrays["terrain_id"]
        elev_i = arrays["elevation"].astype(np.int16)
        water_mask = np.isin(terr, list(water_ids))
        h_bad = np.argwhere((water_mask[:, :-1] != water_mask[:, 1:]) & (elev_i[:, :-1] != elev_i[:, 1:]))
        v_bad = np.argwhere((water_mask[:-1, :] != water_mask[1:, :]) & (elev_i[:-1, :] != elev_i[1:, :]))
        bad_count = int(h_bad.shape[0] + v_bad.shape[0])
        locs_h2: list[dict[str, Any]] = []
        for y, x in h_bad[:25].tolist():
            locs_h2.append({"x": int(x), "y": int(y), "nx": int(x + 1), "ny": int(y), "step": abs(int(elev_i[y, x]) - int(elev_i[y, x + 1]))})
        for y, x in v_bad[:25].tolist():
            locs_h2.append({"x": int(x), "y": int(y), "nx": int(x), "ny": int(y + 1), "step": abs(int(elev_i[y, x]) - int(elev_i[y + 1, x]))})
        report.l3_metrics["water_land_steps_bad"] = bad_count
        report.findings.append(GateFinding(
            "L3-H2", GateSeverity.HARD,
            GateStatus.VIOLACAO_DEMONSTRADA if bad_count > 0 else GateStatus.PASS,
            f"{bad_count} non-zero water/land elevation step(s)" if bad_count > 0 else "Zero water/land elevation steps",
            locs_h2,
        ))

    # --- L3-H_LAYER: layer == -1 or layer in VALID_TERRAIN_IDS ---
    if arrays is None:
        report.findings.append(GateFinding(
            "L3-H_LAYER", GateSeverity.HARD, GateStatus.COBERTURA_INDISPONIVEL,
            f"Missing reopened .npz for L3-H_LAYER: {npz_err}",
        ))
    else:
        layer = arrays["layer"]
        valid_mask = (layer == -1) | np.isin(layer, list(valid_terrain_ids))
        bad_layer = np.argwhere(~valid_mask)
        locs_layer = [
            {"x": int(x), "y": int(y), "layer": int(layer[y, x])}
            for y, x in bad_layer[:50].tolist()
        ]
        report.l3_metrics["invalid_layer_count"] = int(bad_layer.shape[0])
        report.findings.append(GateFinding(
            "L3-H_LAYER", GateSeverity.HARD,
            GateStatus.VIOLACAO_DEMONSTRADA if locs_layer else GateStatus.PASS,
            f"{bad_layer.shape[0]} tile(s) with invalid layer ID" if locs_layer else "All layer IDs valid (-1 or TerrainId)",
            locs_layer,
        ))

    # --- L3-H_OVERLAP: Footprints + collision matrix ---
    if arrays is None or not has_units_detail:
        missing_parts = []
        if arrays is None:
            missing_parts.append(f"npz ({npz_err})")
        if not has_units_detail:
            missing_parts.append("units_detail")
        report.findings.append(GateFinding(
            "L3-H_OVERLAP", GateSeverity.HARD, GateStatus.COBERTURA_INDISPONIVEL,
            f"Missing mandatory evidence for L3-H_OVERLAP: {', '.join(missing_parts)}",
        ))
    else:
        terr = arrays["terrain_id"]
        h_map, w_map = terr.shape
        water_mask = np.isin(terr, list(impassable_water_ids))

        static_at: dict[tuple[int, int], list[dict[str, Any]]] = defaultdict(list)
        chain_at: dict[tuple[int, int], list[tuple[str, dict[str, Any]]]] = defaultdict(list)
        mobile_units: list[tuple[int, int, dict[str, Any]]] = []
        overlap_locs: list[dict[str, Any]] = []

        for u in units_detail:
            uconst = int(u.get("unit_const", -1))
            player = int(u.get("player", 0))
            ux = float(u.get("x", -1.0))
            uy = float(u.get("y", -1.0))
            uname = u.get("name")
            spec = get_footprint_spec(uconst, unit_name=uname)
            uinfo = {"player": player, "unit_const": uconst, "x": ux, "y": uy, "ref": u.get("reference_id")}

            if spec is None:
                if uconst not in _FLYING_BIRD_IDS:
                    mobile_units.append((math.floor(ux), math.floor(uy), uinfo))
                continue

            tiles = footprint_tiles(ux, uy, uconst)
            oob = [(tx, ty) for tx, ty in tiles if not (0 <= tx < w_map and 0 <= ty < h_map)]
            if oob:
                overlap_locs.append({"kind": "out_of_bounds_static", "unit": uinfo, "tile": oob[0]})
                continue

            if spec.occupancy_class == OccupancyClass.COLLIDING_STATIC:
                for tx, ty in tiles:
                    static_at[(tx, ty)].append(uinfo)
            elif spec.occupancy_class == OccupancyClass.CHAINABLE:
                sub = spec.chain_subtype or "chainable"
                for tx, ty in tiles:
                    chain_at[(tx, ty)].append((sub, uinfo))

        for tile, items in static_at.items():
            if len(items) > 1:
                overlap_locs.append({"kind": "colliding_static_x_colliding_static", "tile": list(tile), "units": items})

        for tile, citems in chain_at.items():
            if tile in static_at:
                overlap_locs.append({
                    "kind": "chainable_x_colliding_static",
                    "tile": list(tile),
                    "chainable": [c[1] for c in citems],
                    "static": static_at[tile],
                })
            if len(citems) > 1:
                subtypes = [c[0] for c in citems]
                overlap_locs.append({
                    "kind": f"chainable_stack_{'+'.join(subtypes)}",
                    "tile": list(tile),
                    "units": [c[1] for c in citems],
                })

        for tx, ty, uinfo in mobile_units:
            if not (0 <= tx < w_map and 0 <= ty < h_map):
                overlap_locs.append({"kind": "mobile_out_of_bounds", "tile": [tx, ty], "unit": uinfo})
            elif (tx, ty) in static_at:
                overlap_locs.append({"kind": "mobile_on_colliding_static", "tile": [tx, ty], "unit": uinfo, "static": static_at[(tx, ty)]})
            elif (tx, ty) in chain_at:
                overlap_locs.append({"kind": "mobile_on_chainable", "tile": [tx, ty], "unit": uinfo, "chainable": [c[1] for c in chain_at[(tx, ty)]]})
            elif bool(water_mask[ty, tx]):
                overlap_locs.append({"kind": "mobile_on_water", "tile": [tx, ty], "unit": uinfo})

        report.l3_metrics["overlap_count"] = len(overlap_locs)
        report.findings.append(GateFinding(
            "L3-H_OVERLAP", GateSeverity.HARD,
            GateStatus.VIOLACAO_DEMONSTRADA if overlap_locs else GateStatus.PASS,
            f"{len(overlap_locs)} footprint/unit overlap violation(s)" if overlap_locs else "Zero footprint overlaps",
            overlap_locs[:50],
        ))

    # --- L3-H3: Corner-rule 8-connected BFS, routes, barriers + thin_forest_proxy, fortified rings ---
    if arrays is None or not has_units_detail or not has_map_spec:
        missing_parts = []
        if arrays is None:
            missing_parts.append(f"npz ({npz_err})")
        if not has_units_detail:
            missing_parts.append("units_detail")
        if not has_map_spec:
            missing_parts.append("map_spec")
        report.findings.append(GateFinding(
            "L3-H3", GateSeverity.HARD, GateStatus.COBERTURA_INDISPONIVEL,
            f"Missing mandatory evidence for L3-H3: {', '.join(missing_parts)}",
        ))
    else:
        terr = arrays["terrain_id"]
        h_map, w_map = terr.shape
        water_mask = np.isin(terr, list(impassable_water_ids))

        base_no_trees = ~water_mask
        tree_tiles: set[tuple[int, int]] = set()
        gate_tiles_by_owner: dict[int, set[tuple[int, int]]] = defaultdict(set)
        all_gate_tiles: set[tuple[int, int]] = set()

        for u in units_detail:
            uconst = int(u.get("unit_const", -1))
            player = int(u.get("player", 0))
            ux = float(u.get("x", -1.0))
            uy = float(u.get("y", -1.0))
            spec = get_footprint_spec(uconst, unit_name=u.get("name"))
            if spec is None or spec.walkable_in_bfs:
                continue
            tiles = footprint_tiles(ux, uy, uconst)
            if spec.chain_subtype == "gate":
                for tx, ty in tiles:
                    if 0 <= tx < w_map and 0 <= ty < h_map:
                        gate_tiles_by_owner[player].add((tx, ty))
                        all_gate_tiles.add((tx, ty))
            elif spec.is_tree:
                for tx, ty in tiles:
                    if 0 <= tx < w_map and 0 <= ty < h_map:
                        tree_tiles.add((tx, ty))
            else:
                for tx, ty in tiles:
                    if 0 <= tx < w_map and 0 <= ty < h_map:
                        base_no_trees[ty, tx] = False

        # Route passability: all trees block (all_gates are per-player overlaid)
        route_base_passable = base_no_trees.copy()
        for tx, ty in tree_tiles:
            route_base_passable[ty, tx] = False
        for gx, gy in all_gate_tiles:
            route_base_passable[gy, gx] = False

        # Barrier passability: <3 connected trees marked passable (thin_forest_proxy)
        barrier_passable = _thin_forest_passable_grid(base_no_trees, tree_tiles)
        for gx, gy in all_gate_tiles:
            barrier_passable[gy, gx] = False

        def _grid_for_player(pid: int, dip: dict[int, dict[int, int]]) -> np.ndarray:
            g = route_base_passable.copy()
            for owner, gtiles in gate_tiles_by_owner.items():
                if owner == pid or dip.get(owner, {}).get(pid) == 0:
                    for gx, gy in gtiles:
                        g[gy, gx] = True
            return g

        # Pad entries & settlement fortified flags
        sett_by_pad: dict[str, dict[str, Any]] = {
            str(s["pad_id"]): s
            for s in (map_spec.get("settlements") or [])
            if isinstance(s, dict) and "pad_id" in s
        }
        pad_info: dict[str, dict[str, Any]] = {}
        l3_h3_locs: list[dict[str, Any]] = []

        if geometry_error is not None:
            l3_h3_locs.append({"kind": "geometry_rebuild_failed", "error": geometry_error})
        skel_pads = {p.pad_id: p for p in skel.pads} if skel is not None else {}
        approx_policy = None
        if skel is None:
            from aoe2_factory.terrain.skeleton import resolve_scale_policy

            approx_policy = resolve_scale_policy(map_spec, w_map, profile_dict)

        for pad in map_spec.get("pads") or []:
            pid_str = str(pad["pad_id"])
            if pid_str in skel_pads:
                sp = skel_pads[pid_str]
                cx, cy, x_min, x_max, y_min, y_max = _box_from_center(sp.cx, sp.cy, sp.width, sp.height, w_map, h_map)
            else:
                cx, cy, x_min, x_max, y_min, y_max = _pad_geom(pad, w_map, h_map, map_spec, profile_dict)
            entry = _select_walkable_pad_entry(route_base_passable, cx, cy, x_min, x_max, y_min, y_max)
            sett = sett_by_pad.get(pid_str, {})
            is_fortified = bool(sett.get("fortified", pad.get("fortified", False)))
            if str(pad.get("wall_style", "")).upper() == "NONE":
                is_fortified = False
            player_slot = int(sett.get("player_slot", pad.get("player_slot", 0)) or 0)
            pad_info[pid_str] = {
                "cx": cx,
                "cy": cy,
                "box": (x_min, x_max, y_min, y_max),
                "entry": entry,
                "fortified": is_fortified,
                "player_slot": player_slot,
            }
            if entry is None:
                l3_h3_locs.append({"kind": "no_walkable_pad_entry", "pad_id": pid_str})

        dip_snapshots = _build_diplomacy_snapshots(audit, triggers, reachable)

        # 1. Declared corridors reachability per passable_for player across diplomacy beats
        corridors = map_spec.get("corridors") or []
        corridor_graph: dict[str, set[str]] = defaultdict(set)
        declared_corridor_mask = np.zeros((h_map, w_map), dtype=bool)
        for corr in corridors:
            fp = corr.get("from_pad")
            tp = corr.get("to_pad")
            if fp and tp:
                corridor_graph[str(fp)].add(str(tp))
                corridor_graph[str(tp)].add(str(fp))
            wps = corr.get("waypoints") or []
            crec = skel.corridor_records.get(str(corr.get("corridor_id"))) if skel is not None else None
            approx_half = approx_wobble = 0.0
            if crec is None and approx_policy is not None:
                sr = float(approx_policy["scale_ratio"])
                lo, hi = approx_policy["clamped"]["corridor_width_bounds"]
                if "width_tiles" in corr:
                    cw = float(np.clip(round(float(corr["width_tiles"]) * sr), lo, hi))
                else:
                    cw = float(approx_policy["clamped"]["corridor_width_tiles"])
                approx_half = max(2.5, 0.5 * cw)
                approx_wobble = min(float(corr.get("wobble_amp", 4.5)) * sr, max(2.0, w_map * 0.08))
            if crec is not None:
                declared_corridor_mask |= crec["mask"]
            elif len(wps) >= 2:
                declared_corridor_mask |= _rasterize_polyline(wps, w_map, h_map, max(3.5, approx_half))

            src_pt = pad_info[str(fp)]["entry"] if fp and str(fp) in pad_info else None
            dst_pt = pad_info[str(tp)]["entry"] if tp and str(tp) in pad_info else None
            if src_pt is None and wps:
                sx = int(np.clip(round(float(wps[0][0]) * (w_map - 1)), 0, w_map - 1))
                sy = int(np.clip(round(float(wps[0][1]) * (h_map - 1)), 0, h_map - 1))
                src_pt = _nearest_walkable_near_point(route_base_passable, sx, sy)
            if dst_pt is None and wps:
                dx_w = int(np.clip(round(float(wps[-1][0]) * (w_map - 1)), 0, w_map - 1))
                dy_w = int(np.clip(round(float(wps[-1][1]) * (h_map - 1)), 0, h_map - 1))
                dst_pt = _nearest_walkable_near_point(route_base_passable, dx_w, dy_w)

            if src_pt is None or dst_pt is None:
                l3_h3_locs.append({"kind": "corridor_endpoint_unwalkable", "corridor_id": corr.get("corridor_id")})
                continue

            passable_players = [int(x) for x in (corr.get("passable_for") or [1])]
            band_mask: np.ndarray | None = None
            if crec is not None or len(wps) >= 2:
                if crec is not None:
                    # Real curved corridor + 2-tile margin
                    band_mask = _dilate_chebyshev_1(_dilate_chebyshev_1(crec["mask"]))
                else:
                    # Straight declared spine widened by the generator's wobble bound
                    band_rad = max(5.5, approx_half + approx_wobble + 2.0)
                    band_mask = _rasterize_polyline(wps, w_map, h_map, band_rad)
                for pkey in (fp, tp):
                    if pkey and str(pkey) in pad_info:
                        bx0, bx1, by0, by1 = pad_info[str(pkey)]["box"]
                        band_mask[max(0, by0 - 2) : min(h_map, by1 + 3), max(0, bx0 - 2) : min(w_map, bx1 + 3)] = True
            for p_id in passable_players:
                for beat_idx, dip in enumerate(dip_snapshots):
                    pgrid = _grid_for_player(p_id, dip)
                    if band_mask is not None:
                        pgrid = pgrid & band_mask
                    ok, _ = _bfs_corner_rule(pgrid, [src_pt], {dst_pt})
                    if not ok:
                        l3_h3_locs.append({
                            "kind": "corridor_disconnected",
                            "corridor_id": corr.get("corridor_id"),
                            "player": p_id,
                            "diplomacy_beat": beat_idx,
                            "from": list(src_pt),
                            "to": list(dst_pt),
                        })
                        break

        # 2. Barrier sealing + thin_forest_proxy + blocked_pairs
        pad_box_mask = np.zeros((h_map, w_map), dtype=bool)
        for pdata in pad_info.values():
            px0, px1, py0, py1 = pdata["box"]
            pad_box_mask[py0 : py1 + 1, px0 : px1 + 1] = True

        barriers_sealed = True
        bar_specs = {str(b.get("barrier_id", "<barrier>")): b for b in (map_spec.get("barriers") or [])}
        bar_paths: list[tuple[str, list[tuple[float, float]], float, float, dict[str, Any]]] = []
        if skel is not None:
            for rec in skel.barrier_records:
                bid = str(rec["barrier_id"])
                bar_paths.append((bid, list(rec["polyline_pts"]), float(rec["half_width"]), 0.0, bar_specs.get(bid, {})))
        else:
            sr_b = float(approx_policy["scale_ratio"]) if approx_policy is not None else w_map / 240.0
            for bid, bar in bar_specs.items():
                wps = bar.get("waypoints") or []
                pts_b = [(float(wp[0]) * (w_map - 1), float(wp[1]) * (h_map - 1)) for wp in wps]
                half_b = max(2.0, float(bar.get("width_tiles", 4.0)) / 2.0)
                bar_paths.append((bid, pts_b, half_b, min(3.0, 2.0 * sr_b), bar))

        local_grid_base = barrier_passable & (~declared_corridor_mask)
        for bar_id, pts, half_raw, wobble_b, bar in bar_paths:
            half_w = max(2.0, half_raw)
            probe_off = half_w + 2.0 + wobble_b
            strip_half = int(math.ceil(probe_off + 4.0))

            for cx_s, cy_s, tx_u, ty_u in _resample_polyline(pts, 3.0):
                nx_u, ny_u = -ty_u, tx_u
                icx = int(np.clip(round(cx_s), 0, w_map - 1))
                icy = int(np.clip(round(cy_s), 0, h_map - 1))
                if declared_corridor_mask[icy, icx] or pad_box_mask[icy, icx]:
                    continue

                def _probe_side(sign: float) -> tuple[int, int] | None:
                    for extra in (0.0, 1.0, 2.0, 3.0):
                        off = probe_off + extra
                        px = int(round(cx_s + sign * nx_u * off))
                        py = int(round(cy_s + sign * ny_u * off))
                        if 0 <= px < w_map and 0 <= py < h_map:
                            if local_grid_base[py, px] and not pad_box_mask[py, px]:
                                return (px, py)
                    return None

                left_pt = _probe_side(1.0)
                right_pt = _probe_side(-1.0)
                if left_pt is None or right_pt is None:
                    continue

                bbox = (
                    max(0, min(left_pt[0], right_pt[0], icx) - strip_half),
                    min(w_map - 1, max(left_pt[0], right_pt[0], icx) + strip_half),
                    max(0, min(left_pt[1], right_pt[1], icy) - strip_half),
                    min(h_map - 1, max(left_pt[1], right_pt[1], icy) + strip_half),
                )
                leaked, _ = _bfs_corner_rule(local_grid_base, [left_pt], {right_pt}, bbox=bbox)
                if leaked:
                    barriers_sealed = False
                    l3_h3_locs.append({
                        "kind": "barrier_unsealed_leak",
                        "barrier_id": bar_id,
                        "left": list(left_pt),
                        "right": list(right_pt),
                        "center": [icx, icy],
                    })
                    break

            # blocked_pairs check
            for pair in bar.get("blocked_pairs") or []:
                if len(pair) != 2:
                    continue
                pa, pb = str(pair[0]), str(pair[1])
                if pa not in pad_info or pb not in pad_info:
                    continue
                # Check if a declared corridor path connects pa and pb
                has_corr_path = False
                seen_p = {pa}
                pq = deque([pa])
                while pq:
                    cur = pq.popleft()
                    if cur == pb:
                        has_corr_path = True
                        break
                    for nxt in corridor_graph.get(cur, ()):
                        if nxt not in seen_p:
                            seen_p.add(nxt)
                            pq.append(nxt)
                if has_corr_path:
                    continue
                ea, eb = pad_info[pa]["entry"], pad_info[pb]["entry"]
                if ea and eb:
                    connected, _ = _bfs_corner_rule(barrier_passable, [ea], {eb})
                    if connected:
                        barriers_sealed = False
                        l3_h3_locs.append({
                            "kind": "blocked_pair_connected",
                            "barrier_id": bar_id,
                            "pair": [pa, pb],
                        })

        # 3. Fortified rings (fortified: true)
        fortified_rings_closed = True
        for pid_str, pdata in pad_info.items():
            if not pdata["fortified"]:
                continue
            entry = pdata["entry"]
            if entry is None:
                fortified_rings_closed = False
                continue
            px0, px1, py0, py1 = pdata["box"]
            outer_margin_box = (px0, px1, py0, py1)

            # Enemy check: all gates closed -> entry must NOT escape outside pad ring
            closed_grid = route_base_passable.copy()
            escaped, _ = _bfs_corner_rule(
                closed_grid,
                [entry],
                stop_outside_bbox=outer_margin_box,
            )
            if escaped:
                fortified_rings_closed = False
                l3_h3_locs.append({
                    "kind": "fortified_ring_breached",
                    "pad_id": pid_str,
                    "entry": list(entry),
                })

            # Owner/ally check: pad owner's gates open -> entry must reach connecting corridors / outside
            owner_slot = pdata["player_slot"]
            open_grid = route_base_passable.copy()
            for gx, gy in gate_tiles_by_owner.get(owner_slot, ()):
                open_grid[gy, gx] = True

            outside_targets: set[tuple[int, int]] = set()
            for corr in corridors:
                if corr.get("from_pad") == pid_str or corr.get("to_pad") == pid_str:
                    wps = corr.get("waypoints") or []
                    if len(wps) >= 2:
                        mid_wp = wps[len(wps) // 2]
                        mx = int(np.clip(round(float(mid_wp[0]) * (w_map - 1)), 0, w_map - 1))
                        my = int(np.clip(round(float(mid_wp[1]) * (h_map - 1)), 0, h_map - 1))
                        pt = _nearest_walkable_near_point(open_grid, mx, my, radius=6)
                        if pt is not None:
                            outside_targets.add(pt)

            if outside_targets:
                reached_corr, _ = _bfs_corner_rule(open_grid, [entry], outside_targets)
                if not reached_corr:
                    fortified_rings_closed = False
                    l3_h3_locs.append({
                        "kind": "fortified_ring_blocks_owner",
                        "pad_id": pid_str,
                        "player": owner_slot,
                    })
            else:
                reached_out, _ = _bfs_corner_rule(
                    open_grid,
                    [entry],
                    stop_outside_bbox=(max(0, px0 - 2), min(w_map - 1, px1 + 2), max(0, py0 - 2), min(h_map - 1, py1 + 2)),
                )
                if not reached_out:
                    fortified_rings_closed = False
                    l3_h3_locs.append({
                        "kind": "fortified_ring_no_working_gate",
                        "pad_id": pid_str,
                        "player": owner_slot,
                    })

            if owner_slot != 1 and 1 in {p["player_slot"] for p in pad_info.values()}:
                p1_pad = next((p for p in pad_info.values() if p["player_slot"] == 1), None)
                if p1_pad and p1_pad.get("entry") is not None:
                    p1_grid = _grid_for_player(1, dip_snapshots[0])
                    ext_targets: set[tuple[int, int]] = set()
                    ex0, ex1 = max(0, px0 - 2), min(w_map - 1, px1 + 2)
                    ey0, ey1 = max(0, py0 - 2), min(h_map - 1, py1 + 2)
                    for ex in range(ex0, ex1 + 1):
                        for ey in (ey0, ey1):
                            if p1_grid[ey, ex]:
                                ext_targets.add((ex, ey))
                    for ey in range(ey0, ey1 + 1):
                        for ex in (ex0, ex1):
                            if p1_grid[ey, ex]:
                                ext_targets.add((ex, ey))
                    if not ext_targets:
                        # Every exterior tile is blocked: the siege objective cannot even be approached
                        l3_h3_locs.append({
                            "kind": "fortified_exterior_no_walkable_tile",
                            "pad_id": pid_str,
                        })
                    else:
                        reached_ext, _ = _bfs_corner_rule(
                            p1_grid, [p1_pad["entry"]], ext_targets, any_target=True
                        )
                        if not reached_ext:
                            l3_h3_locs.append({
                                "kind": "human_cannot_reach_fortified_exterior",
                                "pad_id": pid_str,
                            })

        # 4. Gaia resources must be reachable by P1 (own gates open, initial diplomacy), except those
        #    inside another player's fortified pad box (siege objectives behind walls). Trees count as
        #    passable here: they are choppable, so only permanent obstacles (water, cliffs, rocks,
        #    buildings, foreign walls) can seal a resource away.
        from aoe2_factory.terrain.biome import U_FORAGE, U_GOLD, U_RELIC, U_STONE

        resource_ids = {U_GOLD, U_STONE, U_FORAGE, U_RELIC}
        p1_info = next((p for p in pad_info.values() if p["player_slot"] == 1), None)
        unreachable_res: list[dict[str, Any]] = []
        if p1_info is not None and p1_info.get("entry") is not None:
            p1_res_grid = _grid_for_player(1, dip_snapshots[0])
            for tx, ty in tree_tiles:
                p1_res_grid[ty, tx] = True
            p1_seen = _flood_corner_rule(p1_res_grid, p1_info["entry"])
            walled_boxes = [p["box"] for p in pad_info.values() if p["fortified"] and p["player_slot"] != 1]
            for u in units_detail:
                uconst = int(u.get("unit_const", -1))
                if int(u.get("player", -1)) != 0 or uconst not in resource_ids:
                    continue
                tiles = footprint_tiles(float(u.get("x", -1.0)), float(u.get("y", -1.0)), uconst)
                if any(bx0 <= tx <= bx1 and by0 <= ty <= by1 for tx, ty in tiles for bx0, bx1, by0, by1 in walled_boxes):
                    continue
                reach = any(
                    0 <= tx + ddx < w_map and 0 <= ty + ddy < h_map and p1_seen[ty + ddy, tx + ddx]
                    for tx, ty in tiles
                    for ddx in (-1, 0, 1)
                    for ddy in (-1, 0, 1)
                )
                if not reach:
                    unreachable_res.append({"unit_const": uconst, "x": u.get("x"), "y": u.get("y")})
        report.l3_metrics["resources_unreachable"] = len(unreachable_res)
        for loc in unreachable_res[:20]:
            l3_h3_locs.append({"kind": "resource_unreachable_from_p1", **loc})

        report.l3_metrics["bfs_connected"] = len(l3_h3_locs) == 0
        report.l3_metrics["barriers_sealed"] = barriers_sealed
        report.l3_metrics["fortified_rings_closed"] = fortified_rings_closed
        report.findings.append(GateFinding(
            "L3-H3", GateSeverity.HARD,
            GateStatus.VIOLACAO_DEMONSTRADA if l3_h3_locs else GateStatus.PASS,
            f"{len(l3_h3_locs)} navigation/barrier/fortification failure(s)" if l3_h3_locs else "8-connected corner-rule BFS, barriers, and fortified rings passed",
            l3_h3_locs[:50],
        ))

    # --- L3-H_BLOCKER: BLOCKER objects <= 1 tile from cliff, rock, or declared barrier ---
    if not has_units_detail or not has_map_spec:
        missing_parts = []
        if not has_units_detail:
            missing_parts.append("units_detail")
        if not has_map_spec:
            missing_parts.append("map_spec")
        report.findings.append(GateFinding(
            "L3-H_BLOCKER", GateSeverity.HARD, GateStatus.COBERTURA_INDISPONIVEL,
            f"Missing mandatory evidence for L3-H_BLOCKER: {', '.join(missing_parts)}",
        ))
    else:
        map_size = audit.get("map_size") or [0, 0]
        if arrays is not None:
            h_map, w_map = arrays["terrain_id"].shape
        elif len(map_size) == 2 and map_size[0] > 0 and map_size[1] > 0:
            w_map, h_map = int(map_size[0]), int(map_size[1])
        else:
            w_map = h_map = 240

        anchor_mask = np.zeros((h_map, w_map), dtype=bool)
        if skel is not None and skel.barrier_mask.shape == anchor_mask.shape:
            # Real (curved, endpoint-anchored) barrier bands, including the anchored extensions
            for rec in skel.barrier_records:
                anchor_mask |= rec["mask"]
        else:
            for bar in map_spec.get("barriers") or []:
                wps = bar.get("waypoints") or []
                if len(wps) >= 2:
                    half_w = max(2.0, float(bar.get("width_tiles", 4.0)) / 2.0)
                    anchor_mask |= _rasterize_polyline(wps, w_map, h_map, half_w)

        blockers: list[dict[str, Any]] = []
        for u in units_detail:
            uconst = int(u.get("unit_const", -1))
            ux = float(u.get("x", -1.0))
            uy = float(u.get("y", -1.0))
            if uconst in CLIFF_IDS or uconst in ROCK_IDS:
                for tx, ty in footprint_tiles(ux, uy, uconst):
                    if 0 <= tx < w_map and 0 <= ty < h_map:
                        anchor_mask[ty, tx] = True
            elif uconst in BLOCKER_IDS:
                blockers.append({"unit_const": uconst, "x": ux, "y": uy, "tiles": footprint_tiles(ux, uy, uconst)})

        allowed_blocker_mask = _dilate_chebyshev_1(anchor_mask)
        bad_blockers: list[dict[str, Any]] = []
        for b in blockers:
            bad_tiles = [
                [tx, ty]
                for tx, ty in b["tiles"]
                if not (0 <= tx < w_map and 0 <= ty < h_map and allowed_blocker_mask[ty, tx])
            ]
            if bad_tiles:
                bad_blockers.append({
                    "unit_const": b["unit_const"],
                    "x": b["x"],
                    "y": b["y"],
                    "unanchored_tiles": bad_tiles,
                })

        report.l3_metrics["blocker_count"] = len(blockers)
        report.findings.append(GateFinding(
            "L3-H_BLOCKER", GateSeverity.HARD,
            GateStatus.VIOLACAO_DEMONSTRADA if bad_blockers else GateStatus.PASS,
            f"{len(bad_blockers)} blocker(s) outside visual barrier/cliff/rock anchor" if bad_blockers else f"{len(blockers)} blocker(s) anchored to visual barriers",
            bad_blockers[:50],
        ))

    # --- L3-H_RUINS: Zero-waiver cultural ruins_whitelist ---
    if not has_units_detail or not has_map_spec:
        missing_parts = []
        if not has_units_detail:
            missing_parts.append("units_detail")
        if not has_map_spec:
            missing_parts.append("map_spec")
        report.findings.append(GateFinding(
            "L3-H_RUINS", GateSeverity.HARD, GateStatus.COBERTURA_INDISPONIVEL,
            f"Missing mandatory evidence for L3-H_RUINS: {', '.join(missing_parts)}",
        ))
    else:
        snap_ruins = enums.get("RuinIds") or {}
        ruin_name_to_id = {str(k).upper(): int(v) for k, v in snap_ruins.items()}
        for rid in RUIN_IDS:
            spec = get_footprint_spec(rid)
            if spec is not None:
                ruin_name_to_id.setdefault(spec.name.upper(), rid)
        all_ruin_ids = set(RUIN_IDS) | set(ruin_name_to_id.values())

        allowed_ruin_ids: set[int] = set()
        for entry in map_spec.get("ruins_whitelist") or []:
            if isinstance(entry, int) and not isinstance(entry, bool):
                allowed_ruin_ids.add(entry)
            elif isinstance(entry, str):
                s = entry.strip()
                if s.isdigit():
                    allowed_ruin_ids.add(int(s))
                elif s.upper() in ruin_name_to_id:
                    allowed_ruin_ids.add(ruin_name_to_id[s.upper()])

        bad_ruins: list[dict[str, Any]] = []
        for u in units_detail:
            uconst = int(u.get("unit_const", -1))
            if uconst in all_ruin_ids and uconst not in allowed_ruin_ids:
                bad_ruins.append({
                    "unit_const": uconst,
                    "x": u.get("x"),
                    "y": u.get("y"),
                    "allowed": sorted(allowed_ruin_ids),
                })

        report.findings.append(GateFinding(
            "L3-H_RUINS", GateSeverity.HARD,
            GateStatus.VIOLACAO_DEMONSTRADA if bad_ruins else GateStatus.PASS,
            f"{len(bad_ruins)} ruin(s) outside ruins_whitelist" if bad_ruins else "All ruins match ruins_whitelist",
            bad_ruins[:50],
        ))


def _evaluate_strict_l4_gates(
    *,
    report: VerificationReport,
    audit: dict[str, Any],
    scen_manifest: dict[str, Any] | None,
    has_campaign_manifest: bool,
    triggers: list[dict[str, Any]],
    reachable: set[int],
    expected_map_size: tuple[int, int] | list[int] | None = None,
) -> None:
    if not has_campaign_manifest:
        for gid in ("L4-SIGNAL", "L4-DIPLOMACY", "L4-MANIFEST_PARITY"):
            report.findings.append(GateFinding(
                gid, GateSeverity.HARD, GateStatus.COBERTURA_INDISPONIVEL,
                f"Missing campaign_manifest for {gid} in greenfield_strict",
            ))
        return

    if scen_manifest is None:
        for gid in ("L4-SIGNAL", "L4-DIPLOMACY", "L4-MANIFEST_PARITY"):
            report.findings.append(GateFinding(
                gid, GateSeverity.HARD, GateStatus.VIOLACAO_DEMONSTRADA,
                f"Target scenario could not be resolved in campaign_manifest for {gid}",
            ))
        return

    player_ai_files = audit.get("player_ai_files") or []

    # --- L4-SIGNAL: bidirectional (defconst NAME ID) + (event-detected trigger X) <-> reachable AI_SCRIPT_GOAL ---
    signal_issues: list[dict[str, Any]] = []
    trigger_signal_ids: set[int] = set()
    for tr in triggers:
        tid = tr.get("trigger_id", tr.get("idx"))
        if tid not in reachable:
            continue
        for eff in tr.get("effects") or []:
            if eff.get("name") == "AI_SCRIPT_GOAL" or eff.get("type") == _effect_id("AI_SCRIPT_GOAL", 10):
                gid_val = eff.get("ai_script_goal")
                if not isinstance(gid_val, int) or isinstance(gid_val, bool) or gid_val < 0:
                    signal_issues.append({"reason": "invalid_ai_script_goal", "trigger_idx": tr.get("idx"), "val": gid_val})
                else:
                    trigger_signal_ids.add(gid_val)

    per_listeners: list[tuple[int, str, int]] = []
    per_const_by_slot: dict[int, dict[str, int]] = {}
    for slot_idx, per_txt in enumerate(player_ai_files[:8], start=1):
        if not isinstance(per_txt, str) or not per_txt.strip():
            continue
        consts = {
            name: int(val)
            for name, val in re.findall(r"\(\s*defconst\s+([A-Za-z0-9_-]+)\s+(-?\d+)\s*\)", per_txt)
        }
        per_const_by_slot[slot_idx] = consts
        for ref in re.findall(r"\(\s*event-detected\s+trigger\s+([A-Za-z0-9_-]+)\s*\)", per_txt):
            if re.fullmatch(r"-?\d+", ref):
                per_listeners.append((slot_idx, ref, int(ref)))
            elif ref in consts:
                per_listeners.append((slot_idx, ref, consts[ref]))
            else:
                signal_issues.append({"reason": "missing_defconst_for_event_detected", "player": slot_idx, "signal": ref})

    per_listener_ids = {sig_id for _, _, sig_id in per_listeners}
    for slot_idx, ref, sig_id in per_listeners:
        if sig_id not in trigger_signal_ids:
            signal_issues.append({
                "reason": "unpaired_per_event_detected",
                "player": slot_idx,
                "signal": ref,
                "signal_id": sig_id,
            })

    for trig_sig_id in sorted(trigger_signal_ids):
        if trig_sig_id not in per_listener_ids:
            signal_issues.append({
                "reason": "unpaired_trigger_ai_script_goal",
                "signal_id": trig_sig_id,
            })

    # Manifest-declared signals or runtime: per beats
    declared_signals: dict[str, int | None] = {}
    if isinstance(scen_manifest.get("signals"), dict):
        for k, v in scen_manifest["signals"].items():
            declared_signals[str(k)] = int(v) if isinstance(v, int) else None
    beats = (scen_manifest.get("beat_graph") or {}).get("beats") or []
    has_per_beat = False
    for beat in beats:
        if beat.get("runtime") == "per":
            has_per_beat = True
        for sname in beat.get("signals") or []:
            declared_signals.setdefault(str(sname), None)

    for sname, expected_id in declared_signals.items():
        matched_id: int | None = None
        for slot_idx, ref, sig_id in per_listeners:
            if ref == sname or per_const_by_slot.get(slot_idx, {}).get(sname) == sig_id:
                if expected_id is None or sig_id == expected_id:
                    matched_id = sig_id
                    break
        if matched_id is None or matched_id not in trigger_signal_ids:
            signal_issues.append({"reason": "declared_signal_not_paired", "signal": sname, "expected_id": expected_id})

    if has_per_beat and not (per_listener_ids & trigger_signal_ids):
        signal_issues.append({"reason": "runtime_per_beat_missing_signal_bridge"})

    report.findings.append(GateFinding(
        "L4-SIGNAL", GateSeverity.HARD,
        GateStatus.VIOLACAO_DEMONSTRADA if signal_issues else GateStatus.PASS,
        "Unpaired or missing AI_SCRIPT_GOAL <-> event-detected signal bridge" if signal_issues else "Signal bridges paired",
        signal_issues,
    ))

    # --- L4-DIPLOMACY: initial manifest parity + symmetry + CHANGE_DIPLOMACY symmetry ---
    dip_issues: list[dict[str, Any]] = []
    scen_asym = bool(scen_manifest.get("asymmetric", False))
    manifest_players = scen_manifest.get("players") or []
    player_asym: dict[int, bool] = {
        int(mp["slot"]): bool(mp.get("asymmetric", False)) or scen_asym
        for mp in manifest_players
        if "slot" in mp
    }
    audit_players = {int(p["id"]): p for p in (audit.get("players") or []) if p.get("id")}

    for mp in manifest_players:
        slot = int(mp["slot"])
        ap = audit_players.get(slot)
        if ap is None:
            dip_issues.append({"reason": "missing_player_in_audit", "slot": slot})
            continue
        if slot == 1:
            continue
        dip_str = mp.get("diplomacy_with_p1")
        if dip_str:
            expected_dip = _DIP_STR_TO_INT.get(str(dip_str).lower())
            ap_dip = ap.get("diplomacy") or []
            p1_dip = (audit_players.get(1) or {}).get("diplomacy") or []
            if len(ap_dip) < 1 or ap_dip[0] != expected_dip:
                dip_issues.append({
                    "reason": "initial_diplomacy_with_p1_mismatch",
                    "slot": slot,
                    "expected": expected_dip,
                    "actual": ap_dip[0] if ap_dip else None,
                })
            if not player_asym.get(slot, scen_asym):
                if len(p1_dip) < slot or p1_dip[slot - 1] != expected_dip:
                    dip_issues.append({
                        "reason": "initial_p1_to_slot_diplomacy_mismatch",
                        "slot": slot,
                        "expected": expected_dip,
                        "actual": p1_dip[slot - 1] if len(p1_dip) >= slot else None,
                    })

    active_ids = sorted(pid for pid, ap in audit_players.items() if ap.get("active"))
    for i, pa in enumerate(active_ids):
        for pb in active_ids[i + 1 :]:
            if player_asym.get(pa, scen_asym) or player_asym.get(pb, scen_asym):
                continue
            d_ab = (audit_players[pa].get("diplomacy") or [])
            d_ba = (audit_players[pb].get("diplomacy") or [])
            val_ab = d_ab[pb - 1] if len(d_ab) >= pb else None
            val_ba = d_ba[pa - 1] if len(d_ba) >= pa else None
            if val_ab != val_ba:
                dip_issues.append({
                    "reason": "initial_diplomacy_asymmetric",
                    "pair": [pa, pb],
                    "a_to_b": val_ab,
                    "b_to_a": val_ba,
                })

    asym_beat_ids = {
        str(b.get("beat_id", "")).lower()
        for b in beats
        if b.get("asymmetric") and b.get("beat_id")
    }
    for tr in triggers:
        tname_low = str(tr.get("name") or "").lower()
        if scen_asym or tr.get("asymmetric") or any(bid in tname_low for bid in asym_beat_ids):
            continue
        changes: dict[tuple[int, int], int] = {}
        for eff in tr.get("effects") or []:
            if eff.get("name") == "CHANGE_DIPLOMACY" or eff.get("type") == _effect_id("CHANGE_DIPLOMACY", 1):
                if eff.get("mutual_diplomacy"):
                    continue
                src = eff.get("source_player")
                tgt = eff.get("target_player")
                dval = eff.get("diplomacy")
                if isinstance(dval, str):
                    dval = _DIP_STR_TO_INT.get(dval.strip().lower(), -1)
                if isinstance(src, int) and isinstance(tgt, int) and src != tgt:
                    changes[(src, tgt)] = int(dval) if isinstance(dval, int) else -1
        for (src, tgt), dval in changes.items():
            if player_asym.get(src, False) or player_asym.get(tgt, False):
                continue
            if changes.get((tgt, src)) != dval:
                dip_issues.append({
                    "reason": "trigger_diplomacy_asymmetric",
                    "trigger_idx": tr.get("idx"),
                    "trigger_name": tr.get("name"),
                    "from": src,
                    "to": tgt,
                    "diplomacy": dval,
                    "reverse_diplomacy": changes.get((tgt, src)),
                })

    report.findings.append(GateFinding(
        "L4-DIPLOMACY", GateSeverity.HARD,
        GateStatus.VIOLACAO_DEMONSTRADA if dip_issues else GateStatus.PASS,
        "Diplomacy mismatch or unpermitted asymmetry" if dip_issues else "Diplomacy parity and symmetry verified",
        dip_issues,
    ))

    # --- L4-MANIFEST_PARITY: roster, civ, arch, lock_civ, .per 6-difficulty & pop_cap ---
    parity_issues: list[dict[str, Any]] = []

    # Map size contract: binary == build intent (IR), size declared by the scenario, 480 justified
    act_size = [int(v) for v in (audit.get("map_size") or [0, 0])]
    if len(act_size) != 2 or act_size[0] != act_size[1] or act_size[0] <= 0:
        parity_issues.append({"reason": "map_size_not_square", "actual": act_size})
    if expected_map_size is not None and list(expected_map_size) != act_size:
        parity_issues.append({"reason": "map_size_build_mismatch", "expected": list(expected_map_size), "actual": act_size})
    if act_size and act_size[0] > 0:
        declared_sizes = {int(scen_manifest["map_size"])} if "map_size" in scen_manifest else set()
        declared_sizes |= {int(v) for v in (scen_manifest.get("allowed_map_sizes") or [])}
        if declared_sizes and act_size[0] not in declared_sizes:
            parity_issues.append({"reason": "map_size_not_declared", "declared": sorted(declared_sizes), "actual": act_size[0]})
        if act_size[0] == 480 and not str(scen_manifest.get("scale_480_justification") or "").strip():
            parity_issues.append({"reason": "missing_scale_480_justification", "actual": 480})

    audit_active = {int(p["id"]): p for p in (audit.get("players") or []) if p.get("active")}
    if manifest_players:
        manifest_by_slot = {int(mp["slot"]): mp for mp in manifest_players}
        if set(audit_active.keys()) != set(manifest_by_slot.keys()):
            parity_issues.append({
                "reason": "active_player_slots_mismatch",
                "expected": sorted(manifest_by_slot.keys()),
                "actual": sorted(audit_active.keys()),
            })
        for slot, mp in manifest_by_slot.items():
            ap = audit_active.get(slot)
            if ap is None:
                continue
            if str(ap.get("tribe_name") or "").strip() != str(mp["name"]).strip():
                parity_issues.append({
                    "reason": "tribe_name_mismatch",
                    "slot": slot,
                    "expected": mp["name"],
                    "actual": ap.get("tribe_name"),
                })
            exp_civ = _resolve_civ_canonical(mp["civilization"])
            act_civ = _resolve_civ_canonical(ap.get("civilization"))
            if exp_civ != act_civ:
                parity_issues.append({
                    "reason": "civilization_mismatch",
                    "slot": slot,
                    "expected": exp_civ,
                    "actual": act_civ,
                })
            exp_arch = _resolve_civ_canonical(mp.get("architecture_set") or mp["civilization"])
            act_arch = _resolve_civ_canonical(ap.get("architecture_set"))
            if mp.get("architecture_set") or act_arch is not None:
                if exp_arch != act_arch:
                    parity_issues.append({
                        "reason": "architecture_set_mismatch",
                        "slot": slot,
                        "expected": exp_arch,
                        "actual": act_arch,
                    })
            if ap.get("lock_civ") is not True:
                parity_issues.append({
                    "reason": "lock_civ_not_true",
                    "slot": slot,
                    "actual": ap.get("lock_civ"),
                })

    diff_matrix = scen_manifest.get("difficulty_matrix") or {}
    if diff_matrix:
        expanded_matrix = _expand_difficulty_matrix(diff_matrix)
        expected_pop_cap = max(int(cfg["ai_pop_cap"]) for cfg in diff_matrix.values())

        primary_slot: int | None = None
        for mp in manifest_players:
            if mp.get("role") == "primary_enemy":
                primary_slot = int(mp["slot"])
                break
        if primary_slot is None:
            for mp in manifest_players:
                if mp.get("role") != "human":
                    primary_slot = int(mp["slot"])
                    break
        if primary_slot is None:
            for pid, ap in sorted(audit_active.items()):
                if not ap.get("human"):
                    primary_slot = pid
                    break

        if primary_slot is not None:
            ap_primary = audit_active.get(primary_slot)
            if ap_primary is None or ap_primary.get("population_cap") != expected_pop_cap:
                parity_issues.append({
                    "reason": "primary_ai_pop_cap_mismatch",
                    "slot": primary_slot,
                    "expected": expected_pop_cap,
                    "actual": ap_primary.get("population_cap") if ap_primary else None,
                })

            per_txt = player_ai_files[primary_slot - 1] if (primary_slot - 1) < len(player_ai_files) else ""
            if not isinstance(per_txt, str) or not per_txt.strip():
                parity_issues.append({"reason": "missing_primary_ai_per_text", "slot": primary_slot})
            else:
                if re.search(r"#load-if-defined\s+DIFFICULTY-STANDARD\b", per_txt):
                    parity_issues.append({"reason": "forbidden_difficulty_standard_symbol", "slot": primary_slot})
                for diff_key in DIFFICULTY_ORDER:
                    sym = DIFFICULTY_PER_SYMBOLS[diff_key]
                    cfg = expanded_matrix[diff_key]
                    blk_match = re.search(
                        rf"#load-if-defined\s+{re.escape(sym)}\b(.*?)#end-if",
                        per_txt,
                        flags=re.DOTALL,
                    )
                    if not blk_match:
                        parity_issues.append({"reason": "missing_difficulty_per_block", "slot": primary_slot, "symbol": sym})
                        continue
                    blk = blk_match.group(1)
                    exp_cap = int(cfg["ai_pop_cap"])
                    exp_sec = int(cfg["first_attack_sec"])
                    if not re.search(rf"\(\s*defconst\s+AI-POP-CAP\s+{exp_cap}\s*\)", blk):
                        parity_issues.append({
                            "reason": "per_ai_pop_cap_mismatch",
                            "slot": primary_slot,
                            "symbol": sym,
                            "expected": exp_cap,
                        })
                    if not re.search(rf"\(\s*game-time\s*>\s*{exp_sec}\s*\)", blk):
                        parity_issues.append({
                            "reason": "per_first_attack_sec_mismatch",
                            "slot": primary_slot,
                            "symbol": sym,
                            "expected": exp_sec,
                        })
                    from aoe2_factory.compiler.ai_per import attack_group_size  # lazy: compiler imports verifier

                    exp_grp = attack_group_size(float(cfg.get("wave_size_scale", 1.0)))
                    if not re.search(rf"sn-maximum-attack-group-size\s+{exp_grp}\b", blk):
                        parity_issues.append({
                            "reason": "per_wave_size_mismatch",
                            "slot": primary_slot,
                            "symbol": sym,
                            "expected_attack_group": exp_grp,
                        })
                if not re.search(r"\(\s*population\s*<\s*AI-POP-CAP\s*\)", per_txt):
                    parity_issues.append({"reason": "per_ai_pop_cap_not_consumed", "slot": primary_slot})

    report.findings.append(GateFinding(
        "L4-MANIFEST_PARITY", GateSeverity.HARD,
        GateStatus.VIOLACAO_DEMONSTRADA if parity_issues else GateStatus.PASS,
        "Manifest parity violation(s)" if parity_issues else "Player roster, .per 6-difficulty matrix, and pop_cap match manifest",
        parity_issues,
    ))


def verify_scenario_audit(
    audit: dict[str, Any],
    *,
    build_mode: str = "release",
    audit_scope: str = "legacy_static",  # "legacy_static" | "greenfield_strict"
    max_objects: int = 20000,
    require_difficulty: bool = True,
    protected_unit_ids: set[int] | None = None,
    external_trigger_roots: set[int] | None = None,
    xs_whitelist: set[str] | None = None,
    npz_path: Path | str | None = None,
    map_spec: dict[str, Any] | None = None,
    campaign_manifest: dict[str, Any] | None = None,
    allow_unassigned_starting_age: bool = False,
    enum_snapshot: dict[str, Any] | None = None,
    biome_profile: dict[str, Any] | str | None = None,
    seed_bundle: dict[str, int] | None = None,
    expected_map_size: tuple[int, int] | list[int] | None = None,
) -> VerificationReport:
    """Evaluate HARD static gates (L3, L4-01..L4-12, L4-SIGNAL, L4-DIPLOMACY, L4-MANIFEST_PARITY, G5-01/G5-03)."""
    if audit_scope not in VALID_AUDIT_SCOPES:
        raise ValueError(f"Unsupported audit_scope: {audit_scope!r}; expected one of {sorted(VALID_AUDIT_SCOPES)}")

    snapshot = enum_snapshot if enum_snapshot is not None else load_default_enum_snapshot()
    enums = snapshot.get("enums", {})
    valid_starting_ages = {int(v) for v in (enums.get("StartingAge") or {
        "DARK_AGE": 2, "FEUDAL_AGE": 3, "CASTLE_AGE": 4, "IMPERIAL_AGE": 5, "POST_IMPERIAL_AGE": 6
    }).values()}
    if allow_unassigned_starting_age:
        valid_starting_ages.add(-1)

    valid_difficulty_levels = {int(v) for v in (enums.get("DifficultyLevel") or {}).values()} or VALID_DIFFICULTY_LEVELS

    report = VerificationReport(source=audit.get("source", "<unknown>"), build_mode=build_mode)
    triggers: list[dict[str, Any]] = audit.get("triggers", [])
    players: list[dict[str, Any]] = audit.get("players", [])
    units: dict[str, Any] = audit.get("units", {})
    ext_roots = external_trigger_roots or set()
    allowed_xs = xs_whitelist if xs_whitelist is not None else DEFAULT_XS_WHITELIST
    reachable = _reachable_triggers(triggers, ext_roots)

    has_campaign_manifest = isinstance(campaign_manifest, dict)
    scen_manifest = _resolve_scenario_manifest(campaign_manifest, map_spec, audit) if has_campaign_manifest else None

    if audit_scope == "greenfield_strict":
        _evaluate_l3_gates(
            report=report,
            audit=audit,
            npz_path=npz_path,
            map_spec=map_spec,
            enums=enums,
            triggers=triggers,
            reachable=reachable,
            biome_profile=biome_profile,
            seed_bundle=seed_bundle,
        )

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
                if dval not in valid_difficulty_levels:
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

    # L4-04: Unreachable disabled triggers, debug/test names, and exact XS SCRIPT signature
    l4_04_locs = []
    xs_trigger_count = 0
    for tr in triggers:
        tid = tr.get("trigger_id", tr.get("idx"))
        tname = tr.get("name") or ""
        conds = tr.get("conditions", []) or []
        effs = tr.get("effects", []) or []
        is_deprecated_tombstone = tname.startswith("[DEPRECATED]") and not tr.get("enabled") and not effs
        if is_deprecated_tombstone:
            continue
        if tname == "XS SCRIPT":
            is_valid_xs = (
                tr.get("enabled") is False
                and tr.get("looping") is False
                and len(conds) == 0
                and len(effs) == 1
                and (effs[0].get("name") == "SCRIPT_CALL" or effs[0].get("type") == 55)
            )
            if is_valid_xs:
                xs_trigger_count += 1
                if xs_trigger_count > 1:
                    l4_04_locs.append({"idx": tr.get("idx"), "name": tname, "reason": "duplicate_xs_script_trigger"})
            else:
                l4_04_locs.append({"idx": tr.get("idx"), "name": tname, "reason": "invalid_xs_script_signature"})
            continue
        if (not tr.get("enabled") and tid not in reachable) or any(m in tname.upper() for m in ("TESTING", "TRIGGER 0")):
            l4_04_locs.append({"idx": tr.get("idx"), "name": tname})
    report.findings.append(GateFinding(
        "L4-04",
        GateSeverity.HARD,
        GateStatus.VIOLACAO_DEMONSTRADA if l4_04_locs else GateStatus.PASS,
        "Orphan, test-named, or invalid XS SCRIPT triggers found" if l4_04_locs else "All triggers reachable and clean",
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

    # L4-09: Valid player starting_age (2..6 from snapshot, plus -1 only if allow_unassigned_starting_age=True)
    l4_09_locs = [
        {"player": p.get("id"), "starting_age": p.get("starting_age")}
        for p in players
        if p.get("active") and p.get("starting_age") not in valid_starting_ages
    ]
    report.findings.append(GateFinding(
        "L4-09",
        GateSeverity.HARD,
        GateStatus.VIOLACAO_DEMONSTRADA if l4_09_locs else GateStatus.PASS,
        "Invalid player starting_age (must be 2..6)" if l4_09_locs else "All active player starting_age values valid",
        l4_09_locs,
    ))

    # L4-10: Ghost AI, object budget, and per-slot embedded .per in greenfield_strict
    ai_names = audit.get("ai_names", [])
    player_ai_files = audit.get("player_ai_files", [])
    embedded_ai_count = audit.get("embedded_ai_count", 0)
    effective_max_objects = max_objects
    if isinstance(scen_manifest, dict):
        manifest_max = (scen_manifest.get("object_budget") or {}).get("max_total_objects")
        if isinstance(manifest_max, int):
            effective_max_objects = min(max_objects, manifest_max)

    builtin_ai = {"promi", "none", "random", "standard"}
    l4_10_issues: list[dict[str, Any]] = []

    if audit_scope == "greenfield_strict" and not has_campaign_manifest:
        report.findings.append(GateFinding(
            "L4-10", GateSeverity.HARD, GateStatus.COBERTURA_INDISPONIVEL,
            "Missing campaign_manifest for L4-10 in greenfield_strict",
        ))
    else:
        for i, name in enumerate(ai_names[:8]):
            if isinstance(name, str) and name.strip() and name.strip().lower() not in builtin_ai:
                has_slot_per = i < len(player_ai_files) and isinstance(player_ai_files[i], str) and bool(player_ai_files[i].strip())
                if embedded_ai_count == 0 or (player_ai_files and not has_slot_per):
                    l4_10_issues.append({"player": i + 1, "ai_name": name, "reason": "ghost_ai_without_embedded_per"})

        if audit_scope == "greenfield_strict":
            manifest_players = (scen_manifest or {}).get("players") or []
            manifest_by_slot = {int(mp["slot"]): mp for mp in manifest_players if "slot" in mp}
            for p in players:
                if not p.get("active"):
                    continue
                slot = int(p.get("id", 0) or 0)
                if slot <= 0 or slot > 8:
                    continue
                mp = manifest_by_slot.get(slot, {})
                is_human = bool(p.get("human")) or mp.get("role") == "human"
                if is_human:
                    continue
                aname = ai_names[slot - 1] if (slot - 1) < len(ai_names) else ""
                per_txt = player_ai_files[slot - 1] if (slot - 1) < len(player_ai_files) else ""
                needs_embedded = bool(mp) or (isinstance(aname, str) and aname.strip().lower() not in builtin_ai)
                if needs_embedded:
                    if not isinstance(aname, str) or not aname.strip():
                        l4_10_issues.append({"player": slot, "reason": "missing_ai_name"})
                    elif mp.get("ai_file"):
                        exp_ai = str(mp["ai_file"]).strip()
                        if aname.strip() not in {exp_ai, Path(exp_ai).stem}:
                            l4_10_issues.append({"player": slot, "reason": "ai_name_mismatch", "expected": exp_ai, "actual": aname})
                    if not isinstance(per_txt, str) or not per_txt.strip():
                        l4_10_issues.append({"player": slot, "reason": "missing_embedded_per_text"})

        total_obj = units.get("total_count", 0)
        if total_obj > effective_max_objects:
            l4_10_issues.append({"total_objects": total_obj, "max_objects": effective_max_objects})
        report.findings.append(GateFinding(
            "L4-10",
            GateSeverity.HARD,
            GateStatus.VIOLACAO_DEMONSTRADA if l4_10_issues else GateStatus.PASS,
            "Ghost AI, missing embedded .per, or object budget exceeded" if l4_10_issues else f"Object budget & AI OK ({total_obj}/{effective_max_objects})",
            l4_10_issues,
        ))

    # L4-11: Dependency anti-softlock (reachable guard trigger with loss condition AND terminal effect)
    if protected_unit_ids:
        trig_by_id = {tr.get("trigger_id", tr.get("idx")): tr for tr in triggers}
        owner_by_ref = {
            int(u["reference_id"]): int(u.get("player", -1))
            for u in (audit.get("units_detail") or [])
            if isinstance(u.get("reference_id"), int)
        }

        def _fires_unconditionally(tr_obj: dict[str, Any]) -> bool:
            return all(c.get("name") == "TIMER" for c in (tr_obj.get("conditions") or []))

        def _ends_mission_against(tr_obj: dict[str, Any], owner: int, depth: int = 0) -> bool:
            """Terminal = the mission ends with the protected unit's owner losing: DECLARE_VICTORY for
            another player, directly or via ACTIVATE_TRIGGER into a trigger with no blocking conditions."""
            if depth > 4:
                return False
            for eff in tr_obj.get("effects", []) or []:
                ename = eff.get("name")
                if ename == "DECLARE_VICTORY":
                    src = eff.get("source_player")
                    if isinstance(src, int) and src > 0 and src != owner:
                        return True
                if ename == "ACTIVATE_TRIGGER":
                    nxt = trig_by_id.get(eff.get("trigger_id", -1))
                    if nxt is not None and _fires_unconditionally(nxt) and _ends_mission_against(nxt, owner, depth + 1):
                        return True
            return False

        guarded_ids: set[int] = set()
        for tr in triggers:
            tid = tr.get("trigger_id", tr.get("idx"))
            if tid not in reachable:
                continue
            for c in tr.get("conditions", []) or []:
                if c.get("name") in {"DESTROY_OBJECT", "OWN_FEWER_OBJECTS"}:
                    uobj = c.get("unit_object")
                    if isinstance(uobj, int) and uobj >= 0:
                        # Without units_detail (legacy_static) the owner defaults to the human player P1,
                        # whose hero/citadel are the protected objectives.
                        if _ends_mission_against(tr, owner_by_ref.get(uobj, 1)):
                            guarded_ids.add(uobj)
        unguarded = sorted(protected_unit_ids - guarded_ids)
        report.findings.append(GateFinding(
            "L4-11",
            GateSeverity.HARD,
            GateStatus.VIOLACAO_DEMONSTRADA if unguarded else GateStatus.PASS,
            "Protected objective units lack reachable terminal guard trigger" if unguarded else "All protected units guarded",
            unguarded,
        ))
    else:
        report.findings.append(GateFinding("L4-11", GateSeverity.HARD, GateStatus.PASS, "No protected unit IDs declared"))

    # L4-12: Release zero-debug & full XS whitelist tokenization
    l4_12_locs = []
    for tr in triggers:
        tname = (tr.get("name") or "").upper()
        if build_mode == "release" and any(tag in tname for tag in ("[DEBUG]", "[JUMP]")):
            l4_12_locs.append({"idx": tr.get("idx"), "reason": "debug_trigger_name"})
        for eff in tr.get("effects", []):
            scall = eff.get("script_call")
            if isinstance(scall, str) and scall.strip():
                bad_reasons = _validate_script_call(scall, allowed_xs)
                if bad_reasons:
                    l4_12_locs.append({"idx": tr.get("idx"), "script_call": scall, "reasons": bad_reasons})
    xs_body = audit.get("xs_script", "")
    if isinstance(xs_body, str) and xs_body.strip():
        l4_12_locs.extend(_validate_xs_script_body(xs_body, allowed_xs, build_mode))
    report.findings.append(GateFinding(
        "L4-12",
        GateSeverity.HARD,
        GateStatus.VIOLACAO_DEMONSTRADA if l4_12_locs else GateStatus.PASS,
        "Debug artifacts or non-whitelisted XS calls found" if l4_12_locs else "Clean release XS/debug check",
        l4_12_locs,
    ))

    if audit_scope == "greenfield_strict":
        _evaluate_strict_l4_gates(
            report=report,
            audit=audit,
            scen_manifest=scen_manifest,
            has_campaign_manifest=has_campaign_manifest,
            triggers=triggers,
            reachable=reachable,
            expected_map_size=expected_map_size,
        )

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
