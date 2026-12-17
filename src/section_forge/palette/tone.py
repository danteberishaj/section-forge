"""Tone profile: what the site's colours must feel like, as numbers a palette can be scored against.

Built from the brief (brand mood, avoid, tone sentence, brand colours) and the design direction (direction.json tags,
direction.md signature). The direction wins where they disagree.
"""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field

from section_forge.research.brief import MOOD_WORDS

from .color import to_oklch

# Extra words that only matter for colour.
COLOUR_WORDS = {
    "kind": ["warm", "muted"], "plain": ["muted"], "honest": ["muted"], "specific": ["muted"], "soft": ["muted", "light"],
    "earthy": ["warm", "muted"], "natural": ["warm", "muted"], "organic": ["warm", "muted"], "fresh": ["light", "cool"],
    "clinical": ["cool", "light"], "futuristic": ["dark", "cool", "vivid"], "nocturnal": ["dark"], "sunny": ["warm", "light", "vivid"],
    "luxurious": ["dark", "muted"], "youthful": ["vivid"], "confident": ["balanced-colour"], "neutral": ["muted"],
}

CALM = {"calm", "quiet", "minimal", "precise", "premium", "elegant", "refined", "serious", "trustworthy", "editorial", "plain", "kind"}
LOUD = {"bold", "loud", "playful", "vibrant", "energetic", "youthful", "colourful", "colorful", "dynamic"}


@dataclass
class ToneProfile:
    surface: str = "light"                 # light | dark
    surface_l: float = 0.965               # target OKLCH lightness of the main surface
    chroma: str = "balanced"               # muted | balanced | vivid (accent strength)
    accent_c: tuple[float, float] = (0.12, 0.19)
    warmth: float = 0.5                    # 0 cool … 1 warm
    neutral_tint: float = 0.012            # chroma of tinted neutrals
    accents: int = 1                       # how many accent hues the site may use
    harmony: list[str] = field(default_factory=lambda: ["monochrome", "analogous", "complementary"])
    text_contrast: float = 7.0             # body text on surface (WCAG), at least
    anchors: list[str] = field(default_factory=list)   # brand colours that must survive
    families: list[str] = field(default_factory=list)  # colour families the direction asks for (Design Seeds tags)
    words: list[str] = field(default_factory=list)     # where the profile came from
    avoid: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)


def _tags_for(words: list[str]) -> list[str]:
    out = []
    for w in words:
        for t in MOOD_WORDS.get(w, []) + COLOUR_WORDS.get(w, []):
            if t not in out:
                out.append(t)
    return out


def _words(text: str | None) -> list[str]:
    return re.findall(r"[a-z]+", (text or "").lower())


def tone_profile(brief: dict, direction: dict | None = None) -> ToneProfile:
    b = brief.get("brand") or {}
    mood = [w.lower() for w in b.get("mood") or []]
    tone_words = [w for w in _words(brief.get("tone")) if w in MOOD_WORDS or w in COLOUR_WORDS]
    words = mood + [w for w in tone_words if w not in mood]
    want = list((direction or {}).get("mood_tags") or []) or _tags_for(words)
    avoid = list((direction or {}).get("avoid_tags") or []) or _tags_for([w.lower() for w in b.get("avoid") or []])
    avoid = [t for t in avoid if t not in want]
    p = ToneProfile(words=words, avoid=avoid, anchors=[c for c in b.get("colors") or []],
                    families=[str(x).lower() for x in (direction or {}).get("colour_families") or []])

    # Surface: explicit tag, else the brand's lightest/darkest anchor, else light.
    if "dark" in want or ("light" in avoid and "light" not in want):
        p.surface = "dark"
    elif "light" not in want and p.anchors:
        ls = [to_oklch(c)[0] for c in p.anchors]
        if max(ls) < 0.5:
            p.surface = "dark"
    p.surface_l = 0.965 if p.surface == "light" else 0.18
    # A light brand neutral (e.g. cream) is the surface itself.
    if p.anchors:
        near = [to_oklch(c) for c in p.anchors]
        cand = [L for L, C, _ in near if C < 0.05 and ((p.surface == "light" and L > 0.85) or (p.surface == "dark" and L < 0.3))]
        if cand:
            p.surface_l = cand[0]

    # An explicit direction tag beats words picked out of the brief's prose.
    balanced = "balanced-colour" in ((direction or {}).get("mood_tags") or [])
    if "vivid" in want or not balanced and "vivid" not in avoid and LOUD & set(words):
        p.chroma, p.accent_c = "vivid", (0.18, 0.28)
    elif "muted" in want or "vivid" in avoid:
        p.chroma, p.accent_c = "muted", (0.09, 0.17)

    warm, cool = "warm" in want or "warm" in tone_words, "cool" in want
    if "cool" in avoid:
        warm = True
    if "warm" in avoid:
        cool = True
    p.warmth = 0.8 if warm and not cool else 0.2 if cool and not warm else 0.5
    p.neutral_tint = 0.006 if p.chroma == "muted" and not warm else 0.014

    loud = bool(LOUD & set(words)) and "vivid" not in avoid and not balanced
    p.accents = 2 if loud else 1
    p.harmony = ["complementary", "triadic-ish", "analogous"] if loud else ["monochrome", "analogous", "complementary"]
    if "airy" in want or CALM & set(words):
        p.text_contrast = 7.0
    return p
