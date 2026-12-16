from PIL import Image, ImageDraw

from section_forge.capture.diff import compare


def _layout(path, shift=0, colour="#1d4ed8"):
    img = Image.new("RGB", (600, 400), "white")
    d = ImageDraw.Draw(img)
    d.rectangle((40 + shift, 40, 300 + shift, 90), fill="#111111")
    d.rectangle((40 + shift, 120, 560 + shift, 140), fill="#888888")
    d.rounded_rectangle((40 + shift, 300, 200 + shift, 350), radius=8, fill=colour)
    img.save(path)
    return path


def test_identical(tmp_path):
    a = _layout(tmp_path / "a.png")
    r = compare(a, a)
    assert r.pixel_pct == 0 and r.edge_pct == 0 and r.ssim == 1.0 and r.passed()


def test_colour_change_keeps_layout(tmp_path):
    a, b = _layout(tmp_path / "a.png"), _layout(tmp_path / "b.png", colour="#ff5a1f")
    r = compare(a, b)
    assert r.pixel_pct > 0
    assert r.edge_pct < 3  # same layout, different colour


def test_shifted_layout_fails(tmp_path):
    a, b = _layout(tmp_path / "a.png"), _layout(tmp_path / "b.png", shift=24)
    r = compare(a, b, tmp_path / "diff.png")
    assert r.edge_pct > 3 and not r.passed()
    assert (tmp_path / "diff.png").exists()


def test_size_mismatch(tmp_path):
    a = _layout(tmp_path / "a.png")
    Image.open(a).crop((0, 0, 600, 380)).save(tmp_path / "b.png")
    r = compare(a, tmp_path / "b.png")
    assert r.size_mismatch
