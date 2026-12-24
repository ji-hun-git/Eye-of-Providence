"""One polite HTTP getter. It says who it is and never pretends to be a browser."""
from __future__ import annotations

import gzip
import urllib.request

from anbu import __version__

USER_AGENT = f"anbu/{__version__} (personal hazard check)"
TIMEOUT = 25


def get(url: str, accept: str = "*/*", encoding: str = "utf-8") -> str:
    req = urllib.request.Request(
        url, headers={"User-Agent": USER_AGENT, "Accept": accept, "Accept-Encoding": "gzip"})
    with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
        body = r.read()
        if r.headers.get("Content-Encoding") == "gzip":
            body = gzip.decompress(body)
    return body.decode(encoding, "replace")
