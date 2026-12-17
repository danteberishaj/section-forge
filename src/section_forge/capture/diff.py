"""Compare two screenshots: pixel difference, layout (edge) difference and SSIM."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from pathlib import Path

import numpy as np
from PIL import Image


def _box_mean(a: np.ndarray, k: int) -> np.ndarray:
    """Mean over k×k windows (valid region), via an integral image."""
    s = np.pad(a, ((1, 0), (1, 0))).cumsum(0).cumsum(1)
    return (s[k:, k:] - s[:-k, k:] - s[k:, :-k] + s[:-k, :-k]) / (k * k)


def structural_similarity(a: np.ndarray, b: np.ndarray, win: int = 7) -> float:
    """Mean SSIM of two greyscale images in 0–1 (uniform window, as scikit-image's default)."""
    if min(a.shape) < win:
        return 1.0 if np.array_equal(a, b) else 0.0
    a, b = a.astype(np.float64), b.astype(np.float64)
    c1, c2 = (0.01) ** 2, (0.03) ** 2
    ma, mb = _box_mean(a, win), _box_mean(b, win)
    n = win * win
    cov = n / (n - 1)  # sample covariance, like scikit-image
    va = (_box_mean(a * a, win) - ma * ma) * cov
    vb = (_box_mean(b * b, win) - mb * mb) * cov
    vab = (_box_mean(a * b, win) - ma * mb) * cov
    s = ((2 * ma * mb + c1) * (2 * vab + c2)) / ((ma ** 2 + mb ** 2 + c1) * (va + vb + c2))
    return float(s.mean())


def sobel(a: np.ndarray) -> np.ndarray:
    """Edge magnitude (0–~1) with 3×3 Sobel kernels; border pixels are 0."""
    out = np.zeros_like(a, dtype=np.float64)
    gx = (a[:-2, 2:] + 2 * a[1:-1, 2:] + a[2:, 2:]) - (a[:-2, :-2] + 2 * a[1:-1, :-2] + a[2:, :-2])
    gy = (a[2:, :-2] + 2 * a[2:, 1:-1] + a[2:, 2:]) - (a[:-2, :-2] + 2 * a[:-2, 1:-1] + a[:-2, 2:])
    out[1:-1, 1:-1] = np.sqrt(gx ** 2 + gy ** 2) / (4 * np.sqrt(2))
    return out


@dataclass
class DiffResult:
    pixel_pct: float      # % of pixels whose colour differs beyond the threshold
    edge_pct: float       # % of edge pixels (layout structure) that don't line up
    ssim: float           # structural similarity, 1.0 = identical
    size_a: tuple[int, int]
    size_b: tuple[int, int]
    size_mismatch: bool
    tile_edge_pct: float = 0.0   # worst local edge mismatch: % of edge pixels off in the worst tile
    tile: tuple[int, int, int] | None = None  # (x, y, size) of that tile, in image pixels

    def passed(self, max_edge_pct: float = 3.0, min_ssim: float = 0.90) -> bool:
        return self.edge_pct <= max_edge_pct and self.ssim >= min_ssim

    def to_dict(self) -> dict:
        return asdict(self)


def _load(path) -> Image.Image:
    return Image.open(path).convert("RGB")


def _pad(img: Image.Image, size: tuple[int, int]) -> np.ndarray:
    canvas = Image.new("RGB", size, (255, 255, 255))
    canvas.paste(img, (0, 0))
    return np.asarray(canvas, dtype=np.float32)


def compare(a_path: str | Path, b_path: str | Path, diff_out: str | Path | None = None, threshold: float = 0.1,
            tolerance_px: int = 1, tile_px: int = 96) -> DiffResult:
    """tolerance_px: how far (in image pixels) an edge may move and still count as lined up.
    tile_px: side of the square tiles used for the local (worst-tile) edge check; whole-image percentages dilute a
    single moved or missing element in a large section."""
    a, b = _load(a_path), _load(b_path)
    size = (max(a.width, b.width), max(a.height, b.height))
    A, B = _pad(a, size), _pad(b, size)

    # Pixel diff: colour distance normalised to 0–1 (like pixelmatch's threshold).
    dist = np.sqrt(((A - B) ** 2).sum(axis=2)) / (255 * np.sqrt(3))
    changed = dist > threshold
    pixel_pct = float(changed.mean() * 100)

    # Layout diff on edge maps, tolerant to `tolerance_px` of anti-aliasing / sub-pixel placement.
    ga, gb = A.mean(axis=2) / 255, B.mean(axis=2) / 255
    ea, eb = sobel(ga) > 0.1, sobel(gb) > 0.1
    def dilate(m):
        for _ in range(max(1, tolerance_px)):
            out = m.copy()
            out[1:, :] |= m[:-1, :]; out[:-1, :] |= m[1:, :]; out[:, 1:] |= m[:, :-1]; out[:, :-1] |= m[:, 1:]
            m = out
        return m
    edges = ea | eb
    mismatched = (ea & ~dilate(eb)) | (eb & ~dilate(ea))
    # The frame: Sobel can't see an edge on the border row, so an edge within `tolerance_px` of the frame may have
    # its counterpart just outside the other image (sub-pixel clip rounding). Such an edge has moved no more than the
    # tolerance, so it is not judged; an edge further in is judged as everywhere else.
    band = max(1, tolerance_px) + 1
    if min(edges.shape) > 2 * band:
        inner = np.zeros_like(edges)
        inner[band:-band, band:-band] = True
        edges &= inner
        mismatched &= inner
    edge_pct = float(mismatched.sum() / max(1, edges.sum()) * 100)
    tile_pct, tile = _worst_tile(mismatched, edges, tile_px)

    ssim = structural_similarity(ga, gb)

    if diff_out:
        vis = (A * 0.3 + 255 * 0.7).astype(np.uint8)
        vis[changed] = [255, 0, 80]
        Image.fromarray(vis).save(diff_out)

    return DiffResult(round(pixel_pct, 3), round(edge_pct, 3), round(ssim, 4), a.size, b.size, a.size != b.size,
                      round(tile_pct, 2), tile)


def _worst_tile(mismatched: np.ndarray, edges: np.ndarray, size: int) -> tuple[float, tuple[int, int, int] | None]:
    """Worst mismatch % over half-overlapping tiles holding enough edge pixels to judge (≥ size/2)."""
    H, W = edges.shape
    step = max(1, size // 2)
    worst, at = 0.0, None
    sm = np.pad(mismatched, ((1, 0), (1, 0))).cumsum(0).cumsum(1)
    se = np.pad(edges, ((1, 0), (1, 0))).cumsum(0).cumsum(1)
    for y in range(0, max(1, H - size + step), step):
        for x in range(0, max(1, W - size + step), step):
            y2, x2 = min(H, y + size), min(W, x + size)
            e = se[y2, x2] - se[y, x2] - se[y2, x] + se[y, x]
            if e < size // 2:
                continue
            m = sm[y2, x2] - sm[y, x2] - sm[y2, x] + sm[y, x]
            pct = m / e * 100
            if pct > worst:
                worst, at = float(pct), (x, y, size)
    return worst, at
