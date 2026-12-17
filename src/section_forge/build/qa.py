"""The QA gate (docs/PLAN.md §6, .claude/agents/site-builder.md step 7). Runs against the static export, served locally.

Every check returns {id, passed, measured, detail}. The gate passes only if every check passes; thresholds are the
standard's, never loosened to make a build pass.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

from playwright.sync_api import Browser, Page, sync_playwright

from section_forge.image_audit.rendered import audit_page, scroll_through
from section_forge.library.db import Library

from .serve import serve

OVERFLOW_WIDTHS = (320, 360, 390, 414, 768, 1024, 1280, 1440, 1920)
LIGHTHOUSE_MIN = {"performance": 0.90, "accessibility": 0.95, "best-practices": 0.95}
LCP_MAX_MS, CLS_MAX = 2500, 0.1
PLACEHOLDER = re.compile(r"\b(lorem|ipsum|dolor sit|placeholder|todo|tbd|xxx+|your (company|name) here)\b", re.I)
SHINGLE = 6  # words: a shared run this long with a source section counts as copied copy

JS_FOCUSABLES = """() => {
  const sel = 'a[href], button:not([disabled]), summary, input:not([disabled]), select, textarea, [tabindex]:not([tabindex="-1"])';
  const visible = (el) => { if (el.closest('[inert], dialog:not([open])')) return false;
    const cs = getComputedStyle(el); if (cs.visibility === 'hidden' || cs.display === 'none') return false;
    return el.getClientRects().length > 0; };
  // a native radio group is one Tab stop (arrow keys move within it): count its checked radio, or its first if none is
  const tabStop = (el) => { if (el.type !== 'radio' || !el.name) return true;
    const group = [...(el.form || document).querySelectorAll(`input[type=radio][name="${CSS.escape(el.name)}"]`)].filter(visible);
    const checked = group.find(r => r.checked); return el === (checked || group[0]); };
  const els = [...document.querySelectorAll(sel)].filter(el => el.tabIndex >= 0).filter(visible).filter(tabStop);
  els.forEach((el, i) => el.setAttribute('data-qa-i', i));
  return els.length;
}"""

JS_FOCUS_INFO = """() => {
  const el = document.activeElement; if (!el || el === document.body) return null;
  const r = el.getBoundingClientRect(); const cs = getComputedStyle(el);
  const cx = Math.min(innerWidth - 1, Math.max(0, r.left + r.width / 2)), cy = Math.min(innerHeight - 1, Math.max(0, r.top + Math.min(r.height / 2, 12)));
  const hit = document.elementFromPoint(cx, cy);
  const ow = parseFloat(cs.outlineWidth) || 0;
  return { i: el.getAttribute('data-qa-i'), tag: el.tagName.toLowerCase(), text: (el.innerText || el.getAttribute('aria-label') || '').trim().slice(0, 40),
           top: r.top, bottom: r.bottom, w: r.width, h: r.height, vh: innerHeight,
           covered: !!hit && !(el.contains(hit) || hit.contains(el)), coveredBy: hit ? hit.tagName.toLowerCase() + '.' + String(hit.className).slice(0, 30) : null,
           ring: (cs.outlineStyle !== 'none' && ow >= 2) || (cs.boxShadow && cs.boxShadow !== 'none') };
}"""

JS_HIDDEN_TEXT = """() => {
  const out = [];
  for (const el of document.querySelectorAll('main h1, main h2, main h3, main p, main li, main dt, main dd, main blockquote, main td, main th, footer p, footer li')) {
    if (!el.innerText || !el.innerText.trim() || el.closest('[aria-hidden="true"], .sr-only')) continue;
    if (el.getClientRects().length === 0) continue;               // display:none (a responsive variant): not shown, not hidden
    let op = 1, n = el;
    while (n && n.nodeType === 1) { const cs = getComputedStyle(n); op *= parseFloat(cs.opacity);
      if (cs.visibility === 'hidden') op = 0; n = n.parentElement; }
    if (op < 0.99) out.push({ text: el.innerText.trim().slice(0, 50), opacity: Math.round(op * 100) / 100 });
  }
  return out;
}"""

JS_STRUCTURE = """() => {
  const hs = [...document.querySelectorAll('h1,h2,h3,h4,h5,h6')].map(h => +h.tagName[1]);
  const skips = []; for (let i = 1; i < hs.length; i++) if (hs[i] > hs[i - 1] + 1) skips.push(`h${hs[i-1]}→h${hs[i]}`);
  const anchors = [...document.querySelectorAll('a[href^="#"]')].map(a => a.getAttribute('href')).filter(h => h.length > 1);
  const missing = [...new Set(anchors.filter(h => !document.getElementById(decodeURIComponent(h.slice(1)))))];
  const imgs = [...document.querySelectorAll('img, picture source, video, [style*="background-image"]')].map(e => e.currentSrc || e.src || e.getAttribute('srcset') || e.getAttribute('style'));
  return { h1: hs.filter(h => h === 1).length, skips, missing, lang: document.documentElement.lang, title: document.title,
           description: document.querySelector('meta[name="description"]')?.content || '',
           landmarks: ['header', 'nav', 'main', 'footer'].filter(t => !document.querySelector(t)), imgs,
           text: document.body.innerText };
}"""


def check(id_: str, passed: bool, measured=None, detail: str = "") -> dict:
    return {"id": id_, "passed": bool(passed), "measured": measured, "detail": detail}


def _page(browser: Browser, width: int, height: int = 900, **ctx) -> Page:
    return browser.new_context(viewport={"width": width, "height": height}, **ctx).new_page()


def _settle(page: Page) -> None:
    scroll_through(page)
    page.wait_for_timeout(900)


# ── checks ──────────────────────────────────────────────────────────────────────────────────────────────────────

def axe(browser: Browser, url: str) -> list[dict]:
    from axe_playwright_python.sync_playwright import Axe
    out = []
    for w in (1440, 390):
        page = _page(browser, w)
        page.goto(url, wait_until="networkidle")
        _settle(page)
        res = Axe().run(page).response
        bad = [v for v in res.get("violations", []) if v.get("impact") in ("serious", "critical")]
        other = [v for v in res.get("violations", []) if v not in bad]
        out.append(check(f"axe@{w}", not bad, {"serious_critical": len(bad), "moderate_minor": len(other)},
                         "; ".join(f"{v['id']} ({v['impact']}): {[n['target'] for n in v['nodes'][:3]]}" for v in bad + other)))
        page.context.close()
    return out


def keyboard(browser: Browser, url: str) -> list[dict]:
    out = []
    page = _page(browser, 1440)
    page.goto(url, wait_until="networkidle")
    _settle(page)
    total = page.evaluate(JS_FOCUSABLES)
    seen, order, problems = [], [], []
    first = None
    for n in range(total + 3):
        page.keyboard.press("Tab")
        page.wait_for_timeout(40)
        page.wait_for_function("""() => new Promise(r => { let y = scrollY, n = 0;
            const t = setInterval(() => { if (scrollY === y && ++n > 2) { clearInterval(t); r(true); } else if (scrollY !== y) { y = scrollY; n = 0; } }, 30); })""",
                               timeout=3000)
        info = page.evaluate(JS_FOCUS_INFO)
        if info is None or info["i"] is None:
            if seen:
                break
            continue
        if n == 0:
            first = info
        i = int(info["i"])
        if i in seen:
            problems.append(f"focus returned to #{i} ({info['text']}): loop or trap")
            break
        seen.append(i)
        order.append(i)
        label = f"{info['tag']} '{info['text']}'"
        if not info["ring"]:
            problems.append(f"no visible focus indicator: {label}")
        if info["covered"] or info["bottom"] < 0 or info["top"] > info["vh"] or info["w"] < 1:
            problems.append(f"focused but obscured or off-screen (top {round(info['top'])}, under {info['coveredBy']}): {label}")
        if info["w"] < 24 or info["h"] < 24:
            problems.append(f"target smaller than 24×24 ({round(info['w'])}×{round(info['h'])}): {label}")
    unreached = total - len(seen)
    in_order = order == sorted(order)
    skip_first = bool(first and "skip" in first["text"].lower())
    out.append(check("keyboard.path", not problems and unreached == 0 and in_order and skip_first,
                     {"focusable": total, "reached": len(seen), "dom_order": in_order, "skip_link_first": skip_first},
                     "; ".join(problems[:8])))
    page.context.close()

    # mobile menu: opens from the keyboard, traps focus, Esc closes, focus returns
    page = _page(browser, 390)
    page.goto(url, wait_until="networkidle")
    btn = page.locator("button[aria-controls='menu']")
    trap_ok = esc_ok = ret_ok = opened = False
    if btn.count():
        btn.focus()
        page.keyboard.press("Enter")
        page.wait_for_timeout(300)
        opened = page.evaluate("!!document.querySelector('dialog#menu')?.open")
        inside = []
        for _ in range(8):
            page.keyboard.press("Tab")
            inside.append(page.evaluate("!!document.activeElement?.closest('dialog#menu') || document.activeElement === document.body"))
        trap_ok = all(inside)
        page.keyboard.press("Escape")
        page.wait_for_timeout(300)
        esc_ok = not page.evaluate("!!document.querySelector('dialog#menu')?.open")
        ret_ok = page.evaluate("document.activeElement?.getAttribute('aria-controls') === 'menu'")
    out.append(check("keyboard.menu", opened and trap_ok and esc_ok and ret_ok,
                     {"opens": opened, "focus_trapped": trap_ok, "esc_closes": esc_ok, "focus_returns": ret_ok}))
    page.context.close()

    # widgets: accordion and billing toggle work from the keyboard
    page = _page(browser, 1440)
    page.goto(url, wait_until="networkidle")
    w = {}
    summaries = page.locator("summary")
    if summaries.count() > 1:
        s = summaries.nth(1)
        s.focus()
        page.keyboard.press("Enter")
        w["accordion_opens"] = s.evaluate("el => el.parentElement.open")
    toggle = page.locator("[aria-pressed]")
    if toggle.count() > 1:
        t = toggle.nth(1)
        t.focus()
        page.keyboard.press("Enter")
        page.wait_for_timeout(200)
        w["toggle_pressed"] = t.get_attribute("aria-pressed") == "true"
    out.append(check("keyboard.widgets", all(w.values()), w))
    page.context.close()
    return out


def overflow(browser: Browser, url: str) -> list[dict]:
    bad = {}
    for w in OVERFLOW_WIDTHS:
        page = _page(browser, w)
        page.goto(url, wait_until="networkidle")
        sw = page.evaluate("document.documentElement.scrollWidth")
        if sw > w:
            bad[w] = {"scrollWidth": sw, "widest": page.evaluate(f"""() => [...document.querySelectorAll('body *')]
                .filter(e => e.getBoundingClientRect().right > {w} + 1).slice(-3).map(e => e.tagName + '.' + (e.className || '').toString().slice(0, 40))""")}
        page.context.close()
    return [check("overflow.320-1920", not bad, {"widths": list(OVERFLOW_WIDTHS), "overflowing": bad},
                  "320 px also covers 400% zoom of a 1280 px window (WCAG 1.4.10)")]


FINISH_WIDTHS = (1440, 390)


def finish(browser: Browser, url: str) -> list[dict]:
    """Broken details a screenshot shows at once (docs/design-verdicts.md): text overflowing its box, text colliding
    with text, text clipped by an ancestor. No allowance; an intended bleed is marked data-bleed."""
    from .review import JS_FINISH
    found = {}
    for w in FINISH_WIDTHS:
        page = _page(browser, w)
        page.goto(url, wait_until="networkidle")
        scroll_through(page)
        page.add_style_tag(content="*,*::before,*::after{animation:none!important;transition:none!important}")
        found[w] = page.evaluate(JS_FINISH)
        page.context.close()
    out = []
    for k, label in (("overflow", "text inside its box"), ("collisions", "no text colliding with text"), ("clipped", "no text clipped by an ancestor")):
        bad = {w: f[k][:5] for w, f in found.items() if f[k]}
        out.append(check(f"finish.{k}", not bad, {"widths": list(FINISH_WIDTHS), "found": bad}, label))
    return out


def reduced_motion(browser: Browser, url: str) -> list[dict]:
    page = _page(browser, 1440, reduced_motion="reduce")
    page.goto(url, wait_until="networkidle")
    _settle(page)
    running = page.evaluate("""() => document.getAnimations().filter(a => a.playState === 'running'
        && (a.effect?.getComputedTiming().duration || 0) > 50).map(a => a.animationName || a.constructor.name)""")
    hidden = page.evaluate(JS_HIDDEN_TEXT)
    page.context.close()
    return [check("reduced-motion", not running and not hidden, {"running_animations": running, "dimmed_text": hidden[:5]})]


def no_js(browser: Browser, url: str) -> list[dict]:
    page = _page(browser, 1440, java_script_enabled=False)
    page.goto(url, wait_until="load")
    page.wait_for_timeout(1500)  # CSS-only entrances finish on their own; content hidden after that is hidden for good
    hidden = page.evaluate(JS_HIDDEN_TEXT)
    n = page.evaluate("document.querySelectorAll('main h2').length")
    page.context.close()
    return [check("content-without-js", not hidden and n > 0, {"sections_with_headings": n, "hidden_text": hidden[:5]},
                  "§7: content is never hidden until an animation runs")]


def _source_text(project_dir: Path) -> list[str]:
    plan = json.loads((project_dir / "plan" / "section-plan.json").read_text(encoding="utf-8"))
    texts: list[str] = []

    def walk(o):
        if isinstance(o, dict):
            for k, v in o.items():
                if k == "text" and isinstance(v, str):
                    texts.append(v)
                else:
                    walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)

    with Library() as lib:
        for page in plan["pages"]:
            for s in page["sections"]:
                row = lib.section(s["section_id"])
                cap = Path(lib.abs(row["capture_path"])) / "capture.json" if row and row.get("capture_path") else None
                if cap and cap.exists():
                    walk(json.loads(cap.read_text(encoding="utf-8")).get("breakpoints", {}))
    return texts


def _shingles(text: str) -> set[tuple[str, ...]]:
    w = re.findall(r"[a-z0-9']+", text.lower())
    return {tuple(w[i:i + SHINGLE]) for i in range(len(w) - SHINGLE + 1)}


def media_urls(values: list) -> list[str]:
    """Every URL in what the page reports: a srcset string ("a.avif 480w, b.avif 768w") counts as several."""
    out: list[str] = []
    for v in values:
        if not v:
            continue
        v = str(v)
        if v.startswith("data:"):
            continue
        if v.lstrip().startswith(("background", "--")) or "url(" in v:
            out += re.findall(r"url\(['\"]?([^'\")]+)", v)
        elif "," in v or re.search(r"\s\d+(\.\d+)?[wx]\b", v):
            out += [p.strip().split()[0] for p in v.split(",") if p.strip()]
        else:
            out.append(v)
    return [u for u in dict.fromkeys(out) if not u.startswith("data:")]


def approved_media(project_dir: Path, brief: dict) -> set[str]:
    """File names the site may show: the brief's own assets, plus files the pre-build export made from
    approved images (plan/image-manifest.export.json; the export refuses images without known rights)."""
    names = {Path(i.get("path") or i.get("file") or "" if isinstance(i, dict) else i).name
             for i in (brief.get("assets", {}).get("images") or [])}
    exp = Path(project_dir) / "plan" / "image-manifest.export.json" if project_dir else None
    if exp and exp.exists():
        for im in json.loads(exp.read_text(encoding="utf-8")).get("images", []):
            if im.get("rights") and im.get("rights") != "unknown":
                names.add(Path(im["file"]).name)
    return names - {""}


def content(browser: Browser, url: str, project_dir: Path, brief: dict) -> list[dict]:
    page = _page(browser, 1440)
    page.goto(url, wait_until="networkidle")
    s = page.evaluate(JS_STRUCTURE)
    page.context.close()
    out = [
        check("structure", s["h1"] == 1 and not s["skips"] and not s["landmarks"] and s["lang"] and s["title"] and s["description"],
              {"h1": s["h1"], "heading_skips": s["skips"], "missing_landmarks": s["landmarks"], "lang": s["lang"],
               "title": s["title"], "description": bool(s["description"])}),
        check("anchors", not s["missing"], {"missing_targets": s["missing"]}),
    ]
    ph = sorted({m.group(0) for m in PLACEHOLDER.finditer(s["text"])})
    out.append(check("no-placeholder-copy", not ph, {"found": ph}))
    approved = approved_media(project_dir, brief)
    unapproved = [u for u in media_urls(s["imgs"]) if Path(u.split("?")[0].split("#")[0]).name not in approved]
    out.append(check("no-unapproved-media", not unapproved, {"approved": len(approved), "unapproved": unapproved[:5]},
                     "images, video and backgrounds must come from the brief's approved assets"))
    src = set().union(*(_shingles(t) for t in _source_text(project_dir))) if project_dir else set()
    shared = _shingles(s["text"]) & src
    out.append(check("no-source-copy", not shared, {"shared_6grams": [" ".join(x) for x in list(shared)[:5]], "source_6grams": len(src)}))
    return out


def images(browser: Browser, url: str) -> list[dict]:
    reports = []
    for w in (390, 1440):
        page = browser.new_context(viewport={"width": w, "height": 900}, device_scale_factor=2).new_page()
        page.goto(url, wait_until="networkidle")
        reports.append(audit_page(page))
        page.context.close()
    fails = [f for r in reports for f in r.get("findings", []) if f["status"] == "fail"]
    return [check("image-audit.rendered", not fails, {"images": [r["summary"].get("images", 0) for r in reports], "fails": fails[:5]})]


def lighthouse(url: str, app_dir: Path, chrome: str, out_dir: Path) -> list[dict]:
    cli = app_dir / "node_modules" / "lighthouse" / "cli" / "index.js"
    node = shutil.which("node")
    if not cli.exists() or not node:
        return [check("lighthouse", False, None, "lighthouse is not installed in the app (npm install)")]
    out = []
    for preset in ("mobile", "desktop"):
        report = out_dir / f"lighthouse-{preset}.json"
        tmp = tempfile.mkdtemp(prefix="sf-lh-")
        args = [node, str(cli), url, "--quiet", "--output=json", f"--output-path={report}",
                "--only-categories=performance,accessibility,best-practices,seo",
                f"--chrome-flags=--headless=new --no-sandbox --user-data-dir={tmp}"]
        if preset == "desktop":
            args.append("--preset=desktop")
        r = subprocess.run(args, capture_output=True, text=True, encoding="utf-8", errors="replace",
                           env={**os.environ, "CHROME_PATH": chrome}, timeout=300)
        shutil.rmtree(tmp, ignore_errors=True)
        if not report.exists():
            out.append(check(f"lighthouse.{preset}", False, None, (r.stderr or r.stdout)[-400:]))
            continue
        lh = json.loads(report.read_text(encoding="utf-8"))
        scores = {k: v["score"] for k, v in lh["categories"].items()}
        audits = lh["audits"]
        lcp = audits["largest-contentful-paint"]["numericValue"]
        cls = audits["cumulative-layout-shift"]["numericValue"]
        low = {k: s for k, s in scores.items() if k in LIGHTHOUSE_MIN and (s or 0) < LIGHTHOUSE_MIN[k]}
        failing = [a for a, v in audits.items() if v.get("score") is not None and v["score"] < 0.9 and v.get("scoreDisplayMode") in ("binary", "numeric")
                   and any(a in [r["id"] for r in c["auditRefs"] if r.get("weight")] for c in lh["categories"].values())]
        out.append(check(f"lighthouse.{preset}", not low and lcp <= LCP_MAX_MS and cls <= CLS_MAX,
                         {**{k: round(v * 100) for k, v in scores.items()}, "lcp_ms": round(lcp), "cls": round(cls, 3)},
                         ("low: " + ", ".join(failing[:8])) if failing else ""))
    return out


# ── gate ────────────────────────────────────────────────────────────────────────────────────────────────────────

def run_gate(project_dir: Path, *, run_lighthouse: bool = True, log=print) -> dict:
    project_dir = Path(project_dir)
    app = project_dir / "app"
    brief = json.loads((project_dir / "brief.json").read_text(encoding="utf-8"))
    out_dir = project_dir / "build" / "qa"
    out_dir.mkdir(parents=True, exist_ok=True)
    checks: list[dict] = []
    with serve(app / "out") as url, sync_playwright() as p:
        browser = p.chromium.launch()
        try:
            for name, fn in (("axe", lambda: axe(browser, url)), ("keyboard", lambda: keyboard(browser, url)),
                             ("overflow", lambda: overflow(browser, url)), ("finish", lambda: finish(browser, url)), ("reduced motion", lambda: reduced_motion(browser, url)),
                             ("no-JS", lambda: no_js(browser, url)), ("content", lambda: content(browser, url, project_dir, brief)),
                             ("images", lambda: images(browser, url))):
                log(f"  {name} …")
                checks += fn()
        finally:
            browser.close()
        if run_lighthouse:
            log("  lighthouse (mobile, desktop) …")
            checks += lighthouse(url, app, p.chromium.executable_path, out_dir)
    report = {"project": project_dir.name, "passed": all(c["passed"] for c in checks), "checks": checks}
    (out_dir / "report.json").write_text(json.dumps(report, indent=1, ensure_ascii=False), encoding="utf-8")
    (out_dir / "report.md").write_text(render(report), encoding="utf-8")
    return report


def render(report: dict) -> str:
    L = [f"# QA gate: {report['project']}", "", f"**Result:** {'PASS' if report['passed'] else 'FAIL'}", "",
         "| check | result | measured | detail |", "|---|---|---|---|"]
    for c in report["checks"]:
        m = json.dumps(c["measured"], ensure_ascii=False) if c["measured"] is not None else ""
        L.append(f"| {c['id']} | {'✓' if c['passed'] else '✗'} | `{m[:220]}` | {c['detail'][:220]} |")
    return "\n".join(L) + "\n"
