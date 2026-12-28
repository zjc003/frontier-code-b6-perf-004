"""Naive but correct in-memory windowed top-k event index (optimization target)."""
from __future__ import annotations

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
    """Stores every event in a single flat list and rescans it on each query."""

    def __init__(self) -> None:
        self._events: list[Event] = []
        self._seen: set[int] = set()
        self._watermark: int | None = None
        self._evicted: int = 0
        self._query_count: int = 0

    def ingest(self, events: Iterable[Event]) -> None:
        for event in events:
            if event.seq in self._seen:
                continue
            self._seen.add(event.seq)
            if self._watermark is not None and event.ts < self._watermark:
                self._evicted += 1
                continue
            self._events.append(event)

    def query(self, user_id: str, t0: int, t1: int, top_k: int) -> list[QueryResult]:
        if top_k <= 0 or t1 <= t0:
            return []
        self._query_count += 1
        matches = [
            event
            for event in self._events
            if event.user_id == user_id and t0 <= event.ts < t1
        ]
        matches.sort(key=lambda event: (-event.value, event.tag, event.seq))
        return [QueryResult(event.value, event.tag, event.seq) for event in matches[:top_k]]

    def compact(self, before_ts: int) -> int:
        if self._watermark is None or before_ts > self._watermark:
            self._watermark = before_ts
        kept = [event for event in self._events if event.ts >= self._watermark]
        removed = len(self._events) - len(kept)
        self._events = kept
        return removed

    def stats(self) -> dict[str, int]:
        return {
            "events": len(self._events),
            "users": len({event.user_id for event in self._events}),
            "queries": self._query_count,
        }
