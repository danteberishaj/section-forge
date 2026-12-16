"""Design review support: full-page screenshots and the measurable half of docs/design-principles.md.
The judgement half (hierarchy, rhythm, distinctiveness, the Rams test) is written by the agent into review.md under
"## Judgement" after looking at the screenshots; re-running keeps that section."""

from __future__ import annotations

import json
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
    result = {"project": project_dir.name, "screens": {}, "metrics": {}}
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
            page.add_style_tag(content="*,*::before,*::after{animation:none!important;transition:none!important}")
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
    L += ["", "## Sections (1440)", "", "| # | section | height | background |", "|---|---|---|---|"]
    L += [f"| {i + 1} | {s['id']} | {s['h']} px | `{s['bg']}` |" for i, s in enumerate(d["sections"])]
    L += ["", "## Design system", ""] + [f"- **{k}:** {v}" for k, v in system["why"].items()]
    return "\n".join(L) + "\n"
