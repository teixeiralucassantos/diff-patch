"""Parses a unified diff back into hunks and applies them to a source
text - verifying every context and deleted line actually matches the
source exactly before changing anything, rather than blindly trusting
the hunk's recorded line numbers (which is what lets a patch meant for
a slightly different version of a file fail loudly instead of
silently corrupting the wrong lines).
"""

from __future__ import annotations

import re
from dataclasses import dataclass

__all__ = ["Hunk", "PatchError", "apply_patch", "parse_patch"]


class PatchError(ValueError):
    pass


@dataclass(frozen=True)
class Hunk:
    a_start: int  # 0-indexed
    a_count: int
    b_start: int
    b_count: int
    lines: tuple[tuple[str, str], ...]  # (' '|'-'|'+', text) pairs, in hunk order


_HUNK_HEADER = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")


def parse_patch(patch_text: str) -> list[Hunk]:
    lines = patch_text.split("\n")
    if lines and lines[-1] == "":
        lines.pop()  # trailing newline from unified_diff's own join

    hunks: list[Hunk] = []
    i = 0
    # Only the two known file-header lines are skipped unconditionally
    # - anything else before the first hunk is a malformed patch, not
    # silently-ignorable noise.
    if i < len(lines) and lines[i].startswith("--- "):
        i += 1
    if i < len(lines) and lines[i].startswith("+++ "):
        i += 1

    while i < len(lines):
        match = _HUNK_HEADER.match(lines[i])
        if not match:
            raise PatchError(f"expected a hunk header, got: {lines[i]!r}")
        a_start = int(match.group(1)) - 1
        a_count = int(match.group(2)) if match.group(2) is not None else 1
        b_start = int(match.group(3)) - 1
        b_count = int(match.group(4)) if match.group(4) is not None else 1
        i += 1

        body: list[tuple[str, str]] = []
        while i < len(lines) and not lines[i].startswith("@@"):
            line = lines[i]
            if not line or line[0] not in " -+":
                raise PatchError(f"invalid hunk line (must start with ' ', '-' or '+'): {line!r}")
            body.append((line[0], line[1:]))
            i += 1

        hunks.append(Hunk(a_start, a_count, b_start, b_count, tuple(body)))
    return hunks


def apply_patch(source: list[str], patch_text: str) -> list[str]:
    hunks = parse_patch(patch_text)
    result: list[str] = []
    cursor = 0  # how far into `source` we've already copied

    for hunk in hunks:
        if hunk.a_start < cursor:
            raise PatchError("hunks overlap or are out of order")
        # Everything between the end of the previous hunk and the
        # start of this one is copied through unchanged.
        result.extend(source[cursor:hunk.a_start])
        cursor = hunk.a_start

        for kind, text in hunk.lines:
            if kind == " ":
                if cursor >= len(source) or source[cursor] != text:
                    raise PatchError(
                        f"context mismatch at line {cursor + 1}: "
                        f"expected {text!r}, found {source[cursor] if cursor < len(source) else '<end of file>'!r}"
                    )
                result.append(text)
                cursor += 1
            elif kind == "-":
                if cursor >= len(source) or source[cursor] != text:
                    raise PatchError(
                        f"delete mismatch at line {cursor + 1}: "
                        f"expected to remove {text!r}, found "
                        f"{source[cursor] if cursor < len(source) else '<end of file>'!r}"
                    )
                cursor += 1
            else:  # "+"
                result.append(text)

    result.extend(source[cursor:])
    return result
