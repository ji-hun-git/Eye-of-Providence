"""Words shown to people, in Korean and English."""
from __future__ import annotations

import re

SAFEKOREA = "https://www.safekorea.go.kr"
READY = "https://www.ready.gov"

STATE = {
    "act": {"ko": "위험", "en": "Act now"},
    "watch": {"ko": "주의", "en": "Watch"},
    "clear": {"ko": "확인된 위험 없음", "en": "No known danger"},
    "unknown": {"ko": "일부 확인 못 함", "en": "Could not fully check"},
}

SOURCE = {
    "kma": {"ko": "기상청 특보", "en": "KMA warnings (Korea)"},
    "jma": {"ko": "일본 기상청 경보", "en": "JMA warnings (Japan)"},
    "eu": {"ko": "유럽 기상 경보 (MeteoAlarm)", "en": "European weather warnings (MeteoAlarm)"},
    "nws": {"ko": "미국 기상청 경보", "en": "US National Weather Service"},
    "local": {"ko": "현지 공식 경보", "en": "Official local warnings"},
    "kmaq": {"ko": "기상청 지진", "en": "KMA earthquakes (Korea)"},
    "jmaq": {"ko": "일본 기상청 지진", "en": "JMA earthquakes (Japan)"},
    "usgs": {"ko": "지진 (USGS)", "en": "Earthquakes (USGS)"},
    "gdacs": {"ko": "태풍·홍수·화산 (GDACS)", "en": "Cyclones, floods, volcanoes (GDACS)"},
    "firms": {"ko": "위성 화재 감지 (NASA)", "en": "Satellite fire detections (NASA)"},
    "rain": {"ko": "비·눈 위성 관측 (NASA IMERG)", "en": "Rain and snow from orbit (NASA IMERG)"},
    "air": {"ko": "초미세먼지 (Open-Meteo)", "en": "Fine dust (Open-Meteo)"},
}

# kind: (Korean, English, what to do in Korean, what to do in English)
KIND = {
    "quake": ("지진", "earthquake",
              "여진이 올 수 있습니다. 흔들리면 탁자 아래에서 머리를 보호하고, 멈추면 계단으로 나와 건물에서 떨어지세요.",
              "Expect aftershocks. If it shakes, drop, cover and hold on. When it stops, leave by the stairs and stay clear of buildings."),
    "rain": ("호우", "heavy rain",
             "하천변, 지하차도, 반지하에서 벗어나세요. 물에 잠긴 길은 걷거나 운전하지 마세요.",
             "Stay away from streams, underpasses and basements. Never walk or drive through flood water."),
    "flood": ("홍수", "flood",
              "높은 곳으로 이동하고, 물에 잠긴 길은 걷거나 운전하지 마세요.",
              "Move to higher ground. Never walk or drive through flood water."),
    "wind": ("강풍", "strong wind",
             "외출을 줄이고 간판, 공사장, 큰 나무 근처를 피하세요. 창문을 잠그세요.",
             "Stay in if you can, away from signs, building sites and large trees. Lock the windows."),
    "storm": ("폭풍우", "severe storm",
              "튼튼한 건물 안으로 들어가 창문에서 떨어지세요.",
              "Go inside a sturdy building and keep away from windows."),
    "tornado": ("토네이도", "tornado",
                "가장 낮은 층의 창문 없는 방으로 바로 이동하세요.",
                "Go now to a windowless room on the lowest floor."),
    "cyclone": ("태풍", "tropical cyclone",
                "외출하지 말고 창문을 잠그세요. 해안과 하천에서 떨어지고 대피 안내를 따르세요.",
                "Stay inside and secure the windows. Keep away from the coast and rivers, and follow evacuation orders."),
    "snow": ("대설", "heavy snow",
             "운전을 미루고, 꼭 나가야 하면 체인과 담요를 챙기세요.",
             "Put off driving. If you must go, carry chains and a blanket."),
    "ice": ("빙판", "ice",
            "운전을 미루고, 걸을 때는 미끄럼에 조심하세요.",
            "Put off driving, and watch your step on foot."),
    "avalanche": ("눈사태", "avalanche",
                  "산비탈과 그 아래 길을 피하고, 스키나 산행을 미루세요.",
                  "Keep off steep slopes and the roads below them. Put off skiing and hiking."),
    "landslide": ("산사태", "landslide",
                  "비탈이나 계곡 근처라면 밝을 때 미리 안전한 곳으로 옮기세요.",
                  "If you are near a slope or a stream, move somewhere safe early, while it is light."),
    "fog": ("짙은 안개", "dense fog",
            "운전할 때 속도를 줄이고 앞차와 거리를 두세요.",
            "Drive slowly and leave plenty of room."),
    "waves": ("높은 파도", "high waves",
              "해안, 방파제, 갯바위에 가지 마세요.",
              "Stay off beaches, breakwaters and rocks."),
    "cold": ("한파", "extreme cold",
             "외출을 줄이고 따뜻하게 입으세요. 혼자 지내는 어르신께 연락하고 수도 동파를 막아 주세요.",
             "Limit time outside and dress warmly. Call older people who live alone, and keep pipes from freezing."),
    "heat": ("폭염", "extreme heat",
             "낮에는 실내에서 쉬고 물을 자주 드세요. 혼자 지내는 어르신께 연락해 주세요.",
             "Rest indoors through the afternoon and drink water often. Call older people who live alone."),
    "fire": ("화재", "fire",
             "연기나 불이 보이면 바로 대피하고 신고하세요. 현지 안내를 확인하세요.",
             "If you see smoke or flames, leave at once and call emergency services. Check local instructions."),
    "dry": ("건조", "dry air",
            "산이나 밭에서 불을 쓰지 마세요.",
            "Do not light fires in woods or fields."),
    "dust": ("황사", "yellow dust",
             "창문을 닫고, 나갈 때는 보건용 마스크를 쓰세요.",
             "Close the windows and wear a filtering mask outside."),
    "air": ("초미세먼지", "fine dust",
            "바깥 활동을 줄이고, 나갈 때는 보건용 마스크를 쓰세요. 어린이, 어르신, 호흡기 환자는 특히 조심하세요.",
            "Cut down on outdoor activity and wear a filtering mask outside, above all children, older people and anyone with lung disease."),
    "surge": ("폭풍해일", "storm surge",
              "해안에서 벗어나 높은 곳으로 이동하세요.",
              "Leave the shore and move to higher ground."),
    "tsunami": ("지진해일", "tsunami",
                "지금 바로 해안에서 벗어나 높은 곳으로 대피하세요.",
                "Leave the shore now and go to higher ground."),
    "volcano": ("화산", "volcano",
                "현지 대피 안내를 따르고, 화산재가 날리면 실내에 머무르세요.",
                "Follow local evacuation orders. If ash is falling, stay inside."),
    "other": ("위험 경보", "hazard warning",
              "발표 기관의 안내를 확인하세요.",
              "Read the instructions from the issuing office."),
}


def kind_name(kind: str) -> dict[str, str]:
    ko, en, *_ = KIND[kind]
    return {"ko": ko, "en": en}


def advice(kind: str) -> dict[str, str]:
    return {"ko": KIND[kind][2], "en": KIND[kind][3]}


def guide_url(country: str) -> str:
    return SAFEKOREA if country == "KR" else READY


def josa(word: str, with_final: str, without: str) -> str:
    """Pick the particle that fits: 경보+가, 지진+이."""
    code = ord(word[-1]) - 0xAC00 if word else -1
    if 0 <= code < 11172:
        return with_final if code % 28 else without
    return without


def share(place_name: str, hazard_title: dict[str, str] | None) -> dict[str, str]:
    """A short message to send to the person who is there."""
    near = place_name[:-1] if len(place_name) > 2 and place_name[-1] in "시군" else place_name
    if hazard_title is None:
        return {"ko": f"{near} 쪽은 별일 없어요? 생각나서 연락했어요.",
                "en": f"Thinking of you. Is everything all right in {place_name}?"}
    ko = re.sub(r" \(.*\)$", "", hazard_title["ko"])
    return {"ko": f"{near} 쪽에 {ko}{josa(ko, '이', '가')} 있다고 해서 연락했어요. 괜찮으세요? 답장 한 번만 주세요.",
            "en": f"I saw this for {place_name}: {hazard_title['en']}. Are you okay? Please send me a quick reply."}
