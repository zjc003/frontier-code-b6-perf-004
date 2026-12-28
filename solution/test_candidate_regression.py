'''Candidate regression tests for the optimized StreamIndex.'''
from stream_index import Event, QueryResult, StreamIndex


def test_negative_values_sort_before_positive_by_value():
    idx = StreamIndex()
    idx.ingest([Event(1, 10, "u", -5, "a"), Event(2, 10, "u", 0, "z"), Event(3, 10, "u", 7, "m")])
    assert idx.query("u", 0, 20, 3) == [QueryResult(7, "m", 3), QueryResult(0, "z", 2), QueryResult(-5, "a", 1)]


def test_duplicate_seq_after_compaction_still_ignored():
    idx = StreamIndex()
    idx.ingest([Event(42, 10, "u", 3, "a"), Event(43, 50, "u", 4, "b")])
    assert idx.compact(20) == 1
    idx.ingest([Event(42, 60, "u", 999, "replay")])
    assert idx.query("u", 0, 100, 10) == [QueryResult(4, "b", 43)]


def test_compaction_with_smaller_before_ts_keeps_monotonic_watermark():
    idx = StreamIndex()
    idx.ingest([Event(1, 10, "u", 1, "a"), Event(2, 40, "u", 2, "b"), Event(3, 80, "u", 3, "c")])
    assert idx.compact(50) == 2
    assert idx.compact(20) == 0
    idx.ingest([Event(4, 30, "u", 9, "late")])
    assert idx.stats() == {"events": 1, "users": 1, "queries": 0}
