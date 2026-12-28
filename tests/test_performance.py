'''Performance thresholds for B6-04 (do not modify).'''
import gc
import random
import time

from stream_index import Event, StreamIndex


def make_dataset(n_events: int, n_users: int, seed: int = 424242):
    rng = random.Random(seed)
    events = []
    for seq in range(n_events):
        events.append(Event(
            seq=seq,
            ts=rng.randrange(0, 1_000_000),
            user_id=f"u{seq % n_users}",
            value=rng.randrange(-1000, 1000),
            tag=f"tag_{rng.randrange(0, 12):02d}",
        ))
    return events


def test_query_throughput():
    index = StreamIndex()
    events = make_dataset(200_000, 200)
    index.ingest(events)
    rng = random.Random(99)
    queries = [
        (f"u{rng.randrange(200)}", rng.randrange(0, 980_000), 0, 8)
        for _ in range(1500)
    ]
    queries = [(u, t0, t0 + 20_000, k) for u, t0, _, k in queries]
    gc.collect()
    gc.disable()
    try:
        start = time.perf_counter()
        results = [index.query(u, t0, t1, k) for u, t0, t1, k in queries]
        elapsed = time.perf_counter() - start
    finally:
        gc.enable()
    assert len(results) == 1500
    assert elapsed < 2.0, f"query throughput too slow: {elapsed:.3f}s (limit 2.0s)"


def test_compaction_latency():
    index = StreamIndex()
    index.ingest(make_dataset(300_000, 300))
    gc.collect()
    gc.disable()
    try:
        start = time.perf_counter()
        removed_total = 0
        for i in range(1, 401):
            removed_total += index.compact(i * 2_500)
        elapsed = time.perf_counter() - start
    finally:
        gc.enable()
    assert removed_total > 0
    assert elapsed < 1.0, f"compaction too slow: {elapsed:.3f}s (limit 1.0s)"


def test_wide_window_topk_selectivity():
    index = StreamIndex()
    index.ingest(make_dataset(200_000, 200))
    rng = random.Random(777)
    queries = [
        (f"u{rng.randrange(200)}", rng.randrange(0, 500_000), 5)
        for _ in range(1500)
    ]
    queries = [(u, t0, t0 + 500_000, k) for u, t0, k in queries]
    gc.collect()
    gc.disable()
    try:
        start = time.perf_counter()
        results = [index.query(u, t0, t1, k) for u, t0, t1, k in queries]
        elapsed = time.perf_counter() - start
    finally:
        gc.enable()
    assert len(results) == 1500
    assert elapsed < 0.8, f"wide-window top-k too slow: {elapsed:.3f}s (limit 0.8s)"
