"""Earthquakes in Korea and Japan, with the shaking measured in each district.

The USGS list leaves out most small earthquakes here. On 2026-12-22 a magnitude
3.6 shook Seocheon at intensity 5 and was still missing 19 hours later.
"""
from __future__ import annotations

import json
import re
import urllib.error
from datetime import datetime, timedelta, timezone
from html.parser import HTMLParser

from anbu import japan, net
from anbu.base import Source, Unreadable, after_quake
from anbu.geo import distance_km, shaking
from anbu.krzones import sido_key, squash
from anbu.model import ACT, NOTE, WATCH, Hazard

KST = timezone(timedelta(hours=9))  # Japan keeps the same time
DAY = timedelta(hours=24)
FELT = {ACT: ("물건이 떨어지거나 건물이 상할 수 있는 흔들림", "things may fall and buildings may be damaged"),
        WATCH: ("실내에서 많은 사람이 느끼는 흔들림", "felt by many people indoors"),
        NOTE: ("일부만 느끼는 약한 흔들림", "weak, felt by few people")}

FIVE = ("거의 모든 사람이 느끼고 그릇이나 창문이 깨질 수 있는 흔들림", "felt by nearly everyone, dishes and windows may break")


class _Cells(HTMLParser):
    """Rows of cells, with the number of any roma_N.png in place of the picture."""

    def __init__(self) -> None:
        super().__init__()
        self.rows: list[tuple[str, list[str]]] = []
        self.map = ""
        self.maps: list[str] = []
        self.starts = ""

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "tr":
            self.rows.append((a.get("class") or a.get("id") or "", []))
            self.maps.append("")
        elif tag in ("td", "th") and self.rows:
            self.rows[-1][1].append("")
        elif tag == "img" and self.rows and self.rows[-1][1]:
            if m := re.search(r"roma_(\d+)\.png", a.get("src") or ""):
                self.rows[-1][1][-1] += m[1]
        elif tag == "a" and self.rows:
            if m := re.search(r"eqk_img_(\d_\d{14})\.png", a.get("href") or ""):
                self.maps[-1] = m[1]
        elif tag == "input" and a.get("name") == "startTm":
            self.starts = a.get("value") or ""

    def handle_data(self, data):
        if self.rows and self.rows[-1][1]:
            self.rows[-1][1][-1] += data


class KMAQuake(Source):
    id = "kmaq"
    ttl = 120
    url = "https://www.weather.go.kr/w/eqk-vol/search/korea.do"
    DETAIL = "https://www.weather.go.kr/w/XML/INTENSITY/i_{}.html"
    ROMAN = {r: n for n, r in enumerate("ⅠⅡⅢⅣⅤⅥⅦⅧⅨⅩ", 1)}
    # Incheon was redrawn in July 2026; the place table still has the old districts.
    REDRAWN = {"중구": ("영종구", "제물포구"), "동구": ("제물포구",), "서구": ("서해구", "검단구")}

    def __init__(self) -> None:
        self.settled: dict[str, dict] = {}

    def covers(self, place):
        return place.country == "KR"

    def load(self, place):
        now = datetime.now(KST)
        data = self.parse(net.get(self.url))
        for q in data["quakes"]:
            if now - q["at"] > DAY or (q["max"] or 9) < 3:
                continue  # nobody felt it, so there is nothing to look up
            q["districts"] = self.settled.get(q["id"]) or self.districts(q["id"])
            if q["districts"] and now - q["at"] > timedelta(hours=2):
                self.settled[q["id"]] = q["districts"]
        return data

    def districts(self, quake: str) -> dict | None:
        try:
            return self.parse_districts(net.get(self.DETAIL.format(quake), encoding="cp949"))
        except (Unreadable, urllib.error.URLError, TimeoutError):
            return None  # published some minutes after the quake; estimate until then

    @classmethod
    def parse(cls, html: str) -> dict:
        p = _Cells()
        p.feed(html)
        if 'id="excel_body"' not in html or not re.fullmatch(r"\d{4}-\d\d-\d\d", p.starts):
            raise Unreadable("the KMA page no longer looks like the earthquake list")
        out = []
        for (_, cells), image in zip(p.rows, p.maps):
            c = [re.sub(r"\s+", " ", x).strip() for x in cells]
            if len(c) < 8 or not c[0].isdigit():
                continue
            lat, lon = (float(re.fullmatch(r"(-?[\d.]+) ?[NE]", x)[1]) for x in c[5:7])
            out.append({"id": image, "at": datetime.strptime(c[1], "%Y/%m/%d %H:%M:%S").replace(tzinfo=KST),
                        "mag": float(c[2]), "depth": float(c[3]) if c[3][:1].isdigit() else None,
                        "max": cls.ROMAN.get(c[4]), "lat": lat, "lon": lon, "where": c[7], "districts": None})
        starts = datetime.strptime(p.starts, "%Y-%m-%d").replace(tzinfo=KST)
        if not out and datetime.now(KST) - starts > timedelta(days=30):
            raise Unreadable("the KMA earthquake list is empty")  # Korea has about 70 a year
        return {"starts": starts, "quakes": out}

    @staticmethod
    def parse_districts(html: str) -> dict:
        """{(province code, district): intensity}, and (code, "") for the province's strongest."""
        p = _Cells()
        p.feed(html)
        out, names = {}, {}
        for tag, cells in p.rows:
            m = re.fullmatch(r"(sido|sigungu)_(\d+)", tag)
            if not m or len(cells) < 2 or not cells[1].strip().isdigit():
                continue
            name = squash(cells[0]).rstrip("+")
            if m[1] == "sido":
                names[m[2]] = sido_key(name)
            out[m[2], "" if m[1] == "sido" else name] = int(cells[1])
        if len(out) < 200:
            raise Unreadable("the KMA intensity table is incomplete")
        return {(names.get(code), name): v for (code, name), v in out.items()}

    def measured(self, districts: dict, place) -> tuple[int, bool] | None:
        """Intensity here, and whether it is only the strongest in the province."""
        home, gu = sido_key(place.admin1), squash(place.admin2)
        names = self.REDRAWN.get(gu, (gu,)) if home == "인천" else (gu,)
        here = [v for (s, n), v in districts.items() if s == home and n and gu and n.startswith(names)]
        if here:
            return max(here), False
        whole = districts.get((home, ""))
        return (whole, True) if whole is not None else None

    def hazards(self, data, place, now):
        out = []
        for q in data["quakes"]:
            if now - q["at"] > DAY:
                continue
            d = distance_km(place.lat, place.lon, q["lat"], q["lon"])
            found = self.measured(q["districts"], place) if q["districts"] else None
            if found:
                mmi, whole = found
                ko, en = (("시·도 최대 진도", "Strongest in the province: intensity") if whole else ("관측 진도", "Measured intensity"))
            else:
                mmi = min(shaking(q["mag"], d, q["depth"] or 10.0), q["max"] or 10)
                ko, en = "추정 진도", "Estimated intensity"
            if mmi < 2.5:
                continue
            # The estimate runs low, so its line sits lower: see USGS in sources.py.
            level = ACT if mmi >= 5 else WATCH if mmi >= (4 if found else 3.5) else NOTE
            felt = FIVE if round(mmi) == 5 else FELT[level]
            out.append(Hazard(
                key=f"kmaq:{q['at']:%Y%m%d%H%M%S}", kind="quake", level=after_quake(level, mmi >= 7, now - q["at"]),
                title={"ko": f"규모 {q['mag']:.1f} 지진", "en": f"Magnitude {q['mag']:.1f} earthquake"},
                detail={"ko": f"{q['where']}, {d:,.0f}km 거리. {ko} {mmi:.0f}: {felt[0]}.",
                        "en": f"{d:,.0f} km away ({q['where']}). {en} {mmi:.0f}: {felt[1]}."},
                source=self.id, url=self.DETAIL.format(q["id"]) if q["districts"] else self.url,
                official=True, distance_km=d, at=(q["lat"], q["lon"]), issued=q["at"].isoformat()))
        return out

    def gap(self, data, place, now):
        # The list starts over on 1 January, so for a day it cannot show last night.
        return "the list starts today, so earlier earthquakes are missing" if now - data["starts"] < DAY else ""


class JMAQuake(Source):
    id = "jmaq"
    ttl = 120
    url = "https://www.jma.go.jp/bosai/map.html#contents=earthquake_map"
    LIST = "https://www.jma.go.jp/bosai/quake/data/list.json"
    # Japan's own scale. 3 is felt by most people indoors; from 5 lower, things fall.
    SCALE = {"1": (0, NOTE), "2": (1, NOTE), "3": (2, WATCH), "4": (3, WATCH), "5-": (4, ACT), "5+": (5, ACT),
             "6-": (6, ACT), "6+": (7, ACT), "7": (8, ACT)}
    WORDS = {"5-": ("5약", "5 lower"), "5+": ("5강", "5 upper"), "6-": ("6약", "6 lower"), "6+": ("6강", "6 upper")}

    def covers(self, place):
        return place.country == "JP"

    def load(self, place):
        return self.parse(net.get(self.LIST), datetime.now(KST))

    @staticmethod
    def parse(text: str, now: datetime) -> list[dict]:
        rows = json.loads(text)
        newest = max((datetime.fromisoformat(r["rdt"]) for r in rows), default=None)
        if newest is None or now - newest > timedelta(days=5):  # Japan feels one most days
            raise Unreadable(f"the JMA earthquake list stopped at {newest}")
        latest: dict[str, dict] = {}
        for r in sorted(rows, key=lambda r: r["ctt"]):  # later bulletins replace earlier ones
            if "取消" in r.get("ift", ""):
                latest.pop(r["eid"], None)
            elif r.get("int"):
                known = latest.get(r["eid"], {})
                detailed = any(p.get("city") for p in r["int"])
                latest[r["eid"]] = r if detailed or not known.get("detailed") else known
                latest[r["eid"]]["detailed"] = detailed or known.get("detailed", False)
        return list(latest.values())

    @staticmethod
    def centre(r: dict) -> tuple[float, float] | None:
        m = re.match(r"([+-][\d.]+)([+-][\d.]+)", r.get("cod") or "")  # "+38.3+142.1-50000/"
        return (float(m[1]), float(m[2])) if m else None

    def hazards(self, data, place, now):
        out = []
        recent = [r for r in data if now - datetime.fromisoformat(r["at"]) <= DAY]
        code = japan.municipality(place) if recent else ""
        for r in recent:
            pref = next((p for p in r["int"] if p["code"] == code[:2]), None)
            if pref is None:
                continue
            # Warnings split large cities into parts, earthquakes do not: compare the city.
            towns = [c["maxi"] for c in pref.get("city", []) if c["code"][:5] == code[:5]]
            if pref.get("city") and not towns:
                continue
            strength = towns[0] if towns else pref["maxi"]
            rank, level = self.SCALE.get(strength, (0, WATCH))
            if rank < 1 and strength in self.SCALE:
                continue
            ko, en = self.WORDS.get(strength, (strength, strength))
            title = ("규모 {0} 지진", "Magnitude {0} earthquake") if r.get("mag") else ("지진", "Earthquake")
            where = ("관측 진도", "Measured intensity") if towns else ("현 최대 진도", "Strongest in the prefecture: intensity")
            out.append(Hazard(
                key=f"jmaq:{r['eid']}", kind="quake",
                level=after_quake(level, rank >= 6, now - datetime.fromisoformat(r["at"])),
                title={"ko": title[0].format(r.get("mag")), "en": title[1].format(r.get("mag"))},
                detail={"ko": f"진앙 {r.get('anm') or '조사 중'}. {where[0]}(일본 기준) {ko}: {FELT[level][0]}.",
                        "en": f"{r.get('en_anm') or 'Epicentre under review'}. {where[1]} (Japanese scale) {en}: {FELT[level][1]}."},
                source=self.id, url=self.url, official=True, issued=r["at"], at=self.centre(r)))
        return out
