"""Split a page into sections and shallow-capture each (screenshot, outline, archetype guess)."""

from __future__ import annotations

import json
import re
from pathlib import Path

from playwright.sync_api import Page

from section_forge.capture.section import _js

ARCHETYPES = {
    "nav": ["nav", "navbar", "navigation", "menu", "header"],
    "hero": ["hero", "landing", "banner"],
    "logos": ["logo", "logos", "clients", "partners", "trusted", "brands", "marquee"],
    "features": ["feature", "features", "benefit", "benefits", "capabilities", "why"],
    "services": ["service", "services", "offer", "offering", "solutions"],
    "work": ["project", "projects", "work", "portfolio", "case", "cases", "showcase", "gallery", "photos", "reel"],
    "about": ["about", "intro", "story", "mission", "who"],
    "stats": ["stats", "numbers", "metrics", "counter", "results"],
    "process": ["process", "steps", "how", "workflow"],
    "testimonials": ["testimonial", "testimonials", "review", "reviews", "quote", "quotes", "feedback"],
    "pricing": ["pricing", "price", "plans", "plan", "packages"],
    "faq": ["faq", "faqs", "questions", "accordion"],
    "team": ["team", "people", "founders", "staff"],
    "blog": ["blog", "articles", "news", "insights", "posts", "journal", "latest", "updates"],
    "integrations": ["integration", "integrations", "apps", "connect"],
    "comparison": ["comparison", "compare", "versus", "vs"],
    "contact": ["contact", "form", "booking", "book"],
    "cta": ["cta", "call", "signup", "get-started", "start", "subscribe", "newsletter", "join"],
    "footer": ["footer"],
}


def _tokens(*texts: str | None) -> set[str]:
    words = set()
    for t in texts:
        if t:
            words |= set(re.findall(r"[a-z]+", t.lower()))
    return words


def guess_archetype(seg: dict, position: int, count: int) -> tuple[str, str]:
    """Return (archetype, how) from name/heading keywords, then structure."""
    o = seg["outline"]
    name_words = _tokens(seg.get("name"), seg.get("role"), seg["tag"])
    for arch, keys in ARCHETYPES.items():
        if name_words & set(keys):
            return arch, "name"
    if seg["tag"] == "footer" or seg.get("role") == "contentinfo" or (position == count - 1 and o["links"] >= 6):
        return "footer", "structure"
    if seg["fixed"] or seg["tag"] in ("nav", "header") and seg["box"]["h"] < 160:
        return "nav", "structure"
    head_words = _tokens(o.get("heading"))
    for arch, keys in ARCHETYPES.items():
        if arch not in ("nav", "footer", "hero") and head_words & set(keys):
            return arch, "heading"
    if o["has_price"] and o["headings"]:
        return "pricing", "structure"
    if o["has_details"]:
        return "faq", "structure"
    if o["h1"] or (position <= 1 and o["words"] < 120):
        return "hero", "structure"
    if o["has_quote"]:
        return "testimonials", "structure"
    if o["inputs"] >= 2:
        return "contact", "structure"
    if o["images"] >= 6 and o["words"] < 40:
        return "logos", "structure"
    if o["words"] < 60 and o["buttons"] + o["links"] >= 1 and seg["box"]["h"] < 600:
        return "cta", "structure"
    return "unknown", "none"


def segment_page(page: Page) -> tuple[list[dict], dict]:
    res = page.evaluate(_js("segment.js"))
    meta = res.pop()["meta"]
    for i, seg in enumerate(res):
        seg["archetype"], seg["archetype_by"] = guess_archetype(seg, i, len(res))
    return res, meta


def shallow_capture(page: Page, out_dir: Path, max_height: int = 4000) -> list[dict]:
    """Segment the current page and screenshot each section into out_dir. Page must already be scrolled through."""
    out_dir.mkdir(parents=True, exist_ok=True)
    for old in out_dir.glob("section-*.png"):
        old.unlink()
    segs, meta = segment_page(page)
    # Hide floating widgets (template badges, chat bubbles, cookie bars) so they don't sit on every screenshot.
    page.evaluate("""() => { const vw = document.documentElement.clientWidth;
        for (const el of document.querySelectorAll('body *')) {
            const cs = getComputedStyle(el);
            if (cs.position !== 'fixed') continue;
            const r = el.getBoundingClientRect();
            if (r.top > 10 || r.width < vw * 0.5 || /badge/i.test(el.id + ' ' + el.className)) el.style.setProperty('visibility', 'hidden', 'important');
        } }""")
    page.evaluate("window.scrollTo(0, 0)")
    page.wait_for_timeout(300)
    for seg in segs:
        shot = out_dir / f"section-{seg['index']:02d}-{seg['archetype']}.png"
        b = seg["box"]
        try:
            if seg["fixed"]:
                # Navs often hide on scroll: show the top of the page and shoot the bar where it is now.
                page.evaluate("window.scrollTo(0, 0)")
                page.wait_for_timeout(700)
                try:
                    page.locator(seg["selector"]).first.screenshot(path=str(shot), animations="disabled", timeout=5000)
                except Exception:  # noqa: BLE001
                    page.screenshot(path=str(shot), clip={"x": 0, "y": 0, "width": b["w"], "height": max(1, b["h"])}, animations="disabled")
            else:
                page.screenshot(path=str(shot), full_page=True, animations="disabled",
                                clip={"x": b["x"], "y": b["y"], "width": b["w"], "height": min(b["h"], max_height)})
            seg["screenshot"] = shot.name
        except Exception as e:  # noqa: BLE001 — a failed screenshot shouldn't stop the crawl
            seg["screenshot_error"] = str(e)[:200]
    (out_dir / "sections.json").write_text(json.dumps({"page": meta, "sections": segs}, indent=1, ensure_ascii=False), encoding="utf-8")
    return segs
