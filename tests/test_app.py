import contextlib
import io
import json
import re
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from unittest import mock

from anbu import notify, places, text
from anbu.check import Checker
from anbu.cli import watch_once
from anbu.model import ACT
from anbu.places import search_korea
from anbu.server import make
from anbu.store import Store
from tests.test_check import Fake

PLACE = {"name": "강릉시", "lat": 37.75, "lon": 128.88, "country": "KR", "admin1": "강원특별자치도", "admin2": "강릉시"}


class Search(unittest.TestCase):
    def first(self, q):
        r = search_korea(q)[0]
        return f"{r['admin1']} {r['name']}"

    def test_names_people_type(self):
        for q, want in {"강릉": "강원특별자치도 강릉시", "유성구": "대전광역시 유성구", "대전 유성구": "대전광역시 유성구",
                        "해운대": "부산광역시 해운대구", "미추홀구": "인천광역시 미추홀구", "Gangneung": "강원특별자치도 강릉시",
                        "대관령면": "강원특별자치도 대관령면"}.items():
            self.assertEqual(self.first(q), want)

    def test_city_name_lists_its_districts(self):
        self.assertEqual({r["admin1"] for r in search_korea("대전")[:5]}, {"대전광역시"})
        self.assertEqual(len([r for r in search_korea("서울") if r["admin1"] == "서울특별시"]), 25)

    def test_same_name_twice_is_offered_twice(self):
        self.assertEqual([r["admin1"] for r in search_korea("고성")[:2]], ["강원특별자치도", "경상남도"])

    def test_korean_names_the_online_search_misses(self):
        with mock.patch("anbu.places.net.get", return_value='{"results": []}') as get:
            for name, asked in (("교토", "Kyoto"), ("암스테르담", "Amsterdam"), ("파리", "%ED%8C%8C%EB%A6%AC")):
                places.search(name)
                self.assertIn(f"name={asked}&", get.call_args[0][0])


class Words(unittest.TestCase):
    def test_particles(self):
        self.assertIn("대설경보가 있다고", text.share("강릉시", {"ko": "대설경보", "en": ""})["ko"])
        self.assertIn("강풍이 있다고", text.share("Buffalo", {"ko": "강풍 (Wind Advisory)", "en": ""})["ko"])

    def test_every_kind_has_both_languages(self):
        for kind, words in text.KIND.items():
            self.assertTrue(len(words) == 4 and all(words), kind)


class Server(unittest.TestCase):
    def test_any_point_can_be_checked_and_kept(self):
        status, found = self.call("/api/look?lat=37.75&lon=488.88&lang=ko")[:2]
        found = found if isinstance(found, dict) else json.loads(found)
        self.assertEqual((status, found["state"], found["code"]), (200, "clear", "KR"))
        self.assertAlmostEqual(found["place"]["lon"], 128.88)
        self.assertEqual(self.store.add("엄마", found["place"]).admin2, "강릉시")
        for bad in ("lat=x&lon=1", "lat=91&lon=1", "lat=nan&lon=1", "lat=1&lon=inf", "lat=1"):
            self.assertEqual(self.call(f"/api/look?{bad}")[0], 400, bad)

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.store = Store(Path(self.tmp.name))
        self.server = make(0, store=self.store, checker=Checker([Fake()]))
        self.port = self.server.server_address[1]
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.tmp.cleanup()

    def call(self, path, method="GET", body=None, **headers):
        req = urllib.request.Request(f"http://127.0.0.1:{self.port}{path}", method=method,
                                     data=None if body is None else json.dumps(body).encode(),
                                     headers={k.replace("_", "-"): v for k, v in headers.items()})
        try:
            with urllib.request.urlopen(req, timeout=5) as r:
                return r.status, r.read()
        except urllib.error.HTTPError as e:
            return e.code, e.read()

    def test_add_see_remove(self):
        status, body = self.call("/api/places", "POST", {"who": "엄마", "place": PLACE}, X_Anbu="1")
        self.assertEqual(status, 201)
        shown = json.loads(self.call("/api/status?lang=ko")[1])["places"]
        self.assertEqual([(p["who"], p["state"]) for p in shown], [("엄마", "clear")])
        self.assertEqual(self.call(f"/api/places/{json.loads(body)['id']}", "DELETE", X_Anbu="1")[0], 200)
        self.assertEqual(self.store.places(), [])

    def test_other_websites_are_refused(self):
        self.assertEqual(self.call("/api/places", "POST", {"who": "x", "place": PLACE})[0], 403)
        self.assertEqual(self.call("/api/status", Host="evil.example")[0], 403)

    def test_bad_input(self):
        for body in ({}, {"place": {"name": "x", "lat": 999, "lon": 0}}, {"place": {"name": "x", "lat": "a", "lon": 0}}):
            self.assertEqual(self.call("/api/places", "POST", body, X_Anbu="1")[0], 400)

    def test_page_loads_nothing_from_outside(self):
        page = self.call("/")[1].decode() + self.call("/style.css")[1].decode()
        self.assertNotRegex(page, r"(src|href)=\"(https?:)?//|url\([\"']?(?!/[^/])|@import")

    def test_both_languages_have_the_same_words(self):
        js = self.call("/app.js")[1].decode()
        ko, en = js.split("  en: {")[0], js.split("  en: {")[1].split("const MARK")[0]
        keys = [set(re.findall(r"(?:^|[{,]\s)\s*(\w+):", part, re.M)) - {"ko"} for part in (ko, en)]
        self.assertEqual(keys[0], keys[1])


class Phone(unittest.TestCase):
    def test_message_reaches_ntfy_and_is_retried(self):
        got = []

        class Ntfy(BaseHTTPRequestHandler):
            fail = True

            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                if not Ntfy.fail:
                    got.append(body)
                self.send_response(500 if Ntfy.fail else 200)
                self.end_headers()

            def log_message(self, *a):
                pass

        server = HTTPServer(("127.0.0.1", 0), Ntfy)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        url = f"http://127.0.0.1:{server.server_address[1]}"
        with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stderr(io.StringIO()):
            store = Store(Path(tmp))
            store.add("엄마", PLACE)
            checker = Checker([Fake("kma", ACT)])

            def deliver(m):
                notify.send(m, "anbu-test", url)

            watch_once(store, checker, "ko", deliver)
            self.assertEqual(got, [])
            Ntfy.fail = False
            watch_once(store, checker, "ko", deliver)
            watch_once(store, checker, "ko", deliver)
        server.shutdown()
        server.server_close()
        self.assertEqual([(m["title"], m["priority"], m["topic"]) for m in got], [("[위험] 엄마 (강릉시)", 5, "anbu-test")])
        self.assertNotIn("37.75", json.dumps(got), "coordinates stay home")

    def test_topic_is_unguessable(self):
        self.assertGreater(len(notify.new_topic()), 25)
        self.assertNotEqual(notify.new_topic(), notify.new_topic())


if __name__ == "__main__":
    unittest.main()
