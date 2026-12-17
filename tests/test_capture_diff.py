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


def _band(path, fill_to, size=(600, 400), page="#ec3a26", fill="#2a0f2b"):
    """A dark section on a red page: the section's fill ends at row `fill_to`, the rest of the frame is page."""
    img = Image.new("RGB", size, page)
    ImageDraw.Draw(img).rectangle((0, 0, size[0], fill_to - 1), fill=fill)
    img.save(path)
    return path


def test_edge_moved_out_of_frame_within_tolerance_lines_up(tmp_path):
    # Sorbet footer at 1440: the source's fill stops 2 device px short of the frame (page colour shows below);
    # the grey-box's fill reaches the frame, so its edge is outside the image. That edge moved 2 px (= tolerance).
    a = _band(tmp_path / "a.png", 398)
    b = _band(tmp_path / "b.png", 400)
    d = compare(a, b, tolerance_px=2, tile_px=96)
    assert d.edge_pct == 0 and d.tile_edge_pct == 0


def test_edge_moved_out_of_frame_beyond_tolerance_still_fails(tmp_path):
    a = _band(tmp_path / "a.png", 392)   # 8 px short of the frame: a real gap, not rounding
    b = _band(tmp_path / "b.png", 400)
    d = compare(a, b, tolerance_px=2, tile_px=96)
    assert d.tile_edge_pct > 20 and d.edge_pct > 1
