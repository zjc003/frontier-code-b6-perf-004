"""Optimized in-memory windowed top-k event index."""
from __future__ import annotations

import bisect
import heapq
from dataclasses import dataclass
from typing import Iterable


@dataclass(frozen=True)
class Event:
    seq: int
    ts: int
    user_id: str
    value: int
    tag: str


@dataclass(frozen=True)
class QueryResult:
    value: int
    tag: str
    seq: int


class StreamIndex:
    """Per-user sorted-by-timestamp index with lazy compaction."""

    def __init__(self) -> None:
        # user_id -> list of (ts, seq, value, tag) sorted by ts
        self._by_user: dict[str, list[tuple[int, int, int, str]]] = {}
        # user_id -> list of timestamps parallel to _by_user[user_id]
        self._ts_by_user: dict[str, list[int]] = {}
        self._seen: set[int] = set()
        self._watermark: int | None = None
        self._query_count: int = 0
        self._live_count: int = 0
        # Track per-user live counts for stats
        self._user_counts: dict[str, int] = {}

    def ingest(self, events: Iterable[Event]) -> None:
        seen = self._seen
        wm = self._watermark
        by_user = self._by_user
        ts_by_user = self._ts_by_user
        user_counts = self._user_counts
        for event in events:
            seq = event.seq
            if seq in seen:
                continue
            seen.add(seq)
            if wm is not None and event.ts < wm:
                continue
            uid = event.user_id
            lst = by_user.get(uid)
            if lst is None:
                by_user[uid] = [(event.ts, seq, event.value, event.tag)]
                ts_by_user[uid] = [event.ts]
                user_counts[uid] = 1
            else:
                ts_list = ts_by_user[uid]
                # Insert maintaining sorted order by ts
                idx = bisect.bisect_right(ts_list, event.ts)
                ts_list.insert(idx, event.ts)
                lst.insert(idx, (event.ts, seq, event.value, event.tag))
                user_counts[uid] = user_counts.get(uid, 0) + 1
            self._live_count += 1

    def query(self, user_id: str, t0: int, t1: int, top_k: int) -> list[QueryResult]:
        if top_k <= 0 or t1 <= t0:
            return []
        self._query_count += 1
        ts_list = self._ts_by_user.get(user_id)
        if not ts_list:
            return []
        lo = bisect.bisect_left(ts_list, t0)
        hi = bisect.bisect_left(ts_list, t1)
        if lo >= hi:
            return []
        lst = self._by_user[user_id]
        # Slice of candidates
        candidates = lst[lo:hi]
        n = len(candidates)
        if n <= top_k:
            # Sort all
            candidates.sort(key=lambda e: (-e[2], e[3], e[1]))
            return [QueryResult(e[2], e[3], e[1]) for e in candidates]
        # Partial top-k using heapq.nsmallest with key
        top = heapq.nsmallest(top_k, candidates, key=lambda e: (-e[2], e[3], e[1]))
        return [QueryResult(e[2], e[3], e[1]) for e in top]

    def compact(self, before_ts: int) -> int:
        if self._watermark is None or before_ts > self._watermark:
            self._watermark = before_ts
        wm = self._watermark
        removed = 0
        by_user = self._by_user
        ts_by_user = self._ts_by_user
        user_counts = self._user_counts
        empty_users = []
        for uid, ts_list in ts_by_user.items():
            idx = bisect.bisect_left(ts_list, wm)
            if idx > 0:
                removed += idx
                del ts_list[:idx]
                del by_user[uid][:idx]
                user_counts[uid] = user_counts.get(uid, 0) - idx
            if not ts_list:
                empty_users.append(uid)
        for uid in empty_users:
            del by_user[uid]
            del ts_by_user[uid]
            user_counts.pop(uid, None)
        self._live_count -= removed
        return removed

    def stats(self) -> dict[str, int]:
        return {
            "events": self._live_count,
            "users": len(self._by_user),
            "queries": self._query_count,
        }
