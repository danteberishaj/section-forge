"""Where candidate palettes come from.

1. Design Seeds (design-seeds.com): a designer's curated palettes, tagged by colour family and season. Read through
   the blog's public JSON feed; robots.txt allows it. Only the hex values, title, tags and post URL are kept: the
   photos are processed in a temporary folder and deleted.
2. The Section Library: each crawled template's colours, from its section screenshots (what shipping sites use now).
3. Images the user supplies: palette pins they saved from Pinterest, screenshots, mood-board exports. Pinterest,
   Dribbble, Behance, Coolors, Color Hunt and Reddit disallow automated access in robots.txt, so the agent never
   fetches them; the user saves what they like and passes the files.

Every palette is a dict: {id, source, title, url, tags, colors[hex], method}.
"""

from __future__ import annotations

import hashlib
import json
import re
import tempfile
import time
import urllib.parse
import urllib.request
from collections import defaultdict
from pathlib import Path
from typing import Callable, Iterable

from section_forge.capture.robots import USER_AGENT_TOKEN, RobotsDisallowed, check_allowed
from section_forge.library.db import Library, data_dir

from .color import hue_distance, to_oklch
from .extract import dominant, palette_from_image
from .tone import ToneProfile

SEEDS = "https://www.design-seeds.com"
UA = {"User-Agent": f"{USER_AGENT_TOKEN}/0.1 (+palette research; respects robots.txt)"}
Fetch = Callable[[str], bytes]

# Design Seeds colour-family labels by OKLCH hue (degrees).
HUE_LABELS = [(20, "pinks"), (40, "reds"), (75, "oranges"), (100, "yellows"), (160, "greens"), (215, "teals"),
              (275, "blues"), (330, "violets"), (360, "pinks")]


def _pid(*parts: str) -> str:
    return hashlib.sha1("|".join(parts).encode()).hexdigest()[:12]


def hue_label(hex_colour: str) -> str:
    L, C, H = to_oklch(hex_colour)
    if C < 0.04:
        return "neutrals"
    if 40 <= H < 110 and L < 0.55:
        return "browns"
    return next(lbl for edge, lbl in HUE_LABELS if H < edge)


def seed_labels(profile: ToneProfile) -> list[str]:
    """Which Design Seeds tags to read for this tone: the direction's and anchors' families first, then the mood's."""
    out: list[str] = list(dict.fromkeys(profile.families))
    for c in profile.anchors:
        lbl = hue_label(c)
        if lbl not in out:
            out.append(lbl)
    mood = []
    if profile.chroma == "muted":
        mood += ["neutrals", "slow living", "mineral"]
    if profile.warmth >= 0.7:
        mood += ["autumn", "browns", "oranges"]
    elif profile.warmth <= 0.3:
        mood += ["winter", "blues", "teals"]
    if profile.chroma == "vivid":
        mood += ["gemtones", "summer"]
    if profile.surface == "dark":
        mood += ["mineral"]
    for m in mood + ["neutrals"]:
        if m not in out:
            out.append(m)
    return out[:5]


class Polite:
    """robots.txt check on every URL, one request per host every `gap` seconds."""

    def __init__(self, gap: float = 2.0, opener: Fetch | None = None):
        self.gap, self.last, self.opener = gap, {}, opener

    def __call__(self, url: str) -> bytes:
        check_allowed(url)
        host = urllib.parse.urlparse(url).netloc
        wait = self.gap - (time.monotonic() - self.last.get(host, -1e9))
        if wait > 0:
            time.sleep(wait)
        self.last[host] = time.monotonic()
        if self.opener:
            return self.opener(url)
        with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
            return r.read()


def cache_path() -> Path:
    return data_dir() / "palettes" / "index.json"


def load_cache() -> dict[str, dict]:
    p = cache_path()
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}


def save_cache(cache: dict[str, dict]) -> None:
    p = cache_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(cache, indent=1), encoding="utf-8")


def design_seeds(labels: Iterable[str], per_label: int = 20, fetch: Fetch | None = None,
                 log: Callable[[str], None] = lambda m: None) -> list[dict]:
    """Palettes for the given tags. Cached: a palette already in the cache is never downloaded again."""
    fetch = fetch or Polite()
    cache = load_cache()
    out: list[dict] = []
    for label in labels:
        feed = f"{SEEDS}/feeds/posts/default/-/{urllib.parse.quote(label)}?alt=json&max-results={per_label}"
        try:
            entries = json.loads(fetch(feed)).get("feed", {}).get("entry", [])
        except RobotsDisallowed as e:
            log(f"skip {label}: {e}")
            continue
        except Exception as e:  # noqa: BLE001 — one bad feed shouldn't end the research
            log(f"feed {label} failed: {e}")
            continue
        new = 0
        for e in entries:
            url = next((l["href"] for l in e.get("link", []) if l.get("rel") == "alternate"), "")
            pid = "ds-" + _pid(url or e["id"]["$t"])
            if pid in cache:
                out.append(cache[pid])
                continue
            imgs = re.findall(r'src="([^"]+)"', e.get("content", {}).get("$t", ""))
            if not imgs:
                continue
            try:
                data = fetch(imgs[0])
            except Exception as ex:  # noqa: BLE001
                log(f"image for {url} failed: {ex}")
                continue
            with tempfile.TemporaryDirectory() as td:
                p = Path(td) / "seed.img"
                p.write_bytes(data)
                pal = palette_from_image(p)
            if pal["method"] != "strip":   # not the usual chip layout: don't guess
                continue
            cache[pid] = {"id": pid, "source": "design-seeds", "title": e.get("title", {}).get("$t", ""), "url": url,
                          "tags": sorted({c["term"] for c in e.get("category", [])}), "colors": pal["colors"],
                          "method": pal["method"]}
            out.append(cache[pid])
            new += 1
        log(f"design-seeds/{label}: {len(entries)} posts, {new} new")
        save_cache(cache)
    return list({p["id"]: p for p in out}.values())


def from_library(lib: Library, k: int = 6) -> list[dict]:
    """One palette per crawled template: the dominant colours across its section screenshots, by area."""
    rows = lib.db.execute(
        "SELECT s.screenshot, s.width, s.height, s.tags, ss.template, ss.url FROM section s "
        "JOIN source_site ss ON ss.id = s.source_site_id WHERE s.screenshot IS NOT NULL").fetchall()
    by: dict[str, list] = defaultdict(list)
    for r in rows:
        if "needs-recapture" in json.loads(r["tags"] or "[]"):
            continue
        by[(r["template"] or r["url"])].append(r)
    out = []
    from PIL import Image
    for template, rs in by.items():
        weights: dict[str, float] = defaultdict(float)
        for r in rs:
            path = lib.abs(r["screenshot"])
            if not path or not Path(path).exists():
                continue
            area = (r["width"] or 1440) * (r["height"] or 800)
            for hex_c, share in dominant(Image.open(path), k=5):
                weights[hex_c] += share * area
        if not weights:
            continue
        cols = _dedupe(sorted(weights, key=lambda c: -weights[c]), 0.05)[:k]
        cols.sort(key=lambda c: -to_oklch(c)[0])
        out.append({"id": "lib-" + _pid(template), "source": "library", "title": template, "url": rs[0]["url"],
                    "tags": [], "colors": cols, "method": "dominant"})
    return out


def from_images(paths: Iterable[str | Path]) -> list[dict]:
    """The user's own images: saved Pinterest pins, screenshots, mood boards."""
    out = []
    for p in paths:
        p = Path(p)
        pal = palette_from_image(p)
        out.append({"id": "img-" + _pid(str(p.resolve())), "source": "user", "title": p.stem, "url": str(p),
                    "tags": [], "colors": pal["colors"], "method": pal["method"]})
    return out


def _dedupe(colours: list[str], min_dist: float) -> list[str]:
    """Drop colours perceptually close to one already kept (OKLCH distance)."""
    kept: list[str] = []
    for c in colours:
        L, C, H = to_oklch(c)
        if all(abs(L - L2) + abs(C - C2) + (hue_distance(H, H2) / 360) * min(C, C2) * 4 > min_dist
               for L2, C2, H2 in (to_oklch(k) for k in kept)):
            kept.append(c)
    return kept
