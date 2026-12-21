"""Unified-diff generation (LCS-based) and patch application, from scratch."""

from .diff import unified_diff
from .lcs import compute_opcodes
from .patch import Hunk, PatchError, apply_patch, parse_patch

__version__ = "0.1.0"

__all__ = [
    "Hunk",
    "PatchError",
    "apply_patch",
    "compute_opcodes",
    "parse_patch",
    "unified_diff",
]
