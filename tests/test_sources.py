import json
import unittest
from datetime import datetime, timedelta, timezone

from anbu.model import ACT, NOTE, WATCH, Place
from anbu.sources import FIRMS, GDACS, KMA, NWS, USGS, Air, Unreadable

NOW = datetime(2026, 12, 23, 9, 0, tzinfo=timezone.utc)
GANGNEUNG = Place("1", "엄마", "강릉시", 37.75, 128.88, "KR", "강원특별자치도", "강릉시")
NEW_YORK = Place("2", "Min", "New York", 40.71, -74.01, "US", "New York")


def kma_page(rows="", note="o 없 음"):
    body = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows)
    table = f'<table id="current-warnings"><thead><tr><th>특보</th></tr></thead><tbody>{body}</tbody></table>' if rows else ""
    return f"<h4>특보 발효현황</h4><p>{note}</p><!-- - 강풍경보 : 강릉 --> {table}"


class Korea(unittest.TestCase):
    row = ("대설", "<span>경보</span>", "강원도(강릉, 속초)", "2026-12-23 16:00", "2026-12-23 18:00", "")

    def test_warning_reaches_the_right_people(self):
        h, = KMA().hazards(KMA.parse(kma_page([self.row])), GANGNEUNG, NOW)
        self.assertEqual((h.title["ko"], h.level, h.official), ("대설경보", ACT, True))
        self.assertEqual(h.issued, "2026-12-23T16:00:00+09:00")
        seoul = Place("3", "", "", 37.5, 127, "KR", "서울특별시", "중구")
        self.assertEqual(KMA().hazards(KMA.parse(kma_page([self.row])), seoul, NOW), [])

    def test_expired_warning_in_a_comment_is_ignored(self):
        self.assertEqual(KMA.parse(kma_page()), [])

    def test_a_page_we_do_not_understand_is_an_error_not_an_all_clear(self):
        for page in ("", "<html>점검 중입니다</html>", kma_page(note=""), kma_page([("대설", "경보", "강원도")])):
            with self.assertRaises(Unreadable, msg=page):
                KMA.parse(page)

    def test_advisory_and_notice_are_watch(self):
        for word, title in (("주의보", "대설주의보"), ("예비", "대설 예비특보")):
            h, = KMA().hazards(KMA.parse(kma_page([(self.row[0], word, *self.row[2:])])), GANGNEUNG, NOW)
            self.assertEqual((h.level, h.title["ko"]), (WATCH, title))


class UnitedStates(unittest.TestCase):
    def alert(self, **kw):
        return {"status": "Actual", "messageType": "Alert", "event": "Winter Storm Warning", "severity": "Severe",
                "urgency": "Expected", "certainty": "Likely", "ends": "2026-12-24T09:00:00+00:00", **kw}

    def levels(self, *alerts):
        return [h.level for h in NWS().hazards(list(alerts), NEW_YORK, NOW)]

    def test_alert_without_a_polygon_counts(self):
        self.assertEqual(self.levels(self.alert()), [ACT])

    def test_updated_alert_counts_and_cancelled_or_ended_does_not(self):
        self.assertEqual(self.levels(self.alert(messageType="Update")), [ACT])
        self.assertEqual(self.levels(self.alert(messageType="Cancel"), self.alert(status="Test"),
                                     self.alert(ends="2026-12-23T08:00:00+00:00")), [])

    def test_levels(self):
        self.assertEqual(self.levels(self.alert(urgency="Future")), [WATCH])
        self.assertEqual(self.levels(self.alert(severity="Moderate")), [WATCH])
        self.assertEqual(self.levels(self.alert(severity="Minor")), [NOTE])


class World(unittest.TestCase):
    def quake(self, mag, lat, lon, made=NOW):
        return json.dumps({"metadata": {"generated": made.timestamp() * 1000}, "features": [
            {"id": "x", "properties": {"mag": mag, "type": "earthquake", "time": NOW.timestamp() * 1000, "url": ""},
             "geometry": {"coordinates": [lon, lat, 10]}}]})

    def test_quake_levels_follow_distance(self):
        def level(mag, lat):
            hs = USGS().hazards(USGS.parse(self.quake(mag, lat, 128.88), NOW), GANGNEUNG, NOW)
            return hs[0].level if hs else None
        self.assertEqual(level(6.5, 37.8), ACT)
        self.assertEqual(level(5.5, 38.2), WATCH)
        self.assertIsNone(level(5.0, 45.0))

    def test_stopped_quake_feed_is_an_error(self):
        with self.assertRaises(Unreadable):
            USGS.parse(self.quake(5, 0, 0, NOW - timedelta(hours=3)), NOW)

    def test_empty_gdacs_is_a_refusal(self):
        with self.assertRaises(Unreadable):
            GDACS.parse("<rss><channel></channel></rss>")

    def test_gdacs(self):
        feed = """<rss xmlns:gdacs="http://www.gdacs.org" xmlns:geo="http://www.w3.org/2003/01/geo/wgs84_pos#"><channel><item>
          <title>Orange alert</title><link>https://www.gdacs.org/x</link><gdacs:eventtype>TC</gdacs:eventtype>
          <gdacs:eventid>7</gdacs:eventid><gdacs:alertlevel>Orange</gdacs:alertlevel><gdacs:iscurrent>true</gdacs:iscurrent>
          <geo:Point><geo:lat>37.0</geo:lat><geo:long>129.5</geo:long></geo:Point></item></channel></rss>"""
        h, = GDACS().hazards(GDACS.parse(feed), GANGNEUNG, NOW)
        self.assertEqual((h.kind, h.level), ("cyclone", WATCH))
        self.assertEqual(GDACS().hazards(GDACS.parse(feed), NEW_YORK, NOW), [])

    HEADER = "latitude,longitude,bright_ti4,scan,track,acq_date,acq_time,satellite,confidence,version,bright_ti5,frp,daynight\n"

    def test_fires(self):
        line = "37.76,128.90,330,1,1,2026-12-23,{:04d},N,nominal,2,290,{},N\n"
        few = FIRMS.parse(self.HEADER + line.format(410, 5), NOW)
        many = FIRMS.parse(self.HEADER + "".join(line.format(400 + i, 20) for i in range(6)), NOW)
        self.assertEqual([h.level for h in FIRMS().hazards(few, GANGNEUNG, NOW)], [NOTE])
        self.assertEqual([h.level for h in FIRMS().hazards(many, GANGNEUNG, NOW)], [WATCH])
        self.assertEqual(FIRMS().hazards(many, NEW_YORK, NOW), [])

    def test_header_only_or_old_fire_file_is_an_error(self):
        old = "37.76,128.90,330,1,1,2026-12-18,0410,N,nominal,2,290,5,N\n"
        for text in (self.HEADER, self.HEADER + old):
            with self.assertRaises(Unreadable):
                FIRMS.parse(text, NOW)

    def test_fine_dust_bands(self):
        def level(pm):
            return [h.level for h in Air().hazards({"pm2_5": pm, "time": "2026-12-23T08:00"}, GANGNEUNG, NOW)]
        self.assertEqual([level(20), level(50), level(90)], [[], [NOTE], [WATCH]])


if __name__ == "__main__":
    unittest.main()
