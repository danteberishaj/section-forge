"""Score researched palettes against the tone profile, then turn the best into site colour roles that pass WCAG."""

from __future__ import annotations

from .color import contrast, features, from_oklch, harmony, hue_distance, is_warm, to_oklch
from .tone import ToneProfile

AA_TEXT, AA_LARGE, AA_UI = 4.5, 3.0, 3.0


def _dist(a: str, b: str) -> float:
    """Perceptual distance in OKLab (≈ 0.02 just noticeable, 0.1 clearly different)."""
    import math
    L1, C1, H1 = to_oklch(a)
    L2, C2, H2 = to_oklch(b)
    a1, b1 = C1 * math.cos(math.radians(H1)), C1 * math.sin(math.radians(H1))
    a2, b2 = C2 * math.cos(math.radians(H2)), C2 * math.sin(math.radians(H2))
    return math.dist((L1, a1, b1), (L2, a2, b2))


def score_palette(pal: dict, p: ToneProfile, used: set[str] = frozenset()) -> dict:
    """0–100 with the reasons, so the agent can argue with it."""
    cols = pal["colors"]
    f = features(cols)
    s, why = 0.0, []
    # 1. Surface: a colour that can be the page (25)
    Ls = [to_oklch(c)[0] for c in cols]
    best_l = min(abs(L - p.surface_l) for L in Ls)
    s += 25 * max(0.0, 1 - best_l / 0.25)
    why.append(f"surface: nearest lightness off by {best_l:.2f}")
    # 2. Chroma matches the energy of the brand (20)
    lo, hi = p.accent_c
    cm = f["chroma_max"]
    off = 0 if lo <= cm <= hi else (lo - cm if cm < lo else cm - hi)
    s += 20 * max(0.0, 1 - off / 0.08)
    why.append(f"accent chroma {cm:.2f} vs {lo:.2f}–{hi:.2f}")
    # 3. Temperature (15)
    s += 15 * (1 - abs(f["warmth"] - p.warmth))
    why.append(f"warmth {f['warmth']:.2f} vs {p.warmth:.2f}")
    # 4. Harmony type the tone allows (10)
    h = harmony(cols)
    s += 10 if h in p.harmony[:2] else 6 if h in p.harmony else 2 if h == "neutral" else 0
    why.append(f"harmony {h}")
    # 5. Holds readable text (10)
    s += 10 * min(1.0, f["max_contrast"] / p.text_contrast)
    # 6. Designers already pair the brand colours this way (20, only with anchors)
    if p.anchors:
        near = [min(_dist(a, c) for c in cols) for a in p.anchors]
        s += 20 * sum(max(0.0, 1 - d / 0.12) for d in near) / len(near)
        why.append("anchor distances " + ", ".join(f"{d:.2f}" for d in near))
    else:
        s += 10
    # 7. Brings a usable second colour (10): with brand anchors this is the research's main contribution
    if p.anchors:
        anchors_text = min(p.anchors, key=lambda a: to_oklch(a)[0]) if p.surface == "light" else max(p.anchors, key=lambda a: to_oklch(a)[0])
        accent = max(p.anchors, key=lambda a: to_oklch(a)[1])
        bg = max(p.anchors, key=lambda a: to_oklch(a)[0]) if p.surface == "light" else anchors_text
        if support_colour(cols, accent, anchors_text, bg, p):
            s += 10
        else:
            why.append("no second colour to offer")
    # Penalties
    if "vivid" in p.avoid and cm > 0.2:
        s -= 15
        why.append("too vivid for the brand")
    if "dark" in p.avoid and max(Ls) < 0.5:
        s -= 15
    if f["chromatic_count"] > (3 if p.accents > 1 else 2) and p.chroma == "muted":
        s -= 5 * (f["chromatic_count"] - 2)
        why.append(f"{f['chromatic_count']} chromatic colours for a muted brand")
    if pal["id"] in used:
        s -= 30
        why.append("used by a recent project")
    return {"score": round(max(0.0, min(100.0, s)), 1), "why": why, "harmony": h}


# ---------- roles ----------

def _push(c: str, against: str, need: float, direction: int) -> str:
    """Move lightness of c away from `against` (direction -1 darker, +1 lighter) until contrast ≥ need."""
    L, C, H = to_oklch(c)
    for _ in range(100):
        if contrast(c, against) >= need:
            return c
        L = max(0.0, min(1.0, L + 0.01 * direction))
        c = from_oklch(L, C * (0.98 if L < 0.15 or L > 0.95 else 1), H)
    return c


def _mix(a: str, b: str, t: float) -> str:
    La, Ca, Ha = to_oklch(a)
    Lb, Cb, Hb = to_oklch(b)
    if Ca < 0.02:
        Ha = Hb
    if Cb < 0.02:
        Hb = Ha
    dh = ((Hb - Ha + 180) % 360) - 180
    return from_oklch(La + (Lb - La) * t, Ca + (Cb - Ca) * t, (Ha + dh * t) % 360)


def support_colour(cols: list[str], accent: str, text: str, bg: str, p: ToneProfile) -> str | None:
    """The researched palette's best second colour: clearly apart from accent, text and page, inside the tone's chroma.

    Returned as a soft fill (tags, highlights, chart series), light on light sites and deep on dark ones, so it never
    competes with the accent for attention.
    """
    lo, hi = p.accent_c
    want_warm = p.warmth >= 0.6
    best, best_s = None, -1.0
    for c in cols:
        L, C, H = to_oklch(c)
        if C < 0.03 or _dist(c, accent) < 0.1 or _dist(c, text) < 0.12 or _dist(c, bg) < 0.05:
            continue
        s = C + (0.05 if is_warm(H) == want_warm or 0.4 < p.warmth < 0.6 else 0) + min(hue_distance(H, to_oklch(accent)[2]), 90) / 900
        if s > best_s:
            best, best_s = c, s
    if not best:
        return None
    L, C, H = to_oklch(best)
    L = max(L, 0.84) if p.surface == "light" else min(L, 0.38)
    return from_oklch(L, min(C, hi * 0.6), H)


def build_roles(pal: dict, p: ToneProfile) -> dict:
    """Site colour roles. Brand anchors fill the roles they suit; the researched palette supplies the rest."""
    cols = list(pal["colors"])
    lch = {c: to_oklch(c) for c in cols + p.anchors}
    light = p.surface == "light"
    neutrals = [c for c in p.anchors if lch[c][1] < 0.05]
    chromatic_anchors = sorted([c for c in p.anchors if lch[c][1] >= 0.05], key=lambda c: -lch[c][1])

    # Background: a brand neutral on the right side, else the palette colour nearest the target, tinted lightly.
    bg_pool = [c for c in neutrals if (lch[c][0] > 0.8) == light] or sorted(cols, key=lambda c: abs(lch[c][0] - p.surface_l))[:1]
    src = bg_pool[0]
    L, C, H = lch[src]
    bg = src if src in p.anchors else from_oklch(p.surface_l, min(C, p.neutral_tint * 2), H)

    # Text: the brand's darkest (or lightest on dark) neutral-ish colour if it reads, else from the palette.
    text_pool = [c for c in p.anchors if (lch[c][0] < 0.35) == light] or sorted(cols, key=lambda c: lch[c][0] if light else -lch[c][0])[:1]
    text = _push(text_pool[0], bg, max(p.text_contrast, AA_TEXT), -1 if light else 1)
    bL, bC, bH = to_oklch(bg)
    surface = from_oklch(bL + (-0.035 if light else 0.05), bC * 1.2, bH)
    # Muted text must read on both the page and cards: test it against whichever is closer to it.
    worst = min((bg, surface), key=lambda c: contrast(c, text))
    muted = _push(_mix(text, bg, 0.45), worst, AA_TEXT + 0.2, -1 if light else 1)
    border = from_oklch(bL + (-0.12 if light else 0.14), bC * 1.3 + 0.004, bH)

    # Accent: the brand's most chromatic colour, else the palette's, held inside the tone's chroma band.
    lo, hi = p.accent_c
    if chromatic_anchors:
        accent = chromatic_anchors[0]
    else:
        cands = [c for c in cols if lch[c][1] >= 0.05] or cols
        accent = max(cands, key=lambda c: -abs(lch[c][1] - (lo + hi) / 2))
        aL, aC, aH = lch[accent]
        accent = from_oklch(aL, max(lo, min(hi, aC)), aH)
    ink_white, ink_text = contrast(accent, "#ffffff"), contrast(accent, text)
    on_accent = "#ffffff" if ink_white >= ink_text else text
    button = accent if max(ink_white, ink_text) >= AA_TEXT else _push(accent, on_accent, AA_TEXT, -1 if on_accent == "#ffffff" else 1)
    link = _push(accent, bg, AA_TEXT, -1 if light else 1)
    strong = _push(accent, bg, AA_UI, -1 if light else 1)   # focus rings, chart marks, icons: 3:1 non-text contrast

    # Second accent from the research: a palette hue that sits apart from the accent but in an allowed harmony.
    aH = to_oklch(accent)[2]
    second = support_colour(cols, accent, text, bg, p)
    roles = {"bg": bg, "surface": surface, "border": border, "text": text, "text-muted": muted,
             "accent": accent, "accent-strong": strong, "accent-button": button, "on-accent": on_accent, "accent-text": link}
    if second:
        roles["accent-2"] = second
    roles["focus"] = strong
    # States: fixed hue families, the tone's chroma, lightness pushed until they read as text on the page.
    for name, hue in (("success", 150), ("warning", 70), ("danger", 27)):
        roles[name] = _push(from_oklch(0.55 if light else 0.75, min(0.15, hi), hue), bg, AA_TEXT, -1 if light else 1)
    # Inverted band (one dark/light section for rhythm): text colour as background.
    roles["inverse-bg"] = text
    roles["inverse-text"] = bg
    return roles


CHECKS = [  # (foreground, background, minimum, what it is)
    ("text", "bg", AA_TEXT, "body text"), ("text", "surface", AA_TEXT, "text on cards"),
    ("text-muted", "bg", AA_TEXT, "secondary text"), ("text-muted", "surface", AA_TEXT, "secondary text on cards"),
    ("on-accent", "accent-button", AA_TEXT, "button label"), ("accent-text", "bg", AA_TEXT, "links"),
    ("accent-strong", "bg", AA_UI, "focus ring / UI marks"), ("border", "bg", 1.2, "hairlines (decorative)"),
    ("inverse-text", "inverse-bg", AA_TEXT, "text in the inverted band"),
    ("accent", "inverse-bg", AA_UI, "accent on the inverted band"),
    ("text", "accent-2", AA_TEXT, "text on a support-colour fill"),
    ("success", "bg", AA_TEXT, "success message"), ("warning", "bg", AA_TEXT, "warning message"),
    ("danger", "bg", AA_TEXT, "error message"),
]


def check_roles(roles: dict, min_text: float = AA_TEXT) -> list[dict]:
    out = []
    for fg, bg, need, what in CHECKS:
        if fg in roles and bg in roles:
            r = contrast(roles[fg], roles[bg])
            need2 = max(need, min_text) if (fg, bg) == ("text", "bg") else need
            out.append({"fg": fg, "bg": bg, "ratio": round(r, 2), "min": need2, "pass": r >= need2, "use": what})
    return out


def describe(roles: dict) -> dict:
    f = features([v for k, v in roles.items() if k in ("bg", "text", "accent", "accent-2")])
    return {"temperature": "warm" if f["warmth"] >= 0.6 else "cool" if f["warmth"] <= 0.4 else "neutral",
            "accent_hue": "warm" if is_warm(to_oklch(roles["accent"])[2]) else "cool",
            "harmony": harmony([roles[k] for k in ("accent", "accent-2") if k in roles] + [roles["bg"]])}
