// Extract a meaningful element tree with boxes and computed styles for one section.
// Called as page.evaluate(<this file>, { selector }). Requires data-sf-id attributes (assign_ids.js).
({ selector }) => {
  const root = document.querySelector(selector);
  if (!root) return null;

  const LAYOUT = ['display', 'position', 'top', 'right', 'bottom', 'left', 'zIndex', 'boxSizing',
    'width', 'height', 'minWidth', 'maxWidth', 'minHeight', 'maxHeight',
    'marginTop', 'marginRight', 'marginBottom', 'marginLeft',
    'paddingTop', 'paddingRight', 'paddingBottom', 'paddingLeft',
    'flexDirection', 'flexWrap', 'justifyContent', 'alignItems', 'alignContent', 'alignSelf',
    'rowGap', 'columnGap', 'flexGrow', 'flexShrink', 'flexBasis', 'order',
    'gridTemplateColumns', 'gridTemplateRows', 'gridTemplateAreas', 'gridColumn', 'gridRow', 'gridAutoFlow',
    'overflowX', 'overflowY', 'aspectRatio', 'objectFit', 'objectPosition'];
  const VISUAL = ['backgroundColor', 'backgroundImage', 'backgroundSize', 'backgroundPosition', 'backgroundRepeat',
    'backgroundClip', 'backgroundOrigin', 'maskImage', 'webkitMaskImage', 'maskSize', 'maskPosition', 'maskRepeat',
    'opacity', 'mixBlendMode', 'backdropFilter', 'filter', 'transform', 'transformOrigin', 'clipPath',
    'borderTopWidth', 'borderRightWidth', 'borderBottomWidth', 'borderLeftWidth',
    'borderTopStyle', 'borderRightStyle', 'borderBottomStyle', 'borderLeftStyle',
    'borderTopColor', 'borderRightColor', 'borderBottomColor', 'borderLeftColor',
    'borderTopLeftRadius', 'borderTopRightRadius', 'borderBottomRightRadius', 'borderBottomLeftRadius',
    'boxShadow', 'outlineStyle', 'outlineWidth', 'outlineColor', 'outlineOffset', 'cursor',
    'transitionProperty', 'transitionDuration', 'transitionTimingFunction', 'transitionDelay',
    'animationName', 'animationDuration', 'animationTimingFunction', 'animationDelay', 'animationIterationCount'];
  const TEXT = ['fontFamily', 'fontSize', 'fontWeight', 'fontStyle', 'lineHeight', 'letterSpacing',
    'textTransform', 'textAlign', 'textDecorationLine', 'whiteSpace', 'textWrap', 'fontFeatureSettings',
    'fontVariantNumeric', 'color'];

  const DEFAULTS = new Set(['none', 'normal', 'auto', '0px', '0s', 'static', 'visible', 'rgba(0, 0, 0, 0)',
    'nowrap row', '0', '1', 'stretch', 'flex-start', 'start', 'baseline', 'ease', 'all', 'medium',
    'repeat', '0% 0%', 'auto auto', 'content-box', 'initial', '50% 50%', 'fill', 'running']);
  const KEEP_ALWAYS = new Set(['display', 'position', 'width', 'height', 'opacity', 'color', 'fontSize', 'fontWeight', 'fontFamily', 'lineHeight']);

  const SEMANTIC = new Set(['SECTION', 'HEADER', 'NAV', 'FOOTER', 'MAIN', 'ARTICLE', 'ASIDE', 'H1', 'H2', 'H3', 'H4', 'H5', 'H6',
    'P', 'UL', 'OL', 'LI', 'FIGURE', 'FIGCAPTION', 'BLOCKQUOTE', 'FORM', 'LABEL', 'TABLE', 'DETAILS', 'SUMMARY', 'DIALOG']);
  const MEDIA = new Set(['IMG', 'SVG', 'VIDEO', 'PICTURE', 'CANVAS', 'IFRAME']);
  const INTERACTIVE = new Set(['A', 'BUTTON', 'INPUT', 'SELECT', 'TEXTAREA', 'SUMMARY']);
  const IMPLICIT_ROLE = { A: 'link', BUTTON: 'button', NAV: 'navigation', HEADER: 'banner', FOOTER: 'contentinfo',
    MAIN: 'main', IMG: 'img', UL: 'list', OL: 'list', LI: 'listitem', H1: 'heading', H2: 'heading', H3: 'heading',
    H4: 'heading', H5: 'heading', H6: 'heading', FORM: 'form', INPUT: 'textbox', SECTION: 'region', FIGURE: 'figure', BLOCKQUOTE: 'blockquote' };

  const rootRect = root.getBoundingClientRect();
  // Boxes on Chrome's own layout grid (1/64 px, exact in JSON): coarser rounding moves edges that sit near a
  // device-pixel boundary by a whole device pixel when rebuilt.
  const r05 = v => Math.round(v * 64) / 64;
  const box = el => {
    const r = el.getBoundingClientRect();
    return { x: r05(r.left - rootRect.left), y: r05(r.top - rootRect.top), w: r05(r.width), h: r05(r.height) };
  };

  // ---- colour + contrast ----
  const parseColor = s => {
    const m = s && s.match(/rgba?\(([^)]+)\)/);
    if (!m) return null;
    const p = m[1].split(/[ ,/]+/).filter(Boolean).map(Number);
    return { r: p[0], g: p[1], b: p[2], a: p.length > 3 ? p[3] : 1 };
  };
  const lum = c => {
    const f = v => { v /= 255; return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; };
    return 0.2126 * f(c.r) + 0.7152 * f(c.g) + 0.0722 * f(c.b);
  };
  const contrast = (a, b) => { const [l1, l2] = [lum(a), lum(b)].sort((x, y) => y - x); return (l1 + 0.05) / (l2 + 0.05); };
  // Composite translucent backgrounds up the tree until an opaque one (or white as the canvas).
  const effectiveBg = el => {
    let overImage = false;
    const layers = [];
    let base = null;
    const r0 = el.getBoundingClientRect();
    const cx = r0.left + r0.width / 2, cy = r0.top + r0.height / 2;
    for (let e = el; e; e = e.parentElement) {
      if (e !== el && e !== document.documentElement && e !== document.body) {
        // An ancestor only paints behind the element if its box covers it (absolute children, zero-height or
        // display:contents wrappers don't).
        const r = e.getBoundingClientRect();
        if (r.width === 0 || r.height === 0 || cx < r.left || cx > r.right || cy < r.top || cy > r.bottom) continue;
      }
      const cs = getComputedStyle(e);
      if (cs.backgroundImage && cs.backgroundImage !== 'none') overImage = true;
      const c = parseColor(cs.backgroundColor);
      if (c && c.a >= 1) { base = c; break; }
      if (c && c.a > 0) layers.push(c);
    }
    const approximate = !base;
    let out = base || { r: 255, g: 255, b: 255, a: 1 };
    for (const l of layers.reverse()) out = { r: l.r * l.a + out.r * (1 - l.a), g: l.g * l.a + out.g * (1 - l.a), b: l.b * l.a + out.b * (1 - l.a), a: 1 };
    return { color: out, overImage, approximate };
  };
  const blend = (fg, bg) => fg.a >= 1 ? fg : { r: fg.r * fg.a + bg.r * (1 - fg.a), g: fg.g * fg.a + bg.g * (1 - fg.a), b: fg.b * fg.a + bg.b * (1 - fg.a), a: 1 };
  const hex = c => '#' + [c.r, c.g, c.b].map(v => Math.round(v).toString(16).padStart(2, '0')).join('');

  // ---- visibility / meaning ----
  const isHidden = (el, cs) => cs.display === 'none' || cs.visibility === 'hidden' ||
    (el.getBoundingClientRect().width === 0 && el.getBoundingClientRect().height === 0 && cs.overflow !== 'visible');
  const directText = el => [...el.childNodes].filter(n => n.nodeType === 3).map(n => n.textContent).join(' ').replace(/\s+/g, ' ').trim();
  const hasVisual = cs => (parseColor(cs.backgroundColor)?.a || 0) > 0 || cs.backgroundImage !== 'none' ||
    ['Top', 'Right', 'Bottom', 'Left'].some(s => parseFloat(cs['border' + s + 'Width']) > 0 && cs['border' + s + 'Style'] !== 'none') ||
    cs.boxShadow !== 'none' || cs.outlineStyle !== 'none' || cs.backdropFilter !== 'none' || cs.filter !== 'none' || cs.clipPath !== 'none';

  const pick = (cs, props) => {
    const out = {};
    for (const p of props) {
      const v = cs[p];
      if (v === undefined || v === '') continue;
      if (!KEEP_ALWAYS.has(p) && DEFAULTS.has(v)) continue;
      out[p] = v;
    }
    return out;
  };

  const hidden = [];
  const fontsUsed = new Set();

  // ::before / ::after that paint something (offset "3D" edges, connector ticks, divider lines, overlays).
  // Positioned pseudos get a pre-transform box from their resolved offsets; their transform is kept separately.
  const pseudos = el => {
    const out = [];
    const pr = el.getBoundingClientRect();
    const ecs = getComputedStyle(el);
    for (const ps of ['::before', '::after']) {
      const cs = getComputedStyle(el, ps);
      if (!cs.content || cs.content === 'none' || cs.content === 'normal' || cs.display === 'none') continue;
      if (!hasVisual(cs) || !['absolute', 'fixed'].includes(cs.position)) continue;
      const n = v => parseFloat(v) || 0;
      const extra = cs.boxSizing === 'border-box' ? 0 : 1;
      const w = n(cs.width) + extra * (n(cs.paddingLeft) + n(cs.paddingRight) + n(cs.borderLeftWidth) + n(cs.borderRightWidth));
      const h = n(cs.height) + extra * (n(cs.paddingTop) + n(cs.paddingBottom) + n(cs.borderTopWidth) + n(cs.borderBottomWidth));
      if (w <= 0 || h <= 0) continue;
      const left = pr.left + n(ecs.borderLeftWidth) + (cs.left !== 'auto' ? n(cs.left) : pr.width - n(ecs.borderLeftWidth) - n(ecs.borderRightWidth) - n(cs.right) - w);
      const top = pr.top + n(ecs.borderTopWidth) + (cs.top !== 'auto' ? n(cs.top) : pr.height - n(ecs.borderTopWidth) - n(ecs.borderBottomWidth) - n(cs.bottom) - h);
      const styles = { ...pick(cs, LAYOUT), ...pick(cs, VISUAL) };
      out.push({ id: el.dataset.sfId + ps, tag: ps, pseudo: true,
        box: { x: r05(left - rootRect.left), y: r05(top - rootRect.top), w: r05(w), h: r05(h) }, styles });
    }
    return out;
  };

  let lateId = 0;
  function visit(el, isRoot) {
    if (!el.dataset.sfId) el.dataset.sfId = 'late' + (++lateId);  // rendered after ids were assigned
    const cs = getComputedStyle(el);
    if (!isRoot && isHidden(el, cs)) { hidden.push(el.dataset.sfId); return []; }

    const tag = el.tagName.toUpperCase();
    const text = directText(el);
    const visibleKids = [...el.children].filter(c => { const s = getComputedStyle(c); return s.display !== 'none'; });
    const isMedia = MEDIA.has(tag) || el instanceof SVGSVGElement;
    const meaningful = isRoot || text || isMedia || INTERACTIVE.has(tag) || SEMANTIC.has(tag) ||
      el.hasAttribute('role') || el.hasAttribute('tabindex') || hasVisual(cs) ||
      ((cs.display.includes('flex') || cs.display.includes('grid')) && visibleKids.length >= 2) ||
      cs.position === 'absolute' || cs.position === 'fixed' || cs.position === 'sticky' ||
      cs.animationName !== 'none' || cs.transform !== 'none' ||
      cs.overflowX !== 'visible' || cs.overflowY !== 'visible';   // clipping containers (marquee viewports, collapsed panels)
    const pseudoNodes = isMedia ? [] : pseudos(el);

    const children = [];
    if (!isMedia) for (const c of el.children) children.push(...visit(c, false));
    if (!meaningful && !pseudoNodes.length) return children; // pass-through wrapper

    const node = { id: el.dataset.sfId, tag: tag.toLowerCase(), box: box(el) };
    // Rotated / scaled / skewed elements (diamond markers, chevrons, tilted badges, rotated icon circles): `box` is the
    // transformed bounding box; `pre` is the layout box before the transform, so a rebuild can place it and apply the
    // transform. Children keep their own measured (on-screen) boxes.
    if (cs.transform !== 'none') {
      const v = cs.transform.startsWith('matrix(') ? cs.transform.slice(7, -1).split(',').map(Number) : null;
      const linear = !v || Math.abs(v[0] - 1) > 1e-3 || Math.abs(v[1]) > 1e-3 || Math.abs(v[2]) > 1e-3 || Math.abs(v[3] - 1) > 1e-3;
      if (linear) {
        const keep = k => [el.style.getPropertyValue(k), el.style.getPropertyPriority(k)];
        const [tr, trp] = keep('transform'), [tn, tnp] = keep('transition');
        el.style.setProperty('transition', 'none', 'important');
        el.style.setProperty('transform', 'none', 'important');
        node.pre = box(el);
        if (tr) el.style.setProperty('transform', tr, trp); else el.style.removeProperty('transform');
        void el.offsetWidth;  // apply the restore before transitions come back, so nothing animates
        if (tn) el.style.setProperty('transition', tn, tnp); else el.style.removeProperty('transition');
      }
    }
    const role = el.getAttribute('role') || IMPLICIT_ROLE[tag];
    if (role) node.role = role;
    if (/^H[1-6]$/.test(tag)) node.level = Number(tag[1]);
    node.styles = { ...pick(cs, LAYOUT), ...pick(cs, VISUAL) };
    if (text) {
      node.text = text.slice(0, 300);
      node.textLength = text.length;
      Object.assign(node.styles, pick(cs, TEXT));
      const lh = parseFloat(cs.lineHeight) || parseFloat(cs.fontSize) * 1.2;
      node.lines = Math.max(1, Math.round(el.getBoundingClientRect().height / lh));
      fontsUsed.add(cs.fontFamily);
      const bg = effectiveBg(el);
      const fgRaw = parseColor(cs.color);
      const fg = fgRaw && blend(fgRaw, bg.color);
      if (fg) node.contrast = { ratio: Math.round(contrast(fg, bg.color) * 100) / 100, fg: hex(fg), bg: hex(bg.color), overImage: bg.overImage, approximate: bg.approximate };
    }
    const attrs = {};
    for (const a of ['href', 'alt', 'aria-label', 'aria-labelledby', 'aria-hidden', 'aria-expanded', 'aria-controls', 'type', 'loading', 'fetchpriority', 'tabindex', 'title']) {
      if (el.hasAttribute(a)) attrs[a] = a === 'href' ? el.getAttribute(a).slice(0, 200) : el.getAttribute(a);
    }
    if (Object.keys(attrs).length) node.attrs = attrs;

    if (tag === 'IMG') {
      node.media = { kind: 'img', natural: [el.naturalWidth, el.naturalHeight], src: (el.currentSrc || el.src).split('/').pop().split('?')[0],
        srcset: !!el.srcset, sizes: el.sizes || null, objectFit: cs.objectFit, objectPosition: cs.objectPosition };
    } else if (tag === 'VIDEO') {
      node.media = { kind: 'video', autoplay: el.autoplay, muted: el.muted, loop: el.loop, controls: el.controls, poster: !!el.poster };
    } else if (el instanceof SVGSVGElement) {
      node.media = { kind: 'svg', viewBox: el.getAttribute('viewBox'), title: el.querySelector('title')?.textContent || null };
    } else if (tag === 'CANVAS' || tag === 'IFRAME') {
      node.media = { kind: tag.toLowerCase() };
    } else if (cs.backgroundImage.includes('url(')) {
      node.media = { kind: 'background', src: (cs.backgroundImage.match(/url\("?([^")]+)/)?.[1] || '').split('/').pop().split('?')[0] };
    }
    const before = pseudoNodes.filter(p => p.tag === '::before'), after = pseudoNodes.filter(p => p.tag === '::after');
    const kids = [...before, ...children, ...after];
    if (kids.length) node.children = kids;
    return [node];
  }

  const [tree] = visit(root, true);
  const docEl = document.documentElement;
  return {
    viewport: { width: innerWidth, height: innerHeight, dpr: devicePixelRatio },
    section: { x: r05(rootRect.left + scrollX), y: r05(rootRect.top + scrollY), w: r05(rootRect.width), h: r05(rootRect.height),
      background: hex(effectiveBg(root).color) },
    tree,
    hidden,
    fonts: {
      used: [...fontsUsed],
      loaded: [...document.fonts].filter(f => f.status === 'loaded').map(f => ({ family: f.family.replace(/"/g, ''), weight: f.weight, style: f.style })),
    },
    overflow: { document: docEl.scrollWidth > docEl.clientWidth + 1, section: root.scrollWidth > root.clientWidth + 1 },
  };
}
