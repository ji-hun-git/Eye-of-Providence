"""Find a place by name. Korea from a built-in table, the rest of the world online."""
from __future__ import annotations

import json
import re
import urllib.parse
from functools import lru_cache
from pathlib import Path

from anbu import net

# Incheon was redrawn in July 2026; the KMA's zones still use the old districts.
ALIAS = {"영종구": "인천 중구", "제물포구": "인천 동구", "검단구": "인천 서구"}


@lru_cache(maxsize=1)
def korea() -> list[tuple]:
    text = (Path(__file__).parent / "data" / "kr_places.tsv").read_text(encoding="utf-8")
    return [tuple(line.split("\t")) for line in text.splitlines()]


def _short(name: str) -> str:
    """강릉시 -> 강릉, 서울특별시 -> 서울, 충청북도 stays."""
    return re.sub(r"(특별자치시|특별자치도|특별시|광역시)$", "", name) or name


def _hit(token: str, name: str) -> int:
    """2 for the whole name (with or without its 시/군/구), 1 for its beginning."""
    if not name:
        return 0
    if token in (name, _short(name)) or (len(name) > 2 and token == name[:-1]):
        return 2
    return 1 if len(token) > 1 and name.startswith(token) else 0


def search_korea(query: str, limit: int = 30) -> list[dict]:
    query = ALIAS.get(query.strip(), query)
    tokens = query.split()
    plain = re.sub(r"[^a-z]", "", query.lower())
    found = []
    for sido, gu, dong, en, lat, lon in korea():
        names = (sido, gu, dong)
        scores = [max(_hit(t, n) for n in names) for t in tokens]
        if tokens and all(scores):
            # The last word names what is wanted. A province on its own lists its districts.
            last = _hit(tokens[-1], dong) if dong else max(_hit(tokens[-1], gu), _hit(tokens[-1], sido))
            if not last:
                continue
            rank = (-last, bool(dong), sido, gu, dong)
        elif len(plain) > 2 and re.sub(r"[^a-z]", "", en.lower()).startswith(plain):
            rank = (-1, bool(dong), sido, gu, dong)
        else:
            continue
        label = dong or gu
        found.append((rank, {
            "name": label, "where": " ".join(x for x in (sido, gu if dong else "") if x),
            "lat": float(lat), "lon": float(lon), "country": "KR", "admin1": sido, "admin2": gu}))
    found.sort(key=lambda f: f[0])
    return [f[1] for f in found[:limit]]


def search_world(query: str, lang: str = "ko") -> list[dict]:
    url = "https://geocoding-api.open-meteo.com/v1/search?" + urllib.parse.urlencode(
        {"name": query, "count": 10, "language": lang, "format": "json"})
    results = json.loads(net.get(url)).get("results", [])
    results.sort(key=lambda r: -(r.get("population") or 0))
    return [{"name": r["name"], "where": ", ".join(x for x in (r.get("admin1"), r.get("country")) if x),
             "lat": r["latitude"], "lon": r["longitude"], "country": r.get("country_code", ""),
             "admin1": r.get("admin1", ""), "admin2": r.get("admin2", "")}
            for r in results if r.get("country_code") != "KR"]


def search(query: str, lang: str = "ko") -> list[dict]:
    query = query.strip()
    if not query:
        return []
    here = search_korea(query)
    if here and re.search(r"[가-힣]", query):
        return here
    return (here + search_world(query, lang))[:30]
