import json
import re
import time
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

from anbu import eumap, world
from anbu.base import Unreadable
from anbu.check import Checker
from anbu.geo import nest
from anbu.look import look, place_at, whose
from anbu.server import CSP, FILES, WEB
from anbu.world import JapanAreas, Rain, USAreas, World
from tests.test_check import Fake

NOW = datetime(2026, 12, 24, 6, tzinfo=timezone.utc)
BOX = [(0, 0), (10, 0), (10, 10), (0, 10)]


def usgs(minutes, lat, lon, mag=4.0):
    return {"properties": {"time": (NOW - timedelta(minutes=minutes)).timestamp() * 1000, "mag": mag, "type": "earthquake", "place": "x", "url": "https://e"},
            "geometry": {"coordinates": [lon, lat, 10]}}


def eu(**more):
    return {"grade": 3, "type": "wind", "event": "Wind", "sent": "", "onset": "2026-12-24T05:00:00+00:00", "expires": "2026-12-25T00:00:00+00:00",
            "url": "https://e", "area": "Here", "polygons": [BOX], "codes": [], **more}


class Layers(unittest.TestCase):
    """Every source is replaced by an answer, an exception or a wait."""

    def look(self, name, answers, patience=2.0):
        def load(source):
            def answer(place):
                a = answers.get(f"{source.id}:{place.country}", answers.get(source.id, []))
                if isinstance(a, Exception):
                    raise a
                return a() if callable(a) else a
            return answer
        used = [world.USGS, world.GDACS, world.FIRMS, world.Rain]
        patches = [mock.patch.object(c, "load", lambda self, place: load(self)(place)) for c in used]
        patches += [mock.patch.object(s, "load", load(s)) for s in (world.KMA_, world.METEO, world.KMAQUAKE, world.USAREAS, world.JAPANAREAS)]
        for p in patches:
            p.start()
            self.addCleanup(p.stop)
        self.world = World(Checker(clock=lambda: NOW, patience=patience), patience)
        return self.world.layer(name, "ko", NOW)

    def status(self, answer):
        return {p["id"]: p["status"] for p in answer["parts"]}

    def test_the_same_earthquake_is_drawn_once(self):
        korean = {"starts": NOW - timedelta(days=300), "quakes": [{"id": "1", "at": NOW - timedelta(minutes=30), "lat": 36.1, "lon": 126.7,
                                                                 "mag": 3.6, "depth": None, "where": "서천", "max": 5, "districts": None}]}
        a = self.look("quakes", {"usgs": [usgs(30, 36.2, 126.8), usgs(30, 10, 10), usgs(1500, 0, 0)], "kmaq": korean})
        self.assertEqual(sorted(f["properties"]["id"].split(":")[0] for f in a["data"]["features"]), ["kmaq", "usgs"])

    def test_one_silent_source_is_named_and_the_other_still_shows(self):
        a = self.look("quakes", {"usgs": [usgs(30, 10, 10)], "kmaq": TimeoutError()})
        self.assertEqual(self.status(a), {"usgs": "ok", "kmaq": "failed"})
        self.assertEqual(len(a["data"]["features"]), 1)

    def test_nothing_is_not_the_same_as_no_answer(self):
        self.assertEqual(self.status(self.look("events", {"gdacs": []})), {"gdacs": "ok"})
        self.assertEqual(self.status(self.look("events", {"gdacs": Unreadable("x")})), {"gdacs": "failed"})

    def test_slow_source_is_loading_then_there(self):
        def slow():
            time.sleep(.4)
            return []
        self.assertEqual(self.status(self.look("events", {"gdacs": slow}, patience=.1)), {"gdacs": "loading"})
        time.sleep(.5)
        self.assertEqual(self.status(self.world.layer("events", "ko", NOW)), {"gdacs": "ok"})

    def test_fires_are_gathered_but_none_is_lost(self):
        rows = [(10.001, 20.001, 5.0, "2026-12-24", "0130"), (10.002, 20.002, 7.0, "2026-12-24", "0131"), (50.0, 20.0, 1.0, "2026-12-24", "130")]
        found = [f["properties"] for f in self.look("fires", {"firms": rows})["data"]["features"]]
        self.assertEqual(sorted((f["n"], f["frp"]) for f in found), [(1, 1.0), (2, 12.0)])
        self.assertEqual({f["t"] for f in found}, {int(datetime(2026, 12, 24, 1, tzinfo=timezone.utc).timestamp() * 1000)})

    def test_european_warnings(self):
        a = self.look("warnings", {"eu:DE": [eu(), eu(grade=4, event="Red wind"), eu(expires="2026-12-24T05:30:00+00:00", polygons=[[(50, 50), (51, 50), (51, 51)]])]})
        self.assertEqual(self.status(a), {"kma": "ok", "nws": "ok", "jma": "ok", "eu": "ok"})
        area, = a["data"]["features"]
        self.assertEqual((area["properties"]["grade"], len(area["properties"]["items"])), (4, 2))

    def test_a_missing_country_or_unknown_area_is_said(self):
        a = self.look("warnings", {"eu:FR": TimeoutError(), "eu:DE": [eu()]})
        self.assertEqual(self.status(a)["eu"], "failed")
        self.assertIn("38/39", a["parts"][3]["name"])
        with mock.patch.object(eumap, "_map", {"shapes": {}, "alias": {}, "x": 1}):
            a = self.look("warnings", {"eu:DE": [eu(polygons=[], codes=["NEW:1"])]})
        self.assertEqual((a["lost"], self.status(a)["eu"]), (1, "failed"))

    def test_korean_warnings_become_dots_only_where_they_apply(self):
        row = {"type": "대설", "level": "경보", "region": "강원도(강릉평지, 태백)", "issued": "", "starts": "", "ends": ""}
        dots = [f["properties"] for f in self.look("warnings", {"kma": [row]})["data"]["features"]]
        self.assertEqual({d["area"].split()[-1]: d["part"] for d in dots}, {"강릉시": True, "태백시": False})
        self.assertEqual({d["grade"] for d in dots}, {4})

    def test_american_warnings(self):
        def us(event, sig, **more):
            return {"geometry": {"type": "Polygon", "coordinates": [BOX]}, "properties": {
                "prod_type": event, "sig": sig, "wfo": "KBUF", "onset": "2026-12-24T01:00:00-05:00", "ends": None, "expiration": "2026-12-24T06:00:00-05:00", **more}}
        rows = [us("Tornado Warning", "W"), us("Lake Effect Snow Warning", "W"), us("Wind Advisory", "Y"), us("Coastal Flood Statement", "S"),
                us("Flood Watch", "A", ends="2026-12-23T01:00:00-05:00")]
        a = self.look("warnings", {"nws": rows})
        self.assertEqual([(f["properties"]["grade"], f["properties"]["items"][0]["title"]) for f in a["data"]["features"]],
                         [(4, "토네이도 (Tornado Warning)"), (3, "대설 (Lake Effect Snow Warning)"), (2, "강풍 (Wind Advisory)")])

    def test_blind_spots_are_drawn_and_follow_the_sources(self):
        def state(a):
            return {f["properties"]["code"]: f["properties"]["state"] for f in a["data"]["features"]}
        a = self.look("coverage", {})
        self.assertEqual((a["readable"], a["countries"]), (42, 42))
        found = state(a)
        self.assertTrue({"VN", "CN", "KP", "BR"} <= found.keys())
        self.assertFalse({"KR", "US", "JP", "DE", "GB", "PR"} & found.keys())
        self.assertEqual(found["FR"], "none")  # Réunion and the like, not the mainland
        found = state(self.look("coverage", {"nws": TimeoutError(), "eu:DE": Unreadable("x")}))
        self.assertEqual((found["US"], found["PR"], found["DE"]), ("failed",) * 3)

    def test_rain_carries_its_own_time(self):
        a = self.look("rain", {"rain": NOW - timedelta(hours=5)})
        self.assertIn("2026-12-24T01:00:00Z", a["tiles"])
        self.assertIsNone(self.look("rain", {"rain": Unreadable("x")})["tiles"])
        self.assertEqual(Rain.parse("<D>2026-12-23/2026-12-24T00:30:00Z/PT30M</D>", NOW).hour, 0)
        with self.assertRaises(Unreadable):
            Rain.parse("<D>2026-12-20T00:30:00Z</D>", NOW)


class WholeCountries(unittest.TestCase):
    def test_the_american_map_must_add_up(self):
        def answer(n, minutes=5):
            return json.dumps({"features": [{"properties": {"ends": " ", "idp_ingestdate": (NOW - timedelta(minutes=minutes)).timestamp() * 1000}}] * n})
        found = USAreas.parse([answer(2), answer(1), answer(0)], 3, NOW)
        self.assertEqual([f["properties"]["ends"] for f in found], [""] * 3)  # "until further notice" is sent as a space
        for texts, total in (([answer(2), answer(0)], 3), ([answer(0)], 0), (['{"error": {"code": 500}}'], 1), ([answer(1, 300)], 1), ([answer(1)], None)):
            with self.assertRaises(Unreadable):
                USAreas.parse(texts, total, NOW)

    def test_japanese_areas(self):
        outlines = {"features": [{"geometry": {"type": "Polygon", "coordinates": [BOX]}, "properties": {"code": f"{n:06}", "name": "宗谷地方"}} for n in range(120)]}
        def said(n):
            return json.dumps([{"reportDatetime": "2026-12-24T10:00:00+09:00", "warning": {"class10Items": [
                {"areaCode": f"{i:06}", "kinds": [{"code": "13", "status": "発表"}, {"code": "15", "status": "解除"}] if i == 1 else [{"status": "発表警報・注意報はなし"}]} for i in range(n)]}}])
        clock = '{"latestControlDatetime": "2026-12-24T05:00:00Z"}'
        area, = JapanAreas.parse(said(120), clock, outlines, NOW)
        self.assertEqual((area["code"], list(area["warnings"])), ("000001", ["13"]))
        self.assertEqual(World._japan([area], "ko")[0]["properties"]["items"][0]["title"], "눈보라 주의보")
        for text, when in ((said(50), clock), (said(120), '{"latestControlDatetime": "2026-12-22T05:00:00Z"}')):
            with self.assertRaises(Unreadable):
                JapanAreas.parse(text, when, outlines, NOW)


class AnyPoint(unittest.TestCase):
    def test_whose_warnings_apply(self):
        for (lat, lon), want in {(37.56, 126.98): "KR", (37.242, 131.866): "KR", (35.14, 129.17): "KR", (37.97, 126.55): "KP", (48.14, 11.58): "DE",
                                 (13.45, 144.77): "GU", (28.1, -15.4): "ES", (51.5, -.1): "GB", (-16.8, 179.95): "FJ"}.items():
            self.assertEqual(whose(lat, lon)[0]["code"], want)
        self.assertEqual(whose(0, -150), (None, []))

    def test_a_korean_point_is_checked_as_its_nearest_town(self):
        place, about = place_at(37.6, 128.7)
        self.assertEqual((place.admin1, place.admin2, place.name), ("강원특별자치도", "강릉시", "왕산면"))
        self.assertLess(about["town_km"], 10)

    def test_places_without_official_warnings_never_borrow_them(self):
        self.assertEqual(place_at(-21.1, 55.5)[0].country, "")  # Réunion is France, but its warnings are not in the French list
        self.assertEqual(place_at(0, -150)[1]["sea"], True)

    def test_near_a_border_is_not_an_all_clear(self):
        checker = Checker([Fake()])
        inland, border = look(checker, 48.86, 2.35, "", "ko"), look(checker, 48.58, 7.76, "", "ko")
        self.assertEqual((inland["state"], inland["near"]), ("clear", []))
        self.assertEqual((border["state"], [c["code"] for c in border["near"]]), ("unknown", ["DE"]))


class Shapes(unittest.TestCase):
    def test_rings_find_their_holes_and_islands(self):
        hole, island = [(2, 2), (8, 2), (8, 8), (2, 8)], [(4, 4), (6, 4), (6, 6), (4, 6)]
        far = [(20, 20), (21, 20), (21, 21)]
        self.assertEqual([len(p) for p in nest([island, far, hole, BOX])], [2, 1, 1])
        self.assertTrue(all(r[0] == r[-1] for p in nest([BOX]) for r in p))


class Page(unittest.TestCase):
    def test_every_file_is_there(self):
        for name, _ in FILES.values():
            self.assertTrue((WEB / name).is_file(), name)
        self.assertTrue((WEB / "vendor" / "maplibre-LICENSE.txt").is_file())

    def test_the_map_only_talks_to_the_hosts_the_page_allows(self):
        used = set(re.findall(r"(?:https|patched)://[a-z0-9.]+", "".join(re.findall(r"(?:tiles: \[|url: |glyphs: )'[^']+", Path(WEB / "map.js").read_text("utf-8")))))
        self.assertEqual(len(used), 4)
        for host in {u.replace("patched:", "https:") for u in used} | {Rain.LAYER.split("/wmts")[0]}:
            self.assertIn(host, CSP)
