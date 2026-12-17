"""Design review support: full-page screenshots and the measurable half of docs/design-principles.md.
The judgement half (hierarchy, rhythm, distinctiveness, the Rams test) is written by the agent into review.md under
"## Judgement" after looking at the screenshots; re-running keeps that section."""

from __future__ import annotations

import json
import re
from pathlib import Path

import numpy as np
from PIL import Image
from playwright.sync_api import sync_playwright

from section_forge.image_audit.files import delta_e
from section_forge.image_audit.rendered import scroll_through

from .serve import serve

WIDTHS = (1440, 768, 390)

JS_METRICS = """() => {
  const main = document.querySelector('main');
  const texts = [...document.querySelectorAll('main p, main li, main dd, main blockquote, footer p')].filter(e => e.getClientRects().length && !e.closest('.sr-only'));
  const sizes = texts.map(e => parseFloat(getComputedStyle(e).fontSize));
  const measures = [];
  for (const e of document.querySelectorAll('main p')) {
    const cs = getComputedStyle(e); const lh = parseFloat(cs.lineHeight) || parseFloat(cs.fontSize) * 1.5;
    const lines = Math.round(e.getBoundingClientRect().height / lh);
    if (lines >= 3 && e.innerText.trim()) measures.push(Math.round(e.innerText.length / lines));
  }
  const filled = [...document.querySelectorAll('a, button')].filter(b => {
    const r = b.getBoundingClientRect(); if (!r.width || r.top > innerHeight) return false;
    const bg = getComputedStyle(b).backgroundColor; return bg && !bg.endsWith(', 0)') && bg !== 'transparent' && bg !== 'rgba(0, 0, 0, 0)';
  }).map(b => b.innerText.trim());
  const sections = [...main.children].map(s => ({ id: s.id || s.getAttribute('aria-labelledby'), h: Math.round(s.getBoundingClientRect().height),
    bg: getComputedStyle(s).backgroundColor }));
  const families = new Set([...document.querySelectorAll('body *')].filter(e => e.childElementCount === 0 && e.innerText?.trim())
    .map(e => getComputedStyle(e).fontFamily.split(',')[0].replace(/["']/g, '')));
  return { min_text_px: Math.min(...sizes), body_px: parseFloat(getComputedStyle(document.body).fontSize),
           measure_chars: { min: Math.min(...measures), max: Math.max(...measures), n: measures.length },
           filled_actions_above_fold: filled, sections, font_families: [...families] };
}"""


# Creativity (docs/design-principles.md §15), measured at 1440 after scrolling with animations at rest. These feed the
# review's scorecard only: they are warnings for the designer, never QA-gate checks.
JS_CREATIVE = r"""() => {
  const vw = innerWidth, main = document.querySelector('main');
  const vis = e => { const r = e.getBoundingClientRect(); const cs = getComputedStyle(e);
    return r.width > 4 && r.height > 4 && cs.visibility !== 'hidden' && cs.display !== 'none' && !e.closest('.sr-only,[aria-hidden="true"] .sr-only'); };
  const textEls = [...document.querySelectorAll('h1,h2,h3,p,span,a,li,dt,dd,blockquote,strong,em')].filter(e => vis(e) && e.textContent.trim());
  const sizes = textEls.map(e => parseFloat(getComputedStyle(e).fontSize));
  const hero = main.firstElementChild;
  const heroSize = Math.max(0, ...textEls.filter(e => hero && hero.contains(e)).map(e => parseFloat(getComputedStyle(e).fontSize)));
  const angle = e => { const t = getComputedStyle(e).transform; let a = 0;
    if (t && t !== 'none') { const m = t.match(/matrix\(([^)]+)\)/); if (m) { const [x, y] = m[1].split(',').map(Number); a = Math.atan2(y, x) * 180 / Math.PI; } }
    const r = getComputedStyle(e).rotate; if (r && r !== 'none') a += parseFloat(r) || 0; return a; };
  const big = e => { const r = e.getBoundingClientRect(); return r.width >= 64 && r.height >= 28; };   // not chevrons, pills or icons
  const all = [...main.querySelectorAll('*')].filter(e => vis(e) && big(e));
  const rotated = all.filter(e => Math.abs(angle(e)) >= 0.75 && !all.some(p => p !== e && p.contains(e) && Math.abs(angle(p)) >= 0.75)).length;
  const blocks = [...main.querySelectorAll('img, video, figure, h1, h2, blockquote, [class*="card"]')].filter(e => vis(e) && big(e));
  let overlaps = 0;
  for (let i = 0; i < blocks.length && i < 400; i++) for (let j = i + 1; j < blocks.length && j < 400; j++) {
    const a = blocks[i], b = blocks[j]; if (a.contains(b) || b.contains(a)) continue;
    const r = a.getBoundingClientRect(), q = b.getBoundingClientRect();
    const ix = Math.max(0, Math.min(r.right, q.right) - Math.max(r.left, q.left)), iy = Math.max(0, Math.min(r.bottom, q.bottom) - Math.max(r.top, q.top));
    if (ix * iy > 0.08 * Math.min(r.width * r.height, q.width * q.height)) overlaps++;
  }
  const bodyBg = getComputedStyle(document.body).backgroundColor;
  const sections = [...main.children];
  const bgOf = s => { for (let e = s; e; e = e.firstElementChild) { const c = getComputedStyle(e).backgroundColor;
    if (c && c !== 'transparent' && !c.endsWith(', 0)') ) return c; if (e.getBoundingClientRect().width < s.getBoundingClientRect().width * 0.9) break; } return bodyBg; };
  const bgs = sections.map(bgOf);
  const bands = new Set(bgs.filter(c => c !== bodyBg)).size;
  const banded = bgs.filter(c => c !== bodyBg).length;
  let centred = 0, equalGrids = 0;
  for (const s of sections) {
    const h = s.querySelector('h2'); if (h && getComputedStyle(h).textAlign === 'center') centred++;
    for (const g of s.querySelectorAll('*')) { const cs = getComputedStyle(g); if (!(cs.display.includes('grid') || cs.display.includes('flex'))) continue;
      const kids = [...g.children].filter(vis); if (kids.length < 3) continue;
      const ws = kids.map(k => Math.round(k.getBoundingClientRect().width)), hs = kids.map(k => Math.round(k.getBoundingClientRect().top));
      if (Math.max(...ws) - Math.min(...ws) <= 2 && Math.max(...hs) - Math.min(...hs) <= 2 && Math.min(...ws) > 160) { equalGrids++; break; } }
  }
  // Pinned story scenes (docs/design-verdicts.md, D): a section at least 1.5 viewports tall holding a sticky stage of
  // at least 0.6 of the viewport, i.e. a scene that holds while the scroll changes it. A sticky heading doesn't count.
  const pinned = sections.filter(s => s.getBoundingClientRect().height >= 1.5 * innerHeight && [...s.querySelectorAll('*')]
    .some(e => getComputedStyle(e).position === 'sticky' && e.getBoundingClientRect().height >= 0.6 * innerHeight)).length;
  return { vw, hero_display_px: heroSize, hero_display_vw: +(heroSize / vw * 100).toFixed(2), body_px: parseFloat(getComputedStyle(document.body).fontSize),
           display_ratio: +(Math.max(...sizes) / parseFloat(getComputedStyle(document.body).fontSize)).toFixed(2),
           rotated, overlaps, colour_bands: bands, banded_sections: banded, sections: sections.length, centred_headings: centred, equal_card_grids: equalGrids,
           pinned_scenes: pinned, band_colours: [...new Set(bgs.filter(c => c !== bodyBg))] };
}"""

JS_MOTION = """() => { const out = { scroll_moments: 0, load_animations: 0, transitions: 0 };
  for (const e of document.querySelectorAll('*')) { const cs = getComputedStyle(e);
    if (cs.animationName && cs.animationName !== 'none') { if ((cs.animationTimeline || 'auto') !== 'auto') out.scroll_moments++; else out.load_animations++; }
    if (cs.transitionProperty && cs.transitionDuration.split(',').some(d => parseFloat(d) > 0) && /transform|translate|rotate|scale|all/.test(cs.transitionProperty)) out.transitions++; }
  return out; }"""

# Taste and finish (docs/design-verdicts.md): the defects a user sees at once in a screenshot. Measured on line boxes of
# every visible text node, at every review width. An element (or ancestor) with data-bleed is an intended bleed and is
# skipped by the overflow and clip checks.
JS_FINISH = r"""() => {
  const out = { overflow: [], collisions: [], clipped: [], shadowed_display: [], caps_headings: [], headings: 0 };
  const name = e => (e.tagName.toLowerCase() + (e.id ? '#' + e.id : '') + ' "' + e.textContent.trim().replace(/\s+/g, ' ').slice(0, 28) + '"');
  const hidden = e => { for (let a = e; a; a = a.parentElement) { const cs = getComputedStyle(a);
    if (cs.display === 'none' || cs.visibility === 'hidden' || +cs.opacity === 0 || a.classList.contains('sr-only')) return true;
    if (a.tagName === 'DETAILS' && !a.open && !e.closest('summary')) return true; } return false; };
  // measured at the top of the page, so a sticky header sits in its own place and not over the content
  scrollTo({ top: 0, behavior: 'instant' });
  const lines = [];
  const walk = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT, { acceptNode: n => n.textContent.trim() ? 1 : 2 });
  for (let n; (n = walk.nextNode());) {
    const e = n.parentElement; if (!e || e.closest('script,style,noscript,svg') || hidden(e)) continue;
    const r = document.createRange(); r.selectNodeContents(n);
    // a range's rects are the font's content area, taller than the line when leading is tight: keep the glyph band
    // (centre ± 0.38 em, about cap height plus a little) so stacked display lines don't read as overflow or collisions
    const fs = parseFloat(getComputedStyle(e).fontSize);
    for (const c of r.getClientRects()) if (c.width > 2 && c.height > 2) { const m = (c.top + c.bottom) / 2;
      lines.push({ e, q: { left: c.left, right: c.right, top: m - 0.38 * fs, bottom: m + 0.38 * fs, width: c.width, height: 0.76 * fs } }); }
  }
  const inside = (q, b, tol) => q.left >= b.left - tol && q.right <= b.right + tol && q.top >= b.top - tol && q.bottom <= b.bottom + tol;
  const isBox = cs => (cs.backgroundColor && !cs.backgroundColor.endsWith(', 0)') && cs.backgroundColor !== 'transparent') ||
    ['Top', 'Right', 'Bottom', 'Left'].some(s => parseFloat(cs['border' + s + 'Width']) > 0 && cs['border' + s + 'Style'] !== 'none');
  const seen = { overflow: new Set(), clipped: new Set() }, pairs = [];
  for (const { e, q } of lines) {
    if (e.closest('[data-bleed]')) continue;
    for (let a = e; a && a !== document.body; a = a.parentElement) {
      const cs = getComputedStyle(a); const b = a.getBoundingClientRect();
      // a window much narrower than its track (marquee, carousel) clips by design
      const track = a.scrollWidth > 1.5 * a.clientWidth;
      const clipping = /hidden|clip/.test(cs.overflowX + cs.overflowY) || cs.maskImage !== 'none' && cs.maskImage || cs.clipPath !== 'none';
      if (clipping && track) break;
      const clips = clipping;
      if (clips && !inside(q, b, 1)) { if (!seen.clipped.has(e)) { seen.clipped.add(e); out.clipped.push(name(e) + ' by ' + name(a).split(' ')[0]); } break; }
      if (a !== e && isBox(cs) && b.width < innerWidth - 1) { if (!inside(q, b, 2) && !seen.overflow.has(e)) { seen.overflow.add(e); out.overflow.push(name(e) + ' out of ' + name(a).split(' ')[0]); } break; }
    }
  }
  for (let i = 0; i < lines.length && i < 3000; i++) for (let j = i + 1; j < lines.length && j < 3000; j++) {
    const A = lines[i], B = lines[j]; if (A.e === B.e || A.e.contains(B.e) || B.e.contains(A.e)) continue;
    const a = A.q, b = B.q; const ix = Math.min(a.right, b.right) - Math.max(a.left, b.left), iy = Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top);
    if (ix <= 0 || iy <= 0) continue;
    if (iy > 2 && ix > Math.max(2, 0.25 * Math.min(a.width, b.width))) pairs.push([A, B, (Math.max(a.left, b.left) + Math.min(a.right, b.right)) / 2, (Math.max(a.top, b.top) + Math.min(a.bottom, b.bottom)) / 2]);
    if (pairs.length > 60) break;
  }
  // Text under an opaque card or sticker is covered, not colliding (collage, decks): look at what is on top there.
  const opaque = e => { const c = getComputedStyle(e).backgroundColor; const m = c.match(/rgba?\(([^)]+)\)/); if (!m) return false;
    const v = m[1].split(',').map(Number); return v.length < 4 || v[3] > 0.9; };
  const covered = (top, under) => { for (let x = top; x && !x.contains(under); x = x.parentElement) if (opaque(x)) return true; return false; };
  // elementFromPoint skips pointer-events:none layers (decorative bands), which still paint on top
  const pe = document.createElement('style'); pe.textContent = '*{pointer-events:auto!important}'; document.head.append(pe);
  for (const [A, B, x, y] of pairs) {
    scrollTo({ top: Math.max(0, y - innerHeight / 2), behavior: 'instant' }); const top = document.elementFromPoint(x, y - scrollY);
    if (top && (covered(top, B.e) || covered(top, A.e))) continue;
    out.collisions.push(name(A.e) + ' × ' + name(B.e));
  }
  pe.remove();
  scrollTo({ top: 0, behavior: 'instant' });
  for (const e of new Set(lines.map(l => l.e))) {
    const cs = getComputedStyle(e);
    if (parseFloat(cs.fontSize) >= 32 && cs.textShadow && cs.textShadow !== 'none') out.shadowed_display.push(name(e));
  }
  for (const h of document.querySelectorAll('h1, h2, h3')) {
    // small tracked-caps labels (footer column heads, eyebrows) are a convention; loud capitals start at 24 px
    if (hidden(h) || !h.textContent.trim() || parseFloat(getComputedStyle(h).fontSize) < 24) continue; out.headings++;
    const t = h.innerText.replace(/[^A-Za-zÀ-ÿ]/g, '');
    if (t.length >= 3 && (getComputedStyle(h).textTransform === 'uppercase' || t === t.toUpperCase())) out.caps_headings.push(name(h));
  }
  out.collisions = [...new Set(out.collisions)];
  return out;
}"""

# Bars for the finish checks. Broken details have no allowance; taste bars come from docs/design-verdicts.md.
FINISH_BARS = {"overflow": 0, "collisions": 0, "clipped": 0, "shadowed_display": 0, "caps_headings": 2}


def finish_rows(by_width: dict) -> list[tuple[str, str, bool]]:
    """One row per finish check, worst width shown; examples listed so the fix is findable."""
    labels = {
        "overflow": "Text overflowing its box",
        "collisions": "Text colliding with other text",
        "clipped": "Text clipped by an ancestor (overflow, mask, clip-path)",
        "shadowed_display": "Drop-shadowed display type (≥ 32 px)",
        "caps_headings": f"All-caps headings (at most {FINISH_BARS['caps_headings']})",
    }
    rows = []
    for k, label in labels.items():
        per = {w: (f.get(k) or []) for w, f in by_width.items()}
        worst = max(per, key=lambda w: len(per[w])) if per else None
        n = len(per[worst]) if worst is not None else 0
        ex = "; ".join(per[worst][:3]).replace("|", "/") if n else ""
        measured = f"{n} at {worst} px: {ex}" if n else "0"
        rows.append((label, measured, n <= FINISH_BARS[k]))
    return rows


def finish_failures(by_width: dict) -> list[str]:
    return [label for label, _, ok in finish_rows(by_width) if not ok]


# Expectations per boldness. "moves" = rotated + overlapping elements (hand-made, layered composition).
# From the verdicts (docs/design-verdicts.md): pinned_scenes and max_rotated are what separated the "good" build (D,
# 2 pinned scenes, 0 tilts) from the "fine" one (B, 0 and 8), which scored higher on most counts above them.
# accent_fields is the floor of the colour rule (both had one; it doesn't tell a clean accent from a muddy one).
CREATIVE_BARS = {
    "safe": {},
    "bold": {"hero_display_vw": 6.0, "display_ratio": 5.0, "moves": 3, "colour_bands": 2, "scroll_moments": 4, "max_equal_grids": 2, "max_centred": 4,
             "pinned_scenes": 1, "accent_fields": 1, "max_rotated": 3},
    "wild": {"hero_display_vw": 9.0, "display_ratio": 7.0, "moves": 6, "colour_bands": 3, "scroll_moments": 8, "max_equal_grids": 1, "max_centred": 2,
             "pinned_scenes": 2, "accent_fields": 1, "max_rotated": 6},
}


def creativity_rows(c: dict, boldness: str) -> list[tuple[str, str, bool | None]]:
    bar = CREATIVE_BARS.get(boldness, CREATIVE_BARS["bold"])
    def ok(v, key, most=False):
        return None if key not in bar or v is None else (v <= bar[key] if most else v >= bar[key])
    moves = c["rotated"] + c["overlaps"]
    return [
        ("Hero display type (≥ bar, % of viewport width)", f"{c['hero_display_px']:g} px = {c['hero_display_vw']} vw", ok(c["hero_display_vw"], "hero_display_vw")),
        ("Largest type ÷ body", f"{c['display_ratio']}×", ok(c["display_ratio"], "display_ratio")),
        ("Hand-made moves: rotated + overlapping elements", f"{c['rotated']} rotated, {c['overlaps']} overlaps", ok(moves, "moves")),
        ("Colour bands (distinct section fields)", f"{c['colour_bands']} colours over {c['banded_sections']} of {c['sections']} sections", ok(c["colour_bands"], "colour_bands")),
        ("Scroll moments (view/scroll timelines)", f"{c['scroll_moments']} (+{c['load_animations']} load, {c['transitions']} transform transitions)", ok(c["scroll_moments"], "scroll_moments")),
        ("Sameness: equal 3+ card rows (at most)", str(c["equal_card_grids"]), ok(c["equal_card_grids"], "max_equal_grids", most=True)),
        ("Sameness: centred section headings (at most)", str(c["centred_headings"]), ok(c["centred_headings"], "max_centred", most=True)),
        ("Pinned story scenes (a stage that holds while scroll changes it)", _n(c.get("pinned_scenes")), ok(c.get("pinned_scenes"), "pinned_scenes")),
        ("Accent as a field (section grounds in the accent)", _n(c.get("accent_fields")), ok(c.get("accent_fields"), "accent_fields")),
        ("Tilted elements, a slop tell in numbers (at most)", str(c["rotated"]), ok(c["rotated"], "max_rotated", most=True)),
    ]


def _n(v) -> str:
    return "not measured" if v is None else str(v)


def accent_fields(band_colours: list[str], accent: str) -> int:
    """Section grounds painted in the accent (ΔE < 12): colour used as a field, not sprinkled (§4, the award bar)."""
    h = accent.lstrip("#")
    target = tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))
    n = 0
    for c in band_colours:
        m = re.findall(r"[\d.]+", c)
        if len(m) >= 3 and delta_e(tuple(round(float(x)) for x in m[:3]), target) < 12:
            n += 1
    return n


# Measures shown side by side with every rated build (docs/design-verdicts.json).
RATED_MEASURES = [("hero_display_vw", "Hero display, vw"), ("display_ratio", "Largest type ÷ body"), ("overlaps", "Overlaps"),
                  ("rotated", "Tilted elements"), ("colour_bands", "Colour bands"), ("accent_fields", "Accent fields"),
                  ("pinned_scenes", "Pinned story scenes"), ("scroll_moments", "Scroll moments"), ("load_animations", "Load animations"),
                  ("accent_share", "Accent share of pixels")]


def scorecard(creative: dict, accent_share: float | None) -> dict:
    """The numbers kept for a rated build in docs/design-verdicts.json."""
    out = {k: creative[k] for k, _ in RATED_MEASURES if isinstance(creative.get(k), (int, float))}
    if accent_share is not None:
        out["accent_share"] = accent_share
    return out


def rated_rows(this: dict, verdicts: list[dict]) -> list[str]:
    """A markdown table: this build next to every rated build, best verdict first."""
    from section_forge import verdicts as V
    builds = V.rated(verdicts)
    if not builds:
        return []
    def cell(k, v):
        return "—" if v is None else f"{v:.1%}" if k == "accent_share" else f"{v:g}"
    head = "| measure | this build | " + " | ".join(f"{b['build']} ({b['verdict']})" for b in builds) + " |"
    rows = [head, "|---|---|" + "---|" * len(builds)]
    for k, label in RATED_MEASURES:
        rows.append(f"| {label} | {cell(k, this.get(k))} | " + " | ".join(cell(k, b["scorecard"].get(k)) for b in builds) + " |")
    return rows


def accent_share(png: Path, accent: str) -> float:
    """Share of the page painted in the accent (ΔE < 12): §4's 60/30/10 keeps it near or under 10%."""
    im = Image.open(png).convert("RGB")
    px = np.asarray(im.resize((360, max(1, im.height * 360 // im.width)))).reshape(-1, 3)
    h = accent.lstrip("#")
    target = tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))
    sample = px[:: max(1, len(px) // 40000)]
    hits = sum(1 for c in sample if delta_e(tuple(int(v) for v in c), target) < 12)
    return round(hits / len(sample), 4)


def run_review(project_dir: Path, log=print) -> dict:
    project_dir = Path(project_dir)
    out = project_dir / "build" / "review"
    out.mkdir(parents=True, exist_ok=True)
    system = json.loads((project_dir / "plan" / "design-system.json").read_text(encoding="utf-8"))
    accent = system["colors"]["accent"]
    from section_forge.research import creative as CR
    brief_f = project_dir / "brief.json"
    boldness = CR.level(json.loads(brief_f.read_text(encoding="utf-8"))) if brief_f.exists() else CR.DEFAULT
    result = {"project": project_dir.name, "boldness": boldness, "screens": {}, "metrics": {}}
    with serve(project_dir / "app" / "out") as url, sync_playwright() as p:
        browser = p.chromium.launch()
        for w in WIDTHS:
            page = browser.new_context(viewport={"width": w, "height": 900}).new_page()
            page.goto(url, wait_until="networkidle")
            m = page.evaluate(JS_METRICS)  # first viewport, before scrolling
            scroll_through(page)
            page.wait_for_timeout(900)
            shot = out / f"full-{w}.png"
            # Chromium's full-page capture drops layers whose CSS entrance animation has finished; every entrance here
            # ends at its rest state, so switching animations off for the capture shows exactly what users see.
            if w == 1440:
                m["motion"] = page.evaluate(JS_MOTION)
            page.add_style_tag(content="*,*::before,*::after{animation:none!important;transition:none!important}")
            if w == 1440:
                m["creative"] = {**page.evaluate(JS_CREATIVE), **m["motion"]}
                m["creative"]["accent_fields"] = accent_fields(m["creative"].get("band_colours", []), accent)
            m["finish"] = page.evaluate(JS_FINISH)
            page.screenshot(path=str(shot), full_page=True, animations="disabled")
            m["accent_share"] = accent_share(shot, accent)
            result["screens"][w] = str(shot)
            result["metrics"][w] = m
            log(f"  {w}: {shot.name}, accent {m['accent_share']:.1%}, measure {m['measure_chars']}, min text {m['min_text_px']}px")
            page.context.close()
        browser.close()
    (out / "review.json").write_text(json.dumps(result, indent=1), encoding="utf-8")
    md = out / "review.md"
    judgement = ""
    if md.exists() and "## Judgement" in md.read_text(encoding="utf-8"):
        judgement = md.read_text(encoding="utf-8").split("## Judgement", 1)[1]
    md.write_text(render(result, system) + "\n## Judgement" + (judgement or "\n\n_To be written after looking at the screenshots._\n"), encoding="utf-8")
    return result


def render(r: dict, system: dict) -> str:
    m = r["metrics"]
    d = m[1440]
    rows = [
        ("Body size (§2: 16–20 px)", f"{d['body_px']} px", 16 <= d["body_px"] <= 20),
        ("Smallest text (§2: ≥ 12 px meta, 14 px read)", f"{min(x['min_text_px'] for x in m.values())} px", min(x["min_text_px"] for x in m.values()) >= 12),
        ("Measure, paragraphs ≥ 3 lines (§2: 45–75 ch)", f"{d['measure_chars']['min']}–{d['measure_chars']['max']} ch", d["measure_chars"]["max"] <= 80),
        ("Font families (§2: ≤ 2 + mono)", ", ".join(d["font_families"]), len(d["font_families"]) <= 3),
        ("Filled actions in first viewport (§1: one primary)", ", ".join(d["filled_actions_above_fold"]), len(set(d["filled_actions_above_fold"])) <= 1),
        ("Accent share of page, 1440 (§4: ≈ 10%)", f"{d['accent_share']:.1%}", d["accent_share"] <= 0.12),
    ]
    L = [f"# Design review: {r['project']}", "", "Screenshots: " + ", ".join(f"`{Path(v).name}`" for v in r["screens"].values()), "",
         "## Measured", "", "| principle | measured | ok |", "|---|---|---|"]
    L += [f"| {a} | {b} | {'✓' if ok else '✗'} |" for a, b, ok in rows]
    fin = {w: x["finish"] for w, x in m.items() if x.get("finish")}
    if fin:
        L += ["", "## Taste and finish", "",
              "Defects, not judgement calls: every ✗ is fixed before QA (docs/design-verdicts.md). Mark an intended bleed with `data-bleed`.", "",
              "| check | worst | ok |", "|---|---|---|"]
        L += [f"| {a} | {v} | {'✓' if ok else '✗'} |" for a, v, ok in finish_rows(fin)]
    cr = d.get("creative")
    if cr:
        b = r.get("boldness", "bold")
        L += ["", f"## Creativity (boldness: {b})", "",
              "Warnings for the judgement below, not gate checks: a ✗ means the page is plainer than its boldness asks for (§15).", "",
              "| measure | measured | ok |", "|---|---|---|"]
        L += [f"| {a} | {v} | {'—' if ok is None else '✓' if ok else '✗'} |" for a, v, ok in creativity_rows(cr, b)]
        from section_forge import verdicts as V
        rr = rated_rows(scorecard(cr, d.get("accent_share")), V.load())
        if rr:
            L += ["", "## Against rated builds", "",
                  "This build next to every build the user judged (docs/design-verdicts.md). The counts alone don't separate "
                  "\"fine\" from \"good\": B outscored D on most of them. Pinned story scenes and few tilts did. The "
                  "judgement says which rated build this one beats and why.", ""] + rr
    L += ["", "## Award bar", "",
          "Answer before showing the user (docs/design-verdicts.md: \"fine\" is a failure). Write the answers in the judgement.", "",
          "1. What is the wow in the first viewport?",
          "2. What is the signature moment someone would screenshot or send to a friend?",
          "3. Which real award-winning site does this stand next to, and why?",
          "4. Where does colour make a moment (a field, a reveal), and is it neither muddy nor garish?",
          "5. Which sections use a modern composition rather than a template row (two or more)?",
          "6. Which motion responds to the visitor or tells the content, beyond fade and rise?",
          "7. Any AI-slop tell left (tilted polaroids, stickers, cosy collage, decoration not about the content)?"]
    L += ["", "## Sections (1440)", "", "| # | section | height | background |", "|---|---|---|---|"]
    L += [f"| {i + 1} | {s['id']} | {s['h']} px | `{s['bg']}` |" for i, s in enumerate(d["sections"])]
    L += ["", "## Design system", ""] + [f"- **{k}:** {v}" for k, v in system["why"].items()]
    return "\n".join(L) + "\n"
