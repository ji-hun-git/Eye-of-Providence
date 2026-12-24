"""MeteoAlarm's region outlines, fetched from MeteoAlarm and kept on this computer.

They are not part of anbu because the published file states no licence. Each
copy fetches its own the first time a European place needs it, thins 31 MB to
about 1 km of detail, and looks for a newer one every two months.
"""
from __future__ import annotations

import csv
import io
import json
import re
import threading
import time
import urllib.parse

from anbu import net
from anbu.base import Unreadable
from anbu.store import Store

API = "https://gitlab.com/api/v4/projects/meteoalarm-pm-group%2Fdocuments/repository/"
FILE = "eu_zones.json"
STEP = 100      # hundredths of a degree
LOOSE = 0.8     # how far, in those units, a dropped point may be from the line
FRESH = 60 * 86400
_lock = threading.Lock()
_map: dict = {}


def zones() -> dict:
    """{"shapes": {code: [box, ring, ...]}, "alias": {"NUTS3:BG411": [code, ...]}}"""
    global _map
    with _lock:
        if _map:
            return _map
        kept = Store().read(FILE)
        if kept.get("shapes") and time.time() - kept.get("fetched", 0) < FRESH:
            _map = kept
            return _map
        try:
            _map = {**fetch(), "fetched": time.time()}
            Store().write(FILE, _map, indent=None)
        except Exception:
            if not kept.get("shapes"):
                raise
            _map = kept  # outlines hardly change; an older set still works
        return _map


def fetch() -> dict:
    names = [f["name"] for f in json.loads(net.get(API + "tree?per_page=100"))]

    def newest(pattern: str) -> str:
        found = sorted(n for n in names if re.fullmatch(pattern, n))
        if not found:
            raise Unreadable("MeteoAlarm's region file has moved")
        return net.get(f"{API}files/{urllib.parse.quote(found[-1], safe='')}/raw?ref=master")

    return build(newest(r"MeteoAlarm_Geocodes_\d{4}_\d\d_\d\d\.json"), newest(r"MeteoAlarm_Geocodes-Aliases_\d{4}_\d\d_\d\d\.csv"))


def build(outlines: str, aliases: str, least: int = 1500) -> dict:
    shapes = {}
    for f in json.loads(outlines)["features"]:
        g = f["geometry"]
        parts = g["coordinates"] if g["type"] == "MultiPolygon" else [g["coordinates"]]
        shapes[f["properties"]["code"]] = _shape([ring for part in parts for ring in part])
    if len(shapes) < least:
        raise Unreadable(f"only {len(shapes)} regions in MeteoAlarm's file")
    alias: dict[str, list[str]] = {}
    for r in csv.DictReader(io.StringIO(aliases)):
        if r["CODE"] in shapes:
            alias.setdefault(f"{r['ALIAS_TYPE']}:{r['ALIAS_CODE']}", []).append(r["CODE"])
    return {"shapes": shapes, "alias": alias}


def _shape(rings) -> list[list[int]]:
    """A box around everything, then each ring as whole steps from one point to the next."""
    every, packed = [], []
    for ring in rings:
        points = [(round(x), round(y)) for x, y in thin([(p[0] * STEP, p[1] * STEP) for p in ring])]
        every += points
        flat, last = [], (0, 0)
        for p in points[:-1]:  # the closing point repeats the first
            if p != last or not flat:
                flat += [p[0] - last[0], p[1] - last[1]]
                last = p
        if len(flat) >= 6:
            packed.append(flat)
    if not packed:  # smaller than the grid: keep a box around it
        x, y = every[0]
        packed = [[x - 1, y - 1, 2, 0, 0, 2, -2, 0]]
    xs, ys = zip(*every)
    return [[min(xs), min(ys), max(xs), max(ys)], *packed]


def thin(points):
    """Douglas-Peucker, without recursion."""
    keep, todo = {0, len(points) - 1}, [(0, len(points) - 1)]
    while todo:
        a, b = todo.pop()
        (x1, y1), (x2, y2) = points[a], points[b]
        dx, dy = x2 - x1, y2 - y1
        size = dx * dx + dy * dy
        worst, at = 0.0, None
        for i in range(a + 1, b):
            px, py = points[i][0] - x1, points[i][1] - y1
            t = max(0.0, min(1.0, (px * dx + py * dy) / size)) if size else 0.0
            off = (px - t * dx) ** 2 + (py - t * dy) ** 2
            if off > worst:
                worst, at = off, i
        if at is not None and worst > LOOSE**2:
            keep.add(at)
            todo += [(a, at), (at, b)]
    return [points[i] for i in sorted(keep)]


def unpack(flat: list[int]) -> list[tuple[float, float]]:
    x = y = 0
    out = []
    for dx, dy in zip(flat[::2], flat[1::2]):
        x, y = x + dx, y + dy
        out.append((x / STEP, y / STEP))
    return out
