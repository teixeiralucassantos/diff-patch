import random

import pytest

from diff_patch.diff import unified_diff
from diff_patch.patch import PatchError, apply_patch, parse_patch


class TestUnifiedDiff:
    def test_no_changes_produces_empty_diff(self):
        a = ["one", "two", "three"]
        assert unified_diff(a, a) == ""

    def test_diff_has_correct_headers(self):
        result = unified_diff(["a"], ["b"], from_file="old.txt", to_file="new.txt")
        lines = result.splitlines()
        assert lines[0] == "--- old.txt"
        assert lines[1] == "+++ new.txt"

    def test_replaced_line_shows_as_delete_then_insert(self):
        result = unified_diff(["x", "y", "z"], ["x", "Y", "z"])
        assert "-y" in result.splitlines()
        assert "+Y" in result.splitlines()

    def test_context_lines_are_shown_unprefixed(self):
        result = unified_diff(["a", "b", "c"], ["a", "B", "c"])
        assert " a" in result.splitlines()
        assert " c" in result.splitlines()


class TestRoundTrip:
    def test_single_line_replacement_round_trips(self):
        a = ["x", "y", "z"]
        b = ["x", "Y", "z"]
        assert apply_patch(a, unified_diff(a, b)) == b

    def test_insertion_only_round_trips(self):
        a = ["a", "b"]
        b = ["a", "NEW", "b"]
        assert apply_patch(a, unified_diff(a, b)) == b

    def test_deletion_only_round_trips(self):
        a = ["a", "b", "c"]
        b = ["a", "c"]
        assert apply_patch(a, unified_diff(a, b)) == b

    def test_multiple_consecutive_changed_lines_round_trip(self):
        a = ["keep1", "del1", "del2", "del3", "keep2"]
        b = ["keep1", "keep2"]
        assert apply_patch(a, unified_diff(a, b)) == b

    def test_change_at_the_very_start_round_trips(self):
        a = ["FIRST", "b", "c", "d"]
        b = ["first", "b", "c", "d"]
        assert apply_patch(a, unified_diff(a, b)) == b

    def test_change_at_the_very_end_round_trips(self):
        a = ["a", "b", "c", "LAST"]
        b = ["a", "b", "c", "last"]
        assert apply_patch(a, unified_diff(a, b)) == b

    def test_entirely_different_content_round_trips(self):
        a = ["one", "two", "three"]
        b = ["uno", "dos", "tres"]
        assert apply_patch(a, unified_diff(a, b)) == b

    def test_empty_source_round_trips(self):
        a = []
        b = ["new", "content"]
        assert apply_patch(a, unified_diff(a, b)) == b

    def test_empty_target_round_trips(self):
        a = ["old", "content"]
        b = []
        assert apply_patch(a, unified_diff(a, b)) == b


class TestHunkGrouping:
    def test_distant_changes_produce_two_hunks(self):
        """Two single-line changes far enough apart that their
        context windows don't overlap must appear as two separate
        @@ hunks, not merged into one spanning the whole file."""
        a = list("ABCDEFGHIJKLMNOPQRSTUVWXYZ")
        b = a.copy()
        b[1] = "x"
        b[24] = "y"
        result = unified_diff(a, b, context=3)
        assert result.count("@@ -") == 2

    def test_nearby_changes_merge_into_one_hunk(self):
        """Two single-line changes close enough that their context
        windows overlap must be merged into a single hunk - showing
        the connecting unchanged lines once, not duplicated across
        two separate hunks."""
        a = list("ABCDEFGHIJKLMNOPQRSTUVWXYZ")
        b = a.copy()
        b[10] = "x"
        b[13] = "y"
        result = unified_diff(a, b, context=3)
        assert result.count("@@ -") == 1

    def test_both_grouping_cases_still_round_trip_correctly(self):
        a = list("ABCDEFGHIJKLMNOPQRSTUVWXYZ")
        far = a.copy()
        far[1] = "x"
        far[24] = "y"
        assert apply_patch(a, unified_diff(a, far)) == far

        near = a.copy()
        near[10] = "x"
        near[13] = "y"
        assert apply_patch(a, unified_diff(a, near)) == near


class TestPatchErrors:
    def test_context_mismatch_is_detected(self):
        a = ["x", "y", "z"]
        b = ["x", "Y", "z"]
        patch = unified_diff(a, b)
        with pytest.raises(PatchError, match="context mismatch"):
            apply_patch(["totally", "different", "content"], patch)

    def test_delete_mismatch_is_detected(self):
        a = ["a", "b", "c"]
        b = ["a", "c"]
        patch = unified_diff(a, b)
        # Apply to a source where the "deleted" line has already changed.
        with pytest.raises(PatchError, match="delete mismatch"):
            apply_patch(["a", "ALREADY CHANGED", "c"], patch)

    def test_malformed_hunk_header_is_rejected(self):
        with pytest.raises(PatchError):
            parse_patch("--- a\n+++ b\nnot a hunk header\n")

    def test_malformed_hunk_body_line_is_rejected(self):
        with pytest.raises(PatchError):
            parse_patch("--- a\n+++ b\n@@ -1,1 +1,1 @@\nmissing prefix\n")

    def test_applying_to_a_shorter_source_than_the_patch_expects_raises(self):
        a = ["a", "b", "c", "d", "e"]
        b = ["a", "B", "c", "d", "e"]
        patch = unified_diff(a, b)
        with pytest.raises(PatchError):
            apply_patch(["a"], patch)


class TestFuzzRoundTrip:
    def test_random_edits_always_round_trip(self):
        """Generate many random 'before' and 'after' line lists and
        confirm diff-then-patch always reconstructs the target exactly
        - the only real way to gain confidence that opcode generation,
        hunk grouping, and patch application never drift out of sync
        with each other across inputs more varied than a few
        hand-picked examples."""
        rng = random.Random(2026)
        alphabet = ["foo", "bar", "baz", "qux", "quux", "corge"]
        for _ in range(100):
            a_length = rng.randint(0, 15)
            a = [rng.choice(alphabet) for _ in range(a_length)]
            b = list(a)
            for _ in range(rng.randint(0, 5)):
                if not b or rng.random() < 0.5:
                    pos = rng.randint(0, len(b))
                    b.insert(pos, rng.choice(alphabet))
                else:
                    pos = rng.randint(0, len(b) - 1)
                    del b[pos]
            patch = unified_diff(a, b, context=rng.choice([1, 2, 3]))
            assert apply_patch(a, patch) == b
