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


def compare(a_path: str | Path, b_path: str | Path, diff_out: str | Path | None = None, threshold: float = 0.1) -> DiffResult:
    a, b = _load(a_path), _load(b_path)
    size = (max(a.width, b.width), max(a.height, b.height))
    A, B = _pad(a, size), _pad(b, size)

    # Pixel diff: colour distance normalised to 0–1 (like pixelmatch's threshold).
    dist = np.sqrt(((A - B) ** 2).sum(axis=2)) / (255 * np.sqrt(3))
    changed = dist > threshold
    pixel_pct = float(changed.mean() * 100)

    # Layout diff on edge maps, tolerant to 1 px of anti-aliasing.
    ga, gb = A.mean(axis=2) / 255, B.mean(axis=2) / 255
    ea, eb = sobel(ga) > 0.1, sobel(gb) > 0.1
    def dilate(m):
        out = m.copy()
        out[1:, :] |= m[:-1, :]; out[:-1, :] |= m[1:, :]; out[:, 1:] |= m[:, :-1]; out[:, :-1] |= m[:, 1:]
        return out
    edges = ea | eb
    mismatched = (ea & ~dilate(eb)) | (eb & ~dilate(ea))
    edge_pct = float(mismatched.sum() / max(1, edges.sum()) * 100)

    ssim = structural_similarity(ga, gb)

    if diff_out:
        vis = (A * 0.3 + 255 * 0.7).astype(np.uint8)
        vis[changed] = [255, 0, 80]
        Image.fromarray(vis).save(diff_out)

    return DiffResult(round(pixel_pct, 3), round(edge_pct, 3), round(ssim, 4), a.size, b.size, a.size != b.size)
