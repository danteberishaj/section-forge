"""Build briefs: one readable page per planned section, joining the plan's decisions (fit, content, operators, risks)
with what its verified spec measured (layout per breakpoint, type ladder, slots, interactions, accessibility).
The agent writes each component from its brief and the source screenshots; it keeps structure, ratios and
interaction patterns and replaces every visual value with the project's tokens."""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

from section_forge.library.db import Library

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


def section_brief(n: int, item: dict, spec: dict, capture_dir: Path, system: dict) -> str:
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
          f"sizes `text-xs … text-3xl`, `text-heading`, `text-display` (ratio {system['type']['ratio']}).",
          f"- Space: 4 px scale, `py-[var(--section-y)]` between sections, `Container` for the {system['space']['container_px']} px width.",
          f"- Radius `rounded-card` ({system['radius']['card_px']} px) / `rounded-inner` / `rounded-button`; motion `--duration-fast`, "
          f"`--duration-ui`, `Reveal` for entrances (reduced motion handled).",
          "- Copy, images, logos and icons from the source never ship.", ""]
    return "\n".join(L)


def write_briefs(project_dir: Path) -> list[Path]:
    plan = json.loads((project_dir / "plan" / "section-plan.json").read_text(encoding="utf-8"))
    system = json.loads((project_dir / "plan" / "design-system.json").read_text(encoding="utf-8"))
    out_dir = project_dir / "build" / "briefs"
    out_dir.mkdir(parents=True, exist_ok=True)
    paths = []
    with Library() as lib:
        for n, (item, spec) in enumerate(planned_specs(lib, plan), 1):
            cap = Path(lib.abs(lib.section(item["section_id"])["capture_path"]))
            p = out_dir / f"{n:02d}-{item['slot']}.md"
            p.write_text(section_brief(n, item, spec, cap, system), encoding="utf-8")
            paths.append(p)
    return paths
