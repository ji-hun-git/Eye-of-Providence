"""Does a Korean weather warning cover this person's district?

The KMA words a warning as "경기도(수원, 용인남부)" or "전라남도(거문도.초도 제외)".
data/kr_zones.json is the KMA's own table of what each zone covers.
"""
from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path

SIDO = {
    "서울": "서울", "부산": "부산", "대구": "대구", "인천": "인천", "대전": "대전", "울산": "울산", "세종": "세종",
    "경기": "경기", "강원": "강원", "충청북도": "충북", "충북": "충북", "충청남도": "충남", "충남": "충남",
    "전북": "전북", "전라북도": "전북", "전남광주": "전남광주", "전남": "전남광주", "전라남도": "전남광주", "광주": "전남광주",
    "경상북도": "경북", "경북": "경북", "경상남도": "경남", "경남": "경남", "제주": "제주",
}
WHOLE = re.compile(r"(특별시|광역시|특별자치시|특별자치도|통합특별시|통합시|자치도|도)?$")
# Zones whose row names only a township or a mountain.
OWNER = {"추자도": ("제주시",), "제주도산지": ("제주시", "서귀포시"),
         "흑산도.홍도": ("신안군",), "거문도.초도": ("여수시",)}


@lru_cache(maxsize=1)
def zones() -> list[dict]:
    return json.loads((Path(__file__).parent / "data" / "kr_zones.json").read_text(encoding="utf-8"))


def squash(s: str) -> str:
    return re.sub(r"\s+", "", s).replace("·", ".").replace("ㆍ", ".")


def sido_key(name: str) -> str | None:
    """'강원특별자치도' -> '강원'. None when the name is not a whole province or city."""
    n = squash(name)
    for prefix, key in SIDO.items():
        if n.startswith(prefix) and WHOLE.fullmatch(n[len(prefix):]):
            return key
    return None


def split_top(text: str) -> list[str]:
    """Split on commas that are outside parentheses."""
    out, depth, cur = [], 0, ""
    for ch in text:
        depth += (ch == "(") - (ch == ")")
        if ch == "," and depth == 0:
            out.append(cur)
            cur = ""
        else:
            cur += ch
    return [squash(x) for x in [*out, cur] if x.strip()]


def _zone_covers(row: dict, district: str) -> str | None:
    zone, admin = squash(row["zone"]), squash(row["admin"])
    if sido_key(admin):
        return "in"
    stem = district[:-1] if len(district) > 2 and district[-1] in "시군구" else district
    if zone in (stem, district) or district in admin.split("."):
        return "in"
    if any(part.startswith(district) for part in re.split(r"[.(]", admin)) or f"중{district}" in admin:
        return "part"
    if district in OWNER.get(zone, ()) or (len(stem) > 1 and district[-1] in "시군" and zone.startswith(stem)):
        return "part"
    return None


def _best(answers) -> str | None:
    found = set(answers)
    return next((a for a in ("in", "part", "unsure") if a in found), None)


def _other_half(name: str, gwangju: bool) -> bool:
    """Gwangju and South Jeolla share one key since they merged in July 2026, but a warning can still name just one."""
    return name in (("전라남도", "전남") if gwangju else ("광주", "광주광역시"))


def _inner(name: str, sido: str, district: str, gwangju: bool = False) -> str | None:
    if sido == "전남광주" and _other_half(name, gwangju):
        return None
    rows = [z for z in zones() if z["sido"] == sido and squash(z["zone"]) == name]
    if not rows:
        return "unsure"
    return _best(_zone_covers(r, district) for r in rows)


def match(region: str, admin1: str, admin2: str) -> str | None:
    """How a KMA region text covers a district.

    in      the warning covers it
    part    it covers some of the district, or we only know the province
    unsure  the text names a zone we cannot place, so nobody should read it as "no"
    None    it is somewhere else
    """
    home, district = sido_key(admin1), squash(admin2)
    if home is None:
        return "unsure"
    gwangju = squash(admin1).startswith("광주")
    answers = []
    for item in split_top(region):
        m = re.fullmatch(r"([^(]+)(?:\((.*)\))?", item)
        outer, inner = (m.group(1), m.group(2)) if m else (item, None)
        if outer.endswith(("바다", "해상")):
            continue
        sido = sido_key(outer)
        if sido is None:  # a zone named on its own, such as 서울동북권
            rows = [z for z in zones() if squash(z["zone"]) in (item, outer)]
            if rows and inner:  # 서해5도(백령도.대청도): only the islands it names
                named = [squash(n) for n in split_top(inner)]
                rows = [z for z in zones() if squash(z["zone"]) in named and z["sido"] == rows[0]["sido"]] or rows
            if not rows:
                answers.append("unsure")
            elif district:
                answers += [_zone_covers(r, district) for r in rows if r["sido"] == home]
            elif any(r["sido"] == home for r in rows):
                answers.append("part")
            continue
        if sido != home:
            continue
        if sido == "전남광주" and _other_half(outer, gwangju):
            continue
        if not inner:
            answers.append("in")
        elif not district:
            answers.append("part")
        elif inner.endswith("제외"):
            out = _best(_inner(n, sido, district, gwangju) for n in split_top(inner[:-2]))
            answers.append({None: "in", "in": None}.get(out, out))
        else:
            answers += [_inner(n, sido, district, gwangju) for n in split_top(inner)]
    return _best(answers)
