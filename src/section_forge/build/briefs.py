"""Build briefs: one readable page per planned section, joining the plan's decisions (fit, content, operators, risks)
with what its verified spec measured (layout per breakpoint, type ladder, slots, interactions, accessibility).
The agent writes each component from its brief and the source screenshots. The source's structure is the skeleton
(reading order, content capacity, interaction pattern); the picked concept and the section's creative moves decide how
far it is pushed (scale, overlap, rotation, colour fields, grid); every visual value comes from the project's tokens."""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

from section_forge.library.db import Library
from section_forge.research import concept as CO
from section_forge.research import creative as CR

from .tokens import planned_specs


def _layout_rows(spec: dict) -> list[str]:
    rows = ["| bp | content width | side inset | height : width | columns | background |", "|---|---|---|---|---|---|"]
    for bp, l in spec["layout"].items():
        inset = l["content_inset"]
        ok = 0 <= inset < l["container_width"] / 3
        w = f"{round(l['container_width'] - 2 * inset)} px" if ok else "— (content spans past the inset)"
        rows.append(f"| {bp} | {w} | {round(inset) if ok else '—'} px | {round(l['height'] / l['container_width'], 2)} | {l['columns']} | `{l.get('background')}` |")
    return rows


def _type_rows(spec: dict) -> list[str]:
    ts = sorted(spec["tokens"].get("type", {}).values(), key=lambda t: -t.get("size", 0))
    if not ts:
        return []
    top = ts[0]["size"] or 1
    rows = ["| size (× largest) | weight | line-height | tracking | case | uses | family kind |", "|---|---|---|---|---|---|---|"]
    for t in ts[:7]:
        rows.append(f"| {t['size']:g} px ({round(t['size'] / top, 2)}) | {t.get('weight', 400):g} | {t.get('line_height')} | {t.get('tracking')} | "
                    f"{t.get('case')} | {t.get('count')} | {t.get('family_metrics', {}).get('category', '?')} |")
    return rows


def _interactions(spec: dict) -> list[str]:
    it = spec.get("interactions") or {}
    out = []
    hov = Counter()
    for s in it.get("states", []):
        props = ", ".join(sorted((s.get("delta") or {}).keys()))
        tr = s.get("transition") or {}
        hov[(s["state"], props, tr.get("duration_ms") and round(tr["duration_ms"]))] += 1
    for (state, props, dur), n in hov.most_common(6):
        out.append(f"- {state}: {props or '—'}{f' over {dur} ms' if dur else ''} ×{n}")
    ent = it.get("entrance") or []
    if ent:
        e = ent if isinstance(ent, list) else [ent]
        kinds = Counter(", ".join(sorted(x.get("properties", {}) if isinstance(x.get("properties"), dict) else x.get("properties", []) or [])) for x in e)
        out.append(f"- entrance: {len(e)} element(s); " + "; ".join(f"{k or 'opacity/transform'} ×{n}" for k, n in kinds.most_common(3)))
    for s in (it.get("scroll") or [])[:3]:
        out.append(f"- scroll-linked: {s.get('property')} on {s.get('element')}")
    for w in it.get("widgets") or []:
        out.append(f"- widget: {w.get('kind', w) if isinstance(w, dict) else w}")
    for a in (it.get("animations") or [])[:3]:
        out.append(f"- animation: {a.get('name') or a.get('property')} ({'loop' if a.get('infinite') else 'once'})")
    return out or ["- none measured"]


def _a11y(spec: dict) -> list[str]:
    a = spec.get("accessibility") or {}
    out = [f"- landmark: `{a.get('landmark')}`; headings: " + (", ".join(f"h{h['level']}" for h in a.get("headings", [])) or "none")]
    for f in (a.get("fixes") or [])[:6]:
        out.append(f"- fix: {f.get('fix')} ({f.get('issue')})")
    fails = [c for c in a.get("contrast", []) if c.get("passes") is False]
    if fails:
        out.append(f"- source contrast fails on {len(fails)} element(s): the palette roles fix these")
    return out


def _slots(spec: dict) -> list[str]:
    out = []
    for s in spec.get("content_slots") or []:
        ln = s.get("length") or {}
        out.append(f"- {s['id']} ({s['type']}) ×{s.get('count', 1)}: {ln.get('min')}–{ln.get('max')} chars, ideal {ln.get('ideal')}"
                   + (f", {s['font_size_px']:g} px" if s.get("font_size_px") else "")
                   + (f", aspect {s.get('aspect_ratio')}" if s.get("aspect_ratio") else ""))
    return out or ["- none"]


MOTION_BY_LEVEL = {
    "safe": "Entrances with `Reveal` only; hover and press states on every control.",
    "bold": "Entrances with `Reveal` / `sv-rise`; at least one scroll moment on the page's set pieces (`sv-slide`, `sv-pop`, "
            "`sv-draw`, `sv-swing`, `sv-parallax`); hover and press states that feel physical (lift, tilt, settle).",
    "wild": "A scroll moment in most sections, staggered (`--i`); interactions with personality (toss, flip, unzoom); one "
            "signature motion repeated through the page.",
}


def concept_section(item: dict, concept: dict | None, boldness: str) -> list[str]:
    """What this section does for the concept: the moves the plan assigned, how to do each, and the guardrail."""
    cr = item.get("creative") or {}
    moves = cr.get("moves") or [m for m in item.get("variation_operators") or [] if m in CR.MOVES]
    L = ["## Concept", ""]
    if concept:
        L += [f"**{concept['name']}.** {concept['big_idea']}", "",
              f"- Type voice: {concept['type_voice']}", f"- Colour: {concept['colour_behaviour']}",
              f"- Images: {concept['image_treatment']}", f"- Motion signature: {concept['motion_signature']}", ""]
    else:
        L += ["_No concept picked (plan/concept.json): run `sf research concept` before building._", ""]
    label = cr.get("label", "steady")
    L += [f"**This section** is {label} (expressiveness {cr.get('expressive', 0.5):.2f}) at boldness **{boldness}**."
          + (" It is a set piece: make it the moment people remember." if label == "set-piece" and boldness != "safe" else ""), ""]
    if moves:
        L += ["**Moves (required):**", ""] + [f"- `{m}`: {CR.MOVES[m][0]} Guardrail: {CR.MOVES[m][1]}" for m in moves if m in CR.MOVES] + [""]
    if boldness != "safe":
        detail = cr.get("crafted_detail") or "pick one and note it in copy.ts comments: a hand-drawn underline, a stamp, a ticket edge, "             "a number set as a shape, a cursor-following label, a small surprise on hover."
        L += [f"**One crafted detail:** {detail}", ""]
    L += [f"**Motion ({boldness}):** {MOTION_BY_LEVEL.get(boldness, MOTION_BY_LEVEL['bold'])} Transform-only on scroll, nothing "
          "hidden before it animates, off under reduced motion, never on the LCP image during load (§7).", "",
          "**Structure is the skeleton.** Keep the source's reading order, content capacity and interaction pattern; the moves may "
          "change scale, overlap, rotation, colour fields and the grid.", ""]
    return L


def section_brief(n: int, item: dict, spec: dict, capture_dir: Path, system: dict, concept: dict | None = None,
                  boldness: str = CR.DEFAULT) -> str:
    shots = capture_dir / "screenshots"
    L = [f"# {n:02d} · {item['slot']}: {item.get('question', '')}", "",
         f"Source `{item['section_id']}` ({item['archetype']}) from **{item.get('source_template')}** · spec verified "
         f"{spec.get('verification', {}).get('status')} · operators: {', '.join(item.get('variation_operators') or []) or 'none'}", "",
         "## Plan", "", f"**Fit.** {item.get('fit_notes', '')}", ""]
    cm = item.get("content_mapping") or {}
    if cm:
        L += ["**Content (from the brief only).**", ""] + [f"- {k}: {v if isinstance(v, str) else json.dumps(v, ensure_ascii=False)}" for k, v in cm.items()] + [""]
    if item.get("risks"):
        L += ["**Risks.** " + "; ".join(item["risks"] if isinstance(item["risks"], list) else [item["risks"]]), ""]
    if item.get("interaction"):
        L += [f"**Interaction.** {item['interaction'] if isinstance(item['interaction'], str) else json.dumps(item['interaction'], ensure_ascii=False)}", ""]
    L += concept_section(item, concept, boldness)
    L += ["## Source screenshots (look, don't copy)", ""] + [f"- {bp}: `{shots / f'{bp}.png'}`" for bp in spec["layout"]] + [""]
    L += ["## Layout (measured)", ""] + _layout_rows(spec) + [""]
    L += ["## Type ladder (measured; rebuild with the project's scale, keep the steps between levels)", ""] + _type_rows(spec) + [""]
    L += ["## Content slots", ""] + _slots(spec) + [""]
    L += ["## Interactions", ""] + _interactions(spec) + [""]
    L += ["## Accessibility", ""] + _a11y(spec) + [""]
    cr = spec.get("critique") or {}
    if any(cr.get(k) for k in ("why_it_works", "improve", "reskin_risks")):
        L += ["## Critique", ""] + [f"- keep: {x}" for x in cr.get("why_it_works", [])] + [f"- improve: {x}" for x in cr.get("improve", [])] \
             + [f"- re-skin risk: {x}" for x in cr.get("reskin_risks", [])] + [""]
    L += ["## Re-skin rules", "",
          f"- Colours: only the palette roles (`bg-bg`, `bg-surface`, `text-text`, `text-text-muted`, `border-border`, `bg-accent-button`, "
          f"`text-accent-text`, `bg-inverse-bg`, `text-inverse-text`, `bg-accent-2` for fills). Never a source colour.",
          f"- Type: `font-display` {system['fonts']['display']['family']}, `font-body` {system['fonts']['body']['family']}; "
          f"sizes `text-xs … text-3xl`, `text-heading`, `text-display` (ratio {system['type']['ratio']})"
          + (", `text-poster` for oversize-type moves (one or two words or a number, never a sentence)." if system["type"].get("poster") else "."),
          f"- Space: 4 px scale, `py-[var(--section-y)]` between sections, `Container` for the {system['space']['container_px']} px width.",
          f"- Radius `rounded-card` ({system['radius']['card_px']} px) / `rounded-inner` / `rounded-button`; motion `--duration-fast`, "
          f"`--duration-ui`; `Reveal` and the `sv-*` scroll utilities in globals.css (CSS view timelines, reduced motion handled).",
          "- Copy, images, logos and icons from the source never ship.", ""]
    return "\n".join(L)


def write_briefs(project_dir: Path) -> list[Path]:
    plan = json.loads((project_dir / "plan" / "section-plan.json").read_text(encoding="utf-8"))
    system = json.loads((project_dir / "plan" / "design-system.json").read_text(encoding="utf-8"))
    concept = CO.picked(CO.load(project_dir / "plan"))
    brief_f = project_dir / "brief.json"
    boldness = (plan.get("creative") or {}).get("boldness") or (CR.level(json.loads(brief_f.read_text(encoding="utf-8"))) if brief_f.exists() else CR.DEFAULT)
    out_dir = project_dir / "build" / "briefs"
    out_dir.mkdir(parents=True, exist_ok=True)
    paths = []
    with Library() as lib:
        for n, (item, spec) in enumerate(planned_specs(lib, plan), 1):
            cap = Path(lib.abs(lib.section(item["section_id"])["capture_path"]))
            p = out_dir / f"{n:02d}-{item['slot']}.md"
            p.write_text(section_brief(n, item, spec, cap, system, concept, boldness), encoding="utf-8")
            paths.append(p)
    return paths
