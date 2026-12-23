"""Build anbu/data/kr_zones.json from the KMA's published table of warning zones.

    python tools/build_kr_zones.py [saved-page.html]

The table says which administrative areas each warning zone covers. Run this
again when the KMA redraws its zones.
"""
from __future__ import annotations

import json
import re
import sys
import urllib.request
from html.parser import HTMLParser
from pathlib import Path

URL = "https://www.weather.go.kr/w/forecast/guide/wrn-area.do"
OUT = Path(__file__).resolve().parent.parent / "anbu" / "data" / "kr_zones.json"

# Rows that name a whole province or metropolitan city start a new group.
SIDO = {
    "서울특별시": "서울", "부산광역시": "부산", "대구광역시": "대구", "인천광역시": "인천",
    "대전광역시": "대전", "울산광역시": "울산", "세종특별자치시": "세종", "세종특별자치도": "세종", "경기도": "경기",
    "강원특별자치도": "강원", "충청북도": "충북", "충청남도": "충남", "전북특별자치도": "전북",
    "전남광주통합특별시": "전남광주", "전라남도": "전남광주", "광주광역시": "전남광주", "경상북도": "경북", "경상남도": "경남", "제주특별자치도": "제주",
}

# The table is ordered by weather office, not by province: Busan's zones sit under
# South Gyeongsang and Cheonan sits under Daejeon. So a city heading owns only the
# zones that carry its name, and these few are assigned by hand.
METRO = ("서울", "부산", "대구", "인천", "대전", "울산", "세종")
BY_HAND = {
    "군위": "대구", "달성": "대구", "달성북부": "대구", "달성남부": "대구",
    "강화": "인천", "옹진": "인천", "서해5도": "인천", "백령도.대청도": "인천", "연평도.우도": "인천",
}


def sido_of(zone: str, province: str | None) -> str | None:
    if zone in BY_HAND:
        return BY_HAND[zone]
    return next((m for m in METRO if zone.startswith(m)), province)


class Rows(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.rows: list[list[str]] = []
        self.cell: list[str] | None = None

    def handle_starttag(self, tag, attrs):
        if tag == "tr":
            self.rows.append([])
        elif tag == "td" and self.rows:
            self.close_cell()  # the page leaves the first cell of each row open
            self.cell = []

    def handle_endtag(self, tag):
        if tag in ("td", "tr"):
            self.close_cell()

    def close_cell(self):
        if self.cell is not None:
            self.rows[-1].append(re.sub(r"\s+", " ", "".join(self.cell)).strip())
            self.cell = None

    def handle_data(self, data):
        if self.cell is not None:
            self.cell.append(data)


def main() -> None:
    if len(sys.argv) > 1:
        html = Path(sys.argv[1]).read_text(encoding="utf-8")
    else:
        with urllib.request.urlopen(URL, timeout=30) as r:
            html = r.read().decode("utf-8")
    p = Rows()
    p.feed(html)
    sido, zones = None, []
    for row in p.rows:
        if len(row) != 3:
            continue
        _, zone, admin = row
        if SIDO.get(admin) and SIDO[admin] not in METRO:
            sido = SIDO[admin]
        row = {"sido": sido_of(zone, sido), "zone": zone, "admin": admin}
        if not zone.endswith("바다") and row not in zones:  # sea zones cover no home
            zones.append(row)
    if len(zones) < 150 or any(z["sido"] is None for z in zones):
        sys.exit(f"unexpected table: {len(zones)} zones")
    OUT.write_text(
        "[\n" + ",\n".join(json.dumps(z, ensure_ascii=False) for z in zones) + "\n]\n", encoding="utf-8", newline="\n")
    print(f"{len(zones)} zones -> {OUT}")


if __name__ == "__main__":
    main()
