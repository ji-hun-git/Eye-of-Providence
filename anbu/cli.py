"""anbu: check on the places where your people are."""
from __future__ import annotations

import argparse
import json
import locale
import os
import sys
import time
import webbrowser
from datetime import datetime, timezone

from anbu import __version__, notify, places
from anbu.check import Checker
from anbu.model import WATCH
from anbu.store import Store
from anbu.text import SOURCE, STATE, advice
from anbu.view import payload

MARK = {"act": "!!", "watch": "! ", "clear": "o ", "unknown": "? "}
EXIT = {"clear": 0, "unknown": 5, "watch": 10, "act": 20}  # for scripts; the worst place wins


def default_lang() -> str:
    chosen = os.environ.get("ANBU_LANG", "")
    if chosen in ("ko", "en"):
        return chosen
    try:
        return "ko" if "ko" in (locale.getlocale()[0] or "").lower() else "en"
    except ValueError:
        return "en"


def show(reports, lang: str) -> None:
    for r in reports:
        print(f"{MARK[r.state]} {r.place.who} ({r.place.name}): {STATE[r.state][lang]}")
        for h in r.hazards:
            print(f"     - {h.title[lang]}: {h.detail[lang]}")
            if h.level >= WATCH:
                print(f"       {h.instruction or advice(h.kind)[lang]}")
        for s in r.sources:
            if s.status == "failed":
                print(f"     ? {SOURCE[s.id][lang]}: {'확인하지 못함' if lang == 'ko' else 'could not check'} ({s.error})")
            elif s.status == "unsupported":
                print(f"     ? {SOURCE[s.id][lang]}: "
                      f"{'이 나라는 아직 지원하지 않음. 현지 기관을 직접 확인하세요' if lang == 'ko' else 'not supported in this country yet. Check with the local authority'}")


def cmd_add(a, store) -> int:
    found = places.search(a.query, a.lang)
    if not found:
        print("찾지 못했습니다. 해외 도시는 영어 이름으로도 찾아보세요." if a.lang == "ko" else "Nothing found.")
        return 1
    if len(found) > 1 and not a.pick:
        print("여러 곳이 있습니다. --pick 번호로 골라 주세요." if a.lang == "ko" else "Several places match. Choose one with --pick N.")
        for i, f in enumerate(found, 1):
            print(f"  {i}. {f['name']} ({f['where']})")
        return 1
    if a.pick and not 1 <= a.pick <= len(found):
        print(f"1-{len(found)}")
        return 1
    p = store.add(a.who, found[(a.pick or 1) - 1])
    print(f"+ {p.who} ({p.name}, {found[(a.pick or 1) - 1]['where']})")
    return 0


def cmd_list(a, store) -> int:
    for p in store.places():
        print(f"{p.id}  {p.who} ({p.name}, {p.admin1 or p.country})")
    return 0


def cmd_remove(a, store) -> int:
    ok = store.remove(a.id)
    print("-" if ok else "?", a.id)
    return 0 if ok else 1


def cmd_check(a, store) -> int:
    where = store.places()
    if not where:
        print('먼저 장소를 추가하세요: anbu add "엄마" "강릉"' if a.lang == "ko" else 'Add a place first: anbu add "Mum" "Buffalo"')
        return 1
    reports = Checker().check(where)
    if a.json:
        print(json.dumps(payload(reports, a.lang, datetime.now(timezone.utc)), ensure_ascii=False, indent=2))
    else:
        show(reports, a.lang)
    return max(EXIT[r.state] for r in reports)


def watch_once(store, checker, lang: str, deliver) -> int:
    """One round. State moves on only once its messages were delivered."""
    now = datetime.now(timezone.utc)
    memory = store.read("watch.json")
    sent = 0
    reports = checker.check(store.places())
    for r in reports:
        messages, after = notify.changes(memory.get(r.place.id, {}), r, now, lang)
        try:
            for m in messages:
                deliver(m)
                sent += 1
        except Exception as e:
            print(f"{now:%H:%M} send failed, will retry: {type(e).__name__}", file=sys.stderr)
            continue
        memory[r.place.id] = after
    ids = {r.place.id for r in reports}
    store.write("watch.json", {k: v for k, v in memory.items() if k in ids})
    return sent


def cmd_watch(a, store) -> int:
    checker, every = Checker(), max(5, a.every)
    ntfy = store.read("notify.json")

    def deliver(m):
        print(f"\n{m['title']}\n{m['message']}", flush=True)
        if ntfy.get("topic"):
            notify.send(m, ntfy["topic"], ntfy["server"])

    print((f"{every}분마다 확인합니다. " + ("휴대폰 알림: 켜짐" if ntfy.get("topic") else "휴대폰 알림: 꺼짐 (anbu notify on)")) if a.lang == "ko" else
          (f"Checking every {every} minutes. " + ("Phone alerts: on" if ntfy.get("topic") else "Phone alerts: off (anbu notify on)")), flush=True)
    try:
        while True:
            watch_once(store, checker, a.lang, deliver)
            if a.once:
                return 0
            time.sleep(every * 60)
    except KeyboardInterrupt:
        return 0


def cmd_notify(a, store) -> int:
    ko = a.lang == "ko"
    now = store.read("notify.json")
    if a.action == "on":
        now = {"server": a.server.rstrip("/"), "topic": now.get("topic") or notify.new_topic()}
        store.write("notify.json", now)
        print(f"1. 휴대폰에 ntfy 앱을 설치하세요 (https://ntfy.sh)\n2. 앱에서 이 주제를 구독하세요: {now['topic']}\n3. anbu notify test 로 확인하세요\n\n"
              "이 주제 이름을 아는 사람은 알림을 읽을 수 있습니다. 비밀번호처럼 다뤄 주세요." if ko else
              f"1. Install the ntfy app on your phone (https://ntfy.sh)\n2. Subscribe to this topic: {now['topic']}\n3. Run: anbu notify test\n\n"
              "Anyone who knows this topic can read the alerts. Treat it like a password.")
    elif a.action == "off":
        store.write("notify.json", {})
        print("휴대폰 알림을 껐습니다." if ko else "Phone alerts are off.")
    elif not now.get("topic"):
        print("먼저 anbu notify on 을 실행하세요." if ko else "Run anbu notify on first.")
        return 1
    else:
        notify.send({"title": "섭리의 눈" if ko else "Eye of Providence", "level": 0,
                     "message": "알림이 잘 도착했습니다." if ko else "Alerts are working."}, now["topic"], now["server"])
        print("보냈습니다. 휴대폰을 확인하세요." if ko else "Sent. Check your phone.")
    return 0


def cmd_serve(a, store) -> int:
    from anbu.server import make
    server = make(a.port, a.demo, store)
    url = f"http://127.0.0.1:{server.server_address[1]}"
    print(url, flush=True)
    if a.open:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        os._exit(0)  # do not wait for sources that are still loading
    return 0


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    p = argparse.ArgumentParser(prog="anbu", description=__doc__)
    p.add_argument("--version", action="version", version=__version__)
    p.add_argument("--lang", choices=("ko", "en"), default=default_lang())
    sub = p.add_subparsers(dest="command", required=True)
    add = sub.add_parser("add", help="add someone's place")
    add.add_argument("who")
    add.add_argument("query", help="city, district or township")
    add.add_argument("--pick", type=int)
    sub.add_parser("list", help="list your places")
    sub.add_parser("remove", help="remove a place").add_argument("id")
    sub.add_parser("check", help="check every place once").add_argument("--json", action="store_true")
    watch = sub.add_parser("watch", help="keep checking and send alerts")
    watch.add_argument("--every", type=int, default=10, metavar="MINUTES")
    watch.add_argument("--once", action="store_true", help="one round, for cron or Task Scheduler")
    ntfy = sub.add_parser("notify", help="phone alerts through ntfy")
    ntfy.add_argument("action", choices=("on", "test", "off"))
    ntfy.add_argument("--server", default="https://ntfy.sh")
    serve = sub.add_parser("serve", help="open the page")
    serve.add_argument("--port", type=int, default=8425)
    serve.add_argument("--demo", action="store_true", help="made-up data that shows every state")
    serve.add_argument("--open", action="store_true", help="open the browser")
    a = p.parse_args(argv)
    return globals()[f"cmd_{a.command}"](a, Store())


if __name__ == "__main__":
    raise SystemExit(main())
