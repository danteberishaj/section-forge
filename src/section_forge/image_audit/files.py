"""File-level image audit: checks image files against the slots they will fill.

Rules and thresholds: .claude/skills/image-audit/references/image-checklist.md
"""

from __future__ import annotations

import io
import json
import math
import re
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any
from xml.etree import ElementTree

import numpy as np
from PIL import Image, ImageCms, ImageOps

Image.MAX_IMAGE_PIXELS = 200_000_000  # large hero photos are legitimate

IMAGE_EXT = {".jpg", ".jpeg", ".png", ".webp", ".avif", ".gif", ".tif", ".tiff", ".svg", ".bmp"}

# Exported-file weight budgets in KB, by role.
BUDGET_KB = {
    "hero": 250, "full-bleed": 250,
    "content": 150, "product": 150, "proof": 150, "mood": 150, "human": 150, "decorative": 150,
    "thumbnail": 40, "avatar": 40,
    "logo": 15, "icon": 15,
}
PHOTO_ROLES = {"hero", "full-bleed", "content", "mood", "human", "proof", "thumbnail", "avatar", "decorative"}
MODERN_FORMATS = {"avif", "webp", "svg"}
RIGHTS_OK = {"owned", "licensed", "generated", "user-supplied"}

SHARP_BLUR = 30  # Laplacian variance below this: fail
SHARP_SOFT = 80  # below this: warn

SEVERITY = {"pass": 0, "info": 1, "warn": 2, "fail": 3}


@dataclass
class Check:
    id: str
    status: str
    message: str
    value: Any = None


@dataclass
class ImageResult:
    file: str
    status: str = "pass"
    slot: str | None = None
    role: str | None = None
    width: int | None = None
    height: int | None = None
    format: str | None = None
    bytes: int = 0
    has_alpha: bool = False
    dominant: list[dict] | None = None
    checks: list[Check] = field(default_factory=list)

    def add(self, id: str, status: str, message: str, value: Any = None) -> None:
        self.checks.append(Check(id, status, message, value))
        if SEVERITY[status] > SEVERITY[self.status]:
            self.status = status

    def to_dict(self) -> dict:
        return asdict(self)


# ---------- colour helpers ----------

def hex_to_rgb(hex_: str) -> tuple[int, int, int]:
    h = hex_.lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    n = int(h[:6], 16)
    return (n >> 16) & 255, (n >> 8) & 255, n & 255


def rgb_to_hex(rgb) -> str:
    return "#" + "".join(f"{int(round(v)):02x}" for v in rgb)


def rgb_to_lab(rgb) -> tuple[float, float, float]:
    def lin(v):
        v /= 255
        return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4

    r, g, b = (lin(float(c)) for c in rgb)
    x = (r * 0.4124 + g * 0.3576 + b * 0.1805) / 0.95047
    y = r * 0.2126 + g * 0.7152 + b * 0.0722
    z = (r * 0.0193 + g * 0.1192 + b * 0.9505) / 1.08883

    def f(t):
        return math.copysign(abs(t) ** (1 / 3), t) if t > 0.008856 else 7.787 * t + 16 / 116

    fx, fy, fz = f(x), f(y), f(z)
    return 116 * fy - 16, 500 * (fx - fy), 200 * (fy - fz)


def delta_e(a, b) -> float:
    la, lb = rgb_to_lab(a), rgb_to_lab(b)
    return math.dist(la, lb)


def parse_aspect(value) -> float | None:
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return float(value)
    m = re.match(r"^\s*(\d+(?:\.\d+)?)\s*[:/x]\s*(\d+(?:\.\d+)?)\s*$", str(value))
    return float(m[1]) / float(m[2]) if m else float(value)


# ---------- analysis ----------

def _flatten_on_white(img: Image.Image) -> Image.Image:
    if img.mode in ("RGBA", "LA") or (img.mode == "P" and "transparency" in img.info):
        rgba = img.convert("RGBA")
        bg = Image.new("RGBA", rgba.size, (255, 255, 255, 255))
        return Image.alpha_composite(bg, rgba).convert("RGB")
    return img.convert("RGB")


def sharpness_and_luma(img: Image.Image) -> tuple[float, float]:
    """Variance of the Laplacian on a 512 px wide greyscale copy, and mean luminance 0–1."""
    grey = _flatten_on_white(img).convert("L")
    if grey.width > 512:
        grey = grey.resize((512, max(1, round(grey.height * 512 / grey.width))), Image.Resampling.LANCZOS)
    a = np.asarray(grey, dtype=np.int32)
    luma = float(a.mean()) / 255
    if a.shape[0] < 3 or a.shape[1] < 3:
        return 0.0, luma
    lap = a[:-2, 1:-1] + a[2:, 1:-1] + a[1:-1, :-2] + a[1:-1, 2:] - 4 * a[1:-1, 1:-1]
    return float(lap.var()), luma


def dominant_colours(img: Image.Image, k: int = 5) -> tuple[list[dict], bool]:
    """Top colours (4-bit buckets) and whether the image is a flat graphic."""
    small = img.convert("RGBA")
    small.thumbnail((64, 64))
    px = np.asarray(small, dtype=np.uint32).reshape(-1, 4)
    px = px[px[:, 3] >= 128]
    if len(px) == 0:
        return [], True
    keys = ((px[:, 0] >> 4) << 8) | ((px[:, 1] >> 4) << 4) | (px[:, 2] >> 4)
    uniq, inverse, counts = np.unique(keys, return_inverse=True, return_counts=True)
    order = np.argsort(-counts)
    total = len(px)
    top8_share = counts[order[:8]].sum() / total
    colours = []
    for idx in order[:k]:
        members = px[inverse == idx][:, :3]
        mean = members.mean(axis=0)
        colours.append({"rgb": mean.tolist(), "hex": rgb_to_hex(mean), "share": round(counts[idx] / total, 3)})
    return colours, bool(top8_share > 0.9)


def _svg_size(path: Path) -> tuple[int | None, int | None]:
    try:
        root = ElementTree.parse(path).getroot()
    except ElementTree.ParseError:
        return None, None

    def num(v):
        m = re.match(r"^\s*(\d+(?:\.\d+)?)", v or "")
        return int(float(m[1])) if m else None

    w, h = num(root.get("width")), num(root.get("height"))
    if (w is None or h is None) and root.get("viewBox"):
        parts = root.get("viewBox").replace(",", " ").split()
        if len(parts) == 4:
            w, h = int(float(parts[2])), int(float(parts[3]))
    return w, h


def _is_srgb(img: Image.Image) -> tuple[bool, str]:
    if img.mode == "CMYK":
        return False, "CMYK"
    icc = img.info.get("icc_profile")
    if not icc:
        return True, "sRGB (no profile, assumed)"
    try:
        desc = ImageCms.getProfileDescription(ImageCms.ImageCmsProfile(io.BytesIO(icc))).strip()
    except Exception:
        return True, "embedded profile (unreadable)"
    return ("srgb" in desc.lower() or "iec61966" in desc.lower()), desc


# ---------- main audit ----------

def audit_image(
    file: str | Path,
    *,
    slot: str | None = None,
    role: str | None = None,
    min_width: int | None = None,
    aspect=None,
    palette: list[str] | None = None,
    stage: str = "source",
    rights: str | None = None,
) -> ImageResult:
    path = Path(file)
    res = ImageResult(file=str(path), slot=slot, role=role, bytes=path.stat().st_size)
    target_aspect = parse_aspect(aspect)
    is_svg = path.suffix.lower() == ".svg"
    graphic_role = role in ("logo", "icon")

    img: Image.Image | None = None
    if is_svg:
        res.format = "svg"
        res.width, res.height = _svg_size(path)
        res.has_alpha = True
    else:
        try:
            raw = Image.open(path)
            raw.load()
        except Exception as e:  # noqa: BLE001
            res.add("readable", "fail", f"Cannot read image: {e}")
            return res
        res.format = (raw.format or path.suffix.lstrip(".")).lower().replace("jpg", "jpeg")
        exif = raw.getexif()
        orientation = exif.get(274, 1) if exif else 1
        img = ImageOps.exif_transpose(raw)
        res.width, res.height = img.size
        res.has_alpha = img.mode in ("RGBA", "LA", "PA") or "transparency" in img.info

        # Animated
        frames = getattr(raw, "n_frames", 1)
        if frames > 1:
            res.add("animated", "warn", f"Animated ({frames} frames): use MP4/WebM video or animated AVIF/WebP instead of GIF")

    # Aspect ratio and the width that survives cropping to the slot.
    effective_width = res.width
    if target_aspect and not is_svg and res.width and res.height:
        ratio = res.width / res.height
        diff = abs(ratio - target_aspect) / target_aspect
        if diff <= 0.03:
            res.add("aspect", "pass", f"Aspect {ratio:.3f} matches slot {target_aspect:.3f}")
        else:
            keep = target_aspect / ratio if ratio > target_aspect else ratio / target_aspect
            if ratio > target_aspect:
                effective_width = round(res.height * target_aspect)
            msg = f"Aspect {ratio:.3f} vs slot {target_aspect:.3f}: crop keeps {keep:.0%} of the image"
            if keep >= 0.6:
                res.add("aspect", "warn", f"{msg}. Check the focal point survives.", round(keep, 3))
            else:
                res.add("aspect", "fail", f"{msg}. Too much is lost; pick another image or slot.", round(keep, 3))

    # Resolution
    if min_width and not is_svg and effective_width:
        r = effective_width / min_width
        if r >= 1:
            res.add("resolution", "pass", f"{effective_width}px wide (needs {min_width})", effective_width)
        elif r >= 1 / 1.5:
            res.add("resolution", "warn", f"{effective_width}px wide, needs {min_width}: upscaling {1 / r:.2f}× (max 1.5×) or a larger source", effective_width)
        else:
            res.add("resolution", "fail", f"{effective_width}px wide, needs {min_width}: too small (would need {1 / r:.2f}× upscale)", effective_width)

    dominants: list[dict] = []
    if img is not None:
        dominants, flat = dominant_colours(img)
        res.dominant = [{"hex": d["hex"], "share": d["share"]} for d in dominants]

        # Sharpness + exposure (photos only)
        if flat or graphic_role:
            res.add("sharpness", "info", "Flat graphic or logo: sharpness/exposure not measured; check edges by eye at 2×")
        else:
            sharp, luma = sharpness_and_luma(img)
            s = round(sharp)
            if s < SHARP_BLUR:
                res.add("sharpness", "fail", f"Looks blurry (Laplacian variance {s} < {SHARP_BLUR}). Flat illustrations can score low: check by eye.", s)
            elif s < SHARP_SOFT:
                res.add("sharpness", "warn", f"Looks soft (Laplacian variance {s} < {SHARP_SOFT}). Check by eye at rendered size.", s)
            else:
                res.add("sharpness", "pass", f"Sharp (Laplacian variance {s})", s)
            if luma < 0.08:
                res.add("exposure", "warn", f"Very dark (mean luminance {luma:.2f}). Intentional?", round(luma, 3))
            elif luma > 0.92:
                res.add("exposure", "warn", f"Very bright (mean luminance {luma:.2f}). Intentional?", round(luma, 3))
            else:
                res.add("exposure", "pass", f"Mean luminance {luma:.2f}", round(luma, 3))

        # Colour space, metadata, orientation
        srgb, desc = _is_srgb(img)
        res.add("colourspace", "pass" if srgb else "warn", f"Colour space {desc}" + ("" if srgb else ": convert to sRGB"))
        if exif and len(exif):
            gps = 34853 in exif
            res.add("metadata", "warn", "Contains EXIF metadata" + (" including GPS location" if gps else "") + ": strip on export")
        if orientation and orientation > 1:
            res.add("orientation", "warn", f"EXIF orientation {orientation}: apply rotation on export")

        # Logos / icons should be vector and transparent
        if graphic_role:
            res.add("vector", "warn", f"{role} should be SVG")
            if not res.has_alpha:
                res.add("transparency", "warn", f"{role} has no transparency: it will show a box on coloured surfaces")

    # Format + weight (enforced for exported files only)
    budget = BUDGET_KB.get(role or "content", 150)
    kb = res.bytes / 1024
    if stage == "export":
        if res.format not in MODERN_FORMATS and (role or "content") in PHOTO_ROLES:
            res.add("format", "warn", f"{res.format}: export photos as AVIF/WebP")
        if kb > budget:
            res.add("weight", "fail", f"{kb:.0f} KB > {budget} KB budget for role \"{role or 'content'}\"", round(kb))
        else:
            res.add("weight", "pass", f"{kb:.0f} KB (budget {budget} KB)", round(kb))
    else:
        res.add("weight", "info", f"{kb:.0f} KB source (budget after export: {budget} KB)", round(kb))

    # Palette harmony
    if dominants and palette:
        pal = [hex_to_rgb(p) for p in palette]
        share = sum(d["share"] for d in dominants) or 1e-6
        weighted = sum(d["share"] * min(delta_e(d["rgb"], p) for p in pal) for d in dominants) / share
        strict = role in ("mood", "decorative", "hero")
        status = "warn" if weighted > 40 and strict else "info"
        extra = ": colours clash with the brand; consider another image or a gentle grade" if status == "warn" else ""
        res.add("palette", status, f"Avg ΔE to brand palette {weighted:.1f}{extra}", round(weighted, 1))

    # Rights
    if rights is not None:
        if rights in RIGHTS_OK:
            res.add("rights", "pass", f"Rights: {rights}")
        else:
            res.add("rights", "fail", f"Rights unknown (\"{rights}\"): confirm with the user before use")

    return res


def collect(paths: list[str | Path]) -> list[Path]:
    out: list[Path] = []
    for p in map(Path, paths):
        if p.is_file():
            if p.suffix.lower() in IMAGE_EXT:
                out.append(p)
        elif p.is_dir():
            out.extend(sorted(f for f in p.rglob("*") if f.is_file() and f.suffix.lower() in IMAGE_EXT))
    return out


def audit_manifest(manifest_path: str | Path, palette: list[str] | None = None) -> list[ImageResult]:
    manifest_path = Path(manifest_path)
    m = json.loads(manifest_path.read_text(encoding="utf-8"))
    palette = palette or m.get("palette")
    results = []
    for entry in m.get("images", []):
        results.append(audit_image(
            manifest_path.parent / entry["file"],
            slot=entry.get("slot"), role=entry.get("role"),
            min_width=entry.get("min_width"), aspect=entry.get("aspect"),
            palette=palette, stage=entry.get("stage", "source"), rights=entry.get("rights"),
        ))
    return results


def summarise(results: list[ImageResult]) -> dict[str, int]:
    summary: dict[str, int] = {}
    for r in results:
        summary[r.status] = summary.get(r.status, 0) + 1
    return summary
