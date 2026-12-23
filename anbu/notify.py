"""Decide what is worth a message, and send it to a phone through ntfy."""
from __future__ import annotations

import json
import secrets
import urllib.request
from datetime import datetime

from anbu.model import WATCH, Report
from anbu.net import TIMEOUT, USER_AGENT
from anbu.text import SOURCE, STATE, advice

BLIND_AFTER = 3600  # seconds without an answer before saying so


def changes(before: dict, report: Report, now: datetime, lang: str = "ko") -> tuple[list[dict], dict]:
    """Messages to send for one place, and what to remember for next time.

    Speaks up when a danger appears or grows, when it is over, and when a source
    has been silent for an hour. A danger that vanished only because its source
    stopped answering is not over.
    """
    ko, who, name = lang == "ko", report.place.who, report.place.name
    old: dict[str, int] = before.get("hazards", {})
    down = {s.id for s in report.sources if s.status == "failed"}
    live = {h.key: h for h in report.hazards if h.level >= WATCH}
    keep = {k: v for k, v in old.items() if k not in live and k.split(":")[0] in down}
    messages = []

    fresh = [h for k, h in live.items() if h.level > old.get(k, 0)]
    if fresh:
        top = max(h.level for h in fresh)
        state = STATE["act" if top > WATCH else "watch"][lang]
        lines = [f"{h.title[lang]}: {h.detail[lang]}" for h in fresh]
        messages.append({"title": f"[{state}] {who} ({name})", "level": top, "url": fresh[0].url,
                         "message": "\n".join([*lines, "", advice(fresh[0].kind)[lang]])})
    elif old and not live and not keep:
        messages.append({"title": f"[해제] {who} ({name})" if ko else f"[Over] {who} ({name})", "level": 0, "url": "",
                         "message": "알려 드린 위험이 더는 확인되지 않습니다." if ko else "The danger we told you about is no longer reported."})

    since = {s: before.get("down", {}).get(s, now.isoformat()) for s in down}
    told = [s for s in before.get("told_down", []) if s in down]
    blind = [s for s, t in since.items() if s not in told
             and (now - datetime.fromisoformat(t)).total_seconds() >= BLIND_AFTER]
    if blind:
        names = ", ".join(SOURCE[s][lang] for s in sorted(blind))
        messages.append({"title": f"[확인 못 함] {who} ({name})" if ko else f"[Cannot check] {who} ({name})", "level": 0, "url": "",
                         "message": (f"1시간 넘게 확인하지 못했습니다: {names}. 위험이 없다는 뜻이 아니니 직접 확인해 주세요." if ko else
                                     f"No answer for over an hour: {names}. This does not mean all is well. Please check yourself.")})
    return messages, {"hazards": {**keep, **{k: h.level for k, h in live.items()}},
                      "down": since, "told_down": told + blind}


def new_topic() -> str:
    """On ntfy anyone who knows the topic can read it, so make it unguessable."""
    return "anbu-" + secrets.token_urlsafe(18)


def send(message: dict, topic: str, server: str = "https://ntfy.sh") -> None:
    body = {"topic": topic, "title": message["title"], "message": message["message"],
            "priority": {2: 5, 1: 4}.get(message["level"], 3)}
    if message.get("url"):
        body["click"] = message["url"]
    req = urllib.request.Request(server, data=json.dumps(body).encode(), method="POST",
                                 headers={"User-Agent": USER_AGENT, "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=TIMEOUT):
        pass
