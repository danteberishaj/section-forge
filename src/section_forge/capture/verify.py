"""Verify a rebuilt section against its capture: screenshots per breakpoint + element-box and timing checks."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from section_forge.capture.diff import compare
from section_forge.capture.section import CaptureOptions, capture_section

BOX_TOLERANCE_PX = 2
TIMING_TOLERANCE = 0.10


@dataclass
class VerifyThresholds:
    max_edge_pct: float = 3.0
    min_ssim: float = 0.90
    box_px: float = BOX_TOLERANCE_PX
    timing: float = TIMING_TOLERANCE


def _section_box_by_heading(tree: dict) -> dict[str, dict]:
    """Key boxes by element text, so original and rebuild can be matched without shared ids."""
    out = {}
    stack = [tree]
    while stack:
        n = stack.pop()
        if n.get("text"):
            out.setdefault(n["text"][:60], n["box"])
        stack.extend(n.get("children", []))
    return out


def verify(original_dir: str | Path, rebuild_url: str, selector: str, out_dir: str | Path | None = None,
           thresholds: VerifyThresholds | None = None) -> dict:
    t = thresholds or VerifyThresholds()
    original_dir = Path(original_dir)
    orig = json.loads((original_dir / "capture.json").read_text(encoding="utf-8"))
    bps = tuple(int(b) for b in orig["breakpoints"])
    out_dir = Path(out_dir or original_dir / "verify")
    rebuild = capture_section(rebuild_url, selector, out_dir,
                              CaptureOptions(breakpoints=bps, dpr=orig["meta"].get("dpr", 2), states=False, a11y=False,
                                             stress=False, respect_robots=False))
    report: dict = {"original": str(original_dir), "rebuild": str(rebuild.dir), "breakpoints": {}, "passed": True}

    for bp in map(str, bps):
        o_bp, r_bp = orig["breakpoints"][bp], rebuild.data["breakpoints"][bp]
        d = compare(original_dir / o_bp["screenshot"], rebuild.dir / r_bp["screenshot"], rebuild.dir / f"diff-{bp}.png")
        ob, rb = _section_box_by_heading(o_bp["tree"]), _section_box_by_heading(r_bp["tree"])
        box_misses = []
        for key, box in ob.items():
            if key in rb:
                delta = max(abs(box[k] - rb[key][k]) for k in ("x", "y", "w", "h"))
                if delta > t.box_px:
                    box_misses.append({"text": key, "original": box, "rebuild": rb[key], "max_delta": delta})
            else:
                box_misses.append({"text": key, "missing": True})
        ok = d.passed(t.max_edge_pct, t.min_ssim) and not box_misses
        report["breakpoints"][bp] = {"diff": d.to_dict(), "box_misses": box_misses[:30], "box_checked": len(ob), "passed": ok}
        report["passed"] &= ok

    # Animation timings: match WAAPI/CSS animations by name + keyframe props.
    timing_misses = []
    o_anims = orig.get("motion", {}).get("animations", [])
    r_anims = rebuild.data.get("motion", {}).get("animations", [])
    for a in o_anims:
        match = next((b for b in r_anims if b["name"] == a["name"]), None)
        if not match:
            timing_misses.append({"name": a["name"], "missing": True})
            continue
        for k in ("duration", "delay"):
            x, y = a["timing"].get(k), match["timing"].get(k)
            if isinstance(x, (int, float)) and isinstance(y, (int, float)) and x and abs(x - y) / x > t.timing:
                timing_misses.append({"name": a["name"], k: [x, y]})
        if a["timing"].get("easing") != match["timing"].get("easing"):
            timing_misses.append({"name": a["name"], "easing": [a["timing"].get("easing"), match["timing"].get("easing")]})
    report["timing_misses"] = timing_misses
    report["passed"] &= not timing_misses
    (out_dir / "verify-report.json").write_text(json.dumps(report, indent=1), encoding="utf-8")
    return report
