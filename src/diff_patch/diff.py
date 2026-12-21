"""Formats LCS opcodes as a unified diff (the ``diff -u`` / ``.patch``
format): each changed region gets ``context`` lines of unchanged text
on either side, and two changed regions whose context windows would
overlap or touch are merged into a single hunk - producing one hunk
with the unchanged lines *between* the two changes shown once, instead
of two separate hunks that would otherwise duplicate them.
"""

from __future__ import annotations

from .lcs import Opcode, compute_opcodes

__all__ = ["unified_diff"]


def unified_diff(
    a: list[str],
    b: list[str],
    from_file: str = "a",
    to_file: str = "b",
    context: int = 3,
) -> str:
    opcodes = compute_opcodes(a, b)
    changed = [op for op in opcodes if op[0] != "equal"]
    if not changed:
        return ""

    groups = _group_opcodes(opcodes, context)
    lines = [f"--- {from_file}", f"+++ {to_file}"]
    for group in groups:
        lines.extend(_format_hunk(group, a, b))
    return "\n".join(lines) + "\n"


def _group_opcodes(opcodes: list[Opcode], context: int) -> list[list[Opcode]]:
    """Walk the opcodes, clipping each ``equal`` run's leading/trailing
    edge down to at most ``context`` lines, and starting a new hunk
    group only when an ``equal`` run is long enough (more than
    ``2 * context``) to fully separate the surrounding changes -
    anything shorter stays attached as shared context between them.
    """
    groups: list[list[Opcode]] = []
    current: list[Opcode] = []

    for index, op in enumerate(opcodes):
        tag, a_start, a_end, b_start, b_end = op
        if tag != "equal":
            current.append(op)
            continue

        length = a_end - a_start
        is_first = index == 0
        is_last = index == len(opcodes) - 1

        if is_first:
            # Only the trailing `context` lines of this leading equal
            # run matter, as context for whatever change follows it.
            clipped_start = max(a_start, a_end - context)
            if clipped_start < a_end:
                current.append(("equal", clipped_start, a_end, b_start + (clipped_start - a_start), b_end))
            continue

        if is_last:
            clipped_end = min(a_end, a_start + context)
            if clipped_end > a_start:
                current.append(("equal", a_start, clipped_end, b_start, b_start + (clipped_end - a_start)))
            if current:
                groups.append(current)
                current = []
            continue

        if length > 2 * context:
            # Enough unchanged lines to end the current hunk (keeping
            # only its trailing context) and start a fresh one later
            # (keeping only its leading context) - this equal run is
            # genuinely shared by neither change's visible window.
            current.append(("equal", a_start, a_start + context, b_start, b_start + context))
            groups.append(current)
            current = [("equal", a_end - context, a_end, b_end - context, b_end)]
        else:
            # Short enough to keep both changes in the same hunk,
            # shown once as the connecting context between them.
            current.append(op)

    if current:
        groups.append(current)
    return groups


def _format_hunk(group: list[Opcode], a: list[str], b: list[str]) -> list[str]:
    a_start = min(op[1] for op in group)
    a_end = max(op[2] for op in group)
    b_start = min(op[3] for op in group)
    b_end = max(op[4] for op in group)

    header = (
        f"@@ -{a_start + 1},{a_end - a_start} "
        f"+{b_start + 1},{b_end - b_start} @@"
    )
    lines = [header]
    for tag, a_s, a_e, b_s, b_e in group:
        if tag == "equal":
            lines.extend(f" {line}" for line in a[a_s:a_e])
        else:
            if tag in ("delete", "replace"):
                lines.extend(f"-{line}" for line in a[a_s:a_e])
            if tag in ("insert", "replace"):
                lines.extend(f"+{line}" for line in b[b_s:b_e])
    return lines
