'''Exact-semantics correctness suite for B6-04 (do not modify).'''
import random
from stream_index import Event, QueryResult, StreamIndex


def make_event(seq, ts, user="u1", value=0, tag="t"):
    return Event(seq=seq, ts=ts, user_id=user, value=value, tag=tag)


def brute_force(events, user, t0, t1, top_k):
    matches = [e for e in events if e.user_id == user and t0 <= e.ts < t1]
    matches.sort(key=lambda e: (-e.value, e.tag, e.seq))
    return [QueryResult(e.value, e.tag, e.seq) for e in matches[:top_k]]


def test_01_basic_window_and_top_k():
    idx = StreamIndex()
    idx.ingest([make_event(1, 100, value=5, tag="a"), make_event(2, 150, value=9, tag="b"),
                make_event(3, 199, value=7, tag="c"), make_event(4, 200, value=99, tag="d")])
    assert idx.query("u1", 100, 200, 2) == [QueryResult(9, "b", 2), QueryResult(7, "c", 3)]


def test_02_out_of_order_arrival():
    idx = StreamIndex()
    idx.ingest([make_event(1, 300, value=3), make_event(2, 100, value=8), make_event(3, 200, value=5)])
    assert idx.query("u1", 100, 300, 3) == [QueryResult(8, "t", 2), QueryResult(5, "t", 3)]


def test_03_duplicate_seq_first_wins():
    idx = StreamIndex()
    idx.ingest([make_event(7, 100, value=42, tag="first"), make_event(7, 150, value=999, tag="dup")])
    assert idx.query("u1", 0, 1000, 5) == [QueryResult(42, "first", 7)]
    assert idx.stats()["events"] == 1


def test_04_inclusive_start_exclusive_end():
    idx = StreamIndex()
    idx.ingest([make_event(1, 10, value=1), make_event(2, 20, value=2), make_event(3, 30, value=3)])
    assert idx.query("u1", 10, 30, 10) == [QueryResult(2, "t", 2), QueryResult(1, "t", 1)]


def test_05_deterministic_tie_break_value_tag_seq():
    idx = StreamIndex()
    idx.ingest([make_event(3, 10, value=5, tag="b"), make_event(1, 10, value=5, tag="a"),
                make_event(2, 10, value=5, tag="a"), make_event(4, 10, value=6, tag="z")])
    assert idx.query("u1", 0, 100, 4) == [
        QueryResult(6, "z", 4), QueryResult(5, "a", 1),
        QueryResult(5, "a", 2), QueryResult(5, "b", 3),
    ]


def test_06_empty_and_zero_top_k():
    idx = StreamIndex()
    idx.ingest([make_event(1, 100, value=1)])
    assert idx.query("u1", 100, 10, 5) == []
    assert idx.query("u1", 0, 1000, 0) == []
    assert idx.query("u1", 0, 1000, -3) == []
    assert idx.query("missing", 0, 1000, 5) == []


def test_07_compaction_count_and_boundary():
    idx = StreamIndex()
    idx.ingest([make_event(1, 10), make_event(2, 20), make_event(3, 30), make_event(4, 40)])
    assert idx.compact(30) == 2
    assert idx.stats()["events"] == 2
    assert idx.query("u1", 0, 100, 10) == [QueryResult(0, "t", 3), QueryResult(0, "t", 4)]
    assert idx.compact(30) == 0


def test_08_late_arrival_below_watermark_ignored():
    idx = StreamIndex()
    idx.ingest([make_event(1, 100, value=1)])
    assert idx.compact(200) == 1
    idx.ingest([make_event(2, 150, value=999), make_event(3, 250, value=7)])
    assert idx.query("u1", 0, 1000, 10) == [QueryResult(7, "t", 3)]
    assert idx.stats()["events"] == 1


def test_09_watermark_is_monotonic():
    idx = StreamIndex()
    idx.ingest([make_event(1, 10), make_event(2, 50), make_event(3, 90)])
    assert idx.compact(60) == 2
    assert idx.compact(30) == 0
    idx.ingest([make_event(4, 40, value=123)])
    assert idx.stats()["events"] == 1


def test_10_stats_tracks_events_users_queries():
    idx = StreamIndex()
    idx.ingest([make_event(1, 10, user="a"), make_event(2, 20, user="b"),
                make_event(3, 30, user="a"), make_event(3, 99, user="a")])
    idx.query("a", 0, 100, 1)
    assert idx.stats() == {"events": 3, "users": 2, "queries": 1}
    idx.compact(25)
    assert idx.stats() == {"events": 1, "users": 1, "queries": 1}


def test_11_multiple_users_isolated():
    idx = StreamIndex()
    idx.ingest([make_event(i, i * 10, user="a" if i % 2 else "b", value=i) for i in range(1, 21)])
    for user in ("a", "b", "c"):
        expected = brute_force(
            [make_event(i, i * 10, user="a" if i % 2 else "b", value=i) for i in range(1, 21)],
            user, 50, 150, 3,
        )
        assert idx.query(user, 50, 150, 3) == expected


def test_12_randomized_oracle_with_compaction():
    rng = random.Random(20261228)
    idx = StreamIndex()
    oracle = []
    seq = 0
    watermark = 0
    for round_no in range(6):
        batch = []
        for _ in range(60):
            seq += 1
            # 20% duplicate seq, 15% late event
            dup = rng.random() < 0.2 and bool(oracle)
            s = rng.choice([e.seq for e in oracle]) if dup else seq
            ts = rng.randint(max(0, watermark - 30), 500)
            batch.append(make_event(s, ts, user=rng.choice(["u1", "u2", "u3"]),
                                    value=rng.randint(-10, 10), tag=rng.choice(["a", "b", "c"])))
        idx.ingest(batch)
        for e in batch:
            if e.seq in {o.seq for o in oracle}:
                continue
            if e.ts < watermark:
                continue
            oracle.append(e)
        before = rng.randint(watermark, 400)
        removed = sum(1 for e in oracle if e.ts < before)
        assert idx.compact(before) == removed
        watermark = max(watermark, before)
        oracle = [e for e in oracle if e.ts >= watermark]
        for _ in range(15):
            user = rng.choice(["u1", "u2", "u3"])
            t0, t1 = sorted([rng.randint(0, 500), rng.randint(0, 500)])
            k = rng.randint(0, 5)
            assert idx.query(user, t0, t1, k) == brute_force(oracle, user, t0, t1, k)
