"""Build anbu/data/countries.json: who answers for which piece of ground.

    python tools/build_countries.py [saved ne_50m_admin_0_countries.geojson]

Outlines are Natural Earth's (public domain), thinned to about 1 km. They show
who is in control on the ground, which is what decides whose warnings apply,
and take no side in who should be.

A country's warnings may not reach its far islands: MeteoAlarm carries France
but not Réunion. Parts that no MeteoAlarm region touches are listed on their
own, marked "away". So is Svalbard, where nobody has checked.
"""
from __future__ import annotations

import json
import sys
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from anbu import eumap  # noqa: E402
from anbu.europe import FEEDS  # noqa: E402

URL = "https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/ne_50m_admin_0_countries.geojson"
OUT = Path(__file__).resolve().parent.parent / "anbu" / "data" / "countries.json"
# Too small for this map, but people click on it and it must not answer "sea".
ISLETS = {"KR": [(131.860, 37.235), (131.875, 37.235), (131.875, 37.250), (131.860, 37.250), (131.860, 37.235)]}  # Dokdo


OUTLINED = {code[:2] for code in eumap.zones()["shapes"]}


def reached(country: str, ring) -> bool:
    """Whether any MeteoAlarm region of the country overlaps the box around this ring."""
    if country not in OUTLINED:  # these draw each warning themselves; count the European mainland and nearby islands
        return ring[0][0] > -26 and 27 < ring[0][1] < 72
    xs, ys = [p[0] * eumap.STEP for p in ring], [p[1] * eumap.STEP for p in ring]
    return any(code.startswith(country) and s[0][0] - 20 <= max(xs) and s[0][2] + 20 >= min(xs) and s[0][1] - 20 <= max(ys) and s[0][3] + 20 >= min(ys)
               for code, s in eumap.zones()["shapes"].items())


def main() -> None:
    text = Path(sys.argv[1]).read_text(encoding="utf-8") if len(sys.argv) > 1 else urllib.request.urlopen(URL, timeout=60).read()
    out = []
    for f in json.loads(text)["features"]:
        p, g = f["properties"], f["geometry"]
        code = p["ISO_A2_EH"] if p["ISO_A2_EH"] != "-99" else ""
        parts = g["coordinates"] if g["type"] == "MultiPolygon" else [g["coordinates"]]
        here = [part for part in parts if code not in FEEDS or reached(code, part[0])]
        away = [part for part in parts if part not in here]
        for some, far in ((here, False), (away, True)):
            rings = [[(x, y) for x, y, *_ in ring] for part in some for ring in part]
            if not far and code in ISLETS:
                rings.append(ISLETS[code])
            if rings:
                out.append({"code": code, "name": p["NAME"], **({"away": True} if far else {}), "shape": eumap._shape(rings)})
    OUT.write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8", newline="\n")
    print(len(out), "areas,", OUT.stat().st_size // 1024, "KB; away:", [(c["code"], [v / 100 for v in c["shape"][0]]) for c in out if c.get("away")])


if __name__ == "__main__":
    main()
