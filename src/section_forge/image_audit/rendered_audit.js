// In-page image audit for a built Section Forge site.
// Evaluate this file's contents in the page, e.g. with Playwright:
//   const report = await page.evaluate(fs.readFileSync('packages/image-audit/rendered-audit.js', 'utf8'));
// Scroll the page to the bottom and back first so lazy images have loaded.
// Returns { viewport, summary, lcp, findings[] } where each finding is { status, check, element, message }.

(async () => {
  const dpr = window.devicePixelRatio || 1;
  const vh = window.innerHeight;
  const findings = [];
  const add = (status, check, el, message) => findings.push({ status, check, element: describe(el), message });

  function describe(el) {
    if (!el) return null;
    const id = el.id ? `#${el.id}` : '';
    const cls = typeof el.className === 'string' && el.className.trim() ? '.' + el.className.trim().split(/\s+/).slice(0, 2).join('.') : '';
    const src = el.currentSrc || el.src || el.getAttribute?.('src') || '';
    return `${el.tagName.toLowerCase()}${id}${cls}${src ? ` [${src.split('/').pop().split('?')[0]}]` : ''}`;
  }
  const docTop = el => el.getBoundingClientRect().top + window.scrollY;
  const isAboveFold = el => docTop(el) < vh;
  const isVisible = el => {
    const r = el.getBoundingClientRect();
    const cs = getComputedStyle(el);
    return r.width > 0 && r.height > 0 && cs.visibility !== 'hidden' && cs.display !== 'none' && Number(cs.opacity) > 0;
  };

  // Largest Contentful Paint element (buffered entries).
  const lcpEl = await new Promise(resolve => {
    let last = null;
    try {
      const po = new PerformanceObserver(list => { for (const e of list.getEntries()) last = e.element; });
      po.observe({ type: 'largest-contentful-paint', buffered: true });
      setTimeout(() => { po.disconnect(); resolve(last); }, 300);
    } catch { resolve(null); }
  });

  const imgs = [...document.images].filter(isVisible);

  // Fallback LCP guess: largest above-the-fold image.
  const lcpImg = (lcpEl && lcpEl.tagName === 'IMG') ? lcpEl
    : imgs.filter(isAboveFold).sort((a, b) => {
        const ra = a.getBoundingClientRect(), rb = b.getBoundingClientRect();
        return rb.width * rb.height - ra.width * ra.height;
      })[0] || null;

  // For a w-descriptor srcset, naturalWidth is density-corrected (≈ the sizes width), so read the chosen
  // candidate's declared width instead; fall back to naturalWidth for plain src images.
  const intrinsicWidth = (img) => {
    const cur = img.currentSrc;
    const sets = [img.getAttribute('srcset')];
    if (img.parentElement?.tagName === 'PICTURE') img.parentElement.querySelectorAll('source').forEach(s => sets.push(s.getAttribute('srcset')));
    if (cur) for (const set of sets.filter(Boolean)) for (const part of set.split(',')) {
      const [u, d] = part.trim().split(/\s+/);
      if (d && /^\d+w$/.test(d) && new URL(u, location.href).href === cur) return parseInt(d, 10);
    }
    return img.naturalWidth;
  };

  for (const img of imgs) {
    const r = img.getBoundingClientRect();
    const above = isAboveFold(img);

    // Broken
    if (img.complete && img.naturalWidth === 0) { add('fail', 'broken', img, 'Image failed to load'); continue; }

    // Alt text
    const decorativeRole = img.getAttribute('role') === 'presentation' || img.getAttribute('aria-hidden') === 'true';
    if (!img.hasAttribute('alt') && !decorativeRole) add('fail', 'alt', img, 'Missing alt attribute (use alt="" if decorative)');
    else {
      const alt = (img.getAttribute('alt') || '').trim();
      if (/\.(jpe?g|png|webp|avif|gif|svg)$/i.test(alt) || /^(image|img|photo|picture|graphic|screenshot)\s*(of)?\b/i.test(alt) || /^(dsc|img)[-_]?\d+/i.test(alt))
        add('warn', 'alt', img, `Alt text looks unhelpful: "${alt}"`);
      if (alt.length > 150) add('warn', 'alt', img, `Alt text is long (${alt.length} chars): move detail to a caption`);
    }

    // Resolution vs rendered size
    const nw = img.naturalWidth ? intrinsicWidth(img) : 0;
    if (nw && r.width) {
      const need = r.width * dpr;
      const ratio = nw / need;
      if (ratio < 0.75) add('fail', 'resolution', img, `Under-resolved: ${nw}px source for ${Math.round(need)}px needed (${Math.round(r.width)}css × ${dpr}dpr)`);
      else if (ratio < 1) add('warn', 'resolution', img, `Slightly under-resolved: ${nw}px for ${Math.round(need)}px needed`);
      else if (ratio > 2.5 && !img.srcset) add('warn', 'oversize', img, `Oversized: ${nw}px source for ${Math.round(need)}px needed, add srcset/sizes`);
    }

    // Layout shift protection
    const hasDims = img.hasAttribute('width') && img.hasAttribute('height');
    const cssAspect = getComputedStyle(img).aspectRatio;
    if (!hasDims && (!cssAspect || cssAspect === 'auto')) add('fail', 'dimensions', img, 'No width/height attributes or CSS aspect-ratio (causes layout shift)');

    // Responsive images
    const inPicture = img.parentElement?.tagName === 'PICTURE';
    if (r.width > 400 && !img.srcset && !inPicture) add('warn', 'srcset', img, `Rendered ${Math.round(r.width)}px wide without srcset/sizes`);
    if (img.srcset && /\d+w/.test(img.srcset) && !img.sizes) add('warn', 'sizes', img, 'srcset uses w descriptors but has no sizes attribute');

    // Loading strategy
    const loading = img.getAttribute('loading');
    if (img === lcpImg) {
      if (loading === 'lazy') add('fail', 'lcp', img, 'LCP image is lazy-loaded');
      if (img.getAttribute('fetchpriority') !== 'high') add('warn', 'lcp', img, 'LCP image should have fetchpriority="high"');
    } else if (above && loading === 'lazy') {
      add('warn', 'lazy', img, 'Above-the-fold image is lazy-loaded');
    } else if (!above && loading !== 'lazy') {
      add('warn', 'lazy', img, 'Below-the-fold image is not lazy-loaded');
    }
    if (img !== lcpImg && img.getAttribute('decoding') !== 'async') add('info', 'decoding', img, 'Consider decoding="async"');
  }

  // Text over images: flag for screenshot contrast check.
  const mediaRects = [
    ...imgs.map(el => ({ el, r: el.getBoundingClientRect() })),
    ...[...document.querySelectorAll('body *')]
      .filter(el => getComputedStyle(el).backgroundImage.includes('url('))
      .map(el => ({ el, r: el.getBoundingClientRect() })),
  ].filter(m => m.r.width > 100 && m.r.height > 100);

  const textEls = [...document.querySelectorAll('h1,h2,h3,h4,p,a,button,span,li')]
    .filter(el => isVisible(el) && el.childNodes.length && [...el.childNodes].some(n => n.nodeType === 3 && n.textContent.trim()));
  const flagged = new Set();
  for (const t of textEls) {
    const tr = t.getBoundingClientRect();
    for (const m of mediaRects) {
      if (m.el.contains(t) && m.el.tagName === 'IMG') continue;
      const overlap = tr.left < m.r.right && tr.right > m.r.left && tr.top < m.r.bottom && tr.bottom > m.r.top;
      const behind = m.el.contains(t) || getComputedStyle(m.el).position === 'absolute' || getComputedStyle(m.el).position === 'fixed' || m.el.tagName === 'IMG';
      if (overlap && behind && !flagged.has(t)) {
        flagged.add(t);
        add('warn', 'text-over-image', t, `Text "${t.textContent.trim().slice(0, 40)}" sits over ${describe(m.el)}: verify contrast ≥ 4.5:1 (3:1 large) on a screenshot at the worst crop`);
        break;
      }
    }
  }

  // Meaningful CSS background images
  for (const { el, r } of mediaRects) {
    if (el.tagName === 'IMG') continue;
    const hasText = el.innerText && el.innerText.trim().length > 0;
    const labelled = el.getAttribute('role') === 'img' && (el.getAttribute('aria-label') || el.getAttribute('aria-labelledby'));
    if (!hasText && !labelled && r.width * r.height > 200 * 200)
      add('info', 'bg-image', el, 'Large CSS background image with no text: if it carries meaning, add role="img" + aria-label');
  }

  // Inline SVG
  for (const svg of document.querySelectorAll('svg')) {
    if (!isVisible(svg)) continue;
    const hidden = svg.getAttribute('aria-hidden') === 'true';
    const named = svg.getAttribute('aria-label') || svg.getAttribute('aria-labelledby') || svg.querySelector('title');
    const inNamedControl = svg.closest('button,a')?.textContent.trim() || svg.closest('button,a')?.getAttribute('aria-label');
    if (!hidden && !named) add('warn', 'svg', svg, inNamedControl ? 'Decorative icon inside a labelled control: add aria-hidden="true"' : 'SVG has no accessible name and is not aria-hidden');
  }

  // Video
  for (const v of document.querySelectorAll('video')) {
    if (v.autoplay && !v.muted) add('fail', 'video', v, 'Autoplays with sound');
    if (!v.getAttribute('poster')) add('warn', 'video', v, 'No poster image');
    if (v.autoplay && !v.controls) add('warn', 'video', v, 'Autoplaying video needs a visible pause control (WCAG 2.2.2)');
    if (v.autoplay && matchMedia('(prefers-reduced-motion: reduce)').matches && !v.paused) add('fail', 'video', v, 'Video plays despite prefers-reduced-motion');
  }

  const summary = findings.reduce((s, f) => { s[f.status] = (s[f.status] || 0) + 1; return s; }, { images: imgs.length });
  return { viewport: { width: innerWidth, height: vh, dpr }, lcp: describe(lcpImg), summary, findings };
})();
