"""Ask every source about every place, and be honest about the answers."""
from __future__ import annotations

import threading
import time
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as NotYet
from datetime import datetime, timezone

from anbu import sources
from anbu.model import ACT, WATCH, Place, Report, SourceResult


class Checker:
    """Remembers answers, so many places and many looks cost one request."""

    def __init__(self, all_sources=None, clock=lambda: datetime.now(timezone.utc), patience: float | None = None) -> None:
        self.sources = sources.ALL if all_sources is None else all_sources
        self.clock = clock
        # Germany can take 20 seconds to answer. With patience set, a slow source
        # is reported as still loading, and its answer is ready for the next look.
        self.patience = patience
        self.pool = ThreadPoolExecutor(max_workers=16)
        self.cache: dict[str, tuple[datetime, object]] = {}
        self.failed: dict[str, tuple[datetime, str]] = {}
        self.locks: dict[str, threading.Lock] = {}
        self.guard = threading.Lock()
        self.begun: dict[str, float] = {}

    def ask(self, source, place: Place) -> SourceResult:
        if isinstance(source, sources.NoLocal):
            return SourceResult(source.id, "unsupported")
        found = self.recall(source, place)
        return self.meanwhile(source, place) if found is None else self.answer(source, place, *found, self.clock())

    def recall(self, source, place: Place) -> tuple | None:
        """(when, data, error): the kept answer if it is fresh, else a new one. None if that takes too long."""
        key = source.cache_key(place)
        with self.guard:
            lock = self.locks.setdefault(key, threading.Lock())
        # Whoever comes while a slow source is loading waits only for what is left of the patience.
        spent = time.monotonic() - self.begun.get(key, time.monotonic())
        if not lock.acquire(timeout=-1 if self.patience is None else max(0.0, self.patience - spent)):
            return None
        self.begun[key] = time.monotonic()
        try:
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
        finally:
            self.begun.pop(key, None)
            lock.release()
        return at, data, error

    def usable(self, source, place: Place, found: tuple | None) -> tuple:
        """(status, when, data) without reading it for one place: what the globe needs."""
        at, data, error = found or (*self.cache.get(source.cache_key(place), (None, None)), "still loading")
        if at is None or (self.clock() - at).total_seconds() > max(source.max_age, source.ttl):
            return ("failed" if found else "loading"), at, None
        return ("stale" if error else "ok"), at, data

    def meanwhile(self, source, place: Place) -> SourceResult:
        """While a source is still being asked: its last answer if that is recent enough."""
        now = self.clock()
        at, data = self.cache.get(source.cache_key(place), (None, None))
        if at is None or (now - at).total_seconds() > max(source.max_age, source.ttl):
            return SourceResult(source.id, "loading", at)
        return self.answer(source, place, at, data, "still loading", now)

    def answer(self, source, place: Place, at, data, error: str, now) -> SourceResult:
        if at is None or (now - at).total_seconds() > max(source.max_age, source.ttl):
            return SourceResult(source.id, "failed", at, error)
        try:
            found = source.hazards(data, place, now)
            gap = source.gap(data, place, now)
        except Exception as e:  # an answer we cannot interpret is not an all-clear
            return SourceResult(source.id, "failed", at, f"{type(e).__name__}: {e}")
        if gap:  # keep what it did find, but it is not a full answer
            return SourceResult(source.id, "failed", at, gap, found)
        return SourceResult(source.id, "stale" if error else "ok", at, error, found)

    def check(self, places: list[Place]) -> list[Report]:
        jobs = [(p, s) for p in places for s in self.sources if s.covers(p)]
        asked = [self.pool.submit(self.ask, s, p) for p, s in jobs]
        until = None if self.patience is None else time.monotonic() + self.patience
        answers = []
        for (p, s), job in zip(jobs, asked):
            try:
                answers.append(job.result(until and max(0.0, until - time.monotonic())))
            except NotYet:
                answers.append(self.meanwhile(s, p))
        return [judge(p, [a for (q, _), a in zip(jobs, answers) if q is p]) for p in places]


def _when(h) -> float:
    return datetime.fromisoformat(h.issued).timestamp()


def judge(place: Place, results: list[SourceResult]) -> Report:
    """The one rule that matters: "clear" needs an answer from every source."""
    best: dict[str, object] = {}
    felt = [_when(h) for r in results for h in r.hazards if h.kind == "quake" and h.official]
    for h in (h for r in results for h in r.hazards):
        if h.kind == "quake" and not h.official and any(abs(_when(h) - t) < 120 for t in felt):
            continue  # the same earthquake, already here with shaking that was measured
        if h.key not in best or h.level > best[h.key].level:
            best[h.key] = h
    hazards = sorted(best.values(), key=lambda h: (-h.level, not h.official, h.distance_km or 0))
    top = max((h.level for h in hazards), default=0)
    if top >= ACT:
        state = "act"
    elif top >= WATCH:
        state = "watch"
    elif not results or any(r.status in ("failed", "unsupported", "loading") for r in results):
        state = "unknown"
    else:
        state = "clear"
    return Report(place, state, hazards, results)
