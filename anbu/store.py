"""Your places, kept in one JSON file on your own computer."""
from __future__ import annotations

import json
import os
import secrets
import threading
from dataclasses import asdict
from pathlib import Path

from anbu.model import Place


def home() -> Path:
    return Path(os.environ.get("ANBU_HOME") or Path.home() / ".anbu")


class Store:
    lock = threading.Lock()

    def __init__(self, folder: Path | None = None) -> None:
        self.folder = folder or home()

    def read(self, name: str) -> dict:
        try:
            return json.loads((self.folder / name).read_text(encoding="utf-8"))
        except FileNotFoundError:
            return {}

    def write(self, name: str, data: dict, indent: int | None = 2) -> None:
        self.folder.mkdir(parents=True, exist_ok=True)
        tmp = self.folder / f"{name}.{secrets.token_hex(4)}.tmp"
        tmp.write_text(json.dumps(data, ensure_ascii=False, indent=indent) + "\n", encoding="utf-8")
        os.replace(tmp, self.folder / name)

    def places(self) -> list[Place]:
        return [Place(**p) for p in self.read("places.json").get("places", [])]

    def add(self, who: str, found: dict) -> Place:
        place = Place(id=secrets.token_hex(4), who=who.strip()[:40] or found["name"], name=str(found["name"])[:80],
                      lat=float(found["lat"]), lon=float(found["lon"]), country=str(found.get("country", ""))[:2].upper(),
                      admin1=str(found.get("admin1") or "")[:80], admin2=str(found.get("admin2") or "")[:80])
        if not (-90 <= place.lat <= 90 and -180 <= place.lon <= 180):
            raise ValueError("coordinates out of range")
        with self.lock:
            self.write("places.json", {"places": [asdict(p) for p in [*self.places(), place]]})
        return place

    def remove(self, place_id: str) -> bool:
        with self.lock:
            before = self.places()
            after = [p for p in before if p.id != place_id]
            if len(after) != len(before):
                self.write("places.json", {"places": [asdict(p) for p in after]})
        return len(after) != len(before)
