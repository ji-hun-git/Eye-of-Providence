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

# Korean names the online search does not know, or answers with an airport.
WORLD = {
    "교토": "Kyoto", "고베": "Kobe", "나하": "Naha", "센다이": "Sendai", "벳푸": "Beppu", "나라": "Nara", "선전": "Shenzhen",
    "톈진": "Tianjin", "천진": "Tianjin", "다롄": "Dalian", "대련": "Dalian", "옌지": "Yanji", "연길": "Yanji", "시안": "Xi'an",
    "서안": "Xi'an", "청두": "Chengdu", "성도": "Chengdu", "북경": "Beijing", "상해": "Shanghai", "심양": "Shenyang",
    "호찌민": "Ho Chi Minh City", "호치민": "Ho Chi Minh City", "나트랑": "Nha Trang", "냐짱": "Nha Trang", "하이퐁": "Haiphong",
    "푸껫": "Phuket", "푸켓": "Phuket", "발리": "Denpasar", "암스테르담": "Amsterdam", "빈": "Vienna", "비엔나": "Vienna",
    "베네치아": "Venice", "베니스": "Venice", "키이우": "Kyiv", "키예프": "Kyiv", "엘에이": "Los Angeles", "LA": "Los Angeles",
    "새너제이": "San Jose", "샌디에이고": "San Diego", "하와이": "Honolulu", "괌": "Hagåtña",
}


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
            for r in results if r.get("country_code") != "KR" and r.get("feature_code") not in ("AIRP", "AIRF", "RSTN")]


def search(query: str, lang: str = "ko") -> list[dict]:
    query = query.strip()
    if not query:
        return []
    here = search_korea(query)
    if here and re.search(r"[가-힣]", query) and query not in WORLD:
        return here
    found = search_world(WORLD.get(query, query), lang)
    if lang == "ko" and query in WORLD and found and not re.search(r"[가-힣]", found[0]["name"]):
        found[0]["name"] = query  # it only had a romanised name
    return (here + found)[:30]
