

def test_export_fits_role_budget_and_strips_metadata(tmp_path):
    import json
    import numpy as np
    from PIL import Image
    from section_forge.image_audit.export import export_manifest
    rng = np.random.default_rng(0)
    src = tmp_path / "noisy.png"
    img = Image.fromarray(rng.integers(0, 255, (1200, 1600, 3), dtype=np.uint8))
    exif = Image.Exif(); exif[0x010F] = "SecretCam"
    img.save(src, exif=exif)
    m = tmp_path / "m.json"
    m.write_text(json.dumps({"images": [{"file": "noisy.png", "role": "thumbnail", "rights": "generated", "alt": "x"}]}))
    out = tmp_path / "out"
    idx = export_manifest(m, out)["noisy"]
    for f in out.glob("noisy-*.*"):
        assert f.stat().st_size / 1024 <= 40          # thumbnail budget, never loosened
        assert "exif" not in Image.open(f).info
    assert idx["widths"] == sorted(set(idx["by_format"]["avif"] + idx["by_format"]["webp"]))
    assert max(idx["widths"]) <= 1600                    # never upscaled
    assert (tmp_path / "image-manifest.export.json").exists()


def test_export_refuses_unknown_rights(tmp_path):
    import json
    import pytest
    from PIL import Image
    from section_forge.image_audit.export import export_manifest
    Image.new("RGB", (600, 400), "white").save(tmp_path / "a.png")
    m = tmp_path / "m.json"
    m.write_text(json.dumps({"images": [{"file": "a.png", "rights": "unknown"}]}))
    with pytest.raises(ValueError):
        export_manifest(m, tmp_path / "out")
