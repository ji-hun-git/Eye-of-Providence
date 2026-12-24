"""A report as plain data, for the page and for --json."""
from __future__ import annotations

from datetime import datetime

from anbu.model import WATCH, Report
from anbu.text import SOURCE, STATE, advice, guide_url, share


def report(r: Report, lang: str) -> dict:
    serious = next((h for h in r.hazards if h.level >= WATCH), None)
    return {
        "id": r.place.id, "who": r.place.who, "name": r.place.name, "lat": r.place.lat, "lon": r.place.lon,
        "where": " ".join(x for x in (r.place.admin1, r.place.admin2) if x and x != r.place.name),
        "state": r.state, "label": STATE[r.state][lang],
        "share": share(r.place.name, serious.title if serious else None)[lang],
        "guide": guide_url(r.place.country),
        "hazards": [{
            "kind": h.kind, "level": h.level, "title": h.title[lang], "detail": h.detail[lang],
            "advice": advice(h.kind)[lang] if h.level >= WATCH else "", "instruction": h.instruction,
            "official": h.official, "source": SOURCE[h.source][lang], "url": h.url, "issued": h.issued, "until": h.until, "at": h.at,
        } for h in r.hazards],
        "sources": [{
            "id": s.id, "name": SOURCE[s.id][lang], "status": s.status, "error": s.error,
            "checked": s.checked_at.isoformat() if s.checked_at else None,
        } for s in r.sources],
    }


def payload(reports: list[Report], lang: str, now: datetime, demo: bool = False) -> dict:
    return {"now": now.isoformat(), "lang": lang, "demo": demo, "places": [report(r, lang) for r in reports]}
