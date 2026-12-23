"""Ask every source about every place, and be honest about the answers."""
from __future__ import annotations

import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

from anbu import sources
from anbu.model import ACT, WATCH, Place, Report, SourceResult


class Checker:
    """Remembers answers, so many places and many looks cost one request."""

    def __init__(self, all_sources=None, clock=lambda: datetime.now(timezone.utc)) -> None:
        self.sources = sources.ALL if all_sources is None else all_sources
        self.clock = clock
        self.cache: dict[str, tuple[datetime, object]] = {}
        self.failed: dict[str, tuple[datetime, str]] = {}
        self.locks: dict[str, threading.Lock] = {}
        self.guard = threading.Lock()

    def ask(self, source, place: Place) -> SourceResult:
        if isinstance(source, sources.NoLocal):
            return SourceResult(source.id, "unsupported")
        key = source.cache_key(place)
        with self.guard:
            lock = self.locks.setdefault(key, threading.Lock())
        with lock:
            now = self.clock()
            at, data = self.cache.get(key, (None, None))
            error = ""
            if at is None or (now - at).total_seconds() >= source.ttl:
                tried, why = self.failed.get(key, (None, ""))
                if tried and (now - tried).total_seconds() < 60:
                    error = why  # it just failed; do not hammer it
                else:
                    try:
                        data = source.load(place)
                        at = now
                        self.cache[key] = (at, data)
                        self.failed.pop(key, None)
                    except Exception as e:
                        error = f"{type(e).__name__}: {e}"
                        self.failed[key] = (now, error)
        if at is None or (now - at).total_seconds() > max(source.max_age, source.ttl):
            return SourceResult(source.id, "failed", at, error)
        try:
            found = source.hazards(data, place, now)
        except Exception as e:  # an answer we cannot interpret is not an all-clear
            return SourceResult(source.id, "failed", at, f"{type(e).__name__}: {e}")
        return SourceResult(source.id, "stale" if error else "ok", at, error, found)

    def check(self, places: list[Place]) -> list[Report]:
        jobs = [(p, s) for p in places for s in self.sources if s.covers(p)]
        with ThreadPoolExecutor(max_workers=8) as pool:
            answers = list(pool.map(lambda j: self.ask(j[1], j[0]), jobs))
        return [judge(p, [a for (q, _), a in zip(jobs, answers) if q is p]) for p in places]


def judge(place: Place, results: list[SourceResult]) -> Report:
    """The one rule that matters: "clear" needs an answer from every source."""
    best: dict[str, object] = {}
    for h in (h for r in results for h in r.hazards):
        if h.key not in best or h.level > best[h.key].level:
            best[h.key] = h
    hazards = sorted(best.values(), key=lambda h: (-h.level, not h.official, h.distance_km or 0))
    top = max((h.level for h in hazards), default=0)
    if top >= ACT:
        state = "act"
    elif top >= WATCH:
        state = "watch"
    elif not results or any(r.status in ("failed", "unsupported") for r in results):
        state = "unknown"
    else:
        state = "clear"
    return Report(place, state, hazards, results)
