"""section-plan.md (for the user's approval) and image-report.md (media needs vs the user's assets)."""

from __future__ import annotations

from pathlib import Path

from PIL import Image


def thumbnail(src: str | None, out: Path, width: int = 640, max_h: int = 560) -> str | None:
    if not src or not Path(src).exists():
        return None
    im = Image.open(src).convert("RGB")
    h = round(im.height * width / im.width)
    im = im.resize((width, h), Image.LANCZOS).crop((0, 0, width, min(h, max_h)))
    out.parent.mkdir(parents=True, exist_ok=True)
    im.save(out, quality=80)
    return out.name


def section_plan_md(plan: dict, brief: dict, plan_dir: Path, research: dict | None = None, direction_md: str | None = None) -> str:
    p = brief["product"]
    lines = [f"# Section plan: {p['name']}", "",
             f"**Status:** {plan.get('status', 'draft')} · **approved:** {'yes' if plan.get('approved') else 'no'}  ",
             f"**Goal:** {brief.get('goal', '—')} · **audience:** {brief.get('audience', '—')}", ""]
    d = plan.get("direction") or {}
    lines += ["## Direction", "",
              f"- Mood tags: {', '.join(d.get('mood_tags') or []) or '—'}; avoid: {', '.join(d.get('avoid_tags') or []) or '—'}"
              + (f"; density: {d['density']}" if d.get("density") else ""), ""]
    if direction_md:
        lines += ["See [direction.md](direction.md).", ""]
    cr = plan.get("creative") or {}
    if cr:
        lines += ["## Concept and boldness", "",
                  f"- **Boldness:** {cr.get('boldness', 'bold')} · **concept:** {cr.get('concept_name') or 'none yet (run `sf research concept`)'}"
                  + (" · see [concept.md](concept.md)" if cr.get("concept") else ""),
                  f"- **Set pieces:** {cr.get('set_pieces', 0)} (needs {cr.get('required_set_pieces', 0)})"]
        for sw in cr.get("swaps") or []:
            lines.append(f"- Swapped {sw['slot']} for boldness ({sw['rule']}): `{sw['from']}` → `{sw['to']}`, "
                         f"expressive {sw['expressive'][0]:.2f} → {sw['expressive'][1]:.2f}, score −{sw['score_cost']:.2f}")
        for u in cr.get("unmet") or []:
            lines.append(f"- ⚠ {u}")
        lines.append("")
    for page in plan["pages"]:
        secs = page["sections"]
        lines += [f"## Page `{page['route']}`", "", "**Arc:** " + " → ".join(s["slot"] for s in secs), "",
                  f"**Sources:** {len({s['source_site'] for s in secs})} sites for {len(secs)} sections", ""]
        for i, s in enumerate(secs):
            thumb = thumbnail(s.get("screenshot"), plan_dir / "thumbs" / f"{i:02d}-{s['slot']}.jpg")
            score = f"rubric {s['score']:.0f}" if s.get("score") is not None else f"retrieval {s['retrieval_score']:+.2f} (not yet scored)"
            lines += [f"### {i + 1}. {s['slot']}: {s['question']}", ""]
            if thumb:
                lines += [f"![{s['slot']}](thumbs/{thumb})", ""]
            lines += [f"- **Section:** `{s['section_id']}` ({s['archetype']}) from {s.get('source_template') or s['source_site']} · {score} · {s['depth']}",
                      f"- **Fit:** {s['fit_notes']}"]
            if s.get("content_mapping"):
                lines.append("- **Content:** " + " · ".join(f"{k}: {v}" for k, v in s["content_mapping"].items()))
            if s.get("creative"):
                c = s["creative"]
                lines.append(f"- **Expressive:** {c['expressive']:.2f} ({c['label']})" + (f" · moves: {', '.join(c['moves'])}" if c.get("moves") else ""))
            if s.get("variation_operators"):
                lines.append("- **Operators:** " + ", ".join(s["variation_operators"]))
            media = [m for m in s.get("media") or [] if m.get("count")]
            if media:
                lines.append("- **Images:** " + "; ".join(
                    f"{m['count']} × {m['kind']} {'✓ available' if m['have'] else ('optional, none supplied' if m.get('optional') else '✗ missing')}" for m in media))
            if s.get("risks"):
                lines.append("- **Risks:** " + "; ".join(s["risks"]))
            if s.get("alternates"):
                lines.append("- **Alternates:** " + ", ".join(f"`{a}`" for a in s["alternates"]))
            lines.append("")
    n = plan["novelty"]
    lines += ["## Novelty", "",
              f"- Score **{n['score']:.2f}** vs threshold {n['threshold']} → {'passed' if n['passed'] else 'NOT passed'}"
              + (f" (closest past build: {n['closest_project']})" if n.get("closest_project") else f" (compared with {n.get('compared', 0)} past builds)")]
    for r in n.get("rounds") or []:
        if r.get("swapped"):
            lines.append(f"- Round {r['round']}: novelty {r['novelty']:.2f}, swapped `{r['swapped']['section_id']}` out of {r['swapped']['slot']}")
    for prob in n.get("rule_problems") or []:
        lines.append(f"- Rule problem: {prob}")
    if plan.get("unfilled"):
        lines += ["", "**Unfilled slots:** " + ", ".join(f"{u['slot']} ({u['reason']})" for u in plan["unfilled"])]
    if plan.get("dropped_slots"):
        lines += ["", "**Left out (no content in the brief):** " + ", ".join(d["slot"] for d in plan["dropped_slots"])]
    if research:
        lines += ["", "## Research", "",
                  f"- Gaps before crawling: {', '.join(research['gaps_before']) or 'none'}",
                  f"- Templates crawled: {research['crawled_templates']} in {len(research['crawl_rounds'])} round(s)",
                  f"- Gaps left: {', '.join(research['gaps_after']) or 'none'}"]
    lines += ["", "Approve this plan (or name the sections to change) before reverse-engineering starts.", ""]
    return "\n".join(lines)


def image_report_md(plan: dict, brief: dict) -> str:
    a = brief.get("assets") or {}
    lines = ["# Image report (fit mode, from the plan)", "",
             f"Assets folder: `{a.get('folder', '—')}` · images listed: {len(a.get('images') or [])} · "
             f"product screenshots available: {'yes' if a.get('product_screenshots_available') else 'no'} · "
             f"generation allowed: {'yes, each image approved by you' if a.get('generation_allowed') else 'no'}", "",
             "| Section | Needs | Status | Option |", "|---|---|---|---|"]
    for page in plan["pages"]:
        for s in page["sections"]:
            for m in s.get("media") or []:
                if not m.get("count"):
                    continue
                if m["have"]:
                    status, option = "available", "run `sf image-audit files` on the final files (resolution, aspect, weight)"
                elif m.get("optional"):
                    status, option = "optional, none", "text-only variant (initials or no avatar)"
                else:
                    status = "missing"
                    option = {"photo": "shoot or license photos; else a typographic variant",
                              "product-ui": "capture real product screens",
                              "project": "collect project images; else a text-led case list",
                              "logo": "ask for SVG logos and permission"}.get(m["kind"], "source it")
                lines.append(f"| {page['route']} {s['slot']} | {m['count']} × {m['kind']} | {status} | {option} |")
    lines += ["", "Never ship placeholders. Missing images are resolved before the build (image-audit pre-build mode).", ""]
    return "\n".join(lines)
