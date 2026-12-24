"""Is it safe at this point? The same check your own places get, for anywhere on the globe."""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

from anbu.eumap import unpack
from anbu.geo import distance_km, edge_km
from anbu.model import Place
from anbu.places import korea
from anbu.view import report

SHORE = 10.0   # km; a click this close to land means the land
BORDER = 5.0   # km; the outlines are good to one or two


@lru_cache(maxsize=1)
def countries() -> list[dict]:
    """[{"code", "name", "away"?, "box", "rings"}], one per piece of ground with its own warnings."""
    raw = json.loads((Path(__file__).parent / "data" / "countries.json").read_text(encoding="utf-8"))
    return [{**{k: v for k, v in c.items() if k != "shape"}, "box": [v / 100 for v in c["shape"][0]],
             "rings": [unpack(r) for r in c["shape"][1:]]} for c in raw]


def whose(lat: float, lon: float) -> tuple[dict | None, list[dict]]:
    """The country at a point (None at sea), and the others too close by to rule out."""
    near = []
    for c in countries():
        west, south, east, north = c["box"]
        wide = 0.1 if abs(lat) < 60 else 0.5
        if west - wide <= lon <= east + wide and south - 0.1 <= lat <= north + 0.1:
            d = edge_km(lat, lon, c["rings"])
            if d <= SHORE:
                near.append((d, c["code"], c))
    near.sort(key=lambda n: n[:2])
    if not near:
        return None, []
    return near[0][2], [c for d, _, c in near[1:] if d <= BORDER and c["code"] != near[0][1]]


def place_at(lat: float, lon: float, name: str = "") -> tuple[Place, dict]:
    country, others = whose(lat, lon)
    code = country["code"] if country else ""
    about = {"code": code, "country": country["name"] if country else "", "sea": country is None,
             "near": [{"code": c["code"], "country": c["name"]} for c in others], "town_km": None}
    if code == "KR":  # Korean warnings go by district, so the nearest town speaks for the point
        d, row = min((distance_km(lat, lon, float(r[4]), float(r[5])), r) for r in korea() if r[2] or r[1])
        about["town_km"] = round(d, 1)
        return Place("", "", row[2] or row[1], lat, lon, "KR", row[0], row[1]), about
    # Far islands of a country whose warnings do not reach them count as having none.
    return Place("", "", name or about["country"], lat, lon, "" if country and country.get("away") else code), about


def look(checker, lat: float, lon: float, name: str, lang: str) -> dict:
    place, about = place_at(lat, lon, name)
    found = checker.check([place])[0]
    if about["near"] and found.state == "clear":
        found.state = "unknown"  # the warnings across the border were not read
    return {**report(found, lang), **about, "place": {
        "name": place.name, "lat": lat, "lon": lon, "country": place.country, "admin1": place.admin1, "admin2": place.admin2}}
