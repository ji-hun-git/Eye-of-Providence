"""Where the facts come from. Every source either answers or raises.

A source must never turn "I could not read this" into an empty list: an empty
list means somebody looked and found nothing.
"""
from __future__ import annotations

import csv
import io
import json
import re
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from html.parser import HTMLParser

from anbu import krzones, net
from anbu.geo import distance_km, shaking
from anbu.model import ACT, NOTE, WATCH, Hazard, Place
from anbu.text import kind_name

UTC = timezone.utc
US = {"US", "PR", "GU", "VI", "AS", "MP"}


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


# ── Korea ────────────────────────────────────────────────────────────────


class _WarningTable(HTMLParser):
    """Rows of <table id="current-warnings">.

    A parser, not a regular expression: the page keeps expired warnings inside
    HTML comments, and a pattern search reports them as live.
    """

    def __init__(self) -> None:
        super().__init__()
        self.inside = self.found = False
        self.rows: list[list[str]] = []
        self.cell: list[str] | None = None
        self.words: list[str] = []

    def handle_starttag(self, tag, attrs):
        if tag == "table" and dict(attrs).get("id") == "current-warnings":
            self.inside = self.found = True
        elif self.inside and tag == "tr":
            self.rows.append([])
        elif self.inside and tag == "td" and self.rows:
            self.cell = []

    def handle_endtag(self, tag):
        if tag == "td" and self.cell is not None:
            self.rows[-1].append(re.sub(r"\s+", " ", "".join(self.cell)).strip())
            self.cell = None
        elif tag == "table":
            self.inside = False

    def handle_data(self, data):
        self.words.append(data)
        if self.cell is not None:
            self.cell.append(data)


class KMA(Source):
    id = "kma"
    url = "https://www.weather.go.kr/w/wnuri-fct2021/weather/warning.do"
    KINDS = {"강풍": "wind", "호우": "rain", "대설": "snow", "한파": "cold", "폭염": "heat", "태풍": "cyclone",
             "건조": "dry", "황사": "dust", "폭풍해일": "surge", "지진해일": "tsunami", "해일": "surge", "풍랑": "other"}
    # 예비특보 (a warning may follow), 주의보 (advisory), 경보 (warning)
    LEVELS = {"예비": (WATCH, "예비특보", "possible, notice"), "주의": (WATCH, "주의보", "advisory"),
              "경보": (ACT, "경보", "warning")}

    def covers(self, place):
        return place.country == "KR"

    def load(self, place):
        return self.parse(net.get(self.url))

    @staticmethod
    def parse(html: str) -> list[dict]:
        p = _WarningTable()
        p.feed(html)
        text = "".join(p.words)
        rows = [r for r in p.rows if len(r) >= 5]
        if "특보 발효현황" not in text:
            raise Unreadable("the KMA page no longer looks like the warnings page")
        if not rows and not re.search(r"없\s*음|없습니다", text):
            raise Unreadable("no warnings table and no statement that there are none")
        if any(r and len(r) not in (1, 5, 6) for r in p.rows):
            raise Unreadable("the KMA warnings table changed shape")
        return [dict(zip(("type", "level", "region", "issued", "starts", "ends"), [*r, ""])) for r in rows]

    def hazards(self, data, place, now):
        out = []
        for w in data:
            how = krzones.match(w["region"], place.admin1, place.admin2)
            if how is None:
                continue
            level, ko, en = next((v for k, v in self.LEVELS.items() if k in w["level"]), (WATCH, w["level"], "notice"))
            kind = self.KINDS.get(w["type"], "other")
            name = {"ko": w["type"], "en": "high waves"} if w["type"] == "풍랑" else kind_name(kind)
            if kind == "other" and w["type"] != "풍랑":
                name = {"ko": w["type"], "en": w["type"]}
            caveat = {
                "in": {"ko": "", "en": ""},
                "part": {"ko": " 이 지역의 일부에만 해당할 수 있습니다.", "en": " It may cover only part of this area."},
                "unsure": {"ko": " 이 지역이 포함되는지 확인하지 못했습니다.", "en": " We could not tell whether it covers this area."},
            }[how]
            out.append(Hazard(
                key=f"kma:{w['type']}:{ko}", kind=kind, level=level,
                title={"ko": f"{name['ko']} {ko}" if ko == "예비특보" else f"{name['ko']}{ko}",
                       "en": f"{name['en']} {en}".capitalize()},
                detail={"ko": f"해당 지역: {w['region']}.{caveat['ko']}", "en": f"Area: {w['region']}.{caveat['en']}"},
                source=self.id, url=self.url, official=True,
                issued=re.sub(r"^(\d{4}-\d\d-\d\d) (\d\d:\d\d)$", r"\1T\2:00+09:00", w["issued"]), until=w["ends"]))
        return out


# ── United States ────────────────────────────────────────────────────────


class NWS(Source):
    """Asked by point, so the service itself decides which alerts apply.

    Most US alerts have no polygon, only zone codes. A map that plots polygons
    drops them without a word.
    """

    id = "nws"
    ttl = 180
    WORDS = (("tornado", "tornado"), ("tsunami", "tsunami"), ("hurricane", "cyclone"), ("tropical", "cyclone"),
             ("typhoon", "cyclone"), ("surge", "surge"), ("flood", "flood"), ("blizzard", "snow"), ("snow", "snow"),
             ("winter", "snow"), ("ice", "snow"), ("thunderstorm", "storm"), ("fire", "fire"), ("red flag", "fire"),
             ("evacuation", "fire"), ("heat", "heat"), ("cold", "cold"), ("chill", "cold"), ("freeze", "cold"),
             ("frost", "cold"), ("wind", "wind"), ("gale", "wind"), ("dust", "dust"), ("air quality", "air"),
             ("smoke", "air"), ("ash", "volcano"), ("volcano", "volcano"), ("earthquake", "quake"))

    def covers(self, place):
        return place.country in US

    def cache_key(self, place):
        return f"nws:{place.lat:.2f},{place.lon:.2f}"

    def load(self, place):
        url = f"https://api.weather.gov/alerts/active?point={place.lat:.2f},{place.lon:.2f}"
        data = json.loads(net.get(url, "application/geo+json"))
        if not isinstance(data.get("features"), list):
            raise Unreadable("no alert list in the answer")
        return [f["properties"] for f in data["features"]]

    def hazards(self, data, place, now):
        out = []
        for p in data:
            if p.get("status") != "Actual" or p.get("messageType") == "Cancel":
                continue
            ends = p.get("ends") or p.get("expires")
            if ends and datetime.fromisoformat(ends) < now:
                continue
            event = p.get("event") or "Weather alert"
            severity = p.get("severity")
            if severity in ("Extreme", "Severe") and p.get("urgency") in ("Immediate", "Expected") \
                    and p.get("certainty") in ("Observed", "Likely"):
                level = ACT
            elif severity in ("Extreme", "Severe", "Moderate"):
                level = WATCH
            else:
                level = NOTE
            low = event.lower()
            kind = next((k for w, k in self.WORDS if re.search(rf"\b{w}", low)), "other")
            out.append(Hazard(
                key=f"nws:{event}:{p.get('senderName')}", kind=kind, level=level,
                title={"ko": f"{kind_name(kind)['ko']} ({event})", "en": event},
                detail={"ko": p.get("headline") or event, "en": p.get("headline") or event},
                source=self.id, url="https://www.weather.gov/alerts", official=True,
                issued=p.get("sent") or "", until=ends or "", instruction=(p.get("instruction") or "").strip()))
        return out


class NoLocal(Source):
    """Countries whose official warnings anbu cannot read yet. Always a visible gap."""

    id = "local"

    def covers(self, place):
        return place.country not in US | {"KR"}


# ── Everywhere ───────────────────────────────────────────────────────────


class USGS(Source):
    # Set on earthquakes from 2023 to mid-2025, checked on later ones: see
    # tools/validate_quakes.py. The estimate runs low, so the lines do too.
    WATCH_AT, ACT_AT = 3.5, 5.0

    id = "usgs"
    ttl = 120
    url = "https://earthquake.usgs.gov/earthquakes/feed/v1.0/summary/2.5_day.geojson"

    def load(self, place):
        return self.parse(net.get(self.url), datetime.now(UTC))

    @staticmethod
    def parse(text: str, now: datetime) -> list[dict]:
        data = json.loads(text)
        made = datetime.fromtimestamp(data["metadata"]["generated"] / 1000, UTC)
        if now - made > timedelta(hours=2):
            raise Unreadable(f"the feed stopped updating at {made:%Y-%m-%d %H:%M} UTC")
        return data["features"]

    def hazards(self, data, place, now):
        out = []
        for f in data:
            p, (lon, lat, depth) = f["properties"], f["geometry"]["coordinates"]
            if p.get("mag") is None or p.get("type") != "earthquake":
                continue
            d = distance_km(place.lat, place.lon, lat, lon)
            mmi = shaking(p["mag"], d, depth or 10.0)
            if mmi < 2.5:
                continue
            level = ACT if mmi >= self.ACT_AT else WATCH if mmi >= self.WATCH_AT else NOTE
            felt = {ACT: ("물건이 떨어지거나 건물이 상할 수 있는 흔들림", "things may fall and buildings may be damaged"),
                    WATCH: ("실내에서 많은 사람이 느끼는 흔들림", "felt by many people indoors"),
                    NOTE: ("일부만 느끼는 약한 흔들림", "weak, felt by few people")}[level]
            out.append(Hazard(
                key=f"usgs:{f['id']}", kind="quake", level=level,
                title={"ko": f"규모 {p['mag']:.1f} 지진", "en": f"Magnitude {p['mag']:.1f} earthquake"},
                detail={"ko": f"{d:,.0f}km 떨어진 곳에서 발생. 추정 진도 {mmi:.0f}: {felt[0]}.",
                        "en": f"{d:,.0f} km away. Estimated intensity {mmi:.0f}: {felt[1]}."},
                source=self.id, url=p.get("url") or self.url, distance_km=d,
                issued=datetime.fromtimestamp(p["time"] / 1000, UTC).isoformat()))
        return out


class GDACS(Source):
    id = "gdacs"
    ttl = 600
    max_age = 6 * 3600
    url = "https://www.gdacs.org/xml/rss.xml"
    # event type: (kind, reach in km). Quakes and fires have better sources here;
    # a drought is not something to act on today.
    TYPES = {"TC": ("cyclone", 300), "FL": ("flood", 100), "VO": ("volcano", 100), "TS": ("tsunami", 300)}

    def load(self, place):
        return self.parse(net.get(self.url))

    @staticmethod
    def parse(text: str) -> list[dict]:
        items = ET.fromstring(text).findall(".//item")
        if not items:  # the feed always carries something; an empty one is a refusal
            raise Unreadable("GDACS answered without any events")

        def tag(item, name):
            return (item.findtext(f"{{*}}{name}") or "").strip()

        out = []
        for i in items:
            if tag(i, "iscurrent") == "false" or tag(i, "eventtype") not in GDACS.TYPES:
                continue
            out.append({"type": tag(i, "eventtype"), "id": tag(i, "eventid"), "level": tag(i, "alertlevel"),
                        "title": (i.findtext("title") or "").strip(), "url": (i.findtext("link") or "").strip(),
                        "lat": float(i.findtext(".//{*}lat")), "lon": float(i.findtext(".//{*}long")),
                        "updated": tag(i, "todate")})
        return out

    def hazards(self, data, place, now):
        out = []
        for e in data:
            kind, reach = self.TYPES[e["type"]]
            d = distance_km(place.lat, place.lon, e["lat"], e["lon"])
            if d > reach:
                continue
            level = {"Red": ACT, "Orange": WATCH}.get(e["level"], NOTE)
            colour = {"Red": "적색", "Orange": "주황색"}.get(e["level"], "녹색")
            name = kind_name(kind)
            out.append(Hazard(
                key=f"gdacs:{e['type']}{e['id']}", kind=kind, level=level,
                title={"ko": f"{name['ko']} ({colour} 경보)", "en": f"{name['en']} ({e['level'].lower()} alert)".capitalize()},
                detail={"ko": f"중심까지 {d:,.0f}km. {e['title']}", "en": f"{d:,.0f} km from its centre. {e['title']}"},
                source=self.id, url=e["url"] or self.url, distance_km=d, issued=e["updated"]))
        return out


class FIRMS(Source):
    """Every detection from one satellite, with a second as backup. No sampling."""

    id = "firms"
    ttl = 1800
    max_age = 6 * 3600
    url = "https://firms.modaps.eosdis.nasa.gov/map/"
    FILES = ("noaa-20-viirs-c2/csv/J1_VIIRS_C2_Global_24h.csv", "noaa-21-viirs-c2/csv/J2_VIIRS_C2_Global_24h.csv")
    BASE = "https://firms.modaps.eosdis.nasa.gov/data/active_fire/"
    NEAR = 10.0

    def load(self, place):
        errors = []
        for f in self.FILES:
            try:
                return self.parse(net.get(self.BASE + f), datetime.now(UTC))
            except Exception as e:  # try the other satellite, then give up out loud
                errors.append(str(e))
        raise Unreadable("; ".join(errors))

    @staticmethod
    def parse(text: str, now: datetime) -> list[tuple]:
        rows = [(float(r["latitude"]), float(r["longitude"]), float(r["frp"] or 0), r["acq_date"], r["acq_time"])
                for r in csv.DictReader(io.StringIO(text)) if r["confidence"] != "low"]
        if not rows:  # somewhere on Earth is always burning
            raise Unreadable("the fire file has a header and no fires")
        newest = datetime.strptime(max(r[3] for r in rows), "%Y-%m-%d").replace(tzinfo=UTC)
        if now - newest > timedelta(hours=48):
            raise Unreadable(f"the fire file stopped at {newest:%Y-%m-%d}")
        return rows

    def hazards(self, data, place, now):
        near = []
        for lat, lon, frp, day, time in data:
            if abs(lat - place.lat) > 0.1:
                continue
            d = distance_km(place.lat, place.lon, lat, lon)
            if d <= self.NEAR:
                near.append((d, frp, day, time.zfill(4)))
        if not near:
            return []
        closest = min(n[0] for n in near)
        day, time = max((n[2], n[3]) for n in near)
        level = WATCH if len(near) >= 5 and sum(n[1] for n in near) >= 50 else NOTE
        return [Hazard(
            key="firms:near", kind="fire", level=level,
            title={"ko": "위성이 감지한 열", "en": "Heat seen by satellite"},
            detail={"ko": f"{self.NEAR:.0f}km 안에서 24시간 동안 {len(near)}번 감지, 가장 가까운 곳은 {closest:.1f}km. "
                          "산불일 수도, 공장이나 소각일 수도 있습니다.",
                    "en": f"{len(near)} detections within {self.NEAR:.0f} km in 24 hours, the closest {closest:.1f} km away. "
                          "It may be a wildfire, or a factory or controlled burn."},
            source=self.id, url=f"{self.url}#d:24hrs;@{place.lon:.1f},{place.lat:.1f},11z", distance_km=closest,
            issued=f"{day}T{time[:2]}:{time[2:]}:00+00:00")]


class Air(Source):
    id = "air"
    ttl = 1800
    max_age = 3 * 3600
    url = "https://open-meteo.com/en/docs/air-quality-api"

    def cache_key(self, place):
        return f"air:{place.lat:.1f},{place.lon:.1f}"

    def load(self, place):
        cur = json.loads(net.get(
            "https://air-quality-api.open-meteo.com/v1/air-quality"
            f"?latitude={place.lat:.1f}&longitude={place.lon:.1f}&current=pm2_5"))["current"]
        if cur.get("pm2_5") is None:
            raise Unreadable("no fine dust value for this place")
        return cur

    def hazards(self, data, place, now):
        pm = data["pm2_5"]
        if pm <= 35:  # Korean Ministry of Environment bands: 36-75 bad, over 75 very bad
            return []
        ko, en = ("매우 나쁨", "very high") if pm > 75 else ("나쁨", "high")
        return [Hazard(
            key=f"air:{'very' if pm > 75 else 'bad'}", kind="air", level=WATCH if pm > 75 else NOTE,
            title={"ko": f"초미세먼지 {ko}", "en": f"Fine dust {en}"},
            detail={"ko": f"PM2.5 {pm:.0f}㎍/㎥. 측정값이 아니라 대기 모델 추정값입니다.",
                    "en": f"PM2.5 {pm:.0f} µg/m³. This is a model estimate, not a station reading."},
            source=self.id, url=self.url, issued=data["time"] + "+00:00")]


ALL: list[Source] = [KMA(), NWS(), NoLocal(), USGS(), GDACS(), FIRMS(), Air()]
