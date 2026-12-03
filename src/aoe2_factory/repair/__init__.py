"""Track B transactional patcher and Strangler subsystem recompiler with identity preservation (Phase 2)."""

from aoe2_factory.repair.mask import build_contractual_mask, verify_bfs_reachability_diff
from aoe2_factory.repair.patcher import apply_repair_patch

__all__ = [
    "apply_repair_patch",
    "build_contractual_mask",
    "verify_bfs_reachability_diff",
]
