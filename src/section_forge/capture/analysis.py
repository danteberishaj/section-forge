"""Turn raw samples into motion, state and token summaries."""

from __future__ import annotations

import re
from collections import Counter, defaultdict

_NUM = re.compile(r"-?\d+(?:\.\d+)?(?:e-?\d+)?")


def px(value) -> float | None:
    if value is None:
        return None
    m = re.match(r"^\s*(-?\d+(?:\.\d+)?)px\s*$", str(value))
    return float(m[1]) if m else None


def motion_vector(prop: str, value: str) -> list[float]:
    """Numbers that describe a motion value: opacity, or translate/scale from a transform matrix."""
    if value in (None, "none", "normal", "auto"):
        if prop == "opacity":
            return [1.0]
        return [0.0, 0.0, 1.0] if prop == "transform" else [0.0]
    nums = [float(n) for n in _NUM.findall(str(value))]
    if prop == "transform" and str(value).startswith("matrix3d"):
        return [nums[12], nums[13], nums[0]] if len(nums) >= 16 else nums
    if prop == "transform" and str(value).startswith("matrix"):
        return [nums[4], nums[5], nums[0]] if len(nums) >= 6 else nums
    return nums or [0.0]


def _progress(prop: str, start: str, end: str, value: str) -> float | None:
    a, b, v = motion_vector(prop, start), motion_vector(prop, end), motion_vector(prop, value)
    if len(a) != len(b) or len(v) != len(a):
        return None
    deltas = [abs(y - x) for x, y in zip(a, b)]
    i = max(range(len(deltas)), key=deltas.__getitem__)
    if deltas[i] == 0:
        return None
    return round((v[i] - a[i]) / (b[i] - a[i]), 3)


def summarise_entrance(frames: list[dict], max_points: int = 20) -> list[dict]:
    """From time samples, find elements whose motion props changed, with timing and a coarse progress curve."""
    if len(frames) < 2:
        return []
    out = []
    ids = frames[0]["values"].keys()
    for el in ids:
        for prop in frames[0]["values"][el]:
            series = [(f["t"], f["values"].get(el, {}).get(prop)) for f in frames]
            values = [v for _, v in series]
            if all(v == values[0] for v in values):
                continue
            first = next(i for i, v in enumerate(values) if v != values[0])
            last = max(i for i in range(1, len(values)) if values[i] != values[i - 1])
            still = last == len(values) - 1
            start_t, end_t = series[first - 1][0], series[last][0]
            step = max(1, (last - first + 2) // max_points)
            curve = []
            for i in range(first - 1, last + 1, step):
                p = _progress(prop, values[0], values[last], values[i])
                if p is not None:
                    curve.append([series[i][0] - start_t, p])
            out.append({
                "element": el, "property": prop, "from": values[0], "to": values[-1],
                "start_ms": start_t, "end_ms": end_t, "duration_ms": end_t - start_t,
                "still_changing": still, "curve": curve,
            })
    return out


def summarise_scroll(samples: list[dict], time_driven: set[tuple[str, str]]) -> list[dict]:
    """From scroll-position samples, keep props that change with scroll (and not on their own over time)."""
    if len(samples) < 2:
        return []
    out = []
    for el in samples[0]["values"]:
        for prop in samples[0]["values"][el]:
            if (el, prop) in time_driven:
                continue
            series = [[s["progress"], s["values"].get(el, {}).get(prop)] for s in samples]
            if all(v == series[0][1] for _, v in series):
                continue
            out.append({"element": el, "property": prop, "samples": series})
    return out


def time_driven_props(a: dict, b: dict) -> set[tuple[str, str]]:
    """Props that changed between two samples taken at the same scroll position (loops, autoplay)."""
    return {(el, p) for el, props in a.items() for p, v in props.items() if b.get(el, {}).get(p) != v}


def style_delta(rest: dict, state: dict) -> dict:
    delta = {}
    for el, props in state.items():
        changed = {p: [rest.get(el, {}).get(p), v] for p, v in props.items() if rest.get(el, {}).get(p) != v}
        if changed:
            delta[el] = changed
    return delta


# ---------- tokens ----------

def _walk(node):
    yield node
    for c in node.get("children", []):
        yield from _walk(c)


def _snap4(v: float) -> float:
    s = round(v / 4) * 4
    return s if abs(s - v) <= 1 else v


def summarise_tokens(tree: dict) -> dict:
    """Raw design-token summary of one breakpoint's tree (the skill clusters and names them)."""
    text_colours, bg_colours, border_colours = Counter(), Counter(), Counter()
    type_styles: dict[tuple, dict] = {}
    spacing, radii, shadows = Counter(), Counter(), Counter()
    contrast = []

    for n in _walk(tree):
        s = n.get("styles", {})
        if n.get("text"):
            text_colours[s.get("color")] += 1
            key = (s.get("fontFamily", "").split(",")[0].strip('" '), s.get("fontSize"), s.get("fontWeight"),
                   s.get("lineHeight"), s.get("letterSpacing", "normal"), s.get("textTransform", "none"))
            entry = type_styles.setdefault(key, {"count": 0, "elements": [], "sample": n["text"][:60]})
            entry["count"] += 1
            if len(entry["elements"]) < 10:
                entry["elements"].append(n["id"])
            if "contrast" in n:
                contrast.append({"element": n["id"], "text": n["text"][:40], **n["contrast"]})
        if s.get("backgroundColor"):
            bg_colours[s["backgroundColor"]] += 1
        for side in ("Top", "Right", "Bottom", "Left"):
            w = px(s.get(f"border{side}Width"))
            if w and s.get(f"border{side}Color"):
                border_colours[s[f"border{side}Color"]] += 1
        for prop in ("paddingTop", "paddingRight", "paddingBottom", "paddingLeft", "marginTop", "marginRight",
                     "marginBottom", "marginLeft", "rowGap", "columnGap"):
            v = px(s.get(prop))
            if v and v > 0:
                spacing[_snap4(v)] += 1
        for prop in ("borderTopLeftRadius", "borderTopRightRadius", "borderBottomRightRadius", "borderBottomLeftRadius"):
            v = px(s.get(prop))
            if v:
                radii[v] += 1
        if s.get("boxShadow"):
            shadows[s["boxShadow"]] += 1

    sizes = sorted({px(k[1]) for k in type_styles if px(k[1])}, reverse=True)
    ratios = [round(sizes[i] / sizes[i + 1], 3) for i in range(len(sizes) - 1)]
    styles = [
        {"family": k[0], "size": k[1], "weight": k[2], "lineHeight": k[3], "letterSpacing": k[4], "textTransform": k[5], **v}
        for k, v in sorted(type_styles.items(), key=lambda kv: -(px(kv[0][1]) or 0))
    ]
    return {
        "colours": {"text": dict(text_colours.most_common()), "background": dict(bg_colours.most_common()),
                    "border": dict(border_colours.most_common())},
        "type_styles": styles,
        "type_scale": {"sizes_px": sizes, "ratios": ratios},
        "spacing_px": dict(sorted(spacing.items())),
        "radii_px": dict(sorted(radii.items())),
        "shadows": dict(shadows.most_common()),
        "contrast": sorted(contrast, key=lambda c: c["ratio"]),
    }


def find_node(tree: dict, element_id: str) -> dict | None:
    for n in _walk(tree):
        if n["id"] == element_id:
            return n
    return None


def ids_in(tree: dict) -> set[str]:
    return {n["id"] for n in _walk(tree)}


def group_by_element(items: list[dict]) -> dict[str, list[dict]]:
    g: dict[str, list[dict]] = defaultdict(list)
    for it in items:
        g[it["element"]].append(it)
    return dict(g)


def settle_timing(frames: list[dict]) -> dict | None:
    """When a state change started and settled, from sampled frames ({t, values}). None if nothing changed."""
    if len(frames) < 2:
        return None
    first = frames[0]["values"]
    changed = [i for i in range(1, len(frames)) if frames[i]["values"] != frames[i - 1]["values"]]
    if not changed and frames[-1]["values"] == first:
        return None
    if not changed:  # already in the end state at the first sample: effectively instant
        return {"start_ms": 0, "settle_ms": 0, "duration_ms": 0}
    start = frames[changed[0] - 1]["t"]
    settle = frames[changed[-1]]["t"]
    return {"start_ms": start, "settle_ms": settle, "duration_ms": settle - start,
            "still_changing": changed[-1] == len(frames) - 1}
