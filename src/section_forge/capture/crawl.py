"""Crawl Framer marketplace lists → template preview sites → sections (shallow capture).

Lists (www.framer.com, Dec 2026): trending = /marketplace/templates/, best = /explore/best/, recent = /explore/recent/,
category = /marketplace/templates/categories/<slug>/. robots.txt disallows ?sort= URLs, so we only use these paths.
"""

from __future__ import annotations

import json
import os
import re
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urljoin, urlparse

from playwright.sync_api import Page, sync_playwright

from section_forge import __version__
from section_forge.capture.robots import USER_AGENT_TOKEN, RobotsDisallowed, check_allowed
from section_forge.capture.segment import shallow_capture
from section_forge.image_audit.rendered import scroll_through

FRAMER_BASE = "https://www.framer.com"
LISTS = {
    "trending": "/marketplace/templates/",
    "best": "/marketplace/templates/explore/best/",
    "recent": "/marketplace/templates/explore/recent/",
}
LIST_ALIASES = {"top-rated": "best", "top": "best", "featured": "trending", "popular": "trending"}
CATEGORIES = ["portfolio", "software", "agency", "ecommerce", "professional-services", "health", "publishing",
              "real-estate", "hospitality", "events"]
TEMPLATE_HREF = re.compile(r"^/marketplace/templates/(?!categories/|explore/)([a-z0-9-]+)/$")
PREVIEW_HOST = re.compile(r"\.framer\.(website|app|ai|media)$")


class RateLimiter:
    def __init__(self, min_interval_s: float):
        self.min = min_interval_s
        self.last: dict[str, float] = {}

    def wait(self, url: str) -> None:
        host = urlparse(url).netloc
        gap = time.monotonic() - self.last.get(host, -1e9)
        if gap < self.min:
            time.sleep(self.min - gap)
        self.last[host] = time.monotonic()


@dataclass
class CrawlOptions:
    lists: tuple[str, ...] = ("trending", "best")
    category: str | None = None
    max_templates: int = 5
    width: int = 1440
    height: int = 900
    rate_limit_s: float = 3.0
    base_url: str = FRAMER_BASE
    respect_robots: bool = True
    skip: set[str] = field(default_factory=set)  # template slugs already in the library


def long_paths_enabled() -> bool:
    if os.name != "nt":
        return True
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Control\FileSystem") as k:
            return bool(winreg.QueryValueEx(k, "LongPathsEnabled")[0])
    except OSError:
        return False


def warn_long_paths(run_dir: Path, log=print, room: int = 75) -> bool:
    """Windows without long-path support can't write files past 260 characters: screenshots silently go missing."""
    if len(str(run_dir.resolve())) + room <= 259 or long_paths_enabled():
        return False
    log(f"warning: {run_dir.resolve()} is {len(str(run_dir.resolve()))} characters and Windows long paths are off; "
        "section screenshots may fail to save. Set SF_DATA to a short folder (e.g. C:\\sf-data) or enable long paths.")
    return True


def list_url(name: str, category: str | None, base: str) -> str:
    name = LIST_ALIASES.get(name, name)
    if category:
        # Category pages have one order; the list name is recorded but the URL is the category's.
        return urljoin(base, f"/marketplace/templates/categories/{category}/")
    if name not in LISTS:
        raise ValueError(f"Unknown list {name!r}. Use one of {sorted(LISTS)} (aliases: {sorted(LIST_ALIASES)})")
    return urljoin(base, LISTS[name])


def template_links(page: Page) -> list[str]:
    hrefs = page.evaluate("[...document.querySelectorAll('a[href]')].map(a => a.getAttribute('href'))")
    out = []
    for h in hrefs:
        path = urlparse(h).path if h.startswith("http") else h
        if TEMPLATE_HREF.match(path) and path not in out:
            out.append(path)
    return out


def preview_link(page: Page) -> str | None:
    links = page.evaluate("""[...document.querySelectorAll('a[href]')].map(a => ({ href: a.href,
                              text: (a.innerText || a.getAttribute('aria-label') || '').trim() }))""")
    for l in links:
        if re.search(r"\bpreview\b", l["text"], re.I):
            return l["href"]
    for l in links:
        if PREVIEW_HOST.search(urlparse(l["href"]).netloc or ""):
            return l["href"]
    return None


def template_meta(page: Page) -> dict:
    return page.evaluate("""() => {
        const t = s => (document.querySelector(s)?.textContent || '').trim();
        const body = document.body.innerText;
        const price = body.match(/(Free|\\$\\s?\\d+(?:\\.\\d+)?)/);
        const creator = [...document.querySelectorAll('a[href*="/creators/"], a[href*="/@"]')].map(a => a.textContent.trim()).find(Boolean);
        return { title: document.title, name: t('h1'), price: price ? price[1] : null, creator: creator || null };
    }""")


def crawl(out_dir: str | Path = "data/crawls", options: CrawlOptions | None = None, log=print) -> dict:
    o = options or CrawlOptions()
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    run_dir = Path(out_dir) / f"{stamp}-{'-'.join(o.lists)}{'-' + o.category if o.category else ''}"
    run_dir.mkdir(parents=True, exist_ok=True)
    warn_long_paths(run_dir, log)
    limiter = RateLimiter(o.rate_limit_s)
    index = {"meta": {"started_at": stamp, "tool": f"section-forge {__version__}", "lists": list(o.lists),
                      "category": o.category, "max_templates": o.max_templates, "viewport": [o.width, o.height]},
             "templates": [], "skipped": []}

    def allowed(url: str) -> bool:
        if not o.respect_robots:
            return True
        try:
            check_allowed(url)
            return True
        except RobotsDisallowed as e:
            index["skipped"].append({"url": url, "reason": str(e)})
            log(f"  skip (robots): {url}")
            return False

    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        probe = browser.new_page()
        ua = probe.evaluate("navigator.userAgent").replace("HeadlessChrome", "Chrome") + f" {USER_AGENT_TOKEN}/{__version__}"
        probe.close()
        ctx = browser.new_context(viewport={"width": o.width, "height": o.height}, device_scale_factor=1, user_agent=ua)
        page = ctx.new_page()
        page.set_default_timeout(45_000)

        # 1. Collect template pages from the lists, in list order, de-duplicated.
        slugs: list[tuple[str, str]] = []
        ranks: dict[str, dict[str, int]] = {}  # slug → {list name: 1-based rank}
        for name in o.lists:
            url = list_url(name, o.category, o.base_url)
            if not allowed(url):
                continue
            limiter.wait(url)
            log(f"list {name}: {url}")
            page.goto(url, wait_until="domcontentloaded")
            page.wait_for_timeout(1500)
            for rank, path in enumerate(template_links(page), 1):
                slug = TEMPLATE_HREF.match(path)[1]
                ranks.setdefault(slug, {})[LIST_ALIASES.get(name, name) if not o.category else f"category:{o.category}"] = rank
                if slug in o.skip:
                    if not any(s.get("slug") == slug for s in index["skipped"]):
                        index["skipped"].append({"slug": slug, "reason": "already in library"})
                elif slug not in {s for s, _ in slugs}:
                    slugs.append((slug, name))
            if o.category:
                break  # category URL is the same for every list name

        # 2. Each template: meta + preview link → segment the preview's home page.
        for slug, from_list in slugs[: o.max_templates]:
            t_url = urljoin(o.base_url, f"/marketplace/templates/{slug}/")
            entry = {"slug": slug, "list": from_list, "ranks": ranks.get(slug, {}), "category": o.category, "template_url": t_url}
            index["templates"].append(entry)
            if not allowed(t_url):
                entry["error"] = "robots"
                continue
            try:
                limiter.wait(t_url)
                log(f"template {slug}")
                page.goto(t_url, wait_until="domcontentloaded")
                page.wait_for_timeout(1200)
                entry.update(template_meta(page))
                preview = preview_link(page)
                entry["preview_url"] = preview
                if not preview:
                    entry["error"] = "no preview link"
                    continue
                if not allowed(preview):
                    entry["error"] = "robots"
                    continue
                limiter.wait(preview)
                page.goto(preview, wait_until="networkidle")
                scroll_through(page)
                segs = shallow_capture(page, run_dir / slug)
                entry["sections"] = [{k: s.get(k) for k in ("index", "archetype", "archetype_by", "name", "selector", "screenshot")} | {"height": round(s["box"]["h"])} for s in segs]
                log(f"  {len(segs)} sections: {', '.join(s['archetype'] for s in segs)}")
            except Exception as e:  # noqa: BLE001 — one bad template shouldn't end the crawl
                entry["error"] = f"{type(e).__name__}: {str(e)[:200]}"
                log(f"  error: {entry['error']}")
        browser.close()

    index["meta"]["finished_at"] = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    (run_dir / "index.json").write_text(json.dumps(index, indent=1, ensure_ascii=False), encoding="utf-8")
    index["dir"] = str(run_dir)
    return index
