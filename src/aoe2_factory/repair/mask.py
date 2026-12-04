"""Contractual spatial mask and 2D BFS reachability diff for safe scenario repair."""

from __future__ import annotations

from collections import deque
from typing import Any


def build_contractual_mask(
    audit: dict[str, Any],
    *,
    margin: int = 2,
    extra_points: list[tuple[int, int]] | None = None,
    map_tiles: list[dict[str, int]] | None = None,
) -> dict[str, Any]:
    """Build a set of (x, y) coordinates protected from cosmetic terrain/layer edits.

    Protects:
    - Trigger condition area rectangles (expanded by ``margin``)
    - Explicit ``extra_points`` such as unit/building footprints (expanded by 1)
    - Steep elevation transitions when ``map_tiles`` is supplied
    """
    map_size = audit.get("map_size") or [0, 0]
    width = int(map_size[0])
    height = int(map_size[1])
    protected: set[tuple[int, int]] = set()
    counts = {"trigger_area": 0, "extra_point": 0, "elevation_slope": 0}

    def _add_rect(x1: int, y1: int, x2: int, y2: int, pad: int, key: str) -> None:
        lo_x = max(0, min(x1, x2) - pad)
        hi_x = min(width - 1, max(x1, x2) + pad)
        lo_y = max(0, min(y1, y2) - pad)
        hi_y = min(height - 1, max(y1, y2) + pad)
        for x in range(lo_x, hi_x + 1):
            for y in range(lo_y, hi_y + 1):
                if (x, y) not in protected:
                    protected.add((x, y))
                    counts[key] += 1

    for trig in audit.get("triggers", []):
        for cond in trig.get("conditions", []):
            area = cond.get("area")
            if isinstance(area, (list, tuple)) and len(area) == 4:
                ax1, ay1, ax2, ay2 = (int(v) for v in area)
                if ax1 >= 0 and ay1 >= 0 and ax2 >= 0 and ay2 >= 0:
                    _add_rect(ax1, ay1, ax2, ay2, margin, "trigger_area")

    for px, py in extra_points or []:
        _add_rect(int(px), int(py), int(px), int(py), 1, "extra_point")

    if map_tiles and width > 0 and height > 0:
        elev_grid: dict[tuple[int, int], int] = {
            (int(t["x"]), int(t["y"])): int(t.get("elevation", 0)) for t in map_tiles
        }
        for (tx, ty), elev in elev_grid.items():
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nb = elev_grid.get((tx + dx, ty + dy))
                if nb is not None and nb != elev:
                    _add_rect(tx, ty, tx, ty, 1, "elevation_slope")
                    break

    return {
        "width": width,
        "height": height,
        "protected": protected,
        "counts": counts,
    }


def _bfs_component(grid: list[list[bool]], start: tuple[int, int]) -> set[tuple[int, int]]:
    height = len(grid)
    width = len(grid[0]) if height else 0
    sx, sy = start
    if not (0 <= sx < width and 0 <= sy < height) or not grid[sy][sx]:
        return set()
    visited: set[tuple[int, int]] = {(sx, sy)}
    queue: deque[tuple[int, int]] = deque([(sx, sy)])
    while queue:
        cx, cy = queue.popleft()
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nx, ny = cx + dx, cy + dy
            if 0 <= nx < width and 0 <= ny < height and grid[ny][nx] and (nx, ny) not in visited:
                visited.add((nx, ny))
                queue.append((nx, ny))
    return visited


def verify_bfs_reachability_diff(
    before_passable: list[list[bool]],
    after_passable: list[list[bool]],
    anchors: list[tuple[int, int]],
) -> dict[str, Any]:
    """Ensure all previously connected anchor pairs remain connected after a terrain edit."""
    before_comps = [_bfs_component(before_passable, a) for a in anchors]
    after_comps = [_bfs_component(after_passable, a) for a in anchors]

    broken_pairs: list[tuple[tuple[int, int], tuple[int, int]]] = []
    for i, a in enumerate(anchors):
        for j in range(i + 1, len(anchors)):
            b = anchors[j]
            was_connected = b in before_comps[i]
            is_connected = b in after_comps[i]
            if was_connected and not is_connected:
                broken_pairs.append((a, b))

    return {
        "ok": len(broken_pairs) == 0,
        "broken_pairs": broken_pairs,
        "before_reachable_counts": [len(c) for c in before_comps],
        "after_reachable_counts": [len(c) for c in after_comps],
    }
