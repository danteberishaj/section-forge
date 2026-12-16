import json

import pytest

from section_forge.capture.analysis import find_node
from section_forge.capture.robots import RobotsDisallowed, check_allowed
from section_forge.capture.section import capture_section

pytestmark = pytest.mark.browser


@pytest.fixture(scope="module")
def cap(fixture_server, tmp_path_factory):
    out = tmp_path_factory.mktemp("captures")
    return capture_section(f"{fixture_server}/capture/page.html", "#features", out)


def by_class(page_tree, tag, text_part=None):
    """Find the first node with this tag (and text) in a tree."""
    stack = [page_tree]
    while stack:
        n = stack.pop(0)
        if n["tag"] == tag and (text_part is None or text_part in (n.get("text") or "")):
            return n
        stack.extend(n.get("children", []))
    return None


def test_files_written(cap):
    data = json.loads((cap.dir / "capture.json").read_text(encoding="utf-8"))
    assert set(data["breakpoints"]) == {"1440", "1024", "768", "390"}
    for bp in data["breakpoints"]:
        assert (cap.dir / "screenshots" / f"{bp}.png").stat().st_size > 1000
    assert (cap.dir / "screenshots" / "stress-320.png").exists()
    assert data["meta"]["content_hash"]


def test_layout_and_type_per_breakpoint(cap):
    desk, mob = cap.data["breakpoints"]["1440"], cap.data["breakpoints"]["390"]
    wrap_desk = next(n for n in desk["tree"]["children"] if n["styles"].get("display") == "grid")
    wrap_mob = next(n for n in mob["tree"]["children"] if n["styles"].get("display") == "grid")
    assert len(wrap_desk["styles"]["gridTemplateColumns"].split()) == 2
    assert len(wrap_mob["styles"]["gridTemplateColumns"].split()) == 1
    assert wrap_desk["styles"]["columnGap"] == "32px"

    h2 = by_class(desk["tree"], "h2")
    assert h2["styles"]["fontSize"] == "48px" and h2["level"] == 2
    assert by_class(mob["tree"], "h2")["styles"]["fontSize"] == "32px"
    assert desk["tree"]["styles"]["paddingTop"] == "96px"


def test_hidden_on_mobile(cap):
    mob = cap.data["breakpoints"]["390"]
    assert mob["hidden"], "desktop-only span should be listed as hidden at 390"
    assert by_class(mob["tree"], "span", "Chase late payments") is None
    assert by_class(cap.data["breakpoints"]["1440"]["tree"], "span", "Chase late payments")


def test_tokens_and_contrast(cap):
    tokens = cap.data["breakpoints"]["1440"]["tokens"]
    assert 48.0 in tokens["type_scale"]["sizes_px"] and 18.0 in tokens["type_scale"]["sizes_px"]
    low = [c for c in tokens["contrast"] if "Low contrast" in c["text"]]
    assert low and low[0]["ratio"] < 4.5
    assert 32.0 in tokens["spacing_px"] and 96.0 in tokens["spacing_px"]


def test_image_metadata(cap):
    img = by_class(cap.data["breakpoints"]["1440"]["tree"], "img")
    assert img["media"]["natural"] == [400, 300]
    assert img["attrs"]["alt"] == "Invoice dashboard"


def test_hover_states_css_and_js(cap):
    s = cap.data["states"]
    tree = cap.data["breakpoints"]["1440"]["tree"]
    cta = by_class(tree, "button", "Start free trial")["id"]
    card = by_class(tree, "a")["id"]
    assert "backgroundColor" in s["hover"][cta][cta]
    assert "transform" in s["hover"][card][card]  # JS-driven hover (class toggle)
    assert "150ms" in s["transitions"][cta]["duration"] or "0.15s" in s["transitions"][cta]["duration"]
    assert "transform" in s["active"][cta][cta]


def test_focus_order_and_focus_style(cap):
    a11y = cap.data["a11y"]
    names = [f["name"] for f in a11y["focus_order"]]
    assert names[0] == "Start free trial"
    assert len(a11y["focus_order"]) == 3  # cta, icon button, card link
    cta_id = a11y["focus_order"][0]["id"]
    assert a11y["focus_order"][0]["focusVisible"] is True
    assert "outlineStyle" in a11y["focus_visible_delta"][cta_id][cta_id]


def test_axe_finds_planted_issues(cap):
    ids = {v["id"] for v in cap.data["a11y"]["axe"]["violations"]}
    assert "button-name" in ids
    assert "color-contrast" in ids


def test_entrance_animation_measured(cap):
    m = cap.data["motion"]
    assert m["trigger"] == "in-view"
    card = by_class(cap.data["breakpoints"]["1440"]["tree"], "a")["id"]
    fx = [e for e in m["entrance"] if e["element"] == card and e["property"] == "opacity"]
    assert fx, m["entrance"]
    assert 400 <= fx[0]["duration_ms"] <= 900
    waapi = [a for a in m["animations"] if a["target"] == card]
    assert waapi and waapi[0]["timing"]["duration"] == 600
    assert "cubic-bezier(0.16, 1, 0.3, 1)" in waapi[0]["timing"]["easing"]


def test_css_loop_animation(cap):
    loops = [a for a in cap.data["motion"]["animations"] if a["name"] == "pulse"]
    assert loops and loops[0]["timing"]["iterations"] == "infinite" and loops[0]["timing"]["duration"] == 2000


def test_scroll_linked_effect_found_and_loop_excluded(cap):
    tree = cap.data["breakpoints"]["1440"]["tree"]
    scroll = cap.data["motion"]["scroll"]
    elements = {s["element"] for s in scroll if s["property"] == "transform"}
    parallax = [n for n in _all(tree) if n["styles"].get("backgroundColor") == "rgb(224, 231, 255)"][0]["id"]
    assert parallax in elements
    pulse = [n for n in _all(tree) if n["styles"].get("animationName") == "pulse"][0]["id"]
    assert pulse not in {s["element"] for s in scroll}


def test_no_overflow_at_320(cap):
    assert cap.data["stress"]["320"]["overflow"] is False


def test_robots_disallow(fixture_server):
    check_allowed(f"{fixture_server}/capture/page.html")
    with pytest.raises(RobotsDisallowed):
        check_allowed(f"{fixture_server}/private/page.html")


def _all(tree):
    stack = [tree]
    while stack:
        n = stack.pop()
        yield n
        stack.extend(n.get("children", []))


def test_contrast_composites_translucent_backgrounds(cap):
    pill = [c for c in cap.data["breakpoints"]["1440"]["tokens"]["contrast"] if c["text"] == "Popular plan"][0]
    assert pill["bg"] != "#ffffff" and pill["ratio"] > 10 and pill["approximate"] is False


def test_hover_timing_measured(cap):
    tree = cap.data["breakpoints"]["1440"]["tree"]
    cta = by_class(tree, "button", "Start free trial")["id"]
    card = by_class(tree, "a")["id"]
    timing = cap.data["states"]["hover_timing"]
    assert 80 <= timing[cta]["duration_ms"] <= 300, timing[cta]   # CSS 150ms
    assert 120 <= timing[card]["duration_ms"] <= 350, timing[card]  # class toggle + 200ms transition
