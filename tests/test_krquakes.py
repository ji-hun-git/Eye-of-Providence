import unittest
from datetime import datetime, timedelta
from unittest import mock

from anbu.base import Unreadable
from anbu.check import judge
from anbu.krzones import sido_key
from anbu.model import ACT, NOTE, WATCH, Hazard, Place, SourceResult
from anbu.places import korea
from anbu.quakes import KST, KMAQuake

NOW = datetime(2026, 12, 23, 1, 0, tzinfo=KST)
ROW = ("72", "2026/12/22 23:58:24", "3.6", "12", "Ⅴ", "36.09 N", "126.79 E", "충남 서천군 동쪽 9km 지역")


def listing(*rows, starts="2026-01-01"):
    body = "".join("<tr>" + "".join(f"<td><span>{c}</span></td>" for c in r)
                   + '<td><a href="https://x/eqk_img_3_20261222235824.png">지도</a></td></tr>' for r in rows)
    return f'<input name="startTm" value="{starts}"><table id="excel_body"><tbody>{body}</tbody></table>'


def intensities(**strong):
    """A page like the KMA's, with every district at 1 unless named."""
    sidos, rows = {}, []
    old = {("인천광역시", gu) for gu in KMAQuake.REDRAWN}
    new = {("인천광역시", gu) for names in KMAQuake.REDRAWN.values() for gu in names}
    for sido, gu in sorted({(r[0], r[1]) for r in korea()} - old | new):  # the page has the 2026 districts
        code = sidos.setdefault(sido_key(sido), str(10 + len(sidos)))
        rows.append(f'<tr class="sigungu_{code}"><th>{gu}</th><td><img src="images/roma_{strong.get(gu, 1)}.png"></td><td>0</td></tr>')
    heads = [f'<tr id="sido_{c}"><th>{s}<button>+</button></th><td><img src="images/roma_{max(strong.values(), default=1)}.png"></td><td>0</td></tr>'
             for s, c in sidos.items()]
    return "".join(heads + rows)


def at(sido, gu, lat=36.08, lon=126.69):
    return Place("1", "", gu, lat, lon, "KR", sido, gu)


class Quakes(unittest.TestCase):
    def data(self, page=None, *rows):
        with mock.patch("anbu.quakes.datetime", wraps=datetime) as clock:
            clock.now.return_value = NOW
            data = KMAQuake.parse(listing(*(rows or [ROW])))
        for q in data["quakes"]:
            q["districts"] = KMAQuake.parse_districts(page) if page else None
        return data

    def look(self, place, page=None, *rows, hours=0):
        return KMAQuake().hazards(self.data(page, *rows), place, NOW + timedelta(hours=hours))

    def test_seocheon_2026_12_22(self):
        # Magnitude 3.6, not in the USGS list, intensity 5 where it struck.
        page = intensities(서천군=5, 부여군=4, 공주시=3, 유성구=2)
        for sido, gu, level in (("충청남도", "서천군", ACT), ("충청남도", "부여군", WATCH), ("충청남도", "공주시", NOTE)):
            h, = self.look(at(sido, gu), page)
            self.assertEqual((h.level, h.official), (level, True), gu)
            self.assertIn("관측 진도", h.detail["ko"])
        self.assertEqual(self.look(at("대전광역시", "유성구"), page), [])

    def test_every_district_has_its_own_value(self):
        d = KMAQuake.parse_districts(intensities())
        for sido, gu in {(r[0], r[1]) for r in korea()}:
            self.assertEqual(KMAQuake().measured(d, at(sido, gu)), (1, False), (sido, gu))

    def test_redrawn_incheon_districts(self):
        d = {("인천", "서해구"): 2, ("인천", "검단구"): 4, ("인천", ""): 4}
        self.assertEqual(KMAQuake().measured(d, at("인천광역시", "서구")), (4, False))

    def test_estimate_until_the_measurements_are_out(self):
        h, = self.look(at("충청남도", "서천군"))
        self.assertIn("추정 진도", h.detail["ko"])
        weak = (*ROW[:4], "Ⅰ", *ROW[5:])
        self.assertEqual(self.look(at("충청남도", "서천군"), None, weak), [], "never above the strongest measured anywhere")

    def test_next_morning_it_is_no_longer_act_now_unless_it_was_severe(self):
        there = at("충청남도", "서천군")
        self.assertEqual([h.level for h in self.look(there, intensities(서천군=5), hours=8)], [WATCH])
        self.assertEqual([h.level for h in self.look(there, intensities(서천군=7), hours=8)], [ACT])

    def test_yesterday_is_over(self):
        old = (ROW[0], "2026/12/21 23:58:24", *ROW[2:])
        self.assertEqual(self.look(at("충청남도", "서천군"), None, old), [])

    def test_new_year_is_a_gap(self):
        data = {"starts": datetime(2027, 1, 1, tzinfo=KST), "quakes": []}
        there = at("충청남도", "서천군")
        self.assertTrue(KMAQuake().gap(data, there, datetime(2027, 1, 1, 9, tzinfo=KST)))
        self.assertFalse(KMAQuake().gap(data, there, datetime(2027, 1, 2, 9, tzinfo=KST)))

    def test_a_page_we_do_not_understand_is_an_error(self):
        for page in ("", "<html>점검 중</html>", listing().replace("excel_body", "other")):
            with self.assertRaises(Unreadable):
                KMAQuake.parse(page)
        with self.assertRaises(Unreadable):
            KMAQuake.parse_districts("<html>준비 중</html>")

    def test_the_same_quake_from_two_lists_shows_once_as_measured(self):
        def q(source, level, official, seconds):
            t = {"ko": source, "en": source}
            when = (NOW + timedelta(seconds=seconds)).isoformat()
            return SourceResult(source, "ok", NOW, "", [Hazard(f"{source}:1", "quake", level, t, t, source, "", official, when)])
        r = judge(at("충청남도", "서천군"), [q("kmaq", NOTE, True, 0), q("usgs", ACT, False, 20)])
        self.assertEqual(([h.source for h in r.hazards], r.state), (["kmaq"], "clear"))
        r = judge(at("충청남도", "서천군"), [q("kmaq", NOTE, True, 0), q("usgs", ACT, False, 600)])
        self.assertEqual(r.state, "act", "a different earthquake")


if __name__ == "__main__":
    unittest.main()
