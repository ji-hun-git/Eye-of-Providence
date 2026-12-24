import re
import unittest

from anbu.krzones import match, sido_key, zones

G = "강원특별자치도"


class Match(unittest.TestCase):
    def check(self, expected, region, admin1, admin2=""):
        self.assertEqual(match(region, admin1, admin2), expected, f"{region} vs {admin1} {admin2}")

    def test_whole_province(self):
        self.check("in", "경기도", "경기도", "수원시")
        self.check("in", "서울", "서울특별시", "종로구")
        self.check(None, "경기도", "서울특별시", "종로구")

    def test_listed_districts(self):
        self.check("in", "경기도(수원, 성남)", "경기도", "수원시")
        self.check(None, "경기도(수원, 성남)", "경기도", "용인시")
        self.check("in", "서울(서울동북권, 서울서남권)", "서울특별시", "노원구")
        self.check(None, "서울(서울동북권)", "서울특별시", "강남구")
        self.check("in", "서울동북권", "서울특별시", "노원구")

    def test_part_of_a_district(self):
        self.check("part", "강원도(강릉산지, 태백)", G, "강릉시")
        self.check("part", "경기도(용인남부)", "경기도", "용인시")
        self.check("part", "제주도(추자도)", "제주특별자치도", "제주시")
        self.check("part", "제주도(제주도산지)", "제주특별자치도", "서귀포시")
        self.check("part", "경기도(수원)", "경기도")

    def test_same_name_in_two_provinces(self):
        self.check("in", "강원도(고성)", G, "고성군")
        self.check(None, "강원도(고성)", "경상남도", "고성군")
        self.check("in", "경기도(광주)", "경기도", "광주시")
        self.check(None, "광주", "경기도", "광주시")
        self.check(None, "부산(부산중부)", "대구광역시", "북구")

    def test_gwangju_and_south_jeolla(self):
        self.check("in", "광주", "광주광역시", "북구")
        self.check(None, "광주", "전라남도", "목포시")
        self.check(None, "전라남도", "광주광역시", "북구")
        self.check("in", "전남광주통합특별시", "광주광역시", "북구")
        self.check("in", "전남광주(광주동부, 목포)", "전라남도", "목포시")

    def test_merged_province_as_warnings_now_write_it(self):
        """December 2026 wording. While it was unknown, one such warning left the whole country unsure."""
        text = "서해5도(백령도.대청도),전북자치도(군산어청도),전남광주통합시(흑산도.홍도),울릉도.독도"
        self.check("part", text, "전라남도", "신안군")
        self.check("in", text, "경상북도", "울릉군")
        for place in (("서울특별시", "중구"), ("전라남도", "목포시"), ("광주광역시", "북구"), ("인천광역시", "강화군")):
            self.check(None, text, *place)
        self.check("in", "전남광주통합시(광주)", "광주광역시", "북구")
        self.check(None, "전남광주통합시(광주)", "전라남도", "목포시")
        self.check(None, "전남광주통합시(전라남도)", "광주광역시", "북구")

    def test_islands_named_inside_a_zone(self):
        self.check("part", "서해5도(백령도.대청도)", "인천광역시", "옹진군")
        self.check(None, "서해5도(백령도.대청도)", "인천광역시", "강화군")
        self.check("part", "서해5도", "인천광역시", "강화군")

    def test_exclusions(self):
        self.check("in", "전라남도(거문도.초도 제외)", "전라남도", "목포시")
        self.check("part", "전라남도(거문도.초도 제외)", "전라남도", "여수시")
        self.check(None, "대구(군위 제외)", "대구광역시", "군위군")
        self.check("in", "대구(군위 제외)", "대구광역시", "수성구")

    def test_sea_zones_cover_no_home(self):
        self.check(None, "동해중부먼바다(동해중부바깥먼바다)", G, "강릉시")
        self.check(None, "동해중부전해상", G, "강릉시")

    def test_unknown_zone_is_not_a_no(self):
        self.check("unsure", "경기도(새로생긴구역)", "경기도", "수원시")
        self.check("unsure", "이름모를곳", "경기도", "수원시")

    def test_every_zone_reaches_some_district(self):
        """No warning may name a KMA zone that none of our districts would hear about."""
        full = {"강원": G, "경기": "경기도", "인천": "인천광역시", "서울": "서울특별시", "충북": "충청북도",
                "충남": "충청남도", "대전": "대전광역시", "세종": "세종특별자치시", "경북": "경상북도",
                "대구": "대구광역시", "전북": "전북특별자치도", "경남": "경상남도", "부산": "부산광역시",
                "울산": "울산광역시", "제주": "제주특별자치도"}
        districts = {}
        for z in zones():
            found = re.findall(r"[가-힣]{1,4}?[시군구](?=[.(\s]|$)", z["admin"])
            districts.setdefault(z["sido"], set()).update(found)
        for z in zones():
            provinces = ["전라남도", "광주광역시"] if z["sido"] == "전남광주" else [full[z["sido"]]]
            outer = {"전남광주": "전남광주통합특별시"}.get(z["sido"], provinces[0])
            hits = [d for p in provinces for d in districts[z["sido"]] | {"세종시", "대전시"}
                    if match(f"{outer}({z['zone']})", p, d) in ("in", "part")]
            self.assertTrue(hits, z)

    def test_offices_do_not_leak_into_provinces(self):
        """The KMA table is ordered by office: Cheonan is listed under Daejeon."""
        by = {(z["sido"], z["zone"]) for z in zones()}
        for pair in [("충남", "천안"), ("부산", "부산동부"), ("울산", "울산서부"), ("인천", "강화"), ("전남광주", "목포")]:
            self.assertIn(pair, by)

    def test_sido_names(self):
        for name, key in [("전북특별자치도", "전북"), ("전남광주통합특별시", "전남광주"),
                          ("제주도산지", None), ("서울동북권", None)]:
            self.assertEqual(sido_key(name), key)


if __name__ == "__main__":
    unittest.main()
