"""What the globe draws: the same answers the list uses, but for everywhere at once.

Each layer says which sources stand behind it and whether they answered. An
empty layer means "nothing" only when every one of them did.
"""
from __future__ import annotations

import json
import re
import threading
import time
import urllib.parse
from concurrent.futures import Future, ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from functools import lru_cache

from anbu import eumap, krzones, net
from anbu.base import Source, Unreadable
from anbu.check import Checker
from anbu.europe import FEEDS, MeteoAlarm
from anbu.geo import distance_km, nest
from anbu.japan import BASE, JMA, kept_up
from anbu.japan import _table as jma_table
from anbu.look import countries
from anbu.model import Place
from anbu.places import korea
from anbu.quakes import KMAQuake
from anbu.sources import FIRMS, GDACS, KMA, NWS, US, USGS
from anbu.text import SOURCE, kind_name

DAY = timedelta(hours=24)
GRADE = {2: ("주의", "yellow"), 3: ("심각", "orange"), 4: ("위험", "red")}


class Rain(Source):
    """NASA IMERG: rain and snow seen from orbit, every 30 minutes, some hours late."""

    id = "rain"
    ttl = 900
    max_age = 3 * 3600
    url = "https://gpm.nasa.gov/data/imerg"
    LAYER = "https://gibs.earthdata.nasa.gov/wmts/epsg3857/best/"
    TILES = "IMERG_Precipitation_Rate_30min/default/{time}/GoogleMapsCompatible_Level6/{{z}}/{{y}}/{{x}}.png"

    def load(self, place):
        now = datetime.now(timezone.utc)
        return self.parse(net.get(
            f"{self.LAYER}1.0.0/IMERG_Precipitation_Rate_30min/default/GoogleMapsCompatible_Level6/all/"
            f"{now - 2 * DAY:%Y-%m-%d}--{now + DAY:%Y-%m-%d}.xml"), now)

    @staticmethod
    def parse(xml: str, now: datetime) -> datetime:
        times = re.findall(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ", xml)
        if not times:
            raise Unreadable("no time in the rain layer")
        newest = datetime.fromisoformat(max(times))
        if now - newest > DAY:
            raise Unreadable(f"the rain layer stopped at {newest}")
        return newest


class USAreas(Source):
    """Every US watch, warning and advisory with its outline, from the weather service's own map."""

    id = "nws"
    ttl = 300
    url = "https://www.weather.gov/alerts"
    MAP = "https://mapservices.weather.noaa.gov/eventdriven/rest/services/WWA/watch_warn_adv/MapServer/1/query?"
    WORST = ("tornado warning", "extreme wind", "hurricane warning", "typhoon warning", "tsunami warning", "flash flood warning",
             "storm surge warning", "blizzard warning", "ice storm warning", "extreme cold warning", "extreme heat warning")

    def cache_key(self, place):
        return "nws:areas"

    PARTS = ("sig='W'", "sig='Y'", "sig='A' OR prod_type='Air Quality Alert'")

    def load(self, place):
        """The table is emptied and refilled every five minutes, so an answer only counts if it adds up."""
        for wait in (0, 4):
            time.sleep(wait)
            with ThreadPoolExecutor(3) as pool:
                texts = list(pool.map(self._get, self.PARTS))
            total = json.loads(net.get(self.MAP + urllib.parse.urlencode({"where": " OR ".join(self.PARTS), "returnCountOnly": "true", "f": "json"})))
            try:
                return self.parse(texts, total.get("count"), datetime.now(timezone.utc))
            except Unreadable as e:
                why = e
        raise why

    def _get(self, where: str) -> str:
        return net.get(self.MAP + urllib.parse.urlencode({
            "where": where, "outFields": "prod_type,sig,wfo,onset,ends,expiration,idp_ingestdate", "f": "geojson", "outSR": 4326,
            "maxAllowableOffset": 0.01, "geometryPrecision": 3}))

    @staticmethod
    def parse(texts: list[str], total: int | None, now: datetime) -> list[dict]:
        found = []
        for data in map(json.loads, texts):
            if not isinstance(data.get("features"), list):
                raise Unreadable(f"the US map answered with {str(data.get('error'))[:80]}")
            found += data["features"]
        if not found:  # over that much land and sea, something is always in force
            raise Unreadable("the US map answered without any warnings")
        if len(found) != total:
            raise Unreadable(f"the US map sent {len(found)} of {total} warnings")
        newest = datetime.fromtimestamp(max(f["properties"]["idp_ingestdate"] for f in found) / 1000, timezone.utc)
        if now - newest > timedelta(hours=3):
            raise Unreadable(f"the US map stopped at {newest:%Y-%m-%d %H:%M} UTC")
        for f in found:
            p = f["properties"]
            for k in ("onset", "ends", "expiration"):  # "until further notice" comes as a single space
                p[k] = (p.get(k) or "").strip()
                p[k] and datetime.fromisoformat(p[k])  # a time we cannot read must fail here, not halfway through the map
        return found

    @classmethod
    def grade(cls, p: dict) -> int:
        """4 for the few that call for shelter at once, 3 warning, 2 watch or advisory, 1 a statement."""
        event = p["prod_type"].lower()
        if event.startswith(cls.WORST):
            return 4
        return {"W": 3, "A": 2, "Y": 2}.get((p["sig"] or "").strip(), 2 if event == "air quality alert" else 1)


class JapanAreas(Source):
    """Japan's warnings for its 142 forecast areas. Municipalities have no outlines in one file."""

    id = "jma"
    url = JMA.url

    def cache_key(self, place):
        return "jma:areas"

    def load(self, place):
        return self.parse(net.get(BASE + "warning/data/r8/map.json"), net.get(BASE + "warning/data/r8/map_time.json"),
                          jma_table("common/const/geojson/class10s.json"), datetime.now(timezone.utc))

    @staticmethod
    def parse(warnings: str, clock: str, outlines: dict, now: datetime) -> list[dict]:
        kept_up(clock, now)
        areas: dict[str, dict] = {}
        for f in outlines["features"]:
            if f["geometry"]:
                g, p = f["geometry"], f["properties"]
                a = areas.setdefault(p["code"], {"name": p["name"], "en": p.get("enName") or "", "shape": [], "warnings": {}})
                a["shape"] += g["coordinates"] if g["type"] == "MultiPolygon" else [g["coordinates"]]
        seen = set()
        for bulletin in json.loads(warnings):
            for item in bulletin["warning"].get("class10Items", []):
                seen.add(item["areaCode"])
                for k in item["kinds"]:
                    if k.get("code") and k["status"] != "解除":
                        areas[item["areaCode"]]["warnings"][k["code"]] = bulletin["reportDatetime"]
        if len(seen) < 100:
            raise Unreadable(f"only {len(seen)} areas in the JMA warnings")
        return [{"code": c, **a} for c, a in areas.items() if a["warnings"]]


def _ms(t: datetime) -> int:
    return int(t.timestamp() * 1000)


def _point(lon: float, lat: float, **properties) -> dict:
    return {"type": "Feature", "geometry": {"type": "Point", "coordinates": [round(lon, 4), round(lat, 4)]}, "properties": properties}


@lru_cache(maxsize=4096)
def _outline(code: str) -> list:
    return nest([eumap.unpack(r) for r in eumap.zones()["shapes"][code][1:]])


@lru_cache(maxsize=512)
def _ground(i: int) -> list:
    return nest(countries()[i]["rings"])


@lru_cache(maxsize=256)
def _korean_towns(region: str) -> list[tuple[float, float, str, str]]:
    """Every town (lat, lon, district, in/part) a KMA region text covers. "unsure" is kept, never dropped."""
    how = {d: krzones.match(region, *d) for d in {(r[0], r[1]) for r in korea()}}
    return [(float(r[4]), float(r[5]), f"{r[0]} {r[1]}".strip(), how[r[0], r[1]]) for r in korea() if how[r[0], r[1]]]


class World:
    LAYERS = ("quakes", "events", "fires", "warnings", "coverage", "rain")

    def __init__(self, checker: Checker, patience: float = 6) -> None:
        self.checker, self.patience = checker, patience
        self.pool = ThreadPoolExecutor(max_workers=6)
        self.many = ThreadPoolExecutor(max_workers=8)  # 39 countries must not hold up the rest
        self.running: dict[str, Future] = {}
        self.guard = threading.Lock()

    def _ask(self, wanted: list[tuple[Source, Place]]) -> list[tuple]:
        """(status, checked at, data) for each. A slow one is "loading" now and ready for the next look."""
        jobs = []
        with self.guard:
            for source, place in wanted:
                key = source.cache_key(place)
                if key not in self.running or self.running[key].done():
                    self.running[key] = (self.many if source is METEO else self.pool).submit(self.checker.recall, source, place)
                jobs.append(self.running[key])
        until = time.monotonic() + self.patience
        out = []
        for (source, place), job in zip(wanted, jobs):
            try:
                found = job.result(max(0.0, until - time.monotonic()))
            except TimeoutError:
                found = None
            out.append(self.checker.usable(source, place, found))
        return out

    def layer(self, name: str, lang: str, now: datetime | None = None) -> dict:
        now = now or datetime.now(timezone.utc)
        parts, features, extra = getattr(self, f"_{name}")(lang, now)
        return {"layer": name, "now": _ms(now), "parts": parts, **extra,
                "data": {"type": "FeatureCollection", "features": features}}

    @staticmethod
    def _part(source_id: str, lang: str, status: str, at: datetime | None, name: str = "") -> dict:
        return {"id": source_id, "name": name or SOURCE[source_id][lang], "status": status, "checked": at.isoformat() if at else None}

    def _quakes(self, lang, now):
        nowhere = Place("", "", "", 0, 0)
        (s1, at1, usgs), (s2, at2, kma) = self._ask([(USGS(), nowhere), (KMAQUAKE, nowhere)])
        found = []
        for q in (kma or {"quakes": []})["quakes"]:
            if now - q["at"] <= DAY:
                found.append((q["at"], q["lat"], q["lon"], q["mag"], q["depth"], q["where"], KMAQuake.url, "kmaq"))
        for f in usgs or []:
            p, (lon, lat, depth) = f["properties"], f["geometry"]["coordinates"]
            at = datetime.fromtimestamp(p["time"] / 1000, timezone.utc)
            if p.get("mag") is None or p.get("type") != "earthquake" or now - at > DAY:
                continue
            if any(abs((at - k[0]).total_seconds()) < 120 and distance_km(lat, lon, k[1], k[2]) < 150 for k in found if k[7] == "kmaq"):
                continue  # Korea's own record of the same earthquake is already here
            found.append((at, lat, lon, p["mag"], depth, p.get("place") or "", p.get("url") or USGS.url, "usgs"))
        return ([self._part("usgs", lang, s1, at1), self._part("kmaq", lang, s2, at2)],
                [_point(lon, lat, id=f"{src}:{_ms(at)}", t=_ms(at), mag=round(mag, 1), depth=depth if depth is None else round(depth),
                        place=place, url=url, source=SOURCE[src][lang])
                 for at, lat, lon, mag, depth, place, url, src in sorted(found, key=lambda q: q[3])], {})

    def _events(self, lang, now):
        (status, at, data), = self._ask([(GDACS(), Place("", "", "", 0, 0))])
        return [self._part("gdacs", lang, status, at)], [
            _point(e["lon"], e["lat"], id=f"{e['type']}{e['id']}", kind=GDACS.TYPES[e["type"]][0],
                   name=kind_name(GDACS.TYPES[e["type"]][0])[lang], level={"Red": 2, "Orange": 1}.get(e["level"], 0),
                   title=e["title"], url=e["url"], updated=e["updated"], source=SOURCE["gdacs"][lang])
            for e in data or []], {}

    def _fires(self, lang, now):
        (status, at, data), = self._ask([(FIRMS(), Place("", "", "", 0, 0))])
        cells: dict[tuple, list] = {}
        for lat, lon, frp, day, clock in data or []:
            clock = clock.zfill(4)
            key = (round(lat * 20), round(lon * 20), day, clock[:2])  # about 5 km, and one hour
            cell = cells.setdefault(key, [0, 0.0, 0.0, 0.0])
            for i, v in enumerate((1, frp, lat, lon)):
                cell[i] += v
        return [self._part("firms", lang, status, at)], [
            _point(c[3] / c[0], c[2] / c[0], n=c[0], frp=round(c[1], 1),
                   t=_ms(datetime.fromisoformat(f"{k[2]}T{k[3]}:00:00+00:00"))) for k, c in cells.items()], {}

    def _official(self) -> dict[str, tuple]:
        """What every readable country's own weather service says: {country: (status, checked at, data)}."""
        who = {"KR": KMA_, "US": USAREAS, "JP": JAPANAREAS, **{c: METEO for c in sorted(FEEDS)}}
        return dict(zip(who, self._ask([(source, Place("", "", "", 0, 0, c)) for c, source in who.items()])))

    def _coverage(self, lang, now):
        """Where official warnings cannot be read: never, or not right now. The rest of the map is only as good as this."""
        said = self._official()
        blind, states = [], []
        for i, c in enumerate(countries()):
            status = "none" if c.get("away") else said["US" if c["code"] in US else c["code"]][0] if c["code"] in said or c["code"] in US else "none"
            states.append(status)
            if status in ("none", "failed", "loading"):
                blind.append({"type": "Feature", "geometry": {"type": "MultiPolygon", "coordinates": _ground(i)},
                              "properties": {"id": f"blind:{i}", "code": c["code"], "name": c["name"], "state": status}})
        return [{"id": "coverage", "name": "", "status": "loading" if "loading" in states else "ok", "checked": now.isoformat()}], blind, {
            "readable": sum(s in ("ok", "stale") for s, _, _ in said.values()), "countries": len(said)}

    def _warnings(self, lang, now):
        said = self._official()
        korea_status, korea_at, rows = said.pop("KR")
        us_status, us_at, us = said.pop("US")
        japan_status, japan_at, japan = said.pop("JP")
        names, asked = list(said), list(said.values())
        areas: dict[str, dict] = {}
        lost = 0
        for country, (_, _, data) in said.items():
            for w in data or []:
                if w["grade"] < 2 or not METEO._live(w, now):
                    continue
                onset = datetime.fromisoformat(w["onset"])
                kind = METEO.KINDS.get(w["type"], "other")
                item = {"kind": kind, "grade": w["grade"], "title": kind_name(kind)[lang] if kind != "other" else w["event"],
                        "area": w["area"], "from": _ms(onset), "until": w["expires"], "url": w["url"]}
                shapes = {}
                if w["polygons"]:
                    shapes[f"{country}:{hash(str(w['polygons']))}"] = lambda w=w: nest(w["polygons"])
                else:
                    for code in METEO.codes(w):
                        shapes[code] = lambda code=code: _outline(code)
                lost += not shapes
                for key, shape in shapes.items():
                    area = areas.setdefault(key, {"shape": shape, "items": []})
                    if not any(i["title"] == item["title"] and i["grade"] == item["grade"] for i in area["items"]):
                        area["items"].append(item)
        features = []
        for key, a in areas.items():
            items = sorted(a["items"], key=lambda i: -i["grade"])
            features.append({"type": "Feature", "geometry": {"type": "MultiPolygon", "coordinates": a["shape"]()}, "properties": {
                "id": key, "grade": items[0]["grade"], "area": items[0]["area"], "url": items[0]["url"], "source": SOURCE["eu"][lang],
                "items": [{k: i[k] for k in ("title", "grade", "from", "until")} for i in items]}})
        features += self._korea(rows or [], lang) + self._us(us or [], lang, now) + self._japan(japan or [], lang)
        done = sum(s in ("ok", "stale") for s, _, _ in asked)
        waiting = any(s == "loading" for s, _, _ in asked)
        status = "ok" if done == len(names) and not lost else "loading" if waiting else "failed"
        name = f"MeteoAlarm {done}/{len(names)}" + ("개국" if lang == "ko" else " countries")
        return [self._part("kma", lang, korea_status, korea_at), self._part("nws", lang, us_status, us_at), self._part("jma", lang, japan_status, japan_at),
                self._part("eu", lang, status, max((a for _, a, _ in asked if a), default=None), name)], features, {"lost": lost}

    @staticmethod
    def _us(found: list[dict], lang: str, now: datetime) -> list[dict]:
        out = []
        for i, f in enumerate(found):
            p, g = f["properties"], f["geometry"]
            until = p["ends"] or p["expiration"]
            grade = USAreas.grade(p)
            if grade < 2 or not g or until and datetime.fromisoformat(until) < now:
                continue
            kind = NWS.kind(p["prod_type"])
            title = f"{kind_name(kind)['ko']} ({p['prod_type']})" if lang == "ko" else p["prod_type"]
            office = p["wfo"].removeprefix("K")
            out.append({"type": "Feature", "geometry": g, "properties": {
                "id": f"US:{i}", "grade": grade, "url": USAreas.url, "source": SOURCE["nws"][lang],
                "area": f"미국 기상청 {office} 발표 구역" if lang == "ko" else f"Issued by NWS {office}",
                "items": [{"title": title, "grade": grade, "from": _ms(datetime.fromisoformat(p["onset"])) if p["onset"] else None, "until": until}]}})
        return out

    @staticmethod
    def _japan(areas: list[dict], lang: str) -> list[dict]:
        out = []
        for a in areas:
            items = []
            for code, issued in a["warnings"].items():
                name, level = JMA.CODES.get(code, ("other", 2))
                if level >= 2:
                    items.append({"title": JMA.title(name, level)[1][lang], "grade": min(level, 4), "from": _ms(datetime.fromisoformat(issued)), "until": ""})
            if items:
                items.sort(key=lambda i: -i["grade"])
                out.append({"type": "Feature", "geometry": {"type": "MultiPolygon", "coordinates": a["shape"]}, "properties": {
                    "id": f"JP:{a['code']}", "grade": items[0]["grade"], "area": f"{a['name']} ({a['en']})" if a["en"] else a["name"], "part": True,
                    "url": f"{JMA.url}#area_type=class20s", "source": SOURCE["jma"][lang], "items": items}})
        return out

    @staticmethod
    def _korea(rows: list[dict], lang: str) -> list[dict]:
        """Korean zones come without outlines, so every town inside gets a dot."""
        towns: dict[tuple, dict] = {}
        for w in rows:
            level, ko, en = next((v for k, v in KMA.LEVELS.items() if k in w["level"]), (1, w["level"], "notice"))
            grade = 4 if level == 2 else 3 if ko == "주의보" else 2
            kind = KMA.KINDS.get(w["type"], "other")
            title = f"{w['type']} {ko}" if lang == "ko" else f"{kind_name(kind)['en']} {en}".capitalize()
            for lat, lon, district, how in _korean_towns(w["region"]):
                town = towns.setdefault((lon, lat), {"grade": 0, "area": district, "part": True, "items": []})
                town["grade"] = max(town["grade"], grade)
                town["part"] = town["part"] and how != "in"
                town["items"].append({"title": title, "grade": grade, "from": w["starts"], "until": w["ends"]})
        return [_point(lon, lat, id=f"KR:{lat},{lon}", url=KMA.url, source=SOURCE["kma"][lang],
                       **{**t, "items": sorted(t["items"], key=lambda i: -i["grade"])}) for (lon, lat), t in towns.items()]

    def _rain(self, lang, now):
        (status, at, when), = self._ask([(Rain(), Place("", "", "", 0, 0))])
        tiles = Rain.LAYER + Rain.TILES.format(time=f"{when:%Y-%m-%dT%H:%M:%SZ}") if when else None
        return [self._part("rain", lang, status, at)], [], {"tiles": tiles, "time": _ms(when) if when else None}


KMA_, METEO, KMAQUAKE, USAREAS, JAPANAREAS = KMA(), MeteoAlarm(), KMAQuake(), USAreas(), JapanAreas()
