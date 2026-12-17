"""Verify a spec: render its grey-box at every breakpoint, wireframe it exactly like the source was wireframed at
capture time, and compare the two wireframes (layout-edge %, SSIM, pixel %)."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from playwright.sync_api import sync_playwright

from section_forge.capture.diff import compare
from section_forge.capture.section import VIEWPORT_HEIGHT, _js

from .greybox import greybox_html


@dataclass
class Thresholds:
    """Grey-box and source wireframes are drawn by the same script from the same boxes, so a faithful spec matches
    closely; these limits leave room for sub-pixel text ink and transforms, not for a moved or missing element."""
    max_edge_pct: float = 1.0       # whole image
    max_tile_edge_pct: float = 20.0  # worst 48×48 CSS px tile
    min_ssim: float = 0.98


def verify_spec(spec: dict, capture_dir: str | Path, thresholds: Thresholds | None = None, dpr: float | None = None) -> dict:
    t = thresholds or Thresholds()
    capture_dir = Path(capture_dir)
    capture = json.loads((capture_dir / "capture.json").read_text(encoding="utf-8"))
    dpr = dpr or capture["meta"].get("dpr", 2)
    out = capture_dir / "verify"
    out.mkdir(exist_ok=True)
    wire = _js("wireframe.js")
    report = {"capture": str(capture_dir), "method": "wireframe: source vs grey-box", "thresholds": vars(t),
              "breakpoints": {}, "passed": True}
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        for bp in spec["layout"]:
            src = capture["breakpoints"].get(bp, {}).get("wireframe")
            if not src:
                report["breakpoints"][bp] = {"passed": False, "error": "no source wireframe: re-capture with this version"}
                report["passed"] = False
                continue
            page_path = out / f"greybox-{bp}.html"
            html = greybox_html(spec, bp)
            page_path.write_text(html, encoding="utf-8")   # kept for inspection
            ctx = browser.new_context(viewport={"width": int(bp), "height": VIEWPORT_HEIGHT.get(int(bp), 900)}, device_scale_factor=dpr)
            page = ctx.new_page()
            # The grey-box is self-contained, so load it as content: a file:// URL fails past Windows' 260-character
            # path limit when the capture lives under a long project path.
            page.set_content(html, wait_until="load")
            page.evaluate(wire, {"selector": "#sf-root", "on": True, "bg": spec["layout"][bp].get("background")})
            shot = out / f"wire-{bp}.png"
            page.locator("#sf-root").screenshot(path=str(shot), animations="disabled")
            ctx.close()
            # Edges may move 1 CSS px (dpr device px): boxes are exact, text ink and skewed pseudos are not.
            d = compare(capture_dir / src, shot, out / f"diff-{bp}.png", tolerance_px=max(1, round(dpr)), tile_px=round(48 * dpr))
            # Allow 2 CSS px of size difference (sub-pixel layout rounding).
            off = max(abs(d.size_a[0] - d.size_b[0]), abs(d.size_a[1] - d.size_b[1])) / dpr
            ok = d.passed(t.max_edge_pct, t.min_ssim) and d.tile_edge_pct <= t.max_tile_edge_pct and off <= 2
            report["breakpoints"][bp] = {"diff": d.to_dict(), "passed": ok}
            report["passed"] &= ok
        browser.close()
    (out / "verify-report.json").write_text(json.dumps(report, indent=1), encoding="utf-8")
    return report
