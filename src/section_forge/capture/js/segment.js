// Split a page into top-level sections. Returns [{selector, name, tag, box, fixed, outline}].
() => {
  const vw = document.documentElement.clientWidth;
  const docH = document.documentElement.scrollHeight;
  const IGNORE = new Set(['SCRIPT', 'STYLE', 'LINK', 'META', 'NOSCRIPT', 'TEMPLATE', 'SVG', 'IFRAME']);

  const rect = el => { const r = el.getBoundingClientRect(); return { x: r.left + scrollX, y: r.top + scrollY, w: r.width, h: r.height }; };
  const visible = el => { const cs = getComputedStyle(el); return cs.display !== 'none' && cs.visibility !== 'hidden' && cs.opacity !== '0'; };
  const isFixed = el => ['fixed', 'sticky'].includes(getComputedStyle(el).position);

  const cssPath = el => {
    if (el.id && /^[A-Za-z][\w-]*$/.test(el.id) && document.querySelectorAll('#' + el.id).length === 1) return '#' + el.id;
    const parts = [];
    for (let e = el; e && e !== document.body; e = e.parentElement) {
      if (e.id && /^[A-Za-z][\w-]*$/.test(e.id) && document.querySelectorAll('#' + e.id).length === 1) { parts.unshift('#' + e.id); break; }
      const sibs = [...e.parentElement.children].filter(s => s.tagName === e.tagName);
      parts.unshift(e.tagName.toLowerCase() + (sibs.length > 1 ? `:nth-of-type(${sibs.indexOf(e) + 1})` : ''));
    }
    if (!parts[0] || !parts[0].startsWith('#')) parts.unshift('body');
    return parts.join(' > ');
  };

  const vh = innerHeight;
  const isBadge = el => /badge/i.test(el.id + ' ' + (el.className || '').toString());
  // A fixed/sticky bar at the top of the viewport (site nav). Badges and floating widgets are not sections.
  const isTopBar = el => {
    if (!isFixed(el) || isBadge(el)) return false;
    const r = el.getBoundingClientRect();
    return r.width >= vw * 0.5 && r.height >= 24 && r.height <= 200 && r.top <= 10;
  };
  // Children, seeing through `display: contents` wrappers (they have no box; Framer uses them a lot).
  const children = node => [...node.children].flatMap(c => getComputedStyle(c).display === 'contents' ? children(c) : [c]);
  // Empty absolutely-positioned layers (backgrounds, grain, glows) are decoration, not sections.
  const isDecor = c => getComputedStyle(c).position === 'absolute' && !(c.innerText || '').trim() &&
    !c.querySelector('img, video, canvas, picture');
  // Flow children that look like page-level blocks.
  const flowBlocks = node => children(node).filter(c => {
    if (IGNORE.has(c.tagName.toUpperCase()) || !visible(c) || isFixed(c) || isBadge(c) || isDecor(c)) return false;
    const r = c.getBoundingClientRect();
    return r.height >= 40 && r.width >= vw * 0.6;
  });

  const out = new Set();
  const collectBars = node => children(node).forEach(c => { if (isTopBar(c)) out.add(c); });
  // Go down through wrappers that hold a single block.
  const descend = (node, collect) => {
    for (let i = 0; i < 25; i++) {
      if (collect) collectBars(node);
      const kids = flowBlocks(node);
      if (kids.length !== 1) return node;
      node = kids[0];
    }
    return node;
  };
  const walk = (node, depth) => {
    node = descend(node, true);
    const kids = flowBlocks(node);
    if (kids.length === 0 || depth > 8) { if (node !== document.body) out.add(node); return; }
    const total = kids.reduce((s, k) => s + k.getBoundingClientRect().height, 0);
    for (const k of kids) {
      const h = k.getBoundingClientRect().height;
      const inner = descend(k, false);
      // Expand a dominant container (e.g. <main>) that itself holds several blocks.
      if (h >= total * 0.5 && h > vh * 1.5 && flowBlocks(inner).length >= 3) walk(k, depth + 1);
      else { collectBars(k); out.add(k); }
    }
  };
  walk(document.body, 0);
  const ordered = [...out].sort((a, b) => (isFixed(b) - isFixed(a)) || (rect(a).y - rect(b).y));

  const text = el => (el.innerText || '').replace(/\s+/g, ' ').trim();
  return ordered.map((el, i) => {
    const heads = [...el.querySelectorAll('h1,h2,h3,h4,h5,h6,[role="heading"]')].filter(visible);
    const firstHead = heads[0] ? text(heads[0]).slice(0, 120) : null;
    const name = el.dataset.framerName || el.getAttribute('aria-label') || (el.id && !/^[a-z0-9]{6,}$/i.test(el.id) ? el.id : null) || null;
    const words = text(el).split(' ').filter(Boolean).length;
    return {
      index: i,
      selector: cssPath(el),
      tag: el.tagName.toLowerCase(),
      role: el.getAttribute('role') || null,
      name,
      fixed: isFixed(el),
      box: rect(el),
      outline: {
        heading: firstHead,
        headings: heads.slice(0, 12).map(h => ({ level: Number((h.tagName.match(/\d/) || [h.getAttribute('aria-level') || 0])[0]), text: text(h).slice(0, 80) })),
        h1: el.querySelectorAll('h1').length,
        images: el.querySelectorAll('img, picture, [style*="background-image"]').length,
        videos: el.querySelectorAll('video').length,
        svgs: el.querySelectorAll('svg').length,
        buttons: el.querySelectorAll('button, [role="button"]').length,
        links: el.querySelectorAll('a[href]').length,
        inputs: el.querySelectorAll('input, textarea, select').length,
        lists: el.querySelectorAll('ul, ol').length,
        words,
        has_price: /[$€£]\s?\d|\/\s?(mo|month|yr|year)\b/i.test(text(el)),
        has_quote: !!el.querySelector('blockquote') || /[“"].{20,}[”"]/.test(text(el).slice(0, 2000)),
        has_details: !!el.querySelector('details, [aria-expanded]'),
      },
    };
  }).concat([{ meta: { vw, docH } }]);
}
