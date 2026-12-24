"""What every source has in common."""
from __future__ import annotations

from datetime import datetime, timedelta

from anbu.model import ACT, WATCH, Hazard, Place


class Unreadable(Exception):
    """The source answered, but not with something we can trust."""


class Source:
    id = ""
    ttl = 300          # seconds before asking again
    max_age = 3600     # seconds an old answer may stand in for a failed one
    url = ""

    def covers(self, place: Place) -> bool:
        return True

    def cache_key(self, place: Place) -> str:
        return self.id

    def load(self, place: Place):
        raise NotImplementedError

    def hazards(self, data, place: Place, now: datetime) -> list[Hazard]:
        raise NotImplementedError

    def gap(self, data, place: Place, now: datetime) -> str:
        """What this answer leaves out for this place, if anything. Not empty means not an all-clear."""
        return ""


def after_quake(level: int, severe: bool, age: timedelta) -> int:
    """Six hours on, an earthquake that did no great damage is news, not a reason to call right now."""
    return WATCH if level == ACT and not severe and age > timedelta(hours=6) else level
