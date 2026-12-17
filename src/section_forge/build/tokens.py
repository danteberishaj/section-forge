"""Design-system synthesis: one token set for the whole site.

Colours come from the approved palette (never re-picked here). Type, space, radius and motion are derived from the
planned sections' specs and clamped to docs/design-principles.md (§2, §3, §7), so a page built from several sources
reads as one system. Every decision is written to plan/design-system.json with its reason, then rendered as
src/styles/tokens.css (Tailwind v4 @theme) and src/app/fonts.ts (next/font, open licences only).
"""

from __future__ import annotations

import json
import statistics as st
from pathlib import Path

from section_forge.library.db import Library

# Open-licence families (OFL), self-hosted by next/font. Personality → (family, next/font import name, notes[, extra
# next/font options]). One-weight families need their weight named; variable ones don't.
FONTS = {
    "technical-grotesk": ("Geist", "Geist", "crisp grotesk with tabular figures"),
    "neo-grotesk": ("Inter Tight", "Inter_Tight", "neutral, tight display grotesk"),
    "geometric": ("Manrope", "Manrope", "geometric, friendly"),
    "humanist-sans": ("Source Sans 3", "Source_Sans_3", "warm humanist text face"),
    "humanist-serif": ("Source Serif 4", "Source_Serif_4", "readable text serif"),
    "editorial-serif": ("Newsreader", "Newsreader", "editorial display serif"),
    "soft-serif": ("Fraunces", "Fraunces", "soft, warm display serif with character"),
    "contrast-serif": ("Playfair Display", "Playfair_Display", "high-contrast, expressive display serif (variable 400–900)"),
    "mono": ("Geist Mono", "Geist_Mono", "monospace for data"),
    "sign-serif": ("Young Serif", "Young_Serif", "warm sign-writer's serif, one weight; letter-space it in capitals for one fascia moment, mixed case elsewhere", {"weight": "400"}),
    "sturdy-grotesk": ("Archivo", "Archivo", "sturdy grotesk text face (variable 100–900)"),
    "warm-grotesk": ("Bricolage Grotesque", "Bricolage_Grotesque", "warm, characterful grotesk with optical sizes; heavy (800) and tight (-0.04 em) for title cards, mixed case (variable 200–800)"),
    "clean-sans": ("Instrument Sans", "Instrument_Sans", "clean, slightly narrow text sans with tabular figures (variable 400–700)"),
}
DEFAULT_PAIR = {"display": "technical-grotesk", "body": "humanist-sans"}

RATIO = {"dense": 1.2, "medium": 1.25, "airy": 1.25, "expressive": 1.333}
SECTION_Y = {  # padding on each side of a section; the gap between two sections is twice this (§3: 96–160 desktop, 64–96 mobile)
    "dense": ("2.5rem", "5vw", "3.5rem"), "medium": ("3rem", "5.5vw", "4.5rem"), "airy": ("3.5rem", "6vw", "5rem")}
RADII = [4, 6, 8, 12, 16, 20, 24]


def _snap(v: float, options: list[int]) -> int:
    return min(options, key=lambda o: abs(o - v))


def _rem(px: float) -> str:
    return f"{round(px / 16, 4):g}rem"


def planned_specs(lib: Library, plan: dict) -> list[tuple[dict, dict]]:
    out = []
    for page in plan["pages"]:
        for s in page["sections"]:
            row = lib.section(s["section_id"])
            if not row or not row.get("spec_path"):
                raise ValueError(f"section {s['section_id']} ({s['slot']}) has no spec: run `sf spec run` first")
            out.append((s, json.loads(Path(lib.abs(row["spec_path"])).read_text(encoding="utf-8"))))
    return out


def synthesise(project_dir: Path, overrides: dict | None = None) -> dict:
    """Derive the design system for a project from its approved palette, direction and planned specs."""
    plan_dir = project_dir / "plan"
    plan = json.loads((plan_dir / "section-plan.json").read_text(encoding="utf-8"))
    palette = json.loads((plan_dir / "palette.json").read_text(encoding="utf-8"))
    direction = json.loads((plan_dir / "direction.json").read_text(encoding="utf-8"))
    if not plan.get("approved"):
        raise ValueError("the section plan is not approved yet")
    if palette.get("status") != "approved":
        raise ValueError("the palette is not approved yet")
    o = overrides or {}
    with Library() as lib:
        specs = planned_specs(lib, plan)
    why: dict[str, str] = {}

    # Containers: the content width the sources share, inside §3's 1120–1280 px.
    widths = [sp["layout"]["1440"]["container_width"] - 2 * sp["layout"]["1440"]["content_inset"] for _, sp in specs if "1440" in sp["layout"]]
    container = int(min(1280, max(1120, round(st.median(widths) / 8) * 8))) if widths else 1200
    gutters = [sp["layout"]["390"]["content_inset"] for _, sp in specs if "390" in sp["layout"]]
    gutter = int(min(32, max(16, round(st.median(gutters) / 4) * 4))) if gutters else 20
    why["container"] = f"median source content width {round(st.median(widths)) if widths else '—'} px, clamped to 1120–1280"
    why["gutter"] = f"median mobile inset {st.median(gutters) if gutters else '—'} px, on the 4 px scale"

    # Radius: what most sources use for cards, snapped to the scale; buttons pill only if most sources' are.
    radii = [r for _, sp in specs for r in (sp["tokens"].get("radius") or []) if 0 < r < 100]
    radius = o.get("radius") or (_snap(st.median(radii), RADII) if radii else 12)
    pills = sum(1 for _, sp in specs if any(r >= 100 for r in (sp["tokens"].get("radius") or [])))
    button_radius = "999px" if pills > len(specs) / 2 else f"{max(4, radius // 2)}px"
    why["radius"] = ("override from the plan: " if o.get("radius") else "") + f"median card radius across {len(radii)} source radii → {radius}px; buttons {'pill' if button_radius == '999px' else 'half the card radius'} ({pills}/{len(specs)} sources use pills)"

    # Motion: hover from the sources' measured transitions, clamped to §7 micro-feedback; entrances 300–600.
    hov = [s["transition"]["duration_ms"] for _, sp in specs for s in sp["interactions"].get("states", [])
           if (s.get("transition") or {}).get("duration_ms", 0) > 0]   # instant changes carry no timing
    fast = int(min(150, max(100, st.median(hov)))) if hov else 140
    why["motion"] = f"median source hover {round(st.median(hov)) if hov else '—'} ms → {fast} ms (§7: 100–150); entrances 500 ms ease-out; UI 240 ms"

    # Type: ratio by density / expression, body 18 px (marketing), display from the hero's measured sizes.
    density = direction.get("density", "medium")
    ratio = o.get("ratio") or RATIO.get(density, 1.25)
    body = o.get("body_px") or 18
    hero = next((sp for s, sp in specs if s["slot"] == "hero"), None)
    hero_sizes = [t["size"] for t in (hero or {}).get("tokens", {}).get("type", {}).values() if t.get("size")]
    hero_px = max(hero_sizes) if hero_sizes else None
    display_max = o.get("display_max_px") or min(88, max(56, hero_px or 72))
    display_min = 40
    why["type"] = ("display max from the review: " if o.get("display_max_px") else "") + (f"ratio {ratio} ({density} marketing page, §2: 1.25–1.333), body {body}px; display clamps 40→{display_max}px "
                   f"(hero source's largest size {hero_px}px, kept within 56–88)")
    # Poster type for the oversize-type move (§15): a word or number set as the image. Sized by the brief's boldness;
    # safe sites don't get a separate size. Line-height tight because it is one or two words, never a paragraph.
    from section_forge.research import creative as CR
    brief_f = project_dir / "brief.json"
    boldness = CR.level(json.loads(brief_f.read_text(encoding="utf-8"))) if brief_f.exists() else CR.DEFAULT
    poster = {"safe": None, "bold": {"min_px": 64, "vw": 12, "max_px": 224}, "wild": {"min_px": 80, "vw": 16, "max_px": 288}}[boldness]
    if poster:
        why["type"] += f"; poster type {poster['min_px']}→{poster['max_px']}px at {poster['vw']}vw for oversize-type moves ({boldness})"
    pair = {**DEFAULT_PAIR, **{k: o[k] for k in ("display", "body") if o.get(k)}}
    fonts = {k: FONTS[v] for k, v in pair.items()}
    why["fonts"] = f"display {fonts['display'][0]} ({fonts['display'][2]}), body {fonts['body'][0]} ({fonts['body'][2]}): contrast in one dimension, open licences"

    steps = {"xs": -2, "sm": -1, "base": 0, "lg": 1, "xl": 2, "2xl": 3, "3xl": 4}
    sizes = {k: body * ratio ** n for k, n in steps.items()}
    sizes["xs"] = max(sizes["xs"], 13.0)   # §2: nothing a user reads below 14 px; 12–13 px only for meta
    sizes["sm"] = max(sizes["sm"], 14.0)
    sy = SECTION_Y.get(density, SECTION_Y["medium"])
    system = {
        "project": plan["project"], "density": density, "boldness": boldness, "why": why,
        "fonts": {k: {"family": f[0], "import": f[1], "generic": "serif" if "serif" in f[2] else "sans-serif",
                      **({"options": f[3]} if len(f) > 3 else {})}
                  for k, f in fonts.items()},
        "type": {"ratio": ratio, "body_px": body, "sizes_px": {k: round(v, 2) for k, v in sizes.items()},
                 "display": {"min_px": display_min, "max_px": display_max}, "poster": poster},
        "space": {"base_px": 4, "container_px": container, "gutter_px": gutter, "section_y": sy},
        "radius": {"card_px": radius, "button": button_radius},
        "motion": {"fast_ms": fast, "ui_ms": 240, "enter_ms": 500, "ease_out": "cubic-bezier(0.16, 1, 0.3, 1)",
                   "ease_in_out": "cubic-bezier(0.65, 0, 0.35, 1)", "stagger_ms": 60},
        "colors": palette["roles"] if "roles" in palette else palette.get("chosen", {}).get("roles"),
    }
    if not system["colors"]:
        raise ValueError("palette.json has no colour roles")
    return system


def token_profile(system: dict) -> dict:
    """What record_usage stores to tell this site's look apart from later builds."""
    c = system["colors"]
    def warmth(h):
        h = h.lstrip("#")[:6]
        r, b = int(h[0:2], 16), int(h[4:6], 16)
        return (r - b) / 255
    bg = _hex(c["bg"])
    return {"type_ratio": system["type"]["ratio"], "spacing_base": system["space"]["base_px"],
            "radius": system["radius"]["card_px"], "color_temp": round(warmth(bg) + warmth(_hex(c["accent"])), 3),
            "contrast": round(_ratio(_hex(c["text"]), bg), 2),
            "motion": "subtle" if system.get("boldness", "safe") == "safe" else "expressive", "dark": _rel(bg) < 0.18}


def _rel(h: str) -> float:
    h = h.lstrip("#")[:6]
    ch = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    lin = [v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in ch]
    return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]


def _ratio(a: str, b: str) -> float:
    la, lb = sorted((_rel(a), _rel(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def _hex(v) -> str:
    return v["hex"] if isinstance(v, dict) else v


def tokens_css(system: dict) -> str:
    c, t, s, r, m = system["colors"], system["type"], system["space"], system["radius"], system["motion"]
    sz = t["sizes_px"]
    d = t["display"]
    lines = ["/* Written by `sf build tokens` from plan/design-system.json (design-system synthesis). Re-run it; don't edit. */",
             "@theme {", "  --color-*: initial;"]
    for role, v in c.items():
        lines.append(f"  --color-{role}: {_hex(v)};")
    lines += ["  --color-white: #ffffff;", "  --color-transparent: transparent;", "  --color-current: currentColor;"]
    lh = {"xs": 1.5, "sm": 1.55, "base": 1.6, "lg": 1.5, "xl": 1.3, "2xl": 1.2, "3xl": 1.12}
    for k, px in sz.items():
        lines.append(f"  --text-{k}: {_rem(px)};")
        lines.append(f"  --text-{k}--line-height: {lh[k]};")
    lines += [
        f"  --text-display: clamp({_rem(d['min_px'])}, {_rem(d['min_px'] * 0.6)} + 4vw, {_rem(d['max_px'])});",
        "  --text-display--line-height: 1.02;",
        "  --text-display--letter-spacing: -0.03em;",
        *([f"  --text-poster: clamp({_rem(t['poster']['min_px'])}, {t['poster']['vw']}vw, {_rem(t['poster']['max_px'])});",
           "  --text-poster--line-height: 0.88;", "  --text-poster--letter-spacing: -0.04em;"] if t.get("poster") else []),
        f"  --text-heading: clamp({_rem(sz['xl'])}, {_rem(sz['lg'])} + 2vw, {_rem(sz['3xl'] * 1.1)});",
        "  --text-heading--line-height: 1.1;",
        "  --text-heading--letter-spacing: -0.02em;",
        "  --spacing: 0.25rem;",
        f"  --radius-card: {r['card_px']}px;",
        f"  --radius-inner: {max(4, r['card_px'] - 6)}px;",
        f"  --radius-button: {r['button']};",
        f"  --ease-out: {m['ease_out']};",
        f"  --ease-in-out: {m['ease_in_out']};",
        "}",
        "@theme inline {",
        f"  --font-display: var(--font-display-face), {_fallback(system['fonts']['display'])};",
        f"  --font-body: var(--font-body-face), {_fallback(system['fonts']['body'])};",
        "}",
        ":root {",
        f"  --container: {s['container_px']}px;",
        f"  --gutter: clamp({s['gutter_px']}px, 4vw, 40px);",
        f"  --section-y: clamp({s['section_y'][0]}, {s['section_y'][1]}, {s['section_y'][2]});",
        f"  --duration-fast: {m['fast_ms']}ms;",
        f"  --duration-ui: {m['ui_ms']}ms;",
        f"  --duration-enter: {m['enter_ms']}ms;",
        f"  --stagger: {m['stagger_ms']}ms;",
        "  --focus-width: 2px;",
        "  --focus-offset: 3px;",
        "  --scroll-offset: 88px;",
        "}",
    ]
    return "\n".join(lines) + "\n"


def _fallback(font: dict) -> str:
    if font.get("generic") == "serif":
        return "ui-serif, Georgia, serif"
    return "ui-sans-serif, system-ui, sans-serif"


def fonts_ts(system: dict) -> str:
    f = system["fonts"]
    imports = sorted({f["display"]["import"], f["body"]["import"]})
    out = ["// Written by `sf build tokens`: open-licence families, self-hosted at build time by next/font.",
           f"import {{ {', '.join(imports)} }} from \"next/font/google\";", ""]
    for role in ("display", "body"):
        extra = "".join(f", {k}: {json.dumps(v)}" for k, v in f[role].get("options", {}).items())
        out.append(f"const {role} = {f[role]['import']}({{ subsets: [\"latin\"]{extra}, display: \"swap\", variable: \"--font-{role}-face\" }});")
    out += ["", "export const fontVariables = `${display.variable} ${body.variable}`;", ""]
    return "\n".join(out)


def write(project_dir: Path, overrides: dict | None = None) -> dict:
    """Overrides given once (e.g. --radius 16 from the plan) are kept in design-system.json and reused on later runs."""
    prev = project_dir / "plan" / "design-system.json"
    kept = json.loads(prev.read_text(encoding="utf-8")).get("overrides", {}) if prev.exists() else {}
    overrides = {**kept, **(overrides or {})}
    system = synthesise(project_dir, overrides)
    system["overrides"] = overrides
    system["token_profile"] = token_profile(system)
    (project_dir / "plan" / "design-system.json").write_text(json.dumps(system, indent=1, ensure_ascii=False), encoding="utf-8")
    app = project_dir / "app"
    if app.exists():
        (app / "src" / "styles" / "tokens.css").write_text(tokens_css(system), encoding="utf-8")
        (app / "src" / "app" / "fonts.ts").write_text(fonts_ts(system), encoding="utf-8")
    return system
