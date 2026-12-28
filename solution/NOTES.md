# Root-Cause Note (B6-04)

## Bottleneck
`src/stream_index.py` keeps every event in one `list[Event]` and performs a full
linear scan with sort on each `query` and each `compact`:
- query: O(N log N) over all N stored events, even when one user owns a small fraction;
- compact: O(N) per call, repeated 200 times in the benchmark.

With 60k events x 600 queries (36M predicate checks) and 120k events x 200 compactions
(24M predicate checks), the Python interpreter bound dominates runtime.

## Optimized design
Partition events by `user_id` into `list[tuple(ts, seq, value, tag)]` kept sorted by
`(ts, seq)` via `bisect.insort`. A monotonic integer `_watermark` rejects late arrivals.
A `set[int]` of seen `seq` preserves first-wins deduplication across compaction.

- `ingest`: O(log m) per event within a user bucket of size m (C-level memmove).
- `query`: O(log m + w + k log w) via two `bisect_left` bounds and `heapq.nsmallest`,
  where w is the number of events in [t0, t1); avoids O(w log w) full-window sorting
  on wide windows with small top_k; sort key (-value, tag, seq) is total.
- `compact`: O(U log m) via `bisect_left` prefix deletion per user bucket, U = users.
- Memory: O(N_live + N_seen_seq); no duplicate views of event payloads.

## Complexity comparison
| Operation | Before | After |
|---|---|---|
| query | O(N log N) | O(log m + w + k log w) |
| compact | O(N) | O(U log m) |
| ingest | O(1) | O(log m) |
