from diff_patch.lcs import compute_opcodes


def _apply_opcodes(a: list[str], b: list[str], opcodes) -> list[str]:
    result = []
    for tag, a_s, a_e, b_s, b_e in opcodes:
        if tag == "equal":
            result.extend(a[a_s:a_e])
        elif tag == "delete":
            pass
        elif tag == "insert":
            result.extend(b[b_s:b_e])
    return result


class TestComputeOpcodes:
    def test_identical_sequences(self):
        a = ["x", "y", "z"]
        opcodes = compute_opcodes(a, a)
        assert all(tag == "equal" for tag, *_ in opcodes)

    def test_empty_sequences(self):
        assert compute_opcodes([], []) == []

    def test_opcodes_reconstruct_b_exactly(self):
        """The fundamental correctness property: applying every
        opcode's instructions (keep equal ranges, skip deletions, pull
        insertions from b) must reproduce b exactly, for any pair of
        sequences - checked across several deliberately varied cases
        below, not just one easy example."""
        cases = [
            (["a", "b", "c"], ["a", "x", "c"]),
            (["a", "b", "c"], ["a", "b", "c", "d"]),
            (["a", "b", "c", "d"], ["a", "c", "d"]),
            ([], ["a", "b"]),
            (["a", "b"], []),
            (["a", "b", "c"], ["c", "b", "a"]),
            (["one", "two", "three"], ["one", "two", "three"]),
        ]
        for a, b in cases:
            opcodes = compute_opcodes(a, b)
            assert _apply_opcodes(a, b, opcodes) == b

    def test_opcodes_cover_every_index_with_no_gaps_or_overlaps(self):
        a = ["a", "b", "c", "d", "e"]
        b = ["a", "x", "c", "y", "e"]
        opcodes = compute_opcodes(a, b)
        a_pos = b_pos = 0
        for tag, a_s, a_e, b_s, b_e in opcodes:
            assert a_s == a_pos
            assert b_s == b_pos
            a_pos, b_pos = a_e, b_e
        assert a_pos == len(a)
        assert b_pos == len(b)

    def test_consecutive_changes_are_merged_into_one_opcode(self):
        """Three deleted lines in a row must be one 'delete' opcode
        spanning all three, not three separate single-line opcodes -
        this is what _merge_consecutive exists to guarantee."""
        a = ["keep1", "del1", "del2", "del3", "keep2"]
        b = ["keep1", "keep2"]
        opcodes = compute_opcodes(a, b)
        delete_ops = [op for op in opcodes if op[0] == "delete"]
        assert len(delete_ops) == 1
        assert delete_ops[0][2] - delete_ops[0][1] == 3

    def test_completely_different_sequences(self):
        a = ["a", "b", "c"]
        b = ["x", "y", "z"]
        opcodes = compute_opcodes(a, b)
        assert _apply_opcodes(a, b, opcodes) == b
