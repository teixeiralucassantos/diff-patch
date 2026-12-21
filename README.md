# diff-patch

Unified-diff generation and patch application, built from scratch: a
line-based LCS diff algorithm, unified-diff formatting with context
and hunk merging, and a patch parser/applier that verifies every
context and deleted line before changing anything.

## Decisions worth knowing

- **The LCS is computed with a standard O(n\*m) dynamic-programming
  table**, walked backward to produce consecutive-run-merged opcodes
  (`equal`/`delete`/`insert`) - the same shape `difflib.SequenceMatcher`
  exposes, built independently rather than wrapping it.
- **Hunks merge when their context windows would overlap.** Two
  single-line changes far apart in a file produce two separate `@@`
  hunks; two changes close enough together (within `2 * context` lines
  of each other) merge into one hunk, showing the connecting unchanged
  lines once instead of duplicating them across two hunks - this is
  exactly what real `diff -u` output does, and it's the part of this
  project most likely to have a subtle off-by-one, so both the "stays
  separate" and "merges" cases are tested directly, with their hunk
  counts checked explicitly rather than just round-tripping.
- **`apply_patch` verifies every context line and every deleted line
  against the actual source before accepting it**, raising
  `PatchError` with the exact line number and the mismatched text on
  the first disagreement. A patch is a description of an *expected*
  before-and-after, not a blind sequence of line-number operations -
  applying it to content that has since drifted must fail loudly
  rather than silently corrupt the wrong lines.
- **A real parsing bug was found and fixed by a failing test, not just
  smoke-testing**: `parse_patch` originally skipped *any* line before
  the first `@@` header that didn't itself start with `@@`, meaning a
  genuinely malformed patch (garbage in place of a hunk header) was
  silently treated as pre-header noise and produced zero hunks instead
  of raising. Fixed by only skipping the two specific, known `--- `/
  `+++ ` file-header lines, and treating anything else found there as
  an error.

## Usage

```python
from diff_patch import unified_diff, apply_patch

patch_text = unified_diff(original_lines, edited_lines, "a.py", "b.py")
reconstructed = apply_patch(original_lines, patch_text)
assert reconstructed == edited_lines
```

## Tests

`pytest` (28 tests) plus an end-to-end demo diffing and patching a
realistic small code edit, including a drifted-source rejection and a
corrupted-patch rejection.

- `test_distant_changes_produce_two_hunks` and
  `test_nearby_changes_merge_into_one_hunk` are the direct regression
  coverage for the hunk-merging boundary.
- `test_malformed_hunk_header_is_rejected` is the regression test that
  caught the parsing bug described above - it failed against the
  original implementation (`DID NOT RAISE PatchError`) before the fix.
- `test_random_edits_always_round_trip` fuzzes 100 randomized
  before/after line-list pairs (random inserts and deletes, random
  context widths) and confirms diff-then-patch always reconstructs the
  target exactly - the only real way to gain confidence that opcode
  generation, hunk grouping, and patch application never drift out of
  sync with each other beyond a handful of hand-picked examples.

## Known limitations

- Line-based only, with no distinction for a missing trailing newline
  at end-of-file (unlike real `diff`'s `\ No newline at end of file`
  marker) - every line is treated uniformly.
- No support for multi-file patches, renames, or binary diffs.
- `apply_patch` requires hunks to appear in non-overlapping,
  increasing order (as any real diff output does) - it does not
  attempt to re-locate a hunk whose recorded line numbers don't match
  the actual source (no "fuzzy" patching).
