"""Made-up places and dangers, to see every state without waiting for a disaster."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from anbu.check import judge
from anbu.model import ACT, NOTE, WATCH, Hazard, Place, SourceResult

PLACES = [
    Place("demo1", "엄마", "강릉시", 37.75, 128.88, "KR", "강원특별자치도", "강릉시"),
    Place("demo2", "민수 (유학)", "Buffalo", 42.89, -78.88, "US", "New York"),
    Place("demo3", "할머니", "목포시", 34.81, 126.39, "KR", "전라남도", "목포시"),
    Place("demo4", "도쿄 지사", "Tokyo", 35.68, 139.69, "JP", "Tokyo"),
    Place("demo5", "우리 집", "유성구", 36.36, 127.36, "KR", "대전광역시", "유성구"),
]


class DemoChecker:
    def check(self, places):
        now = datetime.now(timezone.utc)

        def ago(minutes):
            return (now - timedelta(minutes=minutes)).isoformat()

        def ok(source, *hazards):
            return SourceResult(source, "ok", now, "", list(hazards))

        rest = [ok("usgs"), ok("gdacs"), ok("firms"), ok("air")]
        snow = Hazard("kma:대설:경보", "snow", ACT, {"ko": "대설경보", "en": "Heavy snow warning"},
                      {"ko": "해당 지역: 강원도(강릉평지, 강릉산지, 속초).", "en": "Area: 강원도(강릉평지, 강릉산지, 속초)."},
                      "kma", "https://www.weather.go.kr", True, ago(42))
        quake = Hazard("usgs:demo", "quake", NOTE, {"ko": "규모 3.1 지진", "en": "Magnitude 3.1 earthquake"},
                       {"ko": "24km 떨어진 곳에서 발생. 추정 진도 3: 일부만 느끼는 약한 흔들림.",
                        "en": "24 km away. Estimated intensity 3: weak, felt by few people."},
                       "usgs", "https://earthquake.usgs.gov", False, ago(190), distance_km=24)
        wind = Hazard("nws:Wind Advisory:demo", "wind", WATCH, {"ko": "강풍 (Wind Advisory)", "en": "Wind Advisory"},
                      {"ko": "Wind Advisory until 5:00PM EST by NWS Buffalo NY", "en": "Wind Advisory until 5:00PM EST by NWS Buffalo NY"},
                      "nws", "https://www.weather.gov/alerts", True, ago(95),
                      instruction="Use extra caution when driving, especially if operating a high profile vehicle.")
        results = [
            [ok("kma", snow), ok("usgs", quake), *rest[1:]],
            [ok("nws", wind), *rest],
            [SourceResult("kma", "failed", now - timedelta(hours=3), "TimeoutError: timed out"), *rest],
            [SourceResult("local", "unsupported"), *rest],
            [ok("kma"), *rest],
        ]
        return [judge(p, r) for p, r in zip(PLACES, results)]
