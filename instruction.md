# Frontier Code Benchmark - B6-04 Performance Optimization

## Objective
`src/stream_index.py` is a **correct but slow** in-memory event index. Optimize its
implementation so it meets the throughput and compaction latency targets while
preserving **exact** query semantics. You may add internal data structures, helper
functions, and modules under `src/`, but you must not change the public API or
the grading tests.

## Public API (must remain unchanged)
```python
@dataclass(frozen=True)
class Event:
    seq: int          # globally unique event sequence number
    ts: int           # event timestamp in integer milliseconds
    user_id: str
    value: int        # integer score, may be negative
    tag: str          # non-empty label

@dataclass(frozen=True)
class QueryResult:
    value: int
    tag: str
    seq: int

class StreamIndex:
    def ingest(self, events: Iterable[Event]) -> None: ...
    def query(self, user_id: str, t0: int, t1: int, top_k: int) -> list[QueryResult]: ...
    def compact(self, before_ts: int) -> int: ...
    def stats(self) -> dict[str, int]: ...
```

## Exact semantics
1. `ingest`: events may arrive in any timestamp order. Each `seq` is accepted at
   most once (first occurrence wins); later duplicates of the same `seq` are ignored.
2. Compaction watermark: after `compact(before_ts)`, the index's watermark becomes
   `max(old_watermark, before_ts)`. Any event with `ts < watermark` is never stored
   and is not returned by queries, including events ingested **after** compaction.
3. `query(user_id, t0, t1, top_k)`: consider stored events where
   `event.user_id == user_id` and `t0 <= event.ts < t1`. Sort by
   `(-event.value, event.tag, event.seq)` and return the first `top_k` as
   `QueryResult(event.value, event.tag, event.seq)`. If `top_k <= 0` or `t1 <= t0`,
   return `[]`. Results must be deterministic and independent of dict/set iteration order.
4. `compact(before_ts)`: remove all stored events with `ts < before_ts` and return
   the number of **stored** events removed (already-evicted events are not counted).
   Calling `compact` with a smaller `before_ts` still advances the watermark monotonically
   and removes any stored events below the new watermark.
5. `stats()`: return `{"events": <live stored events>, "users": <distinct users with
   >=1 live event>, "queries": <number of query calls>}`.

## Performance targets (measured on the provided fixtures)
- `tests/test_performance.py::test_query_throughput`: 200,000 events, 200 users,
  1,500 narrow-window queries must complete in **< 2.0 seconds** (query loop only,
  wall clock, single process).
- `tests/test_performance.py::test_compaction_latency`: 300,000 events followed by
  400 successive `compact` calls must complete in **< 1.0 second**.
- `tests/test_performance.py::test_wide_window_topk_selectivity`: 200,000 events,
  1,500 wide-window `top_k=5` queries must complete in **< 0.8 second**;
  full-window sorting fails this bound, so partial top-k selection is required.
- No third-party runtime dependencies; no network or filesystem I/O during indexing.

## Deliverables
1. Optimized `src/stream_index.py`.
2. A root-cause note `NOTES.md` (<= 40 lines) explaining the bottleneck, the data
   structure chosen, and the asymptotic complexity before/after.
3. At least 3 new regression tests in `tests/test_candidate_regression.py` (do not
   edit `tests/test_correctness.py`, `tests/test_performance.py`, or `tests/grade.py`).

## Verification
```
PYTHONPATH=src pytest -q tests
python tests/grade.py
```
See `rubric.json` for the four weighted dimensions and six blocking criteria.
