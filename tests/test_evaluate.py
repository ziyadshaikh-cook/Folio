from evaluate import measure


def test_strict_evidence_and_false_positives():
    rows = [
        ({"a", "b"}, ["b", "c", "a"]),
        ({"a", "b"}, ["b", "c", "d", "a"]),
        (set(), []),
        (set(), ["a"]),
    ]
    assert measure(rows) == {
        "answerable": 2,
        "complete_at_3": 1,
        "misses": 1,
        "unanswerable": 2,
        "false_positives": 1,
    }
