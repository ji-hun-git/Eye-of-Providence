import json
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from unittest import mock

from anbu import eumap, europe, japan
from anbu.base import Unreadable
from anbu.europe import FEEDS, MeteoAlarm, regions
from anbu.geo import edge_km
from anbu.japan import JMA
from anbu.model import ACT, NOTE, WATCH, Place
from anbu.quakes import JMAQuake

NOW = datetime(2026, 12, 23, 9, 0, tzinfo=timezone.utc)
SHINJUKU = Place("1", "", "東京", 35.69, 139.69, "JP")
CODE = "1310400"
BERLIN = Place("2", "", "Berlin", 52.52, 13.41, "DE")


class Japan(unittest.TestCase):
    def setUp(self):
        patch = mock.patch.dict(japan._towns, {(SHINJUKU.lat, SHINJUKU.lon): CODE})
        patch.start()
        self.addCleanup(patch.stop)

    def read(self, *kinds, code=CODE, clock="2026-12-23T08:55:56Z", tsunami=()):
        bulletins = [{"reportDatetime": "2026-12-23T17:00:00+09:00", "headlineText": "", "warning": {"class20Items": [
            {"areaCode": code, "kinds": [k]}]}} for k in kinds]
        return JMA.parse(json.dumps(bulletins), json.dumps({"latestControlDatetime": clock}), json.dumps(list(tsunami)), CODE, NOW)

    def found(self, *kinds, **kw):
        return [(h.title["ko"], h.level) for h in JMA().hazards(self.read(*kinds, **kw), SHINJUKU, NOW)]

    def test_levels(self):
        for code, title, level in (("33", "호우 특별경보", ACT), ("49", "산사태 위험경보", ACT), ("03", "호우 경보", ACT),
                                   ("12", "대설 주의보", WATCH), ("14", "낙뢰 주의보", NOTE)):
            self.assertEqual(self.found({"code": code, "status": "発表"}), [(title, level)])

    def test_every_code_has_words(self):
        for code in JMA.CODES:
            self.assertEqual(len(self.found({"code": code, "status": "継続"})), 1, code)

    def test_a_code_from_the_future_still_shows(self):
        self.assertEqual(self.found({"code": "77", "status": "発表"}), [("위험 경보 주의보", WATCH)])

    def test_bulletins_add_up_and_lifted_ones_do_not_count(self):
        self.assertEqual(self.found({"code": "03", "status": "解除"}, {"status": "発表警報・注意報はなし"}, {"code": "05", "status": "継続"}),
                         [("강풍 경보", ACT)])

    def test_a_frozen_file_is_an_error(self):
        # The address everyone uses still answers, seven months out of date.
        with self.assertRaises(Unreadable):
            self.read({"status": "発表警報・注意報はなし"}, clock="2026-05-28T01:16:00Z")

    def test_a_town_that_is_not_listed_is_an_error(self):
        with self.assertRaises(Unreadable):
            self.read({"status": "発表警報・注意報はなし"}, code="0000000")

    def test_tsunami(self):
        def wave(kind, at="2026-12-23T17:30:00+09:00", ctt="1"):
            return {"eid": "x", "ctt": ctt, "rdt": at, "ift": "発表", "kind": [{"code": "100", "kind": kind}]}
        none = {"status": "発表警報・注意報はなし"}
        self.assertEqual(self.found(none, tsunami=[wave("大津波警報")]), [("지진해일 경보", ACT)])
        self.assertEqual(self.found(none, tsunami=[wave("津波注意報")]), [("지진해일 주의보", WATCH)])
        self.assertEqual(self.found(none, tsunami=[wave("津波予報（若干の海面変動）")]), [])
        self.assertEqual(self.found(none, tsunami=[wave("津波警報"), wave("津波警報解除", ctt="2")]), [])

    def quake(self, maxi, city="1310400", ctt="1", towns=True, **kw):
        pref = {"code": city[:2], "maxi": maxi, **({"city": [{"code": city, "maxi": maxi}]} if towns else {})}
        return {"eid": "q", "ctt": ctt, "rdt": "2026-12-23T17:00:00+09:00", "at": "2026-12-23T16:58:00+09:00", "ift": "発表",
                "anm": "東京湾", "mag": "5.1", "int": [pref], **kw}

    def felt(self, *rows):
        return [(h.level, h.detail["ko"]) for h in JMAQuake().hazards(JMAQuake.parse(json.dumps(rows), NOW), SHINJUKU, NOW)]

    def test_measured_shaking_in_the_city(self):
        for maxi, level in (("2", NOTE), ("3", WATCH), ("4", WATCH), ("5-", ACT), ("7", ACT)):
            self.assertEqual([f[0] for f in self.felt(self.quake(maxi))], [level])
        self.assertEqual(self.felt(self.quake("5-", city="1310100")), [], "another ward")
        self.assertEqual(self.felt(self.quake("5-", ift="取消")), [], "withdrawn")

    def test_first_report_without_towns_uses_the_prefecture(self):
        (_, detail), = self.felt(self.quake("5+", towns=False))
        self.assertIn("현 최대 진도", detail)
        (level, _), = self.felt(self.quake("5+", towns=False), self.quake("4", ctt="2"))
        self.assertEqual(level, WATCH, "the detailed report replaces it")

    def test_a_list_that_stopped_is_an_error(self):
        for rows in ([], [self.quake("3", rdt="2026-12-10T00:00:00+09:00")]):
            with self.assertRaises(Unreadable):
                JMAQuake.parse(json.dumps(rows), NOW)


class Europe(unittest.TestCase):
    code = "DE001"

    def setUp(self):
        regions.cache_clear()
        self.addCleanup(regions.cache_clear)
        patch = mock.patch.object(eumap, "_map", eumap.build(*outlines(DE001=(13, 52, 14, 53), DE002=(11, 48, 12, 49), BG001=(23, 42, 24, 43)), least=1))
        patch.start()
        self.addCleanup(patch.stop)

    def entry(self, colour="Orange", where=None, onset="2026-12-23T08:00:00+00:00", expires="2026-12-24T00:00:00+00:00", kind="Alert"):
        where = f"<cap:geocode><valueName>EMMA_ID</valueName><value>{self.code}</value></cap:geocode>" if where is None else where
        return (f"<entry>{where}<cap:areaDesc>Here</cap:areaDesc><cap:event>Wind</cap:event><cap:sent>2026-12-23T07:00:00+00:00</cap:sent>"
                f"<cap:onset>{onset}</cap:onset><cap:expires>{expires}</cap:expires><cap:status>Actual</cap:status>"
                f"<cap:message_type>{kind}</cap:message_type><title>{colour} Wind Warning issued for Germany - Here</title></entry>")

    def read(self, *entries, updated="2026-12-23T08:55:00Z"):
        return MeteoAlarm.parse('<feed xmlns="http://www.w3.org/2005/Atom" xmlns:cap="urn:oasis:names:tc:emergency:cap:1.2">'
                                f"<updated>{updated}</updated>{''.join(entries)}</feed>", NOW)

    def look(self, *entries, place=BERLIN):
        data = self.read(*entries)
        return [h.level for h in MeteoAlarm().hazards(data, place, NOW)], MeteoAlarm().gap(data, place, NOW)

    def test_levels(self):
        for colour, want in (("Red", [ACT]), ("Orange", [ACT]), ("Yellow", [WATCH]), ("Green", [])):
            self.assertEqual(self.look(self.entry(colour)), (want, ""))

    def test_a_red_warning_for_tomorrow_night_is_not_act_now(self):
        self.assertEqual(self.look(self.entry("Red", onset="2026-12-24T20:00:00+00:00", expires="2026-12-25T00:00:00+00:00"))[0], [WATCH])

    def test_says_how_long_until_it_starts(self):
        h, = MeteoAlarm().hazards(self.read(self.entry(onset="2026-12-23T18:00:00+02:00")), BERLIN, NOW)
        self.assertIn("약 7시간 뒤 시작", h.detail["ko"])

    def test_ended_or_cancelled(self):
        self.assertEqual(self.look(self.entry(expires="2026-12-23T08:30:00+00:00"))[0], [])
        self.assertEqual(self.look(self.entry(kind="Cancel"))[0], [])

    def test_area_by_polygon_and_by_other_codes(self):
        self.assertEqual(self.look(self.entry(where="<cap:polygon>52,13 53,13 53,14 52,14 52,13</cap:polygon>")), ([ACT], ""))
        self.assertEqual(self.look(self.entry(where="<cap:polygon>48,13 49,13 49,14 48,14 48,13</cap:polygon>")), ([], ""))
        nuts = self.entry(where="<cap:geocode><valueName>NUTS3</valueName><value>BG411</value></cap:geocode>")
        self.assertEqual(self.look(nuts, place=Place("3", "", "Sofia", 42.70, 23.32, "BG")), ([ACT], ""))
        self.assertEqual(self.look(nuts), ([], ""), "a region elsewhere")

    def test_an_area_we_cannot_place_is_a_gap(self):
        for where in ("", "<cap:geocode><valueName>NEW</valueName><value>1</value></cap:geocode>"):
            found, gap = self.look(self.entry(where=where))
            self.assertEqual(found, [])
            self.assertTrue(gap)

    def test_a_list_that_stopped_or_is_something_else_is_an_error(self):
        self.assertEqual(self.read(), [])
        with self.assertRaises(Unreadable):
            self.read(updated="2026-12-23T05:00:00Z")
        with self.assertRaises(Unreadable):
            MeteoAlarm.parse("<html><updated>2026-12-23T08:55:00Z</updated></html>", NOW)

    def test_a_place_outside_every_region_of_its_country_is_a_gap(self):
        self.assertIsNone(regions("DE", 40.0, 10.0))
        self.assertTrue(self.look(self.entry(), place=Place("4", "", "Lost", 40.0, 10.0, "DE"))[1])

    def test_countries(self):
        self.assertEqual(len(FEEDS), 39)


def outlines(**boxes):
    """Region files like MeteoAlarm's, with a hole in every region's middle tenth."""
    def ring(w, s, e, n):
        return [[w, s], [e, s], [e, n], [w, n], [w, s]]
    features = [{"properties": {"code": c}, "geometry": {"type": "Polygon", "coordinates": [
        ring(w, s, e, n), ring(w + .45, s + .05, w + .55, s + .15)]}} for c, (w, s, e, n) in boxes.items()]
    return json.dumps({"features": features}), "CODE,ALIAS_CODE,ALIAS_TYPE\nBG001,BG411,NUTS3\nXX999,X,NUTS3\n"


class Map(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        for patch in (mock.patch.dict("os.environ", {"ANBU_HOME": folder.name}), mock.patch.object(eumap, "_map", {}),
                      mock.patch.object(eumap, "fetch", return_value=eumap.build(*outlines(DE001=(13, 52, 14, 53)), least=1))):
            patch.start()
            self.addCleanup(patch.stop)

    def forget(self):
        eumap._map = {}

    def test_fetched_once_then_kept_on_disk(self):
        first = eumap.zones()
        self.forget()
        self.assertEqual(eumap.zones(), first)
        self.assertEqual(eumap.fetch.call_count, 1)

    def test_an_old_map_is_used_when_a_new_one_cannot_be_had(self):
        with mock.patch.object(eumap.time, "time", return_value=1e9):
            eumap.zones()
        self.forget()
        eumap.fetch.side_effect = TimeoutError()
        self.assertIn("DE001", eumap.zones()["shapes"])

    def test_without_any_map_the_source_fails(self):
        eumap.fetch.side_effect = TimeoutError()
        warning = {"polygons": [], "codes": ["EMMA_ID:DE001"]}
        with mock.patch.object(europe.net, "get"), mock.patch.object(MeteoAlarm, "parse", return_value=[warning]):
            with self.assertRaises(TimeoutError):
                MeteoAlarm().load(BERLIN)

    def test_holes_and_unknown_codes(self):
        m = eumap.build(*outlines(DE001=(13, 52, 14, 53)), least=1)
        rings = [eumap.unpack(r) for r in m["shapes"]["DE001"][1:]]
        self.assertEqual(edge_km(52.5, 13.5, rings), 0)
        self.assertGreater(edge_km(52.1, 13.5, rings), 1, "inside the hole")
        self.assertEqual(m["alias"], {})

    def test_a_cut_off_file_is_an_error(self):
        with self.assertRaises(Unreadable):
            eumap.build(*outlines(DE001=(13, 52, 14, 53)))


if __name__ == "__main__":
    unittest.main()
