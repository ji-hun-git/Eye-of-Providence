"""Compare anbu's estimated shaking with what people reported.

    python tools/validate_quakes.py [--events 60] [--start 2024-01-01] [--end 2026-12-01]

For each earthquake it takes the USGS "Did You Feel It?" map (10 km cells with at
least 5 reports) and compares the reported intensity with geo.shaking(). People
who felt nothing seldom report, so weak shaking is over-represented as felt.
"""
from __future__ import annotations

import argparse
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from statistics import mean, median

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from anbu.geo import distance_km, shaking  # noqa: E402
from anbu.net import get  # noqa: E402

API = "https://earthquake.usgs.gov/fdsnws/event/1/query?format=geojson"


def cells(event: dict) -> list[tuple]:
    try:
        detail = json.loads(get(event["properties"]["detail"]))
        files = detail["properties"]["products"]["dyfi"][0]["contents"]
        grid = json.loads(get(files["dyfi_geo_10km.geojson"]["url"]))
    except Exception as e:
        print(f"  skipped {event['id']}: {type(e).__name__}", file=sys.stderr)
        return []
    lon, lat, depth = detail["geometry"]["coordinates"]
    mag, out = detail["properties"]["mag"], []
    for f in grid["features"]:
        p = f["properties"]
        if p["nresp"] < 5:
            continue
        ring = f["geometry"]["coordinates"][0]
        clon, clat = mean(c[0] for c in ring[:4]), mean(c[1] for c in ring[:4])
        d = distance_km(lat, lon, clat, clon)
        out.append((event["id"], mag, d, p["cdi"], shaking(mag, d, depth)))
    return out


def main() -> None:
    a = argparse.ArgumentParser()
    a.add_argument("--events", type=int, default=60)
    a.add_argument("--start", default="2024-01-01")
    a.add_argument("--end", default="2026-12-01")
    a = a.parse_args()
    events = json.loads(get(f"{API}&starttime={a.start}&endtime={a.end}&minmagnitude=4.5&minfelt=300"
                            f"&orderby=time&limit={a.events}"))["features"]
    with ThreadPoolExecutor(8) as pool:
        rows = [r for part in pool.map(cells, events) for r in part]
    err = [est - seen for *_, seen, est in rows]
    print(f"{len({r[0] for r in rows})} earthquakes, {len(rows)} cells")
    print(f"error (estimate minus reported): mean {mean(err):+.2f}, median {median(err):+.2f}, "
          f"typical size {mean(map(abs, err)):.2f}, within 1 unit {sum(abs(e) <= 1 for e in err) / len(err):.0%}")
    for lo, hi in ((0, 50), (50, 100), (100, 200), (200, 500), (500, 5000)):
        part = [e for e, r in zip(err, rows) if lo <= r[2] < hi]
        if part:
            print(f"  {lo:>4}-{hi:<4} km: {len(part):>5} cells, mean {mean(part):+.2f}")
    print("rule for 'most people indoors felt it' (reported 4 or more):   caught   right when it speaks")
    rules = {f"estimate >= {t}": (lambda r, t=t: r[4] >= t) for t in (3.0, 3.5, 4.0)}
    rules.update({f"within {k} km": (lambda r, k=k: r[2] <= k) for k in (50, 100, 200)})
    for name, rule in rules.items():
        real = [r for r in rows if r[3] >= 4]
        said = [r for r in rows if rule(r)]
        both = sum(1 for r in said if r[3] >= 4)
        print(f"  {name:<18} {both / max(1, len(real)):>40.0%} {both / max(1, len(said)):>14.0%}")
    strong = [r for r in rows if r[3] >= 6]
    if strong:
        for t in (5.0, 5.5, 6.0):
            said = [r for r in rows if r[4] >= t]
            both = sum(1 for r in said if r[3] >= 6)
            print(f"  damage level (reported 6+), estimate >= {t}: caught {both / len(strong):.0%} of {len(strong)}, right {both / max(1, len(said)):.0%}")


if __name__ == "__main__":
    main()
