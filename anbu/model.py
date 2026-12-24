from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime

NOTE, WATCH, ACT = 0, 1, 2


@dataclass
class Place:
    id: str
    who: str              # "엄마", "Seoul office"
    name: str             # "강릉시"
    lat: float
    lon: float
    country: str = ""     # ISO code; decides which official warnings apply
    admin1: str = ""      # province or state
    admin2: str = ""      # city, county or district


@dataclass
class Hazard:
    key: str                      # stays the same while it is the same hazard
    kind: str                     # quake, rain, wind, fire ... see text.py
    level: int                    # NOTE, WATCH or ACT
    title: dict[str, str]         # {"ko": ..., "en": ...}
    detail: dict[str, str]
    source: str                   # source id
    url: str
    official: bool = False        # issued by the authority for this area
    issued: str = ""
    until: str = ""
    distance_km: float | None = None
    instruction: str = ""         # the issuer's own words
    at: tuple[float, float] | None = None  # where it is centred (lat, lon), if it has a centre


@dataclass
class SourceResult:
    id: str
    status: str                   # ok, stale, failed, unsupported, loading
    checked_at: datetime | None = None
    error: str = ""
    hazards: list[Hazard] = field(default_factory=list)


@dataclass
class Report:
    place: Place
    state: str                    # act, watch, clear, unknown
    hazards: list[Hazard]
    sources: list[SourceResult]

    @property
    def gaps(self) -> list[SourceResult]:
        return [s for s in self.sources if s.status in ("failed", "unsupported")]
