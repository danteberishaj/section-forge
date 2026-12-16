import json

import numpy as np
import pytest
from PIL import Image, ImageDraw, ImageFilter

from section_forge.image_audit import audit_image, audit_manifest

PALETTE = ["#0b0b0f", "#f5f3ee", "#ff5a1f"]


def checks(result):
    return {c.id: c.status for c in result.checks}


@pytest.fixture(scope="module")
def images(tmp_path_factory):
    d = tmp_path_factory.mktemp("imgs")
    rng = np.random.default_rng(1)
    w, h = 2560, 1440
    x = np.linspace(0, 160, w)[None, :, None]
    y = np.linspace(0, 140, h)[:, None, None]
    base = np.concatenate([np.broadcast_to(x, (h, w, 1)), np.broadcast_to(y, (h, w, 1)), np.full((h, w, 1), 120.0)], axis=2)
    arr = np.clip(base + rng.uniform(0, 90, (h, w, 1)), 0, 255).astype(np.uint8)
    arr[::40, :, :] = 250  # fine detail lines
    photo = Image.fromarray(arr, "RGB")

    exif = Image.Exif()
    exif[0x8298] = "test copyright"
    photo.save(d / "hero-sharp.jpg", quality=85, exif=exif)
    photo.filter(ImageFilter.GaussianBlur(12)).save(d / "hero-blurry.jpg", quality=85)
    photo.resize((800, 600)).save(d / "small-4x3.jpg", quality=85)

    logo = Image.new("RGB", (400, 120), "white")
    ImageDraw.Draw(logo).rectangle((20, 30, 380, 90), fill="#111111")
    logo.save(d / "logo.png")

    Image.new("RGBA", (120, 40), "#ff5a1f").save(d / "mark.png")
    (d / "mark.svg").write_text('<svg xmlns="http://www.w3.org/2000/svg" width="120" height="40"><rect width="120" height="40" fill="#ff5a1f"/></svg>')
    (d / "broken.jpg").write_bytes(b"not an image")
    return d


def test_sharp_hero_passes_resolution_and_sharpness(images):
    r = audit_image(images / "hero-sharp.jpg", role="hero", min_width=2400, aspect="16:9", palette=PALETTE, rights="owned")
    c = checks(r)
    assert c["resolution"] == "pass"
    assert c["aspect"] == "pass"
    assert c["sharpness"] == "pass"
    assert c["metadata"] == "warn"  # EXIF present
    assert c["rights"] == "pass"
    assert r.status != "fail"


def test_blurry_photo_fails_sharpness(images):
    r = audit_image(images / "hero-blurry.jpg", role="content")
    assert checks(r)["sharpness"] == "fail"


def test_small_image_fails_resolution_after_crop(images):
    r = audit_image(images / "small-4x3.jpg", role="hero", min_width=2400, aspect="16:9")
    c = checks(r)
    assert c["aspect"] == "warn"  # 4:3 → 16:9 keeps 75%
    assert c["resolution"] == "fail"


def test_aspect_crop_too_large_fails(images):
    r = audit_image(images / "hero-sharp.jpg", aspect="9:16")
    assert checks(r)["aspect"] == "fail"


def test_logo_png_is_not_called_blurry(images):
    r = audit_image(images / "logo.png", role="logo")
    c = checks(r)
    assert c["sharpness"] == "info"
    assert c["vector"] == "warn"
    assert c["transparency"] == "warn"
    assert "exposure" not in c


def test_flat_graphic_skips_sharpness_and_export_rules_apply(images):
    r = audit_image(images / "mark.png", role="content", stage="export")
    c = checks(r)
    assert c["sharpness"] == "info"
    assert c["format"] == "warn"
    assert c["weight"] == "pass"


def test_export_weight_budget(images):
    r = audit_image(images / "hero-sharp.jpg", role="hero", stage="export")
    assert checks(r)["weight"] == "fail"


def test_svg_size_read(images):
    r = audit_image(images / "mark.svg", role="logo")
    assert (r.width, r.height, r.format) == (120, 40, "svg")
    assert r.status in ("pass", "info")


def test_unreadable_file_fails(images):
    r = audit_image(images / "broken.jpg")
    assert checks(r)["readable"] == "fail"


def test_manifest_and_unknown_rights(images):
    manifest = images / "manifest.json"
    manifest.write_text(json.dumps({
        "palette": PALETTE,
        "images": [
            {"file": "hero-sharp.jpg", "slot": "home.hero", "role": "hero", "min_width": 2400, "aspect": "16:9", "rights": "owned"},
            {"file": "small-4x3.jpg", "slot": "home.alt", "role": "hero", "rights": "unknown"},
        ],
    }))
    results = audit_manifest(manifest)
    assert [r.slot for r in results] == ["home.hero", "home.alt"]
    assert checks(results[1])["rights"] == "fail"
    assert "palette" in checks(results[0])
