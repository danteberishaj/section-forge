"""Expressiveness: how bold a section looks, from its screenshot (no model, no API).

Measured on the section's first screen (up to 0.9 × its width tall), so a long section is judged by what greets you:

- scale      gradient energy that survives downscaling to 40 px wide, ÷ the energy at 320 px. Big type and big shapes
             keep their edges; body copy and small UI blur away. Independent of contrast, so a pale giant wordmark counts.
- big_forms  the same idea with thresholded edges (strong, large shapes)
- colour     colourfulness (Hasler & Süsstrunk)
- tonal      spread of light and dark across a 6 × 6 grid, plus overall contrast
- asym       how unevenly visual weight sits left vs right
- focus      how concentrated the edges are (one big focal thing vs an even spread of cards)
- fine       fine-detail density (kept for diagnostics; not scored)

A section's score is the weighted mean of its *percentile* on each measure across the whole library, so 0.7 means
"bolder than ~70% of what we have", whatever the library holds. Calibrated by eye on 273 Framer sections (Dec 2026):
the top holds giant-type and colour-block set pieces ("most ordered", CITRUS, a staircase of stats), the bottom holds
logo rows, centred FAQs and dark three-card grids. It is a prior: the agent's own tags win (`set-piece`, `plain`).
"""

from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
from PIL import Image

KEYS = ("scale", "big_forms", "colour", "tonal", "asym", "focus", "fine")
WEIGHTS = {"scale": 0.30, "big_forms": 0.15, "colour": 0.25, "tonal": 0.05, "asym": 0.10, "focus": 0.15}
SET_PIECE = 0.65      # at or above: a set piece (a section people remember)
PLAIN = 0.35          # below: plain (fine in moderation, deadly in runs)
TAG_SET_PIECE, TAG_PLAIN = "set-piece", "plain"


def raw_features(path: str | Path) -> np.ndarray:
    img = Image.open(path).convert("RGB")
    w, h = img.size
    crop = img.crop((0, 0, w, max(1, min(h, int(w * 0.9)))))
    ch = crop.size[1]
    grey = crop.convert("L")

    def grad(width: int, resample=Image.BOX) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        a = np.asarray(grey.resize((width, max(8, round(width * ch / w))), resample), dtype=np.float32) / 255
        return np.abs(np.diff(a, axis=1)), np.abs(np.diff(a, axis=0)), a

    fx, fy, fine_img = grad(320, Image.BILINEAR)
    cx, cy, coarse = grad(40, Image.BILINEAR)
    fine_e = ((fx > 0.08).mean() + (fy > 0.08).mean()) / 2
    coarse_e = ((cx > 0.12).mean() + (cy > 0.12).mean()) / 2
    big_forms = coarse_e / (fine_e + 0.02)

    bx, by, _ = grad(320)
    sx, sy, _ = grad(40)
    fine_energy = (bx.mean() + by.mean()) / 2
    coarse_energy = (sx.mean() + sy.mean()) / 2 * 40 / 320
    scale = coarse_energy / (fine_energy + 1e-4)

    gh, gw = coarse.shape
    cells = [coarse[i * gh // 6:(i + 1) * gh // 6, j * gw // 6:(j + 1) * gw // 6].mean() for i in range(6) for j in range(6)]
    tonal = (np.percentile(cells, 90) - np.percentile(cells, 10)) + fine_img.std()

    rgb = np.asarray(crop.resize((160, max(8, round(160 * ch / w)))), dtype=np.float32) / 255
    rg = rgb[..., 0] - rgb[..., 1]
    yb = 0.5 * (rgb[..., 0] + rgb[..., 1]) - rgb[..., 2]
    colour = math.sqrt(rg.std() ** 2 + yb.std() ** 2) + 0.3 * math.sqrt(rg.mean() ** 2 + yb.mean() ** 2)

    e = fx[:-1, :] + fy[:, :-1]
    col = e.mean(axis=0)
    half = len(col) // 2
    asym = abs(col[:half].sum() - col[half:].sum()) / (col.sum() + 1e-6)
    cells4 = np.array([e[i * e.shape[0] // 4:(i + 1) * e.shape[0] // 4, j * e.shape[1] // 4:(j + 1) * e.shape[1] // 4].mean()
                       for i in range(4) for j in range(4)])
    focus = cells4.std() / (cells4.mean() + 1e-6)
    return np.array([scale, big_forms, colour, tonal, asym, focus, fine_e], dtype=np.float32)


def score_raw(raw: np.ndarray, reference: np.ndarray) -> float:
    """Expressiveness 0–1 of one raw feature vector against a reference library matrix (rows = sections):
    the weighted mean of its percentile on each measure."""
    raw = np.asarray(raw, dtype=np.float32)
    n = len(reference)
    if n < 2:
        return 0.5
    pct = {k: float((reference[:, KEYS.index(k)] < raw[KEYS.index(k)]).sum()) / (n - 1) for k in WEIGHTS}
    return float(sum(WEIGHTS[k] * min(1.0, pct[k]) for k in WEIGHTS) / sum(WEIGHTS.values()))


def _tags(row_tags) -> set[str]:
    if isinstance(row_tags, dict):
        return set(row_tags.get("auto", [])) | set(row_tags.get("agent", []))
    return set(row_tags or [])


def apply_tags(score: float, tags) -> float:
    t = _tags(tags)
    if TAG_SET_PIECE in t:
        return max(score, 0.85)
    if TAG_PLAIN in t:
        return min(score, PLAIN - 0.05)
    return score


def backfill(lib, force: bool = False, log=None) -> int:
    """Compute the `expressive` vector for every section with a screenshot that lacks one. Returns how many."""
    have = set() if force else set(lib.vectors("expressive"))
    n = 0
    for r in lib.db.execute("SELECT id, screenshot FROM section WHERE screenshot IS NOT NULL").fetchall():
        if r["id"] in have:
            continue
        p = lib.abs(r["screenshot"])
        if not p or not Path(p).exists():
            continue
        lib.put_vector(r["id"], "expressive", raw_features(p))
        n += 1
    if n:
        lib.db.commit()
        if log:
            log(f"  expressiveness measured for {n} section(s)")
    return n


def reference(lib) -> np.ndarray:
    vecs = lib.vectors("expressive")
    return np.stack(list(vecs.values())) if vecs else np.zeros((0, len(KEYS)), dtype=np.float32)


def scores(lib, ids: list[str] | None = None) -> dict[str, float]:
    """Expressiveness 0–1 per section (percentile-weighted, agent tags applied). Measures missing sections first."""
    backfill(lib)
    vecs = lib.vectors("expressive")
    if not vecs:
        return {}
    ref = np.stack(list(vecs.values()))
    want = ids if ids is not None else list(vecs)
    tags = {}
    if want:
        q = f"SELECT id, tags FROM section WHERE id IN ({','.join('?' * len(want))})"
        tags = {r["id"]: json.loads(r["tags"]) if r["tags"] else {} for r in lib.db.execute(q, want).fetchall()}
    out = {}
    for i in want:
        if i in vecs:
            out[i] = round(apply_tags(score_raw(vecs[i], ref), tags.get(i)), 4)
    return out


def label(score: float) -> str:
    return "set-piece" if score >= SET_PIECE else "plain" if score < PLAIN else "steady"
