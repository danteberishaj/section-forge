"""Spec → grey-box HTML for one breakpoint: every recorded element at its box, with its recorded colours, borders,
radii, shadows and opacity; text as neutral placeholder, media as neutral boxes. Internal only, never shipped."""

from __future__ import annotations

import html

PAINT = ["backgroundColor", "backgroundImage", "backgroundSize", "backgroundPosition", "backgroundRepeat",
         "backgroundClip", "backgroundOrigin", "opacity", "mixBlendMode", "filter",
         "clipPath", "zIndex", "color", "boxShadow",
         "borderTopColor", "borderRightColor", "borderBottomColor", "borderLeftColor",
         "borderTopLeftRadius", "borderTopRightRadius", "borderBottomRightRadius", "borderBottomLeftRadius",
         "paddingTop", "paddingRight", "paddingBottom", "paddingLeft",
         "outlineStyle", "outlineWidth", "outlineColor", "outlineOffset"]


def _kebab(k: str) -> str:
    return "".join("-" + c.lower() if c.isupper() else c for c in k)


def _css(styles: dict) -> str:
    out = []
    for k in PAINT:
        v = styles.get(k)
        if v in (None, ""):
            continue
        if k == "backgroundImage" and "url(" in v:
            continue                       # images are not stored; the media box stands for them
        out.append(f"{_kebab(k)}:{v}")
    # Every side explicitly: an unrecorded width is 0 (the computed default), never the 3 px "medium".
    for side in ("Top", "Right", "Bottom", "Left"):
        w = styles.get(f"border{side}Width") or "0px"
        style = styles.get(f"border{side}Style") or styles.get("borderTopStyle") or "solid"
        if w not in ("0px", "0"):
            out.append(f"border-{side.lower()}-width:{w};border-{side.lower()}-style:{style}")  # longhands keep the colour
    for ax in ("X", "Y"):
        v = styles.get(f"overflow{ax}")
        if v in ("hidden", "clip"):
            out.append(f"overflow-{ax.lower()}:{v}")
    return ";".join(out)


def _px(v) -> float:
    try:
        return float(str(v).removesuffix("px"))
    except ValueError:
        return 0.0


def _node(n: dict, parent: dict | None) -> str:
    """Absolute children are placed from the parent's padding box, so the parent's border is subtracted."""
    b = n.get("pre") or n["box"]   # transformed leaves: layout box, the transform is applied below
    if parent:
        ps = parent.get("styles", {})
        pb = parent.get("pre") or parent["box"]
        x = b["x"] - pb["x"] - _px(ps.get("borderLeftWidth", 0))
        y = b["y"] - pb["y"] - _px(ps.get("borderTopWidth", 0))
    else:
        x, y = 0, 0
    pos = f"left:{x}px;top:{y}px;width:{b['w']}px;height:{b['h']}px"
    attrs = ""
    media = n.get("media")
    styles = dict(n.get("styles", {}))
    extra = _transform(n)
    if media:
        kind = "svg" if media == "svg" else media
        attrs = f' data-sf-media="{kind}"'
    if media == "background" or "url(" in styles.get("backgroundImage", ""):
        attrs = ' data-sf-media="background"'
    inner = ""
    if n.get("text_length"):
        inner = html.escape("x" * min(int(n["text_length"]), 60))
    if n.get("pre") and parent is not None and n.get("children"):
        # Transformed container: its children's boxes are already on-screen boxes, so they're placed beside it
        # (relative to the same parent) instead of inside, where the transform would apply twice.
        # A box-less wrapper at the parent's origin carries what children inherit as a group (opacity, filter, blend).
        kids = "".join(_node(c, parent) for c in n["children"])
        group = ";".join(f"{_kebab(k)}:{styles[k]}" for k in ("opacity", "filter", "mixBlendMode", "zIndex") if styles.get(k))
        return (f'<div class="n" data-id="{n["id"]}"{attrs} style="{pos};{_css(styles)}{extra}">{inner}</div>'
                f'<div class="n" data-group="{n["id"]}" style="left:0;top:0;width:0;height:0;{group}">{kids}</div>')
    kids = "".join(_node(c, n) for c in n.get("children", []))
    return f'<div class="n" data-id="{n["id"]}"{attrs} style="{pos};{_css(styles)}{extra}">{inner}{kids}</div>'


def _transform(n: dict) -> str:
    """Replayed for pre-transform boxes (pseudos, rotated leaves) and compositing-only transforms (they change how
    Chrome snaps borders to device pixels, not where anything is)."""
    if not (n.get("pseudo") or n.get("pre") or n.get("layer")):
        return ""
    st = dict(n.get("styles", {}))
    # A transformed leaf inside a scaled ancestor: `pre` is measured on screen (already scaled), but the element's own
    # translate and transform-origin are in its local, unscaled px. Replayed outside that ancestor, they are scaled by
    # the same factor (the linear part is unchanged by a uniform ancestor scale), or the element lands off by the
    # difference (a counter-scaled label inside a scaled product shot moved 3 px).
    pre, w = n.get("pre"), _px(st.get("width", 0))
    if pre and w > 0 and abs(pre["w"] / w - 1) > 0.01:
        k = pre["w"] / w
        t = st.get("transform", "")
        if t.startswith("matrix(") and t.endswith(")"):
            v = [float(x) for x in t[7:-1].split(",")]
            if len(v) == 6:
                st["transform"] = f"matrix({v[0]}, {v[1]}, {v[2]}, {v[3]}, {round(v[4] * k, 4)}, {round(v[5] * k, 4)})"
        o = st.get("transformOrigin", "").split()
        if o and all(x.endswith("px") for x in o):
            st["transformOrigin"] = " ".join(f"{round(_px(x) * k, 4)}px" for x in o)
    return "".join(f";{_kebab(k)}:{st[k]}" for k in ("transform", "transformOrigin") if st.get(k))


def greybox_html(spec: dict, bp: str) -> str:
    lay = spec["layout"][bp]
    root = lay["structure"]
    b = root["box"]
    o = lay.get("origin") or {"x": 0, "y": 0}
    body = f'<div id="sf-root" class="n" style="left:{o['x']}px;top:{o['y']}px;width:{b["w"]}px;height:{b["h"]}px;{_css(root.get("styles", {}))}{_transform(root)}">' \
           + "".join(_node(c, root) for c in root.get("children", [])) + "</div>"
    if root.get("media") or root.get("text_length"):
        body = _node(root, None).replace('class="n"', 'id="sf-root" class="n"', 1).replace(
            "left:0px;top:0px", f"left:{o['x']}px;top:{o['y']}px", 1)
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><title>grey-box {html.escape(spec['id'])} @ {bp}</title>
<meta name="robots" content="noindex">
<style>
html, body {{ margin: 0; padding: 0; background: {lay.get('background', '#ffffff')}; }}
.n {{ position: absolute; box-sizing: border-box; margin: 0; font: 1px/1 sans-serif; white-space: nowrap; overflow: visible; }}
#sf-root {{ position: relative; }}
</style></head>
<body>{body}</body></html>
"""
