"""Ordered per-user index for windowed top-k queries with O(log n) compaction."""
from __future__ import annotations

from bisect import bisect_left, insort
from dataclasses import dataclass
from heapq import nsmallest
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
    """Maintain one (ts, seq, value, tag) list per user sorted by (ts, seq)."""

    def __init__(self) -> None:
        self._by_user: dict[str, list[tuple[int, int, int, str]]] = {}
        self._seen: set[int] = set()
        self._watermark: int | None = None
        self._query_count: int = 0

    @staticmethod
    def _rank(entry: tuple[int, int, int, str]) -> tuple[int, str, int]:
        """Return the deterministic query sort key (-value, tag, seq)."""
        _, seq, value, tag = entry
        return (-value, tag, seq)

    def ingest(self, events: Iterable[Event]) -> None:
        """Insert unseen events that are not older than the compaction watermark."""
        for event in events:
            if event.seq in self._seen:
                continue
            self._seen.add(event.seq)
            if self._watermark is not None and event.ts < self._watermark:
                continue
            bucket = self._by_user.setdefault(event.user_id, [])
            insort(bucket, (event.ts, event.seq, event.value, event.tag))

    def query(self, user_id: str, t0: int, t1: int, top_k: int) -> list[QueryResult]:
        """Return the exact top-k events for user_id in [t0, t1)."""
        if top_k <= 0 or t1 <= t0:
            return []
        self._query_count += 1
        bucket = self._by_user.get(user_id)
        if not bucket:
            return []
        lo = bisect_left(bucket, (t0, -1))
        hi = bisect_left(bucket, (t1, -1))
        if lo >= hi:
            return []
        window = bucket[lo:hi]
        chosen = nsmallest(top_k, window, key=self._rank)
        return [QueryResult(entry[2], entry[3], entry[1]) for entry in chosen]

    def compact(self, before_ts: int) -> int:
        """Drop events older than before_ts and advance the watermark monotonically."""
        if self._watermark is None or before_ts > self._watermark:
            self._watermark = before_ts
        removed = 0
        empty_users = []
        for user_id, bucket in self._by_user.items():
            cut = bisect_left(bucket, (self._watermark, -1))
            if cut:
                removed += cut
                del bucket[:cut]
            if not bucket:
                empty_users.append(user_id)
        for user_id in empty_users:
            del self._by_user[user_id]
        return removed

    def stats(self) -> dict[str, int]:
        """Report live event count, active user count, and total query calls."""
        return {
            "events": sum(len(bucket) for bucket in self._by_user.values()),
            "users": len(self._by_user),
            "queries": self._query_count,
        }
