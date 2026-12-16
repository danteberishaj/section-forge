"""Local, deterministic feature vectors and similarities for sections (no model downloads, no API keys).

visual (82):    4×4 grid of mean YCbCr (48) · 4×4 grid of edge density (16) · globals (6) · saturation-weighted hue histogram (12)
structure (14): log counts of headings/images/videos/svgs/buttons/links/inputs/lists/words, aspect, h1, price, quote, details
content (9):    the shape the section can hold: headings, items, words, images, videos, buttons, inputs, price, quote
"""

from __future__ import annotations

import math

import numpy as np
from PIL import Image

GRID = 4
VISUAL_SLICES = {"colour": slice(0, 48), "edges": slice(48, 64), "globals": slice(64, 70), "hue": slice(70, 82)}
CONTENT_KEYS = ("headings", "items", "words", "images", "videos", "buttons", "inputs", "price", "quote")
BOOL_KEYS = {"price", "quote"}


# ---------------- visual ----------------

def _grid_mean(a: np.ndarray, g: int = GRID) -> np.ndarray:
    h, w = a.shape[:2]
    out = []
    for i in range(g):
        for j in range(g):
            cell = a[i * h // g:(i + 1) * h // g, j * w // g:(j + 1) * w // g]
            out.append(cell.reshape(-1, *a.shape[2:]).mean(axis=0))
    return np.array(out).reshape(-1)


def visual_features(path) -> np.ndarray:
    img = Image.open(path).convert("RGB")
    w, h = img.size
    small = img.resize((128, max(16, min(512, round(128 * h / w)))), Image.BILINEAR)
    rgb = np.asarray(small, dtype=np.float32) / 255
    ycc = np.asarray(small.convert("YCbCr"), dtype=np.float32) / 255
    hsv = np.asarray(small.convert("HSV"), dtype=np.float32) / 255
    grey = ycc[..., 0]

    colour = _grid_mean(ycc)                                          # 48
    # Edges at 256 px so thin rules and small text still count.
    big = np.asarray(img.convert("L").resize((256, max(32, min(1024, round(256 * h / w)))), Image.BILINEAR), dtype=np.float32) / 255
    gx = np.abs(np.diff(big, axis=1, prepend=big[:, :1]))
    gy = np.abs(np.diff(big, axis=0, prepend=big[:1, :]))
    edges = _grid_mean(((gx + gy) > 0.06).astype(np.float32))         # 16

    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    rg, yb = r - g, 0.5 * (r + g) - b
    colourfulness = math.sqrt(rg.std() ** 2 + yb.std() ** 2) + 0.3 * math.sqrt(rg.mean() ** 2 + yb.mean() ** 2)
    # HSV saturation is meaningless for near-black pixels (dark navy reads as "saturated"): weight it by value.
    sat, hue = hsv[..., 1] * np.clip((hsv[..., 2] - 0.15) / 0.35, 0, 1), hsv[..., 0]
    saturated = sat > 0.2
    warm = ((hue < 0.17) | (hue > 0.92)) & saturated
    cool = (hue > 0.45) & (hue < 0.75) & saturated
    temp = (warm.sum() - cool.sum()) / max(1, saturated.sum())        # −1 cool … +1 warm
    aspect = math.log(h / w) / 2                                       # ~ −0.5 … 1
    globals_ = np.array([grey.mean(), grey.std() * 2, sat.mean(), min(1.0, colourfulness * 2), (temp + 1) / 2,
                         min(1.0, max(0.0, aspect + 0.5))], dtype=np.float32)          # 6

    hist, _ = np.histogram(hue, bins=12, range=(0, 1), weights=sat)
    hist = hist / hist.sum() if hist.sum() > 0 else hist                # 12
    return np.concatenate([colour, edges, globals_, hist]).astype(np.float32)


def visual_similarity(a: np.ndarray, b: np.ndarray) -> float:
    s = VISUAL_SLICES
    d_colour = np.abs(a[s["colour"]] - b[s["colour"]]).mean() * 2.5
    d_edges = np.abs(a[s["edges"]] - b[s["edges"]]).mean() * 3
    d_glob = np.abs(a[s["globals"]] - b[s["globals"]]).mean() * 2.5
    d_hue = np.abs(a[s["hue"]] - b[s["hue"]]).sum() / 2
    d = 0.4 * min(1, d_colour) + 0.25 * min(1, d_edges) + 0.2 * min(1, d_glob) + 0.15 * min(1, d_hue)
    return float(1 - d)


def visual_tags(v: np.ndarray) -> list[str]:
    g = v[VISUAL_SLICES["globals"]]
    lum, sat, colourful, temp = g[0], g[2], g[3], g[4] * 2 - 1
    edges = v[VISUAL_SLICES["edges"]].mean()
    tags = ["dark" if lum < 0.35 else "light" if lum > 0.65 else "mid-tone"]
    tags.append("muted" if colourful < 0.12 and sat < 0.15 else "vivid" if colourful > 0.35 or sat > 0.4 else "balanced-colour")
    if sat > 0.05 or colourful > 0.1:
        tags.append("warm" if temp > 0.3 else "cool" if temp < -0.3 else "neutral-temp")
    # Calibrated on Framer templates (Dec 2026): minimal sections ~0.01–0.06, card/text-heavy grids ~0.2–0.3.
    tags.append("airy" if edges < 0.06 else "dense" if edges > 0.18 else "medium-density")
    return tags


# ---------------- structure / content ----------------

def _h3plus(outline: dict) -> int:
    return sum(1 for h in outline.get("headings", []) if (h.get("level") or 0) >= 3)


def structure_vector(outline: dict, box: dict) -> np.ndarray:
    o = outline
    counts = [len(o.get("headings", [])), o.get("images", 0), o.get("videos", 0), o.get("svgs", 0), o.get("buttons", 0),
              o.get("links", 0), o.get("inputs", 0), o.get("lists", 0), o.get("words", 0) / 10]
    aspect = math.log(max(1.0, box.get("h", 1)) / max(1.0, box.get("w", 1)))
    flags = [1.0 if o.get("h1") else 0.0, float(bool(o.get("has_price"))), float(bool(o.get("has_quote"))), float(bool(o.get("has_details")))]
    return np.array([math.log1p(c) for c in counts] + [aspect] + flags, dtype=np.float32)


def structure_similarity(a: np.ndarray, b: np.ndarray) -> float:
    d = np.minimum(np.abs(a[:9] - b[:9]) / 2.0, 1).mean() * 0.7 + min(1, abs(a[9] - b[9]) / 1.5) * 0.15 + np.abs(a[10:] - b[10:]).mean() * 0.15
    return float(1 - d)


def content_shape(outline: dict) -> dict:
    o = outline
    return {"headings": len(o.get("headings", [])), "items": max(_h3plus(o), o.get("lists", 0)), "words": o.get("words", 0),
            "images": o.get("images", 0), "videos": o.get("videos", 0), "buttons": o.get("buttons", 0),
            "inputs": o.get("inputs", 0), "price": bool(o.get("has_price")), "quote": bool(o.get("has_quote"))}


def content_vector(shape: dict) -> np.ndarray:
    return np.array([float(shape.get(k, 0)) if k in BOOL_KEYS else math.log1p(float(shape.get(k, 0))) for k in CONTENT_KEYS], dtype=np.float32)


def content_fit(wanted: dict, section_vec: np.ndarray) -> float:
    """How well a section's shape fits the slot's content. Only keys present in `wanted` count."""
    keys = [k for k in CONTENT_KEYS if k in wanted]
    if not keys:
        return 0.5
    w = content_vector(wanted)
    ds = []
    for k in keys:
        i = CONTENT_KEYS.index(k)
        if k in BOOL_KEYS:
            ds.append(0.0 if bool(wanted[k]) == bool(section_vec[i]) else 1.0)
        else:
            ds.append(min(1.0, abs(w[i] - section_vec[i]) / 2.0))
    return float(1 - sum(ds) / len(ds))


def media_tags(outline: dict) -> list[str]:
    o = outline
    if o.get("videos"):
        return ["video"]
    if o.get("images", 0) >= 1 and o.get("words", 0) < 80:
        return ["image-led"]
    if o.get("images", 0) >= 1:
        return ["mixed-media"]
    return ["text-led"]
