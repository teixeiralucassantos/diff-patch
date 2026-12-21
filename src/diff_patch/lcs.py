"""Longest common subsequence between two line lists, via the
standard O(n*m) dynamic-programming table - computed once and then
walked backwards to produce an edit script of ``equal``/``delete``/
``insert`` opcodes, the same shape `difflib` uses internally, built
from scratch here rather than delegating to it.
"""

from __future__ import annotations

__all__ = ["Opcode", "compute_opcodes"]

Opcode = tuple[str, int, int, int, int]  # (tag, a_start, a_end, b_start, b_end)


def _lcs_table(a: list[str], b: list[str]) -> list[list[int]]:
    n, m = len(a), len(b)
    table = [[0] * (m + 1) for _ in range(n + 1)]
    for i in range(n - 1, -1, -1):
        for j in range(m - 1, -1, -1):
            if a[i] == b[j]:
                table[i][j] = 1 + table[i + 1][j + 1]
            else:
                table[i][j] = max(table[i + 1][j], table[i][j + 1])
    return table


def compute_opcodes(a: list[str], b: list[str]) -> list[Opcode]:
    """Describe how to turn ``a`` into ``b`` as a list of opcodes,
    each covering a contiguous range of both sequences, in order, with
    no gaps and no overlaps - exactly as ``difflib.SequenceMatcher``
    promises, which is also what the diff and patch logic built on top
    of this module relies on."""
    table = _lcs_table(a, b)
    raw: list[tuple[str, int, int]] = []  # (tag, a_index, b_index) per step
    i = j = 0
    n, m = len(a), len(b)
    while i < n and j < m:
        if a[i] == b[j]:
            raw.append(("equal", i, j))
            i += 1
            j += 1
        elif table[i + 1][j] >= table[i][j + 1]:
            raw.append(("delete", i, j))
            i += 1
        else:
            raw.append(("insert", i, j))
            j += 1
    while i < n:
        raw.append(("delete", i, j))
        i += 1
    while j < m:
        raw.append(("insert", i, j))
        j += 1

    return _merge_consecutive(raw, n, m)


def _merge_consecutive(raw: list[tuple[str, int, int]], n: int, m: int) -> list[Opcode]:
    """Collapse consecutive steps of the same tag into one opcode
    range - the step-by-step walk above naturally produces one entry
    per single line, which would otherwise make every opcode cover
    exactly one line regardless of how long a real run of
    equal/inserted/deleted lines actually is."""
    if not raw:
        return []

    opcodes: list[Opcode] = []
    current_tag, a_start, b_start = raw[0]
    a_pos, b_pos = a_start, b_start

    def advance(tag: str, a_index: int, b_index: int) -> None:
        nonlocal a_pos, b_pos
        if tag in ("equal", "delete"):
            a_pos = a_index + 1
        if tag in ("equal", "insert"):
            b_pos = b_index + 1

    advance(current_tag, a_start, b_start)

    for tag, a_index, b_index in raw[1:]:
        if tag == current_tag:
            advance(tag, a_index, b_index)
            continue
        opcodes.append((current_tag, a_start, a_pos, b_start, b_pos))
        current_tag, a_start, b_start = tag, a_index, b_index
        a_pos, b_pos = a_start, b_start
        advance(tag, a_index, b_index)

    opcodes.append((current_tag, a_start, a_pos, b_start, b_pos))
    return opcodes
