"""Official weather warnings from 39 countries, through MeteoAlarm.

This reads the short list, which holds what is in force today and tomorrow. The
full one adds later days, and every all-clear: 40 MB for the Netherlands alone.

A warning names its area by polygon, by MeteoAlarm's own region code, or by one
of several statistical codes. eumap.py knows the outlines and the other codes;
an area we cannot place is reported as a gap, never dropped.
"""
from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from functools import lru_cache

from anbu import eumap, net
from anbu.base import Source, Unreadable
from anbu.geo import edge_km
from anbu.model import ACT, NOTE, WATCH, Hazard, Place
from anbu.text import kind_name

FEEDS = {
    "AD": "andorra", "AT": "austria", "BE": "belgium", "BA": "bosnia-herzegovina", "BG": "bulgaria", "HR": "croatia",
    "CY": "cyprus", "CZ": "czechia", "DK": "denmark", "EE": "estonia", "FI": "finland", "FR": "france", "DE": "germany",
    "GR": "greece", "HU": "hungary", "IS": "iceland", "IE": "ireland", "IL": "israel", "IT": "italy", "LV": "latvia",
    "LT": "lithuania", "LU": "luxembourg", "MT": "malta", "MD": "moldova", "ME": "montenegro", "NL": "netherlands",
    "NO": "norway", "PL": "poland", "PT": "portugal", "MK": "republic-of-north-macedonia", "RO": "romania", "RS": "serbia",
    "SK": "slovakia", "SI": "slovenia", "ES": "spain", "SE": "sweden", "CH": "switzerland", "UA": "ukraine", "GB": "united-kingdom",
}
ATOM, CAP = "{http://www.w3.org/2005/Atom}", "{urn:oasis:names:tc:emergency:cap:1.2}"
MARGIN = 1.5  # km; the stored outlines are rounded to about one


@lru_cache(maxsize=256)
def regions(country: str, lat: float, lon: float) -> frozenset[str] | None:
    """Region codes at a point. None when the country has outlines but the point is in none of them."""
    found, outlines = set(), False
    for code, rings in eumap.zones()["shapes"].items():
        if not code.startswith(country):
            continue
        outlines = True
        west, south, east, north = rings[0]
        if west - 5 <= lon * 100 <= east + 5 and south - 5 <= lat * 100 <= north + 5:
            if edge_km(lat, lon, [eumap.unpack(r) for r in rings[1:]]) <= MARGIN:
                found.add(code)
    return frozenset(found) if found or not outlines else None


class MeteoAlarm(Source):
    id = "eu"
    ttl = 600
    max_age = 2 * 3600
    url = "https://meteoalarm.org"
    KINDS = {"wind": "wind", "snow-ice": "snow", "thunderstorm": "storm", "fog": "fog", "high-temperature": "heat",
             "low-temperature": "cold", "coastalevent": "surge", "forest-fire": "fire", "avalanches": "avalanche", "rain": "rain",
             "flooding": "flood", "rain-flood": "flood", "marine-hazard": "waves", "drought": "dry"}
    GRADES = {"green": 1, "yellow": 2, "orange": 3, "red": 4}
    SEVERITY = {"Extreme": 4, "Severe": 3, "Moderate": 2}
    COLOUR = {4: ("적색", "red"), 3: ("주황색", "orange"), 2: ("황색", "yellow")}

    def covers(self, place):
        return place.country in FEEDS

    def cache_key(self, place):
        return f"eu:{place.country}"

    def load(self, place):
        data = self.parse(net.get(f"https://feeds.meteoalarm.org/feeds/meteoalarm-legacy-atom-{FEEDS[place.country]}"),
                          datetime.now(timezone.utc))
        if any(not w["polygons"] for w in data):
            eumap.zones()  # now, so that a missing map makes this source fail instead of guess
        return data

    @classmethod
    def parse(cls, text: str, now: datetime) -> list[dict]:
        root = ET.fromstring(text)
        made = root.findtext(ATOM + "updated")
        if root.tag != ATOM + "feed" or not made:
            raise Unreadable("this is not a MeteoAlarm list")
        if now - datetime.fromisoformat(made) > timedelta(hours=3):
            raise Unreadable(f"the MeteoAlarm list stopped at {made}")
        out = []
        for e in root.findall(ATOM + "entry"):
            def field(name, e=e):
                return (e.findtext(CAP + name) or "").strip()

            if field("status") != "Actual" or field("message_type") == "Cancel":
                continue
            # "Orange Snow-ice Warning issued for Austria - Lienz"
            m = re.match(r"(green|yellow|orange|red) (\S+) warning", e.findtext(ATOM + "title") or "", re.I)
            grade = cls.GRADES[m[1].lower()] if m else cls.SEVERITY.get(field("severity"), 0)
            if grade == 1:
                continue
            out.append({
                "grade": grade, "type": m[2].lower() if m else "", "event": field("event") or "Weather warning",
                "sent": field("sent"), "onset": field("onset") or field("effective") or field("sent"), "expires": field("expires"),
                "url": next((x.get("href") for x in e.findall(ATOM + "link") if (x.get("href") or "").startswith(cls.url)), cls.url),
                "area": field("areaDesc"),
                "polygons": [[(float(lon), float(lat)) for lat, lon in (pair.split(",") for pair in (x.text or "").split())]
                             for x in e.findall(CAP + "polygon")],
                "codes": [f"{g.findtext(ATOM + 'valueName')}:{g.findtext(ATOM + 'value')}" for g in e.findall(CAP + "geocode")]})
        return out

    @staticmethod
    def _applies(w: dict, place: Place) -> bool | None:
        """Whether a warning covers the place. None if that cannot be told."""
        if w["polygons"]:
            return edge_km(place.lat, place.lon, w["polygons"]) <= MARGIN
        here, codes = regions(place.country, place.lat, place.lon), MeteoAlarm.codes(w)
        return bool(codes & here) if codes and here is not None else None

    @staticmethod
    def codes(w: dict) -> set[str]:
        """MeteoAlarm's own codes for the regions a warning names. Empty when we know none of them."""
        out: set[str] = set()
        for c in w["codes"]:
            kind, _, value = c.partition(":")
            if kind == "EMMA_ID" and value in eumap.zones()["shapes"]:
                out.add(value)
            else:
                out.update(eumap.zones()["alias"].get(c, ()))
        return out

    @staticmethod
    def _live(w: dict, now: datetime) -> bool:
        return not w["expires"] or datetime.fromisoformat(w["expires"]) > now

    def hazards(self, data, place, now):
        out = []
        for w in sorted(data, key=lambda w: datetime.fromisoformat(w["onset"])):
            if not self._live(w, now) or not self._applies(w, place):
                continue
            kind = self.KINDS.get(w["type"], "other")
            onset = datetime.fromisoformat(w["onset"])
            level = ACT if w["grade"] >= 3 and onset - now <= timedelta(hours=12) else WATCH if w["grade"] >= 2 else NOTE
            ko, en = self.COLOUR.get(w["grade"], ("", ""))
            hours = max(1, round((onset - now).total_seconds() / 3600))  # the list is in UTC; a wait needs no time zone
            later = onset > now
            name = "눈·빙판" if kind == "snow" else kind_name(kind)["ko"]  # one MeteoAlarm type covers both
            out.append(Hazard(
                key=f"eu:{w['type'] or w['event']}", kind=kind, level=level,
                title={"ko": f"{name} {ko} 경보".replace("  ", " "), "en": f"{w['event']} ({en})" if en and en not in w["event"].lower() else w["event"]},
                detail={"ko": f"해당 지역: {w['area']}." + (f" 약 {hours}시간 뒤 시작." if later else ""),
                        "en": f"Area: {w['area']}." + (f" Starts in about {hours} h." if later else "")},
                source=self.id, url=w["url"], official=True, issued=w["sent"], until=w["expires"]))
        return out

    def gap(self, data, place, now):
        lost = sum(self._live(w, now) and self._applies(w, place) is None for w in data)
        return f"{lost} warnings in this country name an area that could not be placed" if lost else ""
