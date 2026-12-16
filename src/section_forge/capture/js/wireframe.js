// Layout wireframe of one section, the same way for a source page and for a grey-box rebuild:
// text glyphs become ink blocks (content box, in the text colour), media become grey blocks, and the real
// backgrounds, borders, radii and shadows stay. Comparing two wireframes checks geometry and visual tokens
// without comparing copy, fonts or photos (which the build replaces anyway).
// Called as page.evaluate(<this file>, { selector, on, bg }). `bg` (the section's recorded effective background) paints
// the page around the section, with ancestors made transparent, so sub-pixel edge rows don't show the neighbouring page.
({ selector, on, bg }) => {
  const root = document.querySelector(selector);
  if (!root) return null;
  const old = document.getElementById('sf-wire-layer');
  if (!on) {
    old?.remove();
    document.getElementById('sf-wire-style')?.remove();
    for (const el of document.querySelectorAll('[data-sf-wire-hide]')) {
      el.style.removeProperty('visibility');
      el.removeAttribute('data-sf-wire-hide');
    }
    for (const el of document.querySelectorAll('[data-sf-wire-bg]')) {
      el.style.removeProperty('background-image');
      el.removeAttribute('data-sf-wire-bg');
    }
    for (const el of document.querySelectorAll("[data-sf-wire-b]")) el.removeAttribute("data-sf-wire-b");  // borders + fills
    for (const el of document.querySelectorAll("[data-sf-wire-anc]")) el.removeAttribute("data-sf-wire-anc");
    return true;
  }
  if (old) return true;

  const MEDIA = new Set(['IMG', 'VIDEO', 'CANVAS', 'IFRAME', 'svg', 'SVG']);
  const isMedia = el => MEDIA.has(el.tagName) || el.hasAttribute('data-sf-media') ||
    (getComputedStyle(el).backgroundImage || '').includes('url(');
  const effOpacity = el => {
    let o = 1;
    for (let e = el; e && e !== document.documentElement; e = e.parentElement) o *= parseFloat(getComputedStyle(e).opacity || '1');
    return o;
  };
  const visible = el => {
    const cs = getComputedStyle(el);
    const r = el.getBoundingClientRect();
    return cs.visibility === 'visible' && cs.display !== 'none' && r.width > 0 && r.height > 0;
  };
  const directText = el => [...el.childNodes].some(n => n.nodeType === 3 && n.textContent.trim());
  // What of `r` survives the overflow clipping of the element's ancestors up to the section root (null = fully
  // clipped). Ancestors outside the section are ignored (the grey-box can't know them; wrappers there are often
  // zero-size or display:contents). Absolute and fixed elements escape ancestors that are not their containing block.
  const clipped = (el, r) => {
    let box = { l: r.left, t: r.top, r: r.right, b: r.bottom };
    let pos = getComputedStyle(el).position;
    for (let e = el.parentElement; e && root.contains(e); e = e.parentElement) {
      const cs = getComputedStyle(e);
      if (cs.display === 'contents') continue;
      const isCB = cs.position !== 'static' || cs.transform !== 'none';
      const escaping = pos === 'fixed' ? cs.transform === 'none' : pos === 'absolute' ? !isCB : false;
      if (!escaping) {
        const cx = cs.overflowX !== 'visible', cy = cs.overflowY !== 'visible';
        if (cx || cy) {
          const c = e.getBoundingClientRect();
          const bl = parseFloat(cs.borderLeftWidth) || 0, bt = parseFloat(cs.borderTopWidth) || 0;
          const br = parseFloat(cs.borderRightWidth) || 0, bb = parseFloat(cs.borderBottomWidth) || 0;
          if (cx) { box.l = Math.max(box.l, c.left + bl); box.r = Math.min(box.r, c.right - br); }
          if (cy) { box.t = Math.max(box.t, c.top + bt); box.b = Math.min(box.b, c.bottom - bb); }
          if (box.r - box.l < 0.5 || box.b - box.t < 0.5) return null;
        }
      }
      if (pos === 'absolute' && isCB) pos = cs.position === 'static' ? 'relative' : cs.position;
      else if (pos === 'fixed' && cs.transform !== 'none') pos = cs.position;
    }
    return box;
  };
  const clip = (q, c) => {
    const l = Math.max(q.x, c.l + sx), t = Math.max(q.y, c.t + sy), r = Math.min(q.x + q.w, c.r + sx), b = Math.min(q.y + q.h, c.b + sy);
    return r - l > 0.5 && b - t > 0.5 ? { ...q, x: l, y: t, w: r - l, h: b - t } : null;
  };
  const sx = scrollX, sy = scrollY;
  const rects = [];
  // Solid fills and borders are drawn by the overlay too, from the measured box, snapped like everything else: Chrome
  // snaps native paint relative to composited layers (paused animations, perspective, will-change), which differ
  // between the live page and a rebuild, so the same box can paint a device pixel or two apart. Rotated / scaled /
  // skewed boxes, gradients and images, and boxes cut by a clip keep their native paint.
  const flat = t => {
    if (!t || t === 'none') return true;
    const v = t.slice(t.indexOf('(') + 1, -1).split(',').map(Number), c = (a, b) => Math.abs(a - b) < 1e-4;
    if (t.startsWith('matrix(')) return c(v[0], 1) && c(v[1], 0) && c(v[2], 0) && c(v[3], 1);
    if (t.startsWith('matrix3d(')) return c(v[0], 1) && c(v[1], 0) && c(v[4], 0) && c(v[5], 1) && c(v[3], 0) && c(v[7], 0) && c(v[15], 1)
      && c(v[2], 0) && c(v[6], 0) && c(v[8], 0) && c(v[9], 0) && c(v[10], 1) && c(v[14], 0);
    return false;
  };
  const rgba = (s, op) => { const m = (s || '').match(/rgba?\(([^)]+)\)/); if (!m) return null;
    const c = m[1].split(/[ ,/]+/).filter(Boolean).map(Number); const a = (c.length > 3 ? c[3] : 1) * op;
    return a > 0.02 ? `rgba(${c[0]},${c[1]},${c[2]},${a})` : null; };
  const takeBorder = (cs, r, keep, op, owner, part) => {
    if (!flat(cs.transform) || cs.borderImageSource !== 'none') return;
    const sides = ['Top', 'Right', 'Bottom', 'Left'];
    const w = sides.map(s => cs[`border${s}Style`] !== 'none' && cs[`border${s}Style`] !== 'hidden' ? parseFloat(cs[`border${s}Width`]) || 0 : 0);
    const plainBg = cs.backgroundImage === 'none' && cs.backgroundClip === 'border-box' && cs.mixBlendMode === 'normal' && cs.filter === 'none' && cs.backdropFilter === 'none';
    const bg = plainBg ? rgba(cs.backgroundColor, op) : null;
    if (!w.some(v => v > 0) && !bg) return;
    if (keep.l > r.left + 0.01 || keep.t > r.top + 0.01 || keep.r < r.right - 0.01 || keep.b < r.bottom - 0.01) return;
    const col = sides.map(s => rgba(cs[`border${s}Color`], op) || 'transparent');
    const rad = ['TopLeft', 'TopRight', 'BottomRight', 'BottomLeft'].map(k => cs[`border${k}Radius`]).join(' ');
    rects.push({ x: r.left + sx, y: r.top + sy, w: r.width, h: r.height, fill: bg || 'transparent', border: { w, col, rad, style: cs.borderTopStyle } });
    if (bg) part += part === 'self' ? ' selfbg' : ' ' + part + 'bg';
    owner.setAttribute('data-sf-wire-b', ((owner.getAttribute('data-sf-wire-b') || '') + ' ' + part).trim());
  };
  const pseudoRect = (el, cs) => {
    const pr = el.getBoundingClientRect(), ecs = getComputedStyle(el), n = v => parseFloat(v) || 0;
    const extra = cs.boxSizing === 'border-box' ? 0 : 1;
    const w = n(cs.width) + extra * (n(cs.paddingLeft) + n(cs.paddingRight) + n(cs.borderLeftWidth) + n(cs.borderRightWidth));
    const h = n(cs.height) + extra * (n(cs.paddingTop) + n(cs.paddingBottom) + n(cs.borderTopWidth) + n(cs.borderBottomWidth));
    const left = pr.left + n(ecs.borderLeftWidth) + (cs.left !== 'auto' ? n(cs.left) : pr.width - n(ecs.borderLeftWidth) - n(ecs.borderRightWidth) - n(cs.right) - w);
    const top = pr.top + n(ecs.borderTopWidth) + (cs.top !== 'auto' ? n(cs.top) : pr.height - n(ecs.borderTopWidth) - n(ecs.borderBottomWidth) - n(cs.bottom) - h);
    return { left, top, right: left + w, bottom: top + h, width: w, height: h };
  };
  const all = [root, ...root.querySelectorAll('*')];
  for (const el of all) {
    if (el.closest('svg') && el.tagName.toLowerCase() !== 'svg') continue;   // svg internals: the svg box stands for them
    if (!visible(el)) continue;
    const op = effOpacity(el);
    if (op < 0.02) continue;
    const r = el.getBoundingClientRect();
    const keep = el === root ? { l: r.left, t: r.top, r: r.right, b: r.bottom } : clipped(el, r);
    if (!keep) continue;
    const push = q => { const c = clip(q, keep); if (c) rects.push(c); };
    const ecs = getComputedStyle(el);
    if (ecs.backgroundClip === 'text' || ecs.webkitBackgroundClip === 'text') {   // gradient text is text: ink stands for it
      el.setAttribute('data-sf-wire-bg', '');
      el.style.setProperty('background-image', 'none', 'important');
    }
    takeBorder(ecs, r, keep, op, el, 'self');
    for (const ps of ['::before', '::after']) {
      const pcs = getComputedStyle(el, ps);
      if (!pcs.content || pcs.content === 'none' || pcs.content === 'normal' || pcs.display === 'none') continue;
      if (!['absolute', 'fixed'].includes(pcs.position) || pcs.visibility === 'hidden') continue;
      const pop = op * (parseFloat(pcs.opacity) || 0);
      if (pop < 0.02) continue;
      takeBorder(pcs, pseudoRect(el, pcs), keep, pop, el, ps.slice(2));
    }
    if (isMedia(el)) {
      // Vector art (icons, line drawings, decorative guides) as an outline; raster media as a solid block.
      // Backdrops (media covering half the section or more) are outlined too, so they don't hide what sits on them.
      const rr = root.getBoundingClientRect();
      const backdrop = r.width * r.height >= 0.5 * rr.width * rr.height;
      const vector = backdrop || el.tagName.toLowerCase() === 'svg' || el.getAttribute('data-sf-media') === 'svg';
      push({ x: r.left + sx, y: r.top + sy, w: r.width, h: r.height,
        fill: vector ? 'transparent' : `rgba(140,146,154,${op})`, line: vector ? `rgba(110,116,124,${op})` : null });
      if ((getComputedStyle(el).backgroundImage || '').includes('url(')) {
        el.setAttribute('data-sf-wire-bg', '');
        el.style.setProperty('background-image', 'none', 'important');
      }
    }
    if (directText(el) && !el.closest('svg')) {
      const cs = getComputedStyle(el);
      const p = k => parseFloat(cs[k]) || 0;
      const m = (cs.color || '').match(/rgba?\(([^)]+)\)/);
      const c = m ? m[1].split(/[ ,/]+/).filter(Boolean).map(Number) : [0, 0, 0];
      const a = (c.length > 3 ? c[3] : 1) * op;
      if (a > 0.02) push({
        x: r.left + sx + p('paddingLeft') + p('borderLeftWidth'), y: r.top + sy + p('paddingTop') + p('borderTopWidth'),
        w: r.width - p('paddingLeft') - p('paddingRight') - p('borderLeftWidth') - p('borderRightWidth'),
        h: r.height - p('paddingTop') - p('paddingBottom') - p('borderTopWidth') - p('borderBottomWidth'),
        fill: `rgba(${c[0]},${c[1]},${c[2]},${a})`, ink: true });
    }
  }
  // Isolate the section: anything outside it (navs, page-wide overlays, neighbours' overflow) is hidden, and
  // ancestors keep their background colour but lose background images (page textures, grids).
  for (const el of document.body.querySelectorAll('*')) {
    if (root.contains(el)) continue;
    if (el.contains(root)) {
      el.setAttribute('data-sf-wire-anc', '');   // ancestors: only their background colour shows (see style below)
      if (getComputedStyle(el).backgroundImage !== 'none') {
        el.setAttribute('data-sf-wire-bg', '');
        el.style.setProperty('background-image', 'none', 'important');
      }
      continue;
    }
    if (getComputedStyle(el).visibility !== 'hidden') {
      el.setAttribute('data-sf-wire-hide', '');
      el.style.setProperty('visibility', 'hidden', 'important');
    }
  }
  for (const el of [document.documentElement, document.body]) {
    el.setAttribute('data-sf-wire-anc', '');
    if (getComputedStyle(el).backgroundImage !== 'none') {
      el.setAttribute('data-sf-wire-bg', '');
      el.style.setProperty('background-image', 'none', 'important');
    }
  }
  const style = document.createElement('style');
  style.id = 'sf-wire-style';
  style.textContent = `${selector}, ${selector} * { color: transparent !important; -webkit-text-fill-color: transparent !important;
      text-shadow: none !important; text-decoration-color: transparent !important; caret-color: transparent !important; }
    ${selector} *, ${selector} *::before, ${selector} *::after { mask-image: none !important; -webkit-mask-image: none !important; }
    [data-sf-wire-anc] { border-color: transparent !important; box-shadow: none !important; outline-color: transparent !important; }
    [data-sf-wire-anc]::before, [data-sf-wire-anc]::after { visibility: hidden !important; }
    ${bg ? `[data-sf-wire-anc] { background-color: transparent !important; } html[data-sf-wire-anc] { background-color: ${bg} !important; }` : ''}
    [data-sf-wire-b~="self"] { border-color: transparent !important; }
    [data-sf-wire-b~="selfbg"] { background-color: transparent !important; }
    [data-sf-wire-b~="beforebg"]::before { background-color: transparent !important; }
    [data-sf-wire-b~="afterbg"]::after { background-color: transparent !important; }
    [data-sf-wire-b~="before"]::before { border-color: transparent !important; }
    [data-sf-wire-b~="after"]::after { border-color: transparent !important; }
    ${selector} img, ${selector} video, ${selector} canvas, ${selector} iframe, ${selector} svg, ${selector} svg * { visibility: hidden !important; }`;
  document.head.appendChild(style);
  const layer = document.createElement('div');
  layer.id = 'sf-wire-layer';
  layer.style.cssText = 'position:absolute;left:0;top:0;width:0;height:0;z-index:2147483647;pointer-events:none;';
  const rank = q => q.border ? 0 : q.ink ? 2 : 1;
  rects.sort((a, b) => rank(a) - rank(b));   // borders, then media, then text ink on top
  // Snap to device pixels: sources sit at fractional positions, rebuilds at half pixels; both should draw crisp edges.
  const dpr = devicePixelRatio || 1;
  const snap = v => Math.round(v * dpr) / dpr;
  for (const q of rects) {
    const x2 = snap(q.x + q.w), y2 = snap(q.y + q.h);
    q.x = snap(q.x); q.y = snap(q.y); q.w = x2 - q.x; q.h = y2 - q.y;
    if (q.w <= 0 || q.h <= 0) continue;
    const d = document.createElement('div');
    const b = q.border;
    const bcss = b ? `border-style:${b.style === 'none' ? 'solid' : b.style};border-width:${b.w.map(v => snap(v) + 'px').join(' ')};border-color:${b.col.join(' ')};border-radius:${b.rad};` : '';
    d.style.cssText = `position:absolute;left:${q.x}px;top:${q.y}px;width:${q.w}px;height:${q.h}px;background:${q.fill};box-sizing:border-box;${q.line ? `border:2px solid ${q.line};` : ''}${bcss}`;
    layer.appendChild(d);
  }
  document.body.appendChild(layer);
  return rects.length;
}
