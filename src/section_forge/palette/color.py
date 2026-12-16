"""Colour maths for palettes: OKLCH (perceptual), WCAG contrast, palette features."""

from __future__ import annotations

import math
import re

HEX = re.compile(r"^#?([0-9a-fA-F]{3}|[0-9a-fA-F]{6})$")


def hex_to_rgb(h: str) -> tuple[int, int, int]:
    m = HEX.match(h.strip())
    if not m:
        raise ValueError(f"Not a hex colour: {h!r}")
    s = m[1] if len(m[1]) == 6 else "".join(c * 2 for c in m[1])
    return int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16)


def rgb_to_hex(rgb) -> str:
    return "#" + "".join(f"{max(0, min(255, round(v))):02x}" for v in rgb)


def _lin(c: float) -> float:
    c /= 255
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def _gamma(c: float) -> float:
    c = max(0.0, min(1.0, c))
    return 255 * (12.92 * c if c <= 0.0031308 else 1.055 * c ** (1 / 2.4) - 0.055)


def relative_luminance(h: str) -> float:
    r, g, b = (_lin(v) for v in hex_to_rgb(h))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a: str, b: str) -> float:
    """WCAG 2.x contrast ratio, 1–21."""
    la, lb = sorted((relative_luminance(a), relative_luminance(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def to_oklch(h: str) -> tuple[float, float, float]:
    """(L 0–1, C ~0–0.37, hue degrees)."""
    r, g, b = (_lin(v) for v in hex_to_rgb(h))
    l = 0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b
    m = 0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b
    s = 0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b
    l, m, s = (math.copysign(abs(x) ** (1 / 3), x) for x in (l, m, s))
    L = 0.2104542553 * l + 0.7936177850 * m - 0.0040720468 * s
    A = 1.9779984951 * l - 2.4285922050 * m + 0.4505937099 * s
    B = 0.0259040371 * l + 0.7827717662 * m - 0.8086757660 * s
    return L, math.hypot(A, B), math.degrees(math.atan2(B, A)) % 360


def from_oklch(L: float, C: float, H: float) -> str:
    a, b = C * math.cos(math.radians(H)), C * math.sin(math.radians(H))
    l = (L + 0.3963377774 * a + 0.2158037573 * b) ** 3
    m = (L - 0.1055613458 * a - 0.0638541728 * b) ** 3
    s = (L - 0.0894841775 * a - 1.2914855480 * b) ** 3
    r = 4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s
    g = -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s
    bb = -0.0041960863 * l - 0.7034186147 * m + 1.7076147010 * s
    return rgb_to_hex((_gamma(r), _gamma(g), _gamma(bb)))


def hue_distance(a: float, b: float) -> float:
    d = abs(a - b) % 360
    return min(d, 360 - d)


def is_warm(hue: float) -> bool:
    """Reds, oranges, yellows (OKLCH hue ≈ 0–110° and 330–360°)."""
    return hue < 110 or hue >= 330


def features(palette: list[str]) -> dict:
    """What a palette is like, independent of where it came from."""
    lch = [to_oklch(c) for c in palette]
    chromatic = [(L, C, H) for L, C, H in lch if C >= 0.04]
    Ls = [L for L, _, _ in lch]
    warm = [C for L, C, H in chromatic if is_warm(H)]
    hues = [H for _, _, H in chromatic]
    spread = max((hue_distance(a, b) for i, a in enumerate(hues) for b in hues[i + 1:]), default=0.0)
    return {
        "lightness_mean": sum(Ls) / len(Ls), "lightness_range": max(Ls) - min(Ls),
        "chroma_mean": sum(C for _, C, _ in lch) / len(lch), "chroma_max": max(C for _, C, _ in lch),
        "chromatic_count": len(chromatic),
        "warmth": (sum(warm) / sum(C for _, C, _ in chromatic)) if chromatic else 0.5,   # 0 cool … 1 warm
        "hue_spread": spread,
        "max_contrast": max(contrast(a, b) for i, a in enumerate(palette) for b in palette[i + 1:]) if len(palette) > 1 else 1.0,
    }


def harmony(palette: list[str]) -> str:
    hues = [H for _, C, H in (to_oklch(c) for c in palette) if C >= 0.04]
    if len(hues) <= 1:
        return "neutral" if not hues else "monochrome"
    spread = max(hue_distance(a, b) for i, a in enumerate(hues) for b in hues[i + 1:])
    if spread < 25:
        return "monochrome"
    if spread < 70:
        return "analogous"
    if spread > 150:
        return "complementary"
    return "triadic-ish"
