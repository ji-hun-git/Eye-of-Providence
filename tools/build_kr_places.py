"""Build anbu/data/kr_places.tsv: every Korean district and township, with coordinates.

    python tools/build_kr_places.py [KR.zip]

From GeoNames (https://www.geonames.org, CC BY 4.0). Online place search is not
used for Korea: it answers "강릉" with a village in North Korea and cannot find
유성구 at all, and a wrong place that looks safe is worse than no answer.
"""
from __future__ import annotations

import io
import re
import sys
import urllib.request
import zipfile
from pathlib import Path

URL = "https://download.geonames.org/export/dump/KR.zip"
OUT = Path(__file__).resolve().parent.parent / "anbu" / "data" / "kr_places.tsv"
SIDO = {
    "11": "서울특별시", "10": "부산광역시", "15": "대구광역시", "12": "인천광역시", "18": "광주광역시", "19": "대전광역시",
    "21": "울산광역시", "22": "세종특별자치시", "13": "경기도", "06": "강원특별자치도", "05": "충청북도", "17": "충청남도",
    "03": "전북특별자치도", "16": "전라남도", "14": "경상북도", "20": "경상남도", "01": "제주특별자치도",
}
# Missing or out of date in GeoNames.
KOREAN = {"Gyeyang-gu": "계양구", "Sejong-Si": "세종시"}
MOVED = {"군위군": "대구광역시"}  # since July 2023
RENAMED = {("인천광역시", "남구"): "미추홀구"}  # since July 2018


def korean(row: list[str], endings: str) -> str:
    names = [n for n in row[3].split(",") if re.fullmatch(r"[가-힣0-9·.]+", n) and n[-1] in endings]
    return KOREAN.get(row[1]) or (names[0] if names else "")


def main() -> None:
    raw = Path(sys.argv[1]).read_bytes() if len(sys.argv) > 1 else urllib.request.urlopen(URL, timeout=60).read()
    text = io.TextIOWrapper(zipfile.ZipFile(io.BytesIO(raw)).open("KR.txt"), encoding="utf-8")
    rows = [line.rstrip("\n").split("\t") for line in text]
    districts, out = {}, []
    for r in rows:
        if r[7] == "ADM2":
            name = korean(r, "시군구")
            sido = MOVED.get(name, SIDO[r[10]])
            name = RENAMED.get((sido, name), name)
            districts[r[10], r[11]] = (sido, name)
            out.append((sido, name, "", r[1], r[4], r[5]))
    skipped = 0
    for r in rows:
        if r[7] == "ADM3":
            name, parent = korean(r, "읍면동가"), districts.get((r[10], r[11]))
            if name and parent:
                out.append((*parent, name, r[1], r[4], r[5]))
            else:
                skipped += 1
    if len(districts) != 229 or not all(d for _, d in districts.values()):
        sys.exit(f"expected 229 named districts, got {len(districts)}")
    out.sort()
    OUT.write_text("".join(f"{a}\t{b}\t{c}\t{en}\t{float(la):.4f}\t{float(lo):.4f}\n" for a, b, c, en, la, lo in out),
                   encoding="utf-8", newline="\n")
    print(f"{len(districts)} districts, {len(out) - len(districts)} townships ({skipped} without a Korean name) -> {OUT}")


if __name__ == "__main__":
    main()
