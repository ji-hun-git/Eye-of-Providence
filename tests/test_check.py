import threading
import time
import unittest
from datetime import datetime, timedelta, timezone

from anbu.check import Checker
from anbu.model import ACT, NOTE, WATCH, Hazard, Place
from anbu.notify import changes
from anbu.sources import NoLocal, Source

T0 = datetime(2026, 12, 23, tzinfo=timezone.utc)
HOME = Place("1", "엄마", "강릉시", 37.75, 128.88, "KR")


def hazard(source, level, name="x"):
    t = {"ko": name, "en": name}
    return Hazard(f"{source}:{name}", "snow", level, t, t, source, "")


class Fake(Source):
    def __init__(self, sid="usgs", level=None, ttl=300, max_age=3600):
        self.id, self.level, self.ttl, self.max_age = sid, level, ttl, max_age
        self.broken = self.confused = False
        self.calls = 0

    def load(self, place):
        self.calls += 1
        if self.broken:
            raise TimeoutError("timed out")
        return self.level

    def hazards(self, data, place, now):
        if self.confused:
            raise KeyError("shape")
        return [] if data is None else [hazard(self.id, data)]


class Clock:
    now = T0

    def __call__(self):
        return self.now


class Honest(unittest.TestCase):
    def setUp(self):
        self.clock = Clock()

    def run_check(self, *sources):
        self.checker = Checker(list(sources), self.clock)
        return self.again()

    def again(self):
        return self.checker.check([HOME])[0]

    def test_clear_needs_every_answer(self):
        self.assertEqual(self.run_check(Fake(), Fake("gdacs")).state, "clear")
        broken = Fake("gdacs")
        broken.broken = True
        self.assertEqual(self.run_check(Fake(), broken).state, "unknown")

    def test_nothing_asked_is_not_clear(self):
        self.assertEqual(self.run_check().state, "unknown")

    def test_unsupported_country_is_not_clear(self):
        self.assertEqual(self.checker_state_abroad(), "unknown")

    def checker_state_abroad(self):
        lagos = Place("2", "", "Lagos", 6.5, 3.4, "NG")
        return Checker([NoLocal(), Fake()], self.clock).check([lagos])[0].state

    def test_an_answer_we_cannot_read_is_not_clear(self):
        odd = Fake()
        odd.confused = True
        self.assertEqual(self.run_check(odd).state, "unknown")

    def test_danger_shows_even_when_another_source_is_down(self):
        broken = Fake("gdacs")
        broken.broken = True
        r = self.run_check(Fake(level=ACT), broken)
        self.assertEqual((r.state, [g.id for g in r.gaps]), ("act", ["gdacs"]))

    def test_note_does_not_raise_the_state(self):
        self.assertEqual(self.run_check(Fake(level=NOTE)).state, "clear")

    def test_old_answer_stands_in_for_a_while_then_expires(self):
        s = Fake()
        self.assertEqual(self.run_check(s).sources[0].status, "ok")
        s.broken = True
        self.clock.now = T0 + timedelta(minutes=30)
        self.assertEqual((self.again().state, self.again().sources[0].status), ("clear", "stale"))
        self.clock.now = T0 + timedelta(minutes=61)
        self.assertEqual((self.again().state, self.again().sources[0].status), ("unknown", "failed"))

    def test_one_request_serves_many_looks(self):
        s = Fake()
        self.run_check(s)
        self.again()
        self.assertEqual(s.calls, 1)

    def test_a_partial_answer_keeps_its_danger_but_is_not_clear(self):
        s = Fake(level=NOTE)
        s.gap = lambda data, place, now: "one area unknown"
        r = self.run_check(s)
        self.assertEqual((r.state, len(r.hazards)), ("unknown", 1))

    def test_a_slow_source_does_not_hold_up_the_rest(self):
        slow, go = Fake("eu"), threading.Event()
        slow.load = lambda place: go.wait(20) and None
        self.checker = Checker([slow, Fake(level=WATCH)], self.clock, patience=0.2)
        self.addCleanup(go.set)
        r = self.again()
        self.assertEqual(([s.status for s in r.sources], r.state), (["loading", "ok"], "watch"))
        self.checker.sources[1].level = None
        self.checker.cache.pop("usgs")
        started = time.monotonic()
        self.assertEqual(self.again().state, "unknown", "still loading is not clear")
        self.assertLess(time.monotonic() - started, 0.15, "and it does not wait all over again")
        go.set()
        self.checker.patience = 5
        self.assertEqual(self.again().state, "clear")


class Messages(unittest.TestCase):
    def setUp(self):
        self.clock, self.source, self.memory = Clock(), Fake(level=None, ttl=0, max_age=0), {}
        self.checker = Checker([self.source], self.clock)

    def step(self, level=None, broken=False, minutes=10):
        self.clock.now += timedelta(minutes=minutes)
        self.source.level, self.source.broken = level, broken
        sent, self.memory = changes(self.memory, self.checker.check([HOME])[0], self.clock.now)
        return [m["title"].split("]")[0][1:] for m in sent]

    def test_story(self):
        self.assertEqual(self.step(), [])
        self.assertEqual(self.step(WATCH), ["주의"])
        self.assertEqual(self.step(WATCH), [], "the same danger is told once")
        self.assertEqual(self.step(ACT), ["위험"])
        self.assertEqual(self.step(WATCH), [], "getting better is not an alarm")
        self.assertEqual(self.step(), ["해제"])
        self.assertEqual(self.step(), [])

    def test_losing_the_source_is_never_an_all_clear(self):
        self.step(ACT)
        self.assertEqual(self.step(broken=True), [])
        self.assertEqual(self.step(broken=True, minutes=61), ["확인 못 함"])
        self.assertEqual(self.step(broken=True, minutes=61), [], "said once")
        self.assertEqual(self.step(ACT), [], "still the same danger")
        self.assertEqual(self.step(), ["해제"])


if __name__ == "__main__":
    unittest.main()
