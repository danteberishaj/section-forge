"""Pre-build export: turn approved source images into the web set.

AVIF + WebP at the standard widths (capped at the source width, never upscaled), sRGB, metadata stripped.
Writes `<out>/<stem>-<w>.{avif,webp}` and returns an index the builder imports (`images.json`):
{stem: {"width", "height", "widths": [...], "alt", "focal_point"}}.
"""
from __future__ import annotations

import io
import os
import json
from pathlib import Path

from PIL import Image, ImageCms

from .files import BUDGET_KB

WIDTHS = [480, 768, 1024, 1440, 1920, 2560]
QUALITY = {"avif": 55, "webp": 78}       # starting quality
FLOOR = {"avif": 38, "webp": 58}         # never compress below this: drop the width instead


def widths_for(source_width: int, max_width: int | None = None) -> list[int]:
    cap = min(source_width, max_width or source_width)
    out = [w for w in WIDTHS if w <= cap]
    if not out or out[-1] < cap and cap not in out:
        out.append(cap)
    return out


def _srgb(im: Image.Image) -> Image.Image:
    icc = im.info.get("icc_profile")
    if icc:
        src = ImageCms.ImageCmsProfile(io.BytesIO(icc))
        im = ImageCms.profileToProfile(im, src, ImageCms.createProfile("sRGB"), outputMode="RGB")
    return im.convert("RGB")


def _encode(frame: Image.Image, fmt: str, budget_kb: float | None) -> tuple[bytes, int]:
    """Encode at the starting quality, stepping down to the floor until it fits the budget."""
    q = QUALITY[fmt]
    while True:
        buf = io.BytesIO()
        frame.save(buf, fmt.upper(), quality=q)  # fresh save: no EXIF/GPS/XMP carried over
        data = buf.getvalue()
        if budget_kb is None or len(data) / 1024 <= budget_kb or q <= FLOOR[fmt]:
            return data, q
        q = max(FLOOR[fmt], q - 6)


def export_image(src: str | Path, out_dir: str | Path, stem: str | None = None, max_width: int | None = None,
                 role: str | None = None) -> dict:
    src, out_dir = Path(src), Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    stem = stem or src.stem
    budget = BUDGET_KB.get(role or "content", 150)
    with Image.open(src) as raw:
        im = _srgb(raw)
    by_fmt: dict[str, list[int]] = {fmt: [] for fmt in QUALITY}
    files, dropped = [], []
    for w in widths_for(im.width, max_width):
        h = round(im.height * w / im.width)
        frame = im if w == im.width else im.resize((w, h), Image.Resampling.LANCZOS)
        for fmt in QUALITY:
            data, q = _encode(frame, fmt, budget)
            if len(data) / 1024 > budget:
                dropped.append(f"{w}.{fmt}")   # over budget at the quality floor: this format stops below this width
                continue
            p = out_dir / f"{stem}-{w}.{fmt}"
            p.write_bytes(data)
            files.append({"file": str(p), "width": w, "format": fmt, "quality": q, "kb": round(len(data) / 1024)})
            by_fmt[fmt].append(w)
    if not any(by_fmt.values()):
        raise ValueError(f"{src.name}: no width fits the {budget} KB budget for role {role or 'content'}")
    widths = sorted(set(w for ws in by_fmt.values() for w in ws))
    return {"width": im.width, "height": im.height, "widths": widths, "by_format": by_fmt, "files": files, "dropped": dropped}


def export_manifest(manifest: str | Path, out_dir: str | Path) -> dict:
    """Export every image in a manifest whose rights are known; write `images.json` next to the output."""
    manifest = Path(manifest)
    doc = json.loads(manifest.read_text(encoding="utf-8"))
    index, exported = {}, []
    for item in doc["images"]:
        if item.get("rights", "unknown") == "unknown":
            raise ValueError(f"{item['file']}: rights unknown, confirm with the user before exporting")
        src = (manifest.parent / item["file"]).resolve()
        stem = item.get("name") or Path(item["file"]).stem
        max_w = item.get("max_width")
        r = export_image(src, out_dir, stem, max_w, item.get("role"))
        index[stem] = {"width": r["width"], "height": r["height"], "widths": r["widths"], "by_format": r["by_format"],
                       "alt": item.get("alt", ""), "focal_point": item.get("focal_point"), "dropped": r["dropped"]}
        for f in r["files"]:
            exported.append({"file": os.path.relpath(Path(f["file"]).resolve(), manifest.parent.resolve()).replace(os.sep, "/"), "slot": item.get("slot", ""), "role": item.get("role", "content"),
                             "rights": item["rights"], "stage": "export", "notes": f"q{f['quality']}"})
    (Path(out_dir) / "images.json").write_text(
        json.dumps({k: {kk: vv for kk, vv in v.items() if kk != "dropped"} for k, v in index.items()}, indent=1, ensure_ascii=False),
        encoding="utf-8")
    # Next to the source manifest (not in public/): what was exported, with roles, for `sf image-audit files --manifest`.
    (manifest.parent / "image-manifest.export.json").write_text(
        json.dumps({"images": exported}, indent=1, ensure_ascii=False), encoding="utf-8")
    return index
