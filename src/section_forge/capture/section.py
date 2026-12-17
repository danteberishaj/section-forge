"""Deep capture of one website section: layout, styles, tokens, a11y, interactions and motion at several breakpoints.

Output: <out>/<capture_id>/capture.json and screenshots/. Format described in README.md.
"""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from importlib import resources
from pathlib import Path
from urllib.parse import urlparse

from playwright.sync_api import Page, sync_playwright

from section_forge import __version__
from section_forge.capture import analysis
from section_forge.capture.robots import USER_AGENT_TOKEN, check_allowed

DEFAULT_BREAKPOINTS = (1440, 1024, 768, 390)
VIEWPORT_HEIGHT = {1440: 900, 1024: 768, 768: 1024, 390: 844, 320: 640, 1920: 1080}


def _js(name: str) -> str:
    return resources.files("section_forge.capture").joinpath("js", name).read_text(encoding="utf-8")


@dataclass
class CaptureOptions:
    breakpoints: tuple[int, ...] = DEFAULT_BREAKPOINTS
    dpr: float = 2
    states: bool = True
    motion: bool = True
    a11y: bool = True
    stress: bool = True
    respect_robots: bool = True
    timeout_ms: int = 60_000
    entrance_ms: int = 2000
    sample_interval_ms: int = 40
    scroll_steps: int = 11
    wireframe: bool = True


@dataclass
class CaptureResult:
    id: str
    dir: Path
    data: dict = field(repr=False)

    @property
    def summary(self) -> dict:
        d = self.data
        return {
            "id": self.id,
            "breakpoints": list(d["breakpoints"]),
            "elements": {bp: len(analysis.ids_in(v["tree"])) for bp, v in d["breakpoints"].items()},
            "hover_deltas": len(d.get("states", {}).get("hover", {})),
            "focus_stops": len(d.get("a11y", {}).get("focus_order", [])),
            "entrance_effects": len(d.get("motion", {}).get("entrance", [])),
            "scroll_effects": len(d.get("motion", {}).get("scroll", [])),
            "animations": len(d.get("motion", {}).get("animations", [])),
            "axe_violations": [v["id"] for v in d.get("a11y", {}).get("axe", {}).get("violations", [])],
            "overflow_320": d.get("stress", {}).get("320", {}).get("overflow"),
        }


def capture_id(url: str, selector: str) -> str:
    p = urlparse(url)
    slug = re.sub(r"[^a-z0-9]+", "-", f"{p.hostname or 'local'}{p.path}".lower()).strip("-")[:60]
    return f"{slug}-{hashlib.sha1(f'{url}|{selector}'.encode()).hexdigest()[:8]}"


_VISIBLE_MATCHES = """sel => { try { return [...document.querySelectorAll(sel)].filter(e => {
    const r = e.getBoundingClientRect(), cs = getComputedStyle(e);
    return r.width > 0 && r.height > 0 && cs.display !== 'none' && cs.visibility !== 'hidden'; }).length; } catch (e) { return -1; } }"""


def resolve_selector(page: Page, selector: str) -> str:
    """The selector for this viewport. Builders such as Framer render a separate layout variant per breakpoint, so a
    path recorded at one width (`#main > div:nth-of-type(3) > main > section:nth-of-type(3)`) can miss or point at a
    hidden variant at another. Then the most specific tail of the same path, under the same root, that matches exactly
    one visible element stands for it (`#main main > section:nth-of-type(3)`); if none does, the original is kept."""
    if page.evaluate(_VISIBLE_MATCHES, selector) == 1:
        return selector
    parts = [x.strip() for x in selector.split(">")]
    root = parts[0] if parts[0].startswith("#") else ""
    for i in range(1, len(parts)):
        tail = " > ".join(parts[i:])
        cand = f"{root} {tail}".strip()
        if page.evaluate(_VISIBLE_MATCHES, cand) == 1:
            return cand
    return selector


def _scroll_section_into_view(page: Page, selector: str, at: float = 0.1) -> None:
    page.evaluate(
        """([sel, at]) => { const r = document.querySelector(sel).getBoundingClientRect();
             window.scrollTo({ top: scrollY + r.top - innerHeight * at, behavior: 'instant' }); }""",
        [selector, at],
    )


def _settle(page: Page, ms: int = 400) -> None:
    page.evaluate("document.fonts.ready.then(() => true)")
    page.wait_for_timeout(ms)


def _wait_stable(page: Page, selector: str, timeout_ms: int = 5000, interval_ms: int = 150) -> bool:
    """Wait until no element box in the section moves between two samples (appear effects replay after a resize)."""
    js = """sel => { const r = document.querySelector(sel); if (!r) return '';
        return [r, ...r.querySelectorAll('*')].map(e => { const b = e.getBoundingClientRect();
            return [b.x, b.y, b.width, b.height, getComputedStyle(e).opacity].map(v => Math.round(v * 4)).join(','); }).join(';'); }"""
    last, steady, waited = None, 0, 0
    while waited < timeout_ms:
        cur = page.evaluate(js, selector)
        steady = steady + 1 if cur == last else 0
        if steady >= 2:
            return True
        last = cur
        page.wait_for_timeout(interval_ms)
        waited += interval_ms
    return False


def _freeze(page: Page) -> bool:
    """Stop the page at one frame: timers and rAF (Playwright clock) and CSS/WAAPI animations. Extraction and both
    screenshots then see the same state, even on sections that animate forever (tickers, chat loops, carousels)."""
    clock_ok = True
    try:
        # Playwright (Python) reads a number as *seconds*; Date.now() is ms.
        page.clock.pause_at((page.evaluate("Date.now()") + 1) / 1000)
    except Exception:  # clock not installed or page refuses: animations are still paused below
        clock_ok = False
    page.evaluate("""() => { window.__sfPaused = document.getAnimations().filter(a => a.playState === 'running');
                             window.__sfPaused.forEach(a => a.pause()); }""")
    return clock_ok


def _unfreeze(page: Page, clock_ok: bool) -> None:
    page.evaluate("() => { (window.__sfPaused || []).forEach(a => a.play()); window.__sfPaused = []; }")
    if clock_ok:
        page.clock.resume()


def capture_section(url: str, selector: str, out_dir: str | Path = "data/captures", options: CaptureOptions | None = None) -> CaptureResult:
    o = options or CaptureOptions()
    if o.respect_robots:
        check_allowed(url)

    cid = capture_id(url, selector)
    base = Path(out_dir) / cid
    shots = base / "screenshots"
    shots.mkdir(parents=True, exist_ok=True)
    helpers = _js("helpers.js")
    extract = _js("extract.js")
    first_bp = o.breakpoints[0]

    data: dict = {
        "meta": {"id": cid, "url": url, "selector": selector, "captured_at": datetime.now(timezone.utc).isoformat(),
                 "tool": f"section-forge {__version__}", "dpr": o.dpr},
        "breakpoints": {},
    }

    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        probe = browser.new_page()
        ua = probe.evaluate("navigator.userAgent") + f" {USER_AGENT_TOKEN}/{__version__}"
        probe.close()
        ctx = browser.new_context(viewport={"width": first_bp, "height": VIEWPORT_HEIGHT.get(first_bp, 900)},
                                  device_scale_factor=o.dpr, user_agent=ua, reduced_motion="no-preference")
        ctx.add_init_script(helpers)
        page = ctx.new_page()
        page.set_default_timeout(o.timeout_ms)
        try:
            page.clock.install()  # time still flows; lets _freeze stop timers and rAF later
        except Exception:
            pass
        page.goto(url, wait_until="networkidle")
        if page.locator(selector).count() == 0:
            browser.close()
            raise ValueError(f"Selector {selector!r} matched nothing on {url}")
        page.evaluate("sel => window.__sf.assignIds(sel)", selector)
        data["meta"]["content_hash"] = hashlib.sha256(page.evaluate("sel => window.__sf.contentHash(sel)", selector).encode()).hexdigest()
        data["meta"]["title"] = page.title()

        # ---- motion: entrance + scroll-linked + WAAPI/CSS animations (first breakpoint) ----
        if o.motion:
            in_first_view = page.evaluate("sel => document.querySelector(sel).getBoundingClientRect().top < innerHeight", selector)
            if in_first_view:
                trigger = "load"
                page.reload(wait_until="commit")
                frames = page.evaluate("([s, d, i]) => window.__sf.sampleFromLoad(s, d, i)", [selector, o.entrance_ms, o.sample_interval_ms])
                page.wait_for_load_state("networkidle")
                page.evaluate("sel => window.__sf.assignIds(sel)", selector)
            else:
                trigger = "in-view"
                g = page.evaluate("""sel => { const r = document.querySelector(sel).getBoundingClientRect();
                                      return { top: r.top + scrollY, height: r.height, vh: innerHeight }; }""", selector)
                from_y = max(0, g["top"] - g["vh"])
                to_y = g["top"] + max(0, g["height"] - g["vh"] * 0.9)  # until the section's bottom is in view
                scroll_ms = 1200
                frames = page.evaluate("([s, a, b, sm, tm, i]) => window.__sf.sampleWhileScrolling(s, a, b, sm, tm, i)",
                                       [selector, from_y, to_y, scroll_ms, scroll_ms + o.entrance_ms, o.sample_interval_ms])
            animations = page.evaluate("sel => window.__sf.animations(sel)", selector)

            # Scroll-linked: sample motion props from section entering (top at viewport bottom) to leaving.
            geo = page.evaluate("""sel => { const r = document.querySelector(sel).getBoundingClientRect();
                                     return { top: r.top + scrollY, height: r.height, vh: innerHeight }; }""", selector)
            start, end = geo["top"] - geo["vh"], geo["top"] + geo["height"]
            samples = []
            for i in range(o.scroll_steps):
                prog = i / (o.scroll_steps - 1)
                page.evaluate("y => window.scrollTo({ top: y, behavior: 'instant' })", max(0, start + (end - start) * prog))
                page.wait_for_timeout(120)
                samples.append({"progress": round(prog, 3), "values": page.evaluate("sel => window.__sf.sample(sel, window.__sf.MOTION_PROPS)", selector)})
            again_a = page.evaluate("sel => window.__sf.sample(sel, window.__sf.MOTION_PROPS)", selector)
            page.wait_for_timeout(350)
            again_b = page.evaluate("sel => window.__sf.sample(sel, window.__sf.MOTION_PROPS)", selector)
            looping = analysis.time_driven_props(again_a, again_b)
            scroll_fx = analysis.summarise_scroll(samples, looping)
            # Entrance = changed once and settled: not scroll-linked, not a loop.
            exclude = looping | {(s["element"], s["property"]) for s in scroll_fx}
            entrance = [e for e in analysis.summarise_entrance(frames) if (e["element"], e["property"]) not in exclude]
            data["motion"] = {"trigger": trigger, "entrance": entrance, "scroll": scroll_fx, "animations": animations}

        # ---- layout + styles + screenshots per breakpoint ----
        base_selector = selector
        for bp in o.breakpoints:
            page.set_viewport_size({"width": bp, "height": VIEWPORT_HEIGHT.get(bp, 900)})
            _settle(page, 300)
            selector = resolve_selector(page, base_selector)   # per-breakpoint layout variants
            _scroll_section_into_view(page, selector)
            _settle(page, 600)
            # Element screenshots scroll their target into view first; do that scroll now, so scroll-linked styles
            # (word reveals, parallax) are the same when extracted as when screenshotted and wireframed.
            page.locator(selector).first.scroll_into_view_if_needed()
            _settle(page, 300)
            page.evaluate("sel => window.__sf.assignIds(sel)", selector)  # variants re-render on resize
            stable = _wait_stable(page, selector)
            clock_ok = _freeze(page)
            scroll_y = page.evaluate("scrollY")
            snap = page.evaluate(extract, {"selector": selector})
            snap["stable"] = stable
            snap["tokens"] = analysis.summarise_tokens(snap["tree"])
            if o.a11y:
                snap["aria_snapshot"] = page.locator(selector).first.aria_snapshot()
            shot = shots / f"{bp}.png"
            page.locator(selector).first.screenshot(path=str(shot), animations="allow")  # frozen: no reset to frame 0
            snap["screenshot"] = str(shot.relative_to(base)).replace("\\", "/")
            if o.wireframe:
                wire = _js("wireframe.js")
                page.evaluate(wire, {"selector": selector, "on": True, "bg": (snap.get("section") or {}).get("background")})
                wshot = shots / f"wire-{bp}.png"
                page.locator(selector).first.screenshot(path=str(wshot), animations="allow")
                page.evaluate(wire, {"selector": selector, "on": False})
                snap["wireframe"] = str(wshot.relative_to(base)).replace("\\", "/")
            snap["scroll"] = {"extract": scroll_y, "screenshots": page.evaluate("scrollY")}
            _unfreeze(page, clock_ok)
            snap["frozen"] = {"clock": clock_ok}
            if selector != base_selector:
                snap["selector"] = selector
            data["breakpoints"][str(bp)] = snap
        selector = base_selector

        # ---- interaction states (first breakpoint) ----
        page.set_viewport_size({"width": first_bp, "height": VIEWPORT_HEIGHT.get(first_bp, 900)})
        _settle(page, 300)
        page.evaluate("sel => window.__sf.assignIds(sel)", selector)
        if o.states:
            data["states"] = _capture_states(ctx, page, selector)

        # ---- accessibility (first breakpoint) ----
        if o.a11y:
            data["a11y"] = _capture_a11y(page, selector)

        # ---- stress widths ----
        if o.stress:
            data["stress"] = {}
            for w in (320, 1920):
                page.set_viewport_size({"width": w, "height": VIEWPORT_HEIGHT[w]})
                _settle(page, 300)
                sel_w = resolve_selector(page, base_selector)
                _scroll_section_into_view(page, sel_w)
                _settle(page, 400)
                ov = page.evaluate("""sel => { const d = document.documentElement, r = document.querySelector(sel);
                    return { document: d.scrollWidth > d.clientWidth + 1, section: r.scrollWidth > r.clientWidth + 1,
                             section_width: r.getBoundingClientRect().width }; }""", sel_w)
                entry = {"overflow": ov["document"] or ov["section"], **ov}
                if w == 320:
                    p = shots / "stress-320.png"
                    page.locator(sel_w).first.screenshot(path=str(p), animations="disabled")
                    entry["screenshot"] = "screenshots/stress-320.png"
                data["stress"][str(w)] = entry

        browser.close()

    (base / "capture.json").write_text(json.dumps(data, indent=1, ensure_ascii=False), encoding="utf-8")
    return CaptureResult(cid, base, data)


def _capture_states(ctx, page: Page, selector: str) -> dict:
    ids = page.evaluate("sel => window.__sf.interactive(sel)", selector)
    hover, hover_timing, active, transitions = {}, {}, {}, {}
    for el in ids:
        transitions[el] = page.evaluate("id => window.__sf.transitionOf(id)", el)
        pt = page.evaluate("id => window.__sf.center(id)", el)
        if pt is None:
            continue
        page.mouse.move(1, 1)
        page.wait_for_timeout(350)
        rest = page.evaluate("id => window.__sf.stateStyles(id)", el)
        page.mouse.move(pt["x"], pt["y"])
        # Measured timing works for CSS transitions and JS (Framer Motion) hovers alike.
        frames = page.evaluate("id => window.__sf.sampleState(id, 700, 16)", el)
        d = analysis.style_delta(rest, page.evaluate("id => window.__sf.stateStyles(id)", el))
        if d:
            hover[el] = d
            hover_timing[el] = analysis.settle_timing(frames)
    page.mouse.move(1, 1)
    page.wait_for_timeout(350)

    # :active via forced pseudo-state (CDP), since a real press would follow links.
    cdp = ctx.new_cdp_session(page)
    cdp.send("DOM.enable")
    cdp.send("CSS.enable")
    doc = cdp.send("DOM.getDocument", {"depth": 0})
    for el in ids:
        node = cdp.send("DOM.querySelector", {"nodeId": doc["root"]["nodeId"], "selector": f'[data-sf-id="{el}"]'})
        if not node.get("nodeId"):
            continue
        rest = page.evaluate("id => window.__sf.stateStyles(id)", el)
        cdp.send("CSS.forcePseudoState", {"nodeId": node["nodeId"], "forcedPseudoClasses": ["active"]})
        page.wait_for_timeout(250)
        d = analysis.style_delta(rest, page.evaluate("id => window.__sf.stateStyles(id)", el))
        cdp.send("CSS.forcePseudoState", {"nodeId": node["nodeId"], "forcedPseudoClasses": []})
        if d:
            active[el] = d
    cdp.detach()
    return {"candidates": ids, "transitions": transitions, "hover": hover, "hover_timing": hover_timing, "active": active}


def _capture_a11y(page: Page, selector: str) -> dict:
    from axe_playwright_python.sync_playwright import Axe

    # Hover capture can make a builder re-mount components (Framer variants), dropping their ids; ids are positional,
    # so re-assigning gives the same id to the same element and focus stops keep their element ids.
    page.evaluate("sel => window.__sf.assignIds(sel)", selector)
    # Keyboard walk: Tab from a probe placed just before the section until focus leaves it.
    page.evaluate("sel => window.__sf.focusProbe(sel)", selector)
    order, focused_styles = [], {}
    entered = False
    for _ in range(80):
        page.keyboard.press("Tab")
        page.wait_for_timeout(60)
        info = page.evaluate("sel => window.__sf.activeInfo(sel)", selector)
        if info["inside"]:
            entered = True
            order.append(info)
            if info["id"]:
                focused_styles[info["id"]] = page.evaluate("id => window.__sf.stateStyles(id, 0)", info["id"])
        elif entered or info.get("after"):
            break
    page.evaluate("document.activeElement && document.activeElement.blur()")
    page.evaluate("() => window.__sf.removeProbe()")
    page.wait_for_timeout(300)
    focus_delta = {}
    for el, styles in focused_styles.items():
        d = analysis.style_delta(page.evaluate("id => window.__sf.stateStyles(id, 0)", el), styles)
        if d:
            focus_delta[el] = d

    axe = Axe().run(page, context=selector, options={"resultTypes": ["violations", "incomplete"]}).response
    slim = lambda items: [  # noqa: E731
        {"id": v["id"], "impact": v.get("impact"), "help": v.get("help"), "tags": [t for t in v.get("tags", []) if t.startswith("wcag")],
         "nodes": [{"target": n.get("target"), "summary": (n.get("failureSummary") or "")[:300]} for n in v.get("nodes", [])[:10]]}
        for v in items
    ]
    return {
        "focus_order": order,
        "focus_visible_delta": focus_delta,
        "axe": {"violations": slim(axe.get("violations", [])), "incomplete": slim(axe.get("incomplete", []))},
    }
