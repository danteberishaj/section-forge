"""capture.json → section spec (schemas/section-spec.schema.json).

The spec describes structure, measurements, behaviour and accessibility. It never carries the source's copy: text is
recorded as length and line count only, media as kind, size and aspect.
"""

from __future__ import annotations

import math
import re
import statistics
from collections import Counter, defaultdict
from fractions import Fraction

from section_forge.capture.analysis import px

BREAKPOINTS = ("1440", "1024", "768", "390")
RENDER_KEYS = {  # styles the grey-box needs to reproduce a breakpoint
    "backgroundColor", "backgroundImage", "backgroundSize", "backgroundPosition", "backgroundRepeat", "backgroundClip",
    "backgroundOrigin", "maskImage", "webkitMaskImage", "maskSize", "maskPosition", "maskRepeat",
    "opacity", "mixBlendMode", "filter",
    "clipPath", "zIndex", "overflowX", "overflowY", "color",
    "borderTopWidth", "borderRightWidth", "borderBottomWidth", "borderLeftWidth",
    "borderTopStyle", "borderRightStyle", "borderBottomStyle", "borderLeftStyle",
    "borderTopColor", "borderRightColor", "borderBottomColor", "borderLeftColor",
    "borderTopLeftRadius", "borderTopRightRadius", "borderBottomRightRadius", "borderBottomLeftRadius", "boxShadow",
    "paddingTop", "paddingRight", "paddingBottom", "paddingLeft", "outlineStyle", "outlineWidth", "outlineColor", "outlineOffset",
}
LAYOUT_KEYS = {"display", "position", "flexDirection", "flexWrap", "justifyContent", "alignItems", "alignContent", "alignSelf",
               "rowGap", "columnGap", "gridTemplateColumns", "gridTemplateRows", "gridColumn", "gridRow", "gridAutoFlow",
               "flexGrow", "flexShrink", "flexBasis", "order", "maxWidth", "minWidth", "maxHeight", "minHeight", "aspectRatio",
               "paddingTop", "paddingRight", "paddingBottom", "paddingLeft", "marginTop", "marginRight", "marginBottom",
               "marginLeft", "top", "right", "bottom", "left", "width", "height", "objectFit", "objectPosition"}
DROP = {"transitionProperty", "transitionDuration", "transitionTimingFunction", "transitionDelay", "animationName",
        "animationDuration", "animationTimingFunction", "animationDelay", "animationIterationCount", "cursor",
        "transformOrigin", "fontFeatureSettings"}
NUMERIC = re.compile(r"^[\s\d$€£¥+%.,×xkKmMbB/~<>≈–-]+$")
CURRENCY = re.compile(r"[$€£¥]")
EASINGS = {
    "linear": (0, 0, 1, 1), "ease": (0.25, 0.1, 0.25, 1), "ease-in": (0.42, 0, 1, 1), "ease-out": (0, 0, 0.58, 1),
    "ease-in-out": (0.42, 0, 0.58, 1), "cubic-bezier(0.33, 1, 0.68, 1)": (0.33, 1, 0.68, 1),
    "cubic-bezier(0.25, 1, 0.5, 1)": (0.25, 1, 0.5, 1), "cubic-bezier(0.16, 1, 0.3, 1)": (0.16, 1, 0.3, 1),
    "cubic-bezier(0.65, 0, 0.35, 1)": (0.65, 0, 0.35, 1), "cubic-bezier(0.22, 1, 0.36, 1)": (0.22, 1, 0.36, 1),
}
COMMON_RATIOS = [(1, 1), (4, 3), (3, 2), (16, 9), (16, 10), (21, 9), (5, 4), (2, 1), (3, 4), (2, 3), (9, 16), (4, 5)]


# ---------- helpers ----------

TEXT_ATTRS = {"alt", "title", "aria-label", "aria-description", "placeholder", "value", "label", "aria-valuetext"}
DROP_ATTRS = {"href", "src", "srcset", "poster", "action", "data", "id", "class", "name", "for", "aria-labelledby", "aria-describedby", "aria-controls"}
DROP_MEDIA = {"src", "title", "alt", "currentSrc"}  # srcset is recorded as a boolean


def redact_attrs(attrs: dict) -> dict:
    """Keep what an attribute tells the build (role, state, that alt text exists and how long it is), never its words or URLs."""
    out = {}
    for k, v in attrs.items():
        if k in TEXT_ATTRS:
            out[k] = {"length": len(v or "")}
        elif k in DROP_ATTRS:
            out[k] = "present"
        else:
            out[k] = v if not isinstance(v, str) or len(v) <= 40 else "present"
    return out


def walk(n: dict):
    yield n
    for c in n.get("children", []):
        yield from walk(c)


def parents(tree: dict) -> dict[str, dict]:
    out = {}
    for n in walk(tree):
        for c in n.get("children", []):
            out[c["id"]] = n
    return out


def rgb_hex(s: str | None) -> str | None:
    """rgb()/rgba() (0–255) or CSS Color 4 `color(srgb r g b / a)` (0–1 channels) → #rrggbb[aa]."""
    m = re.match(r"rgba?\(([^)]+)\)", s or "")
    if m:
        p = [float(v) for v in re.split(r"[ ,/]+", m[1].strip()) if v]
    else:
        m = re.match(r"color\(\s*srgb\s+([^)]+)\)", s or "")
        if not m:
            return None
        v = [float(x) for x in re.split(r"[ ,/]+", m[1].strip()) if x]
        p = [c * 255 for c in v[:3]] + v[3:4]
    h = "#" + "".join(f"{round(v):02x}" for v in p[:3])
    return h + f"{round(p[3] * 255):02x}" if len(p) > 3 and p[3] < 1 else h


def ratio_str(w: float, h: float) -> str:
    if not w or not h:
        return "0:0"
    r = w / h
    for a, b in COMMON_RATIOS:
        if abs(r - a / b) / (a / b) < 0.03:
            return f"{a}:{b}"
    f = Fraction(r).limit_denominator(12)
    return f"{f.numerator}:{f.denominator}" if abs(f.numerator / f.denominator - r) / r < 0.02 else f"{r:.2f}:1"


def _bezier(p: tuple, x: float) -> float:
    x1, y1, x2, y2 = p
    lo, hi = 0.0, 1.0
    for _ in range(30):
        t = (lo + hi) / 2
        bx = 3 * (1 - t) ** 2 * t * x1 + 3 * (1 - t) * t * t * x2 + t ** 3
        lo, hi = (t, hi) if bx < x else (lo, t)
    t = (lo + hi) / 2
    return 3 * (1 - t) ** 2 * t * y1 + 3 * (1 - t) * t * t * y2 + t ** 3


def fit_easing(curve: list) -> tuple[str, float]:
    """Closest standard easing to a measured progress curve [[ms, 0–1], …]; returns (css, rms error)."""
    pts = [(t, v) for t, v in curve if v is not None]
    if len(pts) < 3 or not pts[-1][0]:
        return "ease", 1.0
    T = pts[-1][0]
    best = min(EASINGS.items(), key=lambda kv: sum((_bezier(kv[1], t / T) - v) ** 2 for t, v in pts))
    err = math.sqrt(sum((_bezier(best[1], t / T) - v) ** 2 for t, v in pts) / len(pts))
    return best[0], round(err, 3)


def _num(v) -> float:
    return px(v) or 0.0


# ---------- tokens ----------

def build_tokens(bp: dict) -> tuple[dict, dict, dict]:
    """Named tokens + lookups {rgb → colour token}, {type key → type token}."""
    t = bp["tokens"]
    colour, lookup = {}, {}
    for role, counts in t["colours"].items():
        short = {"text": "text", "background": "bg", "border": "border"}[role]
        for i, (rgb, n) in enumerate(counts.items(), 1):
            name = f"{short}-{i}"
            colour[name] = {"hex": rgb_hex(rgb), "role": role, "count": n}
            lookup.setdefault((role, rgb), name)
    type_tokens, type_lookup = {}, {}
    for i, s in enumerate(t["type_styles"], 1):
        name = f"type-{i}"
        fam = s.get("family", "")
        type_tokens[name] = {
            "family_metrics": {"reference_family": fam, "category": font_category(fam, bp)},
            "weight": float(s.get("weight") or 400), "size": _num(s.get("size")),
            "line_height": round(_num(s.get("lineHeight")) / (_num(s.get("size")) or 1), 3) if _num(s.get("lineHeight")) else 1.2,
            "tracking": round(_num(s.get("letterSpacing")) / (_num(s.get("size")) or 1), 4) if s.get("letterSpacing") not in (None, "normal") else 0,
            "case": s.get("textTransform") or "none", "count": s.get("count", 0),
        }
        for e in s.get("elements", []):
            type_lookup[e] = name
    tokens = {"color": colour, "type": type_tokens,
              "spacing": sorted(float(k) for k in t.get("spacing_px", {})),
              "radius": sorted(float(k) for k in t.get("radii_px", {})),
              "shadow": list(t.get("shadows", {}))}
    return tokens, lookup, type_lookup


def font_category(family: str, bp: dict) -> str:
    stack = next((u for u in bp.get("fonts", {}).get("used", []) if family and family in u), "").lower()
    if "mono" in stack or "monospace" in stack:
        return "monospace"
    if re.search(r"(^|[ ,])serif", stack) and "sans-serif" not in stack:
        return "serif"
    if "cursive" in stack or "script" in stack:
        return "script"
    return "sans-serif"


def styled(node: dict, colour_lookup: dict, type_lookup: dict) -> dict:
    out = {}
    for k, v in node.get("styles", {}).items():
        if k in DROP:
            continue
        entry = {"raw": v}
        if k == "color":
            tok = colour_lookup.get(("text", v))
        elif k == "backgroundColor":
            tok = colour_lookup.get(("background", v))
        elif k.startswith("border") and k.endswith("Color"):
            tok = colour_lookup.get(("border", v))
        elif k in ("fontSize", "fontFamily", "fontWeight", "lineHeight", "letterSpacing"):
            tok = type_lookup.get(node["id"])
        else:
            tok = None
        if tok:
            entry["token"] = tok
        out[k] = entry
    return out


# ---------- elements + layout ----------

def element_tree(node: dict, colour_lookup: dict, type_lookup: dict, slots: dict) -> dict:
    e = {"id": node["id"], "tag": node["tag"], "box": node["box"], "styles": styled(node, colour_lookup, type_lookup)}
    for k in ("role", "level", "lines"):
        if k in node:
            e[k] = node[k]
    if node.get("text"):
        e["text_length"] = node.get("textLength", len(node["text"]))
    if node.get("media"):
        e["media"] = {k: v for k, v in node["media"].items() if k not in DROP_MEDIA}
    if node.get("attrs"):
        e["attrs"] = redact_attrs(node["attrs"])
    if node["id"] in slots:
        e["slot"] = slots[node["id"]]
    if node.get("children"):
        e["children"] = [element_tree(c, colour_lookup, type_lookup, slots) for c in node["children"]]
    return e


def layer_only(transform: str | None) -> bool:
    """A transform that leaves flat content where it is (identity 2D part, no translation) but still makes Chrome
    composite the element, e.g. a perspective matrix3d or translateZ(0). It changes pixel snapping, not geometry."""
    t = (transform or "none").strip()
    if t == "none":
        return False
    try:
        v = [float(x) for x in t[t.index("(") + 1:-1].split(",")]
    except ValueError:
        return False
    close = lambda a, b: abs(a - b) < 1e-4
    if t.startswith("matrix3d(") and len(v) == 16:
        return (all(close(v[i], e) for i, e in ((0, 1), (1, 0), (4, 0), (5, 1), (12, 0), (13, 0), (3, 0), (7, 0), (15, 1)))
                and not all(close(v[i], e) for i, e in ((2, 0), (6, 0), (8, 0), (9, 0), (10, 1), (11, 0), (14, 0))))
    return False


def structure(node: dict) -> dict:
    """Compact per-breakpoint tree: layout + render styles, boxes, text length (no copy)."""
    s = {k: v for k, v in node.get("styles", {}).items() if k in RENDER_KEYS or k in LAYOUT_KEYS}
    out = {"id": node["id"], "tag": node["tag"], "box": node["box"], "styles": s}
    if node.get("text"):
        out["text_length"] = node.get("textLength", len(node["text"]))
        out["lines"] = node.get("lines", 1)
    if node.get("media"):
        out["media"] = node["media"]["kind"]
    elif node["tag"] in ("canvas", "iframe"):
        out["media"] = node["tag"]
    if node.get("pre"):
        out["pre"] = node["pre"]
    if layer_only(node["styles"].get("transform")):
        out["layer"] = True
    if node.get("pseudo") or node.get("pre") or out.get("layer"):
        if node.get("pseudo"):
            out["pseudo"] = True
        for k in ("transform", "transformOrigin"):
            if node["styles"].get(k):
                s[k] = node["styles"][k]
    if node.get("children"):
        out["children"] = [structure(c) for c in node["children"]]
    return out


def columns(tree: dict) -> int:
    """How many columns the content sits in. Sweeps the section top to bottom; at each height counts the separate
    horizontal runs of content (text, media, leaf boxes; gaps > 16 px split runs) and returns the largest count that
    holds over ≥ 25 % of the content's height, so short rows (stats, logos, buttons) don't count as columns."""
    leaves = [n["box"] for n in walk(tree) if n is not tree and not n.get("pseudo")
              and (n.get("text") or n.get("media") or not n.get("children")) and n["box"]["w"] >= 4 and n["box"]["h"] >= 4
              and n["box"]["w"] * n["box"]["h"] < 0.5 * tree["box"]["w"] * tree["box"]["h"]]  # backdrops aren't columns
    if not leaves:
        return 1
    top = min(b["y"] for b in leaves)
    bottom = max(b["y"] + b["h"] for b in leaves)
    counts = []
    for y in range(int(top), int(bottom), 8):
        spans = sorted((b["x"], b["x"] + b["w"]) for b in leaves if b["y"] <= y < b["y"] + b["h"])
        runs, end = 0, None
        for x1, x2 in spans:
            if end is None or x1 > end + 16:
                runs += 1
                end = x2
            else:
                end = max(end, x2)
        counts.append(runs)
    need = 0.25 * len(counts)
    best = 1
    for c in range(2, 13):
        if sum(1 for k in counts if k >= c) >= need:
            best = c
    return best


def layout(capture: dict) -> dict:
    out = {}
    for bp, snap in capture["breakpoints"].items():
        t = snap["tree"]
        st = t.get("styles", {})
        texts = [n for n in walk(t) if n.get("text")]
        inset = min((n["box"]["x"] for n in texts), default=0)
        out[bp] = {
            "container_width": t["box"]["w"], "height": t["box"]["h"],
            "padding": {k: _num(st.get(f"padding{k.title()}")) for k in ("top", "right", "bottom", "left")},
            "content_inset": inset, "columns": columns(t),
            "background": snap["section"].get("background") or "#ffffff",
            # Sub-pixel phase of the section on the page: edges anti-alias differently at x.39 than at x.00.
            "origin": {"x": snap["section"]["x"] % 1, "y": snap["section"]["y"] % 1},  # exact (1/64 px grid)
            "structure": structure(t),
            "boxes": {n["id"]: n["box"] for n in walk(t)},
            "hidden": snap.get("hidden", []),
        }
    return out


# ---------- content slots ----------

def _body_size(tree: dict) -> float:
    chars = Counter()
    for n in walk(tree):
        if n.get("text"):
            chars[_num(n["styles"].get("fontSize"))] += n.get("textLength", 0)
    return chars.most_common(1)[0][0] if chars else 16.0


def text_kind(n: dict, body: float, parent: dict | None) -> str:
    s = n["styles"]
    size = _num(s.get("fontSize"))
    text = n.get("text", "")
    if n["tag"] in ("a", "button") or n.get("role") in ("button", "link"):
        return "cta"
    if parent and (parent["tag"] in ("a", "button") or parent.get("role") in ("button", "link")):
        return "cta"
    if NUMERIC.match(text) and size >= 1.3 * body:
        return "price" if CURRENCY.search(text) else "stat"
    if n["tag"] == "blockquote" or text[:1] in "“\"«":
        return "quote"
    if re.match(r"h[1-6]$", n["tag"]) or size >= 1.6 * body:
        return "heading" if size >= 2 * body or n["tag"] in ("h1", "h2") else "subheading"
    if (s.get("textTransform") == "uppercase" or _num(s.get("letterSpacing")) > 0.5) and size <= body:
        return "eyebrow"
    if n["tag"] == "li" or (parent and parent["tag"] == "li"):
        return "list"
    return "body"


def content_slots(capture: dict, archetype: str) -> tuple[list[dict], dict]:
    widest = max(capture["breakpoints"], key=int)
    tree = capture["breakpoints"][widest]["tree"]
    par = parents(tree)
    body = _body_size(tree)
    groups: dict[tuple, dict] = {}
    node_slot: dict[str, str] = {}
    # Text: group words a site split into spans (same parent, same kind) into one instance.
    instances: dict[tuple, list] = defaultdict(list)
    for n in walk(tree):
        if not n.get("text"):
            continue
        p = par.get(n["id"])
        kind = text_kind(n, body, p)
        style = (n["styles"].get("fontSize"), n["styles"].get("fontWeight"))
        siblings = [c for c in (p or {}).get("children", []) if c.get("text")]
        inst = p["id"] if p and len(siblings) > 1 and all(text_kind(c, body, p) == kind for c in siblings) and kind in ("heading", "subheading") else n["id"]
        instances[(kind, style, inst)].append(n)
    for (kind, style, inst), nodes in instances.items():
        g = groups.setdefault((kind, style), {"type": kind, "lengths": [], "elements": []})
        g["lengths"].append(sum(x.get("textLength", 0) for x in nodes) + len(nodes) - 1)
        g["elements"] += [x["id"] for x in nodes]
    slots = []
    counters = Counter()
    for (kind, style), g in sorted(groups.items(), key=lambda kv: -_num(kv[0][1][0])):
        counters[kind] += 1
        sid = kind if counters[kind] == 1 else f"{kind}-{counters[kind]}"
        L = g["lengths"]
        slots.append({"id": sid, "type": kind, "count": len(L),
                      "length": {"min": max(1, round(min(L) * 0.6)), "ideal": round(statistics.median(L)), "max": round(max(L) * 1.25)},
                      "font_size_px": _num(style[0])})
        for e in g["elements"]:
            node_slot[e] = sid
    slots += media_slots(capture, archetype, node_slot)
    return slots, node_slot


def media_slots(capture: dict, archetype: str, node_slot: dict) -> list[dict]:
    per_bp = {}
    for bp, snap in capture["breakpoints"].items():
        t = snap["tree"]
        per_bp[bp] = [n for n in walk(t) if n.get("media")]
    widest = max(per_bp, key=int)
    W = capture["breakpoints"][widest]["tree"]["box"]
    texts = [n for n in walk(capture["breakpoints"][widest]["tree"]) if n.get("text")]
    out, groups = [], {}
    for i, n in enumerate(per_bp[widest]):
        kind = n["media"]["kind"]
        b = n["box"]
        area = b["w"] * b["h"] / max(1, W["w"] * W["h"])
        radius = _num(n["styles"].get("borderTopLeftRadius"))
        if kind == "svg":
            stype, role = ("logo", "logo") if archetype in ("logos", "integrations") else ("icon", "icon") if max(b["w"], b["h"]) <= 64 else ("image", "decorative")
        elif kind == "video":
            stype, role = "video", "hero" if area > 0.4 else "content"
        else:
            stype = "image"
            role = ("avatar" if max(b["w"], b["h"]) <= 96 and radius >= min(b["w"], b["h"]) / 2 - 1 else
                    "logo" if archetype in ("logos", "integrations") else
                    "full-bleed" if b["w"] >= 0.95 * W["w"] else "hero" if area > 0.35 else
                    "thumbnail" if max(b["w"], b["h"]) <= 160 else "content")
            if role == "avatar":
                stype = "avatar"
        same = [per_bp[bp][i] for bp in per_bp if i < len(per_bp[bp]) and per_bp[bp][i]["media"]["kind"] == kind]
        widths = {bp: per_bp[bp][i]["box"]["w"] for bp in per_bp if i < len(per_bp[bp]) and per_bp[bp][i]["media"]["kind"] == kind}
        aspects = {bp: ratio_str(per_bp[bp][i]["box"]["w"], per_bp[bp][i]["box"]["h"]) for bp in widths}
        overlay = any(_overlap(t["box"], b) > 0.5 for t in texts)
        op = (n["media"].get("objectPosition") or n["styles"].get("objectPosition") or "50% 50%").split()
        focal = {"x": _pct(op[0]), "y": _pct(op[1] if len(op) > 1 else op[0])}
        key = (stype, role, aspects.get(widest), round(b["w"] / 16))
        if key in groups:
            groups[key]["count"] += 1
            node_slot[n["id"]] = groups[key]["id"]
            continue
        sid = f"{stype}-{len([s for s in out if s['type'] == stype]) + 1}"
        slot = {"id": sid, "type": stype, "count": 1, "image_role": role, "aspect_ratio": aspects.get(widest),
                "aspect_by_breakpoint": aspects, "rendered_width_px": widths,
                "min_width_px": int(math.ceil(max(widths.values(), default=b["w"]) * 2)),
                "object_fit": n["media"].get("objectFit") or n["styles"].get("objectFit") or ("cover" if kind == "background" else "fill"),
                "focal_point": focal, "text_overlay": overlay,
                "art_direction": {"svg": "vector artwork (line or flat)", "video": "motion footage", "background": "background image",
                                  "img": "raster image"}.get(kind, kind) + (": transparent/3D render on canvas" if n["tag"] == "canvas" else "")}
        groups[key] = slot
        out.append(slot)
        node_slot[n["id"]] = sid
        _ = same
    return out


def _pct(v: str) -> float:
    if v.endswith("%"):
        return round(float(v[:-1]) / 100, 3)
    return {"left": 0.0, "top": 0.0, "center": 0.5, "right": 1.0, "bottom": 1.0}.get(v, 0.5)


def _overlap(a: dict, b: dict) -> float:
    x = max(0, min(a["x"] + a["w"], b["x"] + b["w"]) - max(a["x"], b["x"]))
    y = max(0, min(a["y"] + a["h"], b["y"] + b["h"]) - max(a["y"], b["y"]))
    return x * y / max(1, a["w"] * a["h"])


# ---------- interactions ----------

def _ms(v: str) -> float:
    v = (v or "0s").split(",")[0].strip()
    return float(v[:-2]) if v.endswith("ms") else float(v[:-1]) * 1000 if v.endswith("s") else 0.0


def interactions(capture: dict) -> dict:
    st = capture.get("states", {})
    states = []
    for kind, key in (("hover", "hover"), ("active", "active")):
        for owner, deltas in st.get(key, {}).items():
            timing = (st.get("hover_timing", {}).get(owner) or {}) if kind == "hover" else {}
            css = st.get("transitions", {}).get(owner) or {}
            for el, delta in deltas.items():
                tr = {"trigger": "hover" if kind == "hover" else "press",
                      "duration_ms": timing.get("duration_ms", _ms(css.get("duration"))),
                      "delay_ms": _ms(css.get("delay")),
                      "easing": (css.get("easing") or "ease").split(",")[0].strip() if css else "measured (JS-driven)",
                      "reduced": {"strategy": "instant", "note": "apply the end state without transition"}}
                states.append({"element": el, "state": kind, "owner": owner, "delta": delta, "transition": tr})
    for owner, deltas in capture.get("a11y", {}).get("focus_visible_delta", {}).items():
        for el, delta in deltas.items():
            states.append({"element": el, "state": "focus-visible", "owner": owner, "delta": delta,
                           "transition": {"trigger": "focus", "duration_ms": 0}})

    m = capture.get("motion", {})
    trigger = m.get("trigger", "in-view")
    motion = []
    by_el = defaultdict(list)
    for e in m.get("entrance", []):
        by_el[e["element"]].append(e)
    for el, props in by_el.items():
        start = min(p["start_ms"] for p in props)
        end = max(p["end_ms"] for p in props)
        easing, err = fit_easing(next((p["curve"] for p in props if p.get("curve")), []))
        names = {p["property"] for p in props}
        hides = any(p["property"] == "opacity" and _num(p["from"]) < 0.1 for p in props)
        motion.append({"element": el, "kind": "entrance", "trigger": trigger, "delay_ms": start, "duration_ms": end - start,
                       "easing": easing, "easing_fit_rms": err,
                       "properties": [{"name": p["property"], "from": p["from"], "to": p["to"]} for p in props],
                       "reduced": {"strategy": "fade" if "opacity" in names else "none", "duration_ms": 150 if "opacity" in names else 0,
                                   "note": "no movement; content visible without waiting" + (" (source starts hidden)" if hides else "")}})
    _stagger(motion)
    for s in m.get("scroll", []):
        motion.append({"element": s["element"], "kind": "scroll-linked", "trigger": "scroll-progress",
                       "properties": [{"name": s["property"], "samples": s["samples"]}],
                       "reduced": {"strategy": "static", "value": s["samples"][len(s["samples"]) // 2][1]}})
    widgets = []
    for a in m.get("animations", []):
        t = a.get("timing", {})
        infinite = t.get("iterations") in ("infinite", float("inf")) or str(t.get("iterations")) == "Infinity"
        kf_easing = next((k.get("easing") for k in a.get("keyframes", []) if k.get("easing") and k["easing"] != "linear"), None)
        motion.append({"element": a.get("target"), "kind": "animation", "name": a.get("name"),
                       "trigger": "interval" if infinite else trigger,
                       "duration_ms": t.get("duration"), "delay_ms": t.get("delay"),
                       "easing": kf_easing if (t.get("easing") == "linear" and kf_easing) else t.get("easing"),
                       "iterations": "infinite" if infinite else t.get("iterations"),
                       "properties": [{"name": k, "keyframes": [f.get(k) for f in a.get("keyframes", [])]}
                                      for k in sorted({k for f in a.get("keyframes", []) for k in f if k not in ("offset", "easing", "composite", "computedOffset")})],
                       "reduced": {"strategy": "pause" if infinite else "none"}})
        if infinite and any("translateX" in str(f.get("transform", "")) or "translate3d" in str(f.get("transform", "")) for f in a.get("keyframes", [])):
            widgets.append({"kind": "marquee", "behaviour": {"element": a.get("target"), "loop_ms": t.get("duration"),
                                                             "pause_on_hover": "recommended", "reduced": "static row, no scrolling"}})
    widest = max(capture["breakpoints"], key=int)
    tree = capture["breakpoints"][widest]["tree"]
    for n in walk(tree):
        s = n.get("styles", {})
        if s.get("position") == "sticky":
            widgets.append({"kind": "sticky", "behaviour": {"element": n["id"], "top": s.get("top")}})
        if n["tag"] in ("details",) or (n.get("attrs") or {}).get("aria-expanded") is not None:
            widgets.append({"kind": "accordion", "behaviour": {"element": n["id"], "keyboard": "Enter/Space toggles; aria-expanded mirrors state"}})
        if n.get("role") == "tablist":
            widgets.append({"kind": "tabs", "behaviour": {"element": n["id"], "keyboard": "Arrow keys move, Home/End, automatic activation"}})
        if (n.get("media") or {}).get("kind") == "video":
            v = n["media"]
            widgets.append({"kind": "video", "behaviour": {"element": n["id"], "autoplay": v.get("autoplay"), "muted": v.get("muted"),
                                                           "loop": v.get("loop"), "controls": v.get("controls"),
                                                           "reduced": "no autoplay; show poster and a play button"}})
        if s.get("overflowX") in ("auto", "scroll") and len(n.get("children", [])) >= 3:
            widgets.append({"kind": "carousel", "behaviour": {"element": n["id"], "scroll": "native horizontal scroll",
                                                              "keyboard": "focusable region; arrow keys scroll"}})
    return {"states": states, "motion": motion, "widgets": widgets}


def _stagger(motion: list[dict]) -> None:
    groups = defaultdict(list)
    for mo in motion:
        groups[(tuple(sorted(p["name"] for p in mo["properties"])), round(mo["duration_ms"] / 50))].append(mo)
    for items in groups.values():
        if len(items) < 3:
            continue
        items.sort(key=lambda x: x["delay_ms"])
        steps = [b["delay_ms"] - a["delay_ms"] for a, b in zip(items, items[1:])]
        step = statistics.median(steps)
        if step >= 20 and all(abs(s - step) <= max(25, 0.35 * step) for s in steps):
            for mo in items:
                mo["stagger_ms"] = round(step)


# ---------- accessibility ----------

def accessibility(capture: dict, slots_by_node: dict) -> dict:
    widest = max(capture["breakpoints"], key=int)
    tree = capture["breakpoints"][widest]["tree"]
    a = capture.get("a11y", {})
    issues, fixes = [], []

    def add(rule, element, description, fix):
        issues.append({"rule": rule, "element": element, "description": description})
        fixes.append({"issue": rule + (f":{element}" if element else ""), "fix": fix})

    root = tree
    landmark = root.get("role") or root["tag"]
    headings = [{"level": n["level"], "element": n["id"]} for n in walk(tree) if n.get("level")]
    big_text = [n for n in walk(tree) if slots_by_node.get(n["id"], "").startswith("heading")]
    if not headings and big_text:
        add("heading-missing", big_text[0]["id"], "The largest text is not a heading element.",
            "Mark the main heading slot as <h2> (or <h1> in the page hero).")
    for prev, cur in zip(headings, headings[1:]):
        if cur["level"] > prev["level"] + 1:
            add("heading-order", cur["element"], f"Heading level jumps from h{prev['level']} to h{cur['level']}.",
                f"Use h{prev['level'] + 1} for this heading; keep the visual size from its type token.")
    if root["tag"] == "section" and not (root.get("attrs") or {}).get("aria-label") and not (root.get("attrs") or {}).get("aria-labelledby"):
        fixes.append({"issue": "landmark-name", "fix": "Render as <section aria-labelledby=\"<heading id>\"> so the region has a name."})

    contrast = []
    for n in walk(tree):
        c = n.get("contrast")
        if not c:
            continue
        size, weight = _num(n["styles"].get("fontSize")), float(n["styles"].get("fontWeight") or 400)
        large = size >= 24 or (size >= 18.66 and weight >= 700)
        need = 3.0 if large else 4.5
        ok = c["ratio"] >= need if not (c.get("overImage") or c.get("approximate")) else None
        contrast.append({"element": n["id"], "ratio": c["ratio"], "required": need, "passes": ok,
                         **({"note": "over an image: check in image-audit rendered mode"} if c.get("overImage") else {})})
        if ok is False:
            add("color-contrast", n["id"], f"Text contrast {c['ratio']}:1 is below {need}:1.",
                f"Use a text token that reaches ≥ {need}:1 on its background (the palette's text or text-muted role).")
        if c.get("overImage"):
            fixes.append({"issue": f"text-over-image:{n['id']}", "fix": "Add a scrim or solid panel so text stays ≥ 4.5:1 on any image."})

    focus = a.get("focus_order", [])
    for f in focus:
        has_ring = f.get("focusVisible") and ((f.get("outline") or {}).get("style") not in (None, "none") or f.get("boxShadow") not in (None, "none"))
        if not has_ring and not a.get("focus_visible_delta", {}).get(f["id"]):
            add("focus-visible", f["id"], "No visible focus indicator.", "Add a 2 px focus ring in the palette's focus colour, offset 2 px (≥ 3:1).")
    for n in walk(capture["breakpoints"][min(capture["breakpoints"], key=int)]["tree"]):
        if n["tag"] in ("a", "button") and (n["box"]["w"] < 24 or n["box"]["h"] < 24):
            add("target-size", n["id"], f"Target {n['box']['w']}×{n['box']['h']} px on mobile is below 24×24.",
                "Pad the hit area to at least 24×24 px (44×44 preferred) without changing the visual size.")
    for n in walk(tree):
        if n["tag"] == "img" and "alt" not in (n.get("attrs") or {}):
            add("image-alt", n["id"], "Image has no alt attribute.", "Write alt text from the content brief; use alt=\"\" if decorative.")
        if (n.get("media") or {}).get("kind") == "video" and n["media"].get("autoplay") and not n["media"].get("controls"):
            add("media-pause", n["id"], "Autoplaying video without controls.", "Add a visible pause/play button; no autoplay under reduced motion.")
    for v in a.get("axe", {}).get("violations", []):
        add(f"axe:{v['id']}", None, v.get("help", ""), "Fix per axe guidance: " + v.get("help", ""))
    fixes.append({"issue": "reduced-motion", "fix": "Every motion entry carries a reduced variant; honour prefers-reduced-motion."})
    return {"landmark": landmark, "headings": headings, "focus_order": [f["id"] for f in focus], "contrast": contrast,
            "issues": issues, "fixes": fixes,
            "axe_incomplete": [i["id"] for i in a.get("axe", {}).get("incomplete", [])]}


# ---------- whole spec ----------

def ratios(capture: dict, tokens: dict, slots: list[dict]) -> dict:
    widest = max(capture["breakpoints"], key=int)
    t = capture["breakpoints"][widest]["tree"]
    sizes = [v["size"] for v in tokens["type"].values() if v["size"]]
    body = _body_size(t)
    texts = [n["box"]["w"] for n in walk(t) if n.get("text")]
    media = [n["box"]["w"] for n in walk(t) if n.get("media") and n["media"]["kind"] != "svg"]
    out = {"section_aspect": round(t["box"]["h"] / max(1, t["box"]["w"]), 3)}
    if sizes and body:
        out["type_scale"] = round(max(sizes) / body, 3)
    inset = min((n["box"]["x"] for n in walk(t) if n.get("text")), default=0)
    out["inset_to_width"] = round(inset / max(1, t["box"]["w"]), 4)
    if texts and media:
        out["media_to_text_width"] = round(max(media) / max(texts), 3)
    sp = tokens["spacing"]
    if len(sp) >= 2:
        out["spacing_max_to_min"] = round(max(sp) / max(1, min(sp)), 2)
    return out


def tags(capture: dict, slots: list[dict]) -> dict:
    m = capture.get("motion", {})
    n = len(m.get("entrance", [])) + len(m.get("scroll", [])) + len(m.get("animations", []))
    media = Counter(s["type"] for s in slots if s["type"] in ("image", "video", "avatar", "logo"))
    widest = max(capture["breakpoints"], key=int)
    t = capture["breakpoints"][widest]["tree"]
    count = sum(1 for x in walk(t) if x.get("text") or x.get("media"))
    density = count / max(1, t["box"]["w"] * t["box"]["h"] / 100_000)
    return {"density": "airy" if density < 1.5 else "dense" if density > 4 else "medium",
            "media": "video" if media.get("video") else "image-led" if media.get("image", 0) >= 1 else "text-led",
            "motion_intensity": "none" if n == 0 else "subtle" if n <= 10 else "medium" if n <= 40 else "high"}


def build_spec(capture: dict, section_id: str, archetype: str = "unknown", template: str | None = None) -> dict:
    widest = max(capture["breakpoints"], key=int)
    bp = capture["breakpoints"][widest]
    tokens, colour_lookup, type_lookup = build_tokens(bp)
    slots, node_slot = content_slots(capture, archetype)
    meta = capture["meta"]
    assets = []
    for s in slots:
        if s["type"] in ("image", "video", "avatar", "logo", "icon"):
            assets.append({"kind": s["type"], "description": f"{s['count']} × {s.get('image_role')} ({s.get('aspect_ratio')}), {s['art_direction']}"})
    return {
        "id": section_id,
        "source": {"url": meta["url"], "template": template or "", "selector": meta["selector"], "captured_at": meta["captured_at"],
                   "content_hash": meta.get("content_hash"), "capture_id": meta["id"]},
        "archetype": archetype,
        "tags": tags(capture, slots),
        "layout": layout(capture),
        "tokens": tokens,
        "elements": [element_tree(bp["tree"], colour_lookup, type_lookup, node_slot)],
        "interactions": interactions(capture),
        "accessibility": accessibility(capture, node_slot),
        "content_slots": slots,
        "ratios": ratios(capture, tokens, slots),
        "critique": {"why_it_works": [], "improve": [], "reskin_risks": []},
        "assets": assets,
        "notes": "",
        "verification": {"status": "pending", "rounds": 0},
    }
