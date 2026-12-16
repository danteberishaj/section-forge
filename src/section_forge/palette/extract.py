"""Palette from an image: designer swatches when the image has them, else the image's dominant colours."""

from __future__ import annotations

from pathlib import Path

import numpy as np
from PIL import Image

from .color import rgb_to_hex, to_oklch


def _oklab(rgb: np.ndarray) -> np.ndarray:
    c = rgb / 255.0
    lin = np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
    m1 = np.array([[0.4122214708, 0.5363325363, 0.0514459929], [0.2119034982, 0.6806995451, 0.1073969566], [0.0883024619, 0.2817188376, 0.6299787005]])
    lms = np.cbrt(lin @ m1.T)
    m2 = np.array([[0.2104542553, 0.7936177850, -0.0040720468], [1.9779984951, -2.4285922050, 0.4505937099], [0.0259040371, 0.7827717662, -0.8086757660]])
    return lms @ m2.T


def _merge(colours: list[tuple[np.ndarray, float]], min_dist: float) -> list[tuple[np.ndarray, float]]:
    """Merge colours closer than min_dist in OKLab, weighting by share."""
    out: list[list] = []
    for rgb, w in sorted(colours, key=lambda x: -x[1]):
        lab = _oklab(rgb[None, :])[0]
        for o in out:
            if np.linalg.norm(o[2] - lab) < min_dist:
                o[0] = (o[0] * o[1] + rgb * w) / (o[1] + w)
                o[1] += w
                o[2] = _oklab(o[0][None, :])[0]
                break
        else:
            out.append([rgb.astype(float), w, lab])
    return [(o[0], o[1]) for o in out]


def _runs(row: np.ndarray, tol: float, min_w: int) -> list[tuple[int, int]]:
    """Spans of near-constant colour along one pixel row."""
    out, start = [], 0
    for x in range(1, len(row) + 1):
        if x == len(row) or np.abs(row[x] - row[start]).max() > tol:
            if x - start >= min_w:
                out.append((start, x))
            start = x
    return out


def swatch_strip(img: Image.Image, tol: float = 10.0) -> list[tuple[str, float]]:
    """A row of 3–10 swatch chips (the usual palette-card layout: photo above, chips below, gutters between).

    Scans rows, keeps those that split into the same number of wide flat runs, and takes each column's median colour,
    so a logo or label printed on one chip doesn't change its colour.
    """
    a = np.asarray(img.convert("RGB"), dtype=float)
    h, w = a.shape[:2]
    min_w = max(8, w // 14)
    rows: dict[int, list[tuple[int, list[tuple[int, int]]]]] = {}
    for y in range(0, h, max(1, h // 200)):
        r = [(x0, x1) for x0, x1 in _runs(a[y], tol, min_w) if not (a[y, x0:x1].mean(0) > 245).all()]  # white gutters/margins
        if 3 <= len(r) <= 10 and sum(x1 - x0 for x0, x1 in r) > 0.6 * w:
            rows.setdefault(len(r), []).append((y, r))
    if not rows:
        return []
    n, hits = max(rows.items(), key=lambda kv: len(kv[1]))
    if len(hits) < 5:
        return []
    cols = []
    for i in range(n):
        x0 = int(np.median([r[i][0] for _, r in hits]))
        x1 = int(np.median([r[i][1] for _, r in hits]))
        px = np.concatenate([a[y, x0:x1] for y, _ in hits])
        cols.append((np.median(px, axis=0), (x1 - x0) / w))
    return [(rgb_to_hex(c), round(s, 4)) for c, s in cols]


def swatches(img: Image.Image, tile: int = 12, flat_std: float = 3.0, min_share: float = 0.004) -> list[tuple[str, float]]:
    """Colours of flat rectangular areas (swatch chips, solid panels). Empty when the image has none."""
    a = np.asarray(img.convert("RGB").resize((min(img.width, 600), round(img.height * min(img.width, 600) / img.width))), dtype=float)
    h, w = a.shape[0] // tile * tile, a.shape[1] // tile * tile
    t = a[:h, :w].reshape(h // tile, tile, w // tile, tile, 3).swapaxes(1, 2).reshape(-1, tile * tile, 3)
    flat = t.std(axis=1).max(axis=1) < flat_std
    if flat.sum() < 6:
        return []
    means = t[flat].mean(axis=1)
    total = len(t)
    merged = _merge([(m, 1 / total) for m in means], 0.03)
    return [(rgb_to_hex(c), round(s, 4)) for c, s in merged if s >= min_share]


def dominant(img: Image.Image, k: int = 6, iters: int = 12, seed: int = 0) -> list[tuple[str, float]]:
    """k-means in OKLab on a small copy (photos, screenshots without swatches)."""
    small = img.convert("RGB")
    small.thumbnail((120, 120))
    px = np.asarray(small, dtype=float).reshape(-1, 3)
    lab = _oklab(px)
    rng = np.random.default_rng(seed)
    # k-means++ init
    centers = [lab[rng.integers(len(lab))]]
    for _ in range(k - 1):
        d = np.min(((lab[:, None, :] - np.array(centers)[None]) ** 2).sum(-1), axis=1)
        centers.append(lab[rng.choice(len(lab), p=d / d.sum())] if d.sum() > 0 else lab[rng.integers(len(lab))])
    centers = np.array(centers)
    for _ in range(iters):
        assign = ((lab[:, None, :] - centers[None]) ** 2).sum(-1).argmin(1)
        for j in range(k):
            if (assign == j).any():
                centers[j] = lab[assign == j].mean(0)
    assign = ((lab[:, None, :] - centers[None]) ** 2).sum(-1).argmin(1)
    out = []
    for j in range(k):
        members = px[assign == j]
        if len(members):
            out.append((members.mean(0), len(members) / len(px)))
    return [(rgb_to_hex(c), round(s, 4)) for c, s in _merge(out, 0.04)]


def palette_from_image(path: str | Path, max_colours: int = 6) -> dict:
    img = Image.open(path)
    strip = swatch_strip(img)
    if strip:
        method, cols = "strip", strip[:max_colours + 2]
    else:
        sw = swatches(img)
        method = "swatches" if len(sw) >= 3 else "dominant"
        cols = sorted(sw if method == "swatches" else dominant(img), key=lambda x: -x[1])[:max_colours]
    cols.sort(key=lambda x: -to_oklch(x[0])[0])  # light → dark, the way palettes are read
    return {"colors": [c for c, _ in cols], "shares": [s for _, s in cols], "method": method}
