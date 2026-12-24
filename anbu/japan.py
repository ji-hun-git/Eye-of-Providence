"""Official warnings for Japan, by municipality.

The JMA moved these files when it brought in five warning levels in May 2026.
The old address (warning/data/warning/) still answers, with warnings frozen on
2026-05-28, so every load also checks that the new one is being kept up.
"""
from __future__ import annotations

import json
import threading
from datetime import datetime, timedelta, timezone

from anbu import net
from anbu.base import Source, Unreadable
from anbu.geo import edge_km
from anbu.model import ACT, NOTE, WATCH, Hazard, Place
from anbu.text import kind_name

BASE = "https://www.jma.go.jp/bosai/"
_kept: dict[str, object] = {}
_towns: dict[tuple[float, float], str] = {}
_lock = threading.Lock()


def _table(path: str):
    """Boundaries and codes hardly change: ask once per run."""
    if path not in _kept:
        _kept[path] = json.loads(net.get(BASE + path))
    return _kept[path]


def municipality(place: Place) -> str:
    """The JMA code of the municipality this point is in."""
    spot = (place.lat, place.lon)
    with _lock:
        if spot not in _towns:
            m = 0.05  # degrees; lets a point just off the coast find its town
            near = [code for code, b in _table("common/const/class20relm.json").items()
                    if b["sw"][0] - m <= place.lat <= b["ne"][0] + m and b["sw"][1] - m <= place.lon <= b["ne"][1] + m]
            best = min(((_distance(code, place), code) for code in near), default=(99.0, ""))
            if best[0] > 3:
                raise Unreadable("this point is in no Japanese municipality")
            _towns[spot] = best[1]
        return _towns[spot]


def _distance(code: str, place: Place) -> float:
    shape = json.loads(net.get(f"{BASE}common/const/geojson/class20s/{code}.json"))["features"][0]["geometry"]
    parts = shape["coordinates"] if shape["type"] == "MultiPolygon" else [shape["coordinates"]]
    return edge_km(place.lat, place.lon, [ring for part in parts for ring in part])


def office(code: str) -> str:
    """The office that issues for a municipality: town, district, region, office."""
    area = _table("common/const/area.json")
    for step in ("class20s", "class15s", "class10s"):
        code = area[step][code]["parent"]
    return code


def kept_up(clock: str, now: datetime) -> None:
    updated = datetime.fromisoformat(json.loads(clock)["latestControlDatetime"])
    if now - updated > timedelta(hours=24):  # some office in Japan issues something every day
        raise Unreadable(f"the JMA warnings stopped updating at {updated:%Y-%m-%d %H:%M} UTC")


class JMA(Source):
    id = "jma"
    url = "https://www.jma.go.jp/bosai/warning/"
    # From the JMA page itself: what each code warns of, and its level from 1 to 5.
    CODES = {
        "33": ("rain", 5), "43": ("rain", 4), "03": ("rain", 3), "10": ("rain", 2),
        "39": ("landslide", 5), "49": ("landslide", 4), "09": ("landslide", 3), "29": ("landslide", 2),
        "38": ("surge", 5), "48": ("surge", 4), "08": ("surge", 3), "19": ("surge", 2),
        "35": ("wind", 5), "05": ("wind", 3), "15": ("wind", 2),
        "32": ("blizzard", 5), "02": ("blizzard", 3), "13": ("blizzard", 2),
        "36": ("snow", 5), "06": ("snow", 3), "12": ("snow", 2),
        "37": ("waves", 5), "07": ("waves", 3), "16": ("waves", 1),
        "22": ("avalanche", 2), "23": ("cold", 2), "17": ("melt", 1),
        # In force somewhere almost every day: worth a line, not a warning colour.
        "14": ("thunder", 1), "20": ("fog", 1), "21": ("dry", 1), "24": ("frost", 1), "25": ("icing", 1), "26": ("wetsnow", 1),
    }
    NAMES = {"blizzard": ("눈보라", "snowstorm", "snow"), "melt": ("융설", "snow melt", "flood"), "thunder": ("낙뢰", "thunderstorm", "storm"),
             "frost": ("서리", "frost", "cold"), "icing": ("착빙", "ice accretion", "ice"), "wetsnow": ("착설", "snow accretion", "snow"),
             "dry": ("건조", "dry air", "dry")}
    GRADES = {5: ("특별경보", "emergency warning"), 4: ("위험경보", "urgent warning"), 3: ("경보", "warning"),
              2: ("주의보", "advisory"), 1: ("주의보", "advisory")}

    @classmethod
    def title(cls, name: str, grade: int) -> tuple[str, dict[str, str]]:
        if name in cls.NAMES:
            ko, en, kind = cls.NAMES[name]
        else:
            kind, (ko, en) = name, kind_name(name).values()
        g = cls.GRADES[grade]
        return kind, {"ko": f"{ko} {g[0]}", "en": f"{en} {g[1]}".capitalize()}

    def covers(self, place):
        return place.country == "JP"

    def cache_key(self, place):
        return f"jma:{place.lat},{place.lon}"

    def load(self, place):
        code = municipality(place)
        return self.parse(net.get(f"{BASE}warning/data/r8/{office(code)}.json"),
                          net.get(BASE + "warning/data/r8/map_time.json"),
                          net.get(BASE + "tsunami/data/list.json"), code, datetime.now(timezone.utc))

    @staticmethod
    def parse(warnings: str, clock: str, tsunami: str, code: str, now: datetime) -> dict:
        kept_up(clock, now)
        found, seen = [], False
        for bulletin in json.loads(warnings):  # one per family of hazards, each with its own latest state
            for item in bulletin["warning"].get("class20Items", []):
                if item["areaCode"] == code:
                    seen = True
                    found += [{"code": k["code"], "issued": bulletin["reportDatetime"], "text": bulletin.get("headlineText") or ""}
                              for k in item["kinds"] if k.get("code") and k["status"] != "解除"]
        if not seen:
            raise Unreadable(f"municipality {code} is not in the JMA warnings")
        waves: dict[str, dict] = {}
        for t in sorted(json.loads(tsunami), key=lambda t: t["ctt"]):
            waves[t["eid"]] = t  # the last bulletin about an earthquake is the one that counts
        return {"warnings": found, "tsunami": list(waves.values())}

    def hazards(self, data, place, now):
        out = []
        for w in data["warnings"]:
            name, grade = self.CODES.get(w["code"], ("other", 2))
            kind, title = self.title(name, grade)
            out.append(Hazard(
                key=f"jma:{name}", kind=kind, level=ACT if grade >= 3 else WATCH if grade == 2 else NOTE,
                title=title,
                detail={"ko": f"일본 기상청 발표: {w['text']}", "en": f"From the JMA: {w['text']}"},
                source=self.id, url=f"{self.url}#area_type=class20s&area_code={municipality(place)}",
                official=True, issued=w["issued"]))
        for t in data["tsunami"]:
            kinds = " ".join(k["kind"] for k in t.get("kind", []) if "解除" not in k["kind"])
            if now - datetime.fromisoformat(t["rdt"]) > timedelta(hours=48) or "取消" in t.get("ift", ""):
                continue
            if "津波警報" in kinds or "津波注意報" in kinds:
                big = "津波警報" in kinds
                out.append(Hazard(
                    key=f"jma:tsunami:{t['eid']}", kind="tsunami", level=ACT if big else WATCH,
                    title={"ko": f"지진해일 {'경보' if big else '주의보'}", "en": f"Tsunami {'warning' if big else 'advisory'}"},
                    detail={"ko": "일본 해안 일부에 발표됐습니다. 이 지역의 해안이 포함되는지는 아래 출처에서 확인하세요.",
                            "en": "Issued for part of the Japanese coast. Check the source below for whether it includes this shore."},
                    source=self.id, url="https://www.jma.go.jp/bosai/map.html#contents=tsunami", official=True, issued=t["rdt"]))
        return out
