import copy
import json
from pathlib import Path

import pytest
from PIL import Image, ImageDraw

from section_forge.capture.diff import compare
from section_forge.research.brief import validate
from section_forge.spec.build import _stagger, build_spec, fit_easing, ratio_str, text_kind, walk
from section_forge.spec.greybox import greybox_html


# ---------- unit ----------

def test_fit_easing_recovers_ease_out():
    from section_forge.spec.build import EASINGS, _bezier

    curve = [[t * 20, _bezier(EASINGS["ease-out"], t / 30)] for t in range(31)]
    name, err = fit_easing(curve)
    assert name == "ease-out" and err < 0.01


def test_ratio_names_common_aspects():
    assert ratio_str(1600, 900) == "16:9"
    assert ratio_str(400, 300) == "4:3"
    assert ratio_str(500, 500) == "1:1"


def test_text_kinds():
    body = 16

    def n(tag, size, text="Some words here", **styles):
        return {"id": "x", "tag": tag, "text": text, "styles": {"fontSize": f"{size}px", **styles}}

    assert text_kind(n("h1", 56), body, None) == "heading"
    assert text_kind(n("p", 12, textTransform="uppercase"), body, None) == "eyebrow"
    assert text_kind(n("b", 32, text="38%"), body, None) == "stat"
    assert text_kind(n("b", 32, text="$49"), body, None) == "price"
    assert text_kind(n("a", 15), body, None) == "cta"
    assert text_kind(n("p", 16), body, None) == "body"


def test_stagger_detected_only_for_even_steps():
    even = [{"delay_ms": d, "duration_ms": 400, "properties": [{"name": "opacity"}]} for d in (0, 80, 160, 240)]
    _stagger(even)
    assert all(m["stagger_ms"] == 80 for m in even)
    uneven = [{"delay_ms": d, "duration_ms": 400, "properties": [{"name": "opacity"}]} for d in (0, 30, 400, 410)]
    _stagger(uneven)
    assert not any("stagger_ms" in m for m in uneven)


def test_greybox_borders_are_explicit_longhands():
    spec = {"id": "t", "layout": {"1440": {"background": "#fff", "structure": {
        "id": "e0", "tag": "section", "box": {"x": 0, "y": 0, "w": 100, "h": 50}, "styles": {},
        "children": [{"id": "e1", "tag": "div", "box": {"x": 10, "y": 10, "w": 20, "h": 20},
                      "styles": {"borderTopWidth": "1px", "borderTopColor": "rgb(0, 0, 0)"}}]}}}}
    html = greybox_html(spec, "1440")
    assert "border-top-width:1px;border-top-style:solid" in html
    # unrecorded sides stay 0, not the 3 px "medium" a bare border-style would give them
    assert "border-left" not in html and "border-style:" not in html


def _boxes(path, rects, size=(600, 400)):
    img = Image.new("RGB", size, "white")
    d = ImageDraw.Draw(img)
    for r in rects:
        d.rectangle(r, fill="black")
    img.save(path)


def test_worst_tile_catches_a_local_shift(tmp_path):
    many = [(x, y, x + 30, y + 20) for x in range(10, 560, 60) for y in range(10, 360, 50)]
    moved = list(many)
    moved[5] = (moved[5][0] + 12, moved[5][1], moved[5][2] + 12, moved[5][3])
    _boxes(tmp_path / "a.png", many)
    _boxes(tmp_path / "b.png", moved)
    d = compare(tmp_path / "a.png", tmp_path / "b.png", tile_px=64)
    assert d.edge_pct < 3          # the whole-image number barely moves…
    assert d.tile_edge_pct > 40    # …the worst tile does
    same = compare(tmp_path / "a.png", tmp_path / "a.png", tile_px=64)
    assert same.tile_edge_pct == 0


def test_tolerance_px_absorbs_small_offsets(tmp_path):
    _boxes(tmp_path / "a.png", [(100, 100, 200, 160)])
    _boxes(tmp_path / "b.png", [(102, 100, 202, 160)])
    assert compare(tmp_path / "a.png", tmp_path / "b.png", tolerance_px=1).edge_pct > 0
    assert compare(tmp_path / "a.png", tmp_path / "b.png", tolerance_px=2).edge_pct == 0


# ---------- capture → spec → grey-box verify (browser) ----------

@pytest.fixture(scope="module")
def captured(fixture_server, tmp_path_factory):
    from section_forge.capture.section import CaptureOptions, capture_section

    out = tmp_path_factory.mktemp("spec")
    opts = CaptureOptions(breakpoints=(1440, 768, 390), stress=False, entrance_ms=300, scroll_steps=3)
    return capture_section(f"{fixture_server}/spec/page.html", "#hero", out, opts)


@pytest.fixture(scope="module")
def spec(captured):
    return build_spec(captured.data, "fixture-hero", "hero", "fixture")


@pytest.mark.browser
def test_spec_is_schema_valid_and_carries_no_copy(spec, captured):
    assert validate(spec, "section-spec.schema.json") == []
    dump = json.dumps(spec)
    for phrase in ("Plan the week", "Start planning", "teams on board", "A planning board on a desk", "photo-400.jpg"):
        assert phrase not in dump


@pytest.mark.browser
def test_spec_content_slots_and_pseudos(spec):
    slots = {s["type"]: s for s in spec["content_slots"]}
    assert {"eyebrow", "heading", "body", "cta", "stat", "image"} <= set(slots)
    assert slots["cta"]["count"] == 2 and slots["stat"]["count"] == 3
    img = slots["image"]
    assert img["aspect_ratio"] == "4:3" and img["object_fit"] == "cover"
    assert set(img["aspect_by_breakpoint"]) == {"1440", "768", "390"}
    assert img["min_width_px"] >= 2 * max(img["rendered_width_px"].values()) - 1
    pseudo = [n for n in walk(spec["layout"]["1440"]["structure"]) if n.get("pseudo")]
    skewed = [n for n in pseudo if "matrix" in (n["styles"].get("transform") or "")]
    assert len(pseudo) == 5 and len(skewed) == 4   # the 3D button edges + the masked icon
    assert spec["layout"]["1440"]["columns"] >= 2 and spec["layout"]["390"]["columns"] == 1


@pytest.mark.browser
def test_spec_accessibility(spec):
    a = spec["accessibility"]
    assert a["headings"] and a["headings"][0]["level"] == 1
    assert len(a["focus_order"]) == 2
    assert all(c["passes"] is not False for c in a["contrast"])


@pytest.mark.browser
def test_greybox_matches_source_wireframe(spec, captured):
    from section_forge.spec.check import verify_spec

    r = verify_spec(spec, captured.dir)
    assert r["passed"], json.dumps(r["breakpoints"], indent=1)
    assert (captured.dir / "verify" / "verify-report.json").exists()


@pytest.mark.browser
@pytest.mark.parametrize("mutation", ["move", "drop", "radius"])
def test_greybox_rejects_a_wrong_spec(spec, captured, mutation):
    from section_forge.spec.check import verify_spec

    bad = copy.deepcopy(spec)
    bad["layout"] = {"1440": bad["layout"]["1440"]}
    root = bad["layout"]["1440"]["structure"]
    cta = next(n for n in walk(root) if n["tag"] == "a")
    if mutation == "move":
        cta["box"]["x"] += 6
    elif mutation == "drop":
        for n in walk(root):
            n["children"] = [c for c in n.get("children", []) if c is not cta]
    else:
        cta["styles"].update({k: "12px" for k in ("borderTopLeftRadius", "borderTopRightRadius",
                                                    "borderBottomRightRadius", "borderBottomLeftRadius")})
    assert not verify_spec(bad, captured.dir)["passed"]


@pytest.mark.browser
def test_pipeline_marks_section_verified(captured, tmp_path):
    from section_forge.library.db import Library
    from section_forge.library.ingest import ingest_capture
    from section_forge.spec.pipeline import spec_section

    with Library(tmp_path / "lib") as lib:
        sec_id = ingest_capture(lib, captured.dir, archetype="hero")
        r = spec_section(lib, sec_id, log=lambda _: None)
        row = lib.section(sec_id)
    assert r["verified"] and r["rounds"] == 1
    assert row["capture_depth"] == "verified" and row["spec_path"].endswith("spec.json")
    saved = json.loads((captured.dir / "spec.json").read_text(encoding="utf-8"))
    assert saved["verification"]["status"] == "passed"


@pytest.mark.browser
def test_transformed_leaves_masks_and_clipping_are_recorded(spec):
    root = spec["layout"]["1440"]["structure"]
    pre = [n for n in walk(root) if n.get("pre")]
    assert pre and all("transform" in n["styles"] for n in pre)           # the rotated diamond
    d = pre[0]
    assert d["box"]["w"] > d["pre"]["w"] + 3                                # bbox of a 45° square is ~1.41× wider
    assert any("no-repeat" in (n["styles"].get("backgroundRepeat") or "") for n in walk(root))
    assert any("radial-gradient" in (n["styles"].get("maskImage") or n["styles"].get("webkitMaskImage") or "")
               for n in walk(root))


def test_layer_only_transforms():
    from section_forge.spec.build import layer_only
    assert layer_only("matrix3d(1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, -0.000833333, 0, 0, 0, 1)")   # perspective only
    assert not layer_only("none")
    assert not layer_only("matrix(0.707107, -0.707107, 0.707107, 0.707107, 0, 0)")           # rotation
    assert not layer_only("matrix3d(1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 12, 0, 0, 1)")        # translates


def test_greybox_transformed_container_children_beside_it():
    from section_forge.spec.greybox import _node
    parent = {"id": "p", "box": {"x": 0, "y": 0, "w": 200, "h": 200}, "styles": {}}
    kid = {"id": "k", "box": {"x": 60, "y": 60, "w": 10, "h": 10}, "styles": {}}
    rot = {"id": "r", "box": {"x": 40, "y": 40, "w": 50, "h": 50}, "pre": {"x": 50, "y": 50, "w": 30, "h": 30},
           "styles": {"transform": "matrix(0.7, 0.7, -0.7, 0.7, 0, 0)", "opacity": "0.5"}, "children": [kid]}
    out = _node(rot, parent)
    assert 'data-id="r"' in out and "left:50.0px;top:50.0px;width:30px" in out and "transform:matrix" in out
    head, group = out.split('data-group="r"')
    assert 'data-id="k"' not in head and "opacity:0.5" in group and "left:60.0px;top:60.0px" in group


def test_capture_guarded_kills_a_stalled_child(monkeypatch):
    import section_forge.spec.pipeline as pl
    monkeypatch.setattr(pl, "_CAPTURE", "import time; time.sleep(60)")
    with pytest.raises(TimeoutError):
        pl.capture_guarded("https://example.test/", "#x", Path("."), log=lambda m: None, timeout_s=2, attempts=1)


def test_rgb_hex_reads_css_color_4_srgb():
    from section_forge.spec.build import rgb_hex
    assert rgb_hex("rgb(235, 221, 207)") == "#ebddcf"
    assert rgb_hex("color(srgb 0.921569 0.866667 0.811765)") == "#ebddcf"
    assert rgb_hex("color(srgb 0.921569 0.866667 0.811765 / 0.7)") == "#ebddcfb2"
    assert rgb_hex("transparent") is None


def test_greybox_scales_a_counter_scaled_leaf_inside_a_scaled_ancestor():
    from section_forge.spec.greybox import _transform
    n = {"pre": {"x": 0, "y": 0, "w": 36, "h": 20},
         "styles": {"width": "41.5469px", "transform": "matrix(1.15385, 0, 0, 1.15385, -20.7734, -6)", "transformOrigin": "20.7734px 23px"}}
    out = _transform(n)
    k = 36 / 41.5469
    assert f"{round(-20.7734 * k, 4)}" in out and f"{round(-6 * k, 4)}" in out and "matrix(1.15385, 0.0, 0.0, 1.15385" in out
    assert f"{round(20.7734 * k, 4)}px {round(23 * k, 4)}px" in out
    same = {"pre": {"x": 0, "y": 0, "w": 40, "h": 20}, "styles": {"width": "40px", "transform": "matrix(0.9, 0.4, -0.4, 0.9, 0, 0)", "transformOrigin": "20px 10px"}}
    assert _transform(same) == ";transform:matrix(0.9, 0.4, -0.4, 0.9, 0, 0);transform-origin:20px 10px"   # unscaled context: unchanged
