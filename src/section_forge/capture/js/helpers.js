// Shared in-page helpers. Evaluated once per page; exposes window.__sf.
(() => {
  const MOTION_PROPS = ['opacity', 'transform', 'clipPath', 'filter', 'translate', 'scale', 'rotate'];
  const STATE_PROPS = ['color', 'backgroundColor', 'backgroundImage', 'borderTopColor', 'borderBottomColor',
    'borderLeftColor', 'borderRightColor', 'borderTopWidth', 'boxShadow', 'transform', 'opacity', 'textDecorationLine',
    'outlineStyle', 'outlineWidth', 'outlineColor', 'outlineOffset', 'filter', 'width', 'height', 'letterSpacing',
    'translate', 'scale'];

  const root = sel => document.querySelector(sel);

  window.__sf = {
    MOTION_PROPS, STATE_PROPS,

    assignIds(sel) {
      const r = root(sel);
      if (!r) return 0;
      r.setAttribute('data-sf-id', 'root');
      const all = r.querySelectorAll('*');
      all.forEach((el, i) => { if (!el.hasAttribute('data-sf-id')) el.setAttribute('data-sf-id', 'e' + i); });
      return all.length;
    },

    elements(sel, limit = 600) {
      const r = root(sel);
      if (!r) return [];
      return [r, ...r.querySelectorAll('[data-sf-id]')].filter(el => !el.closest('svg') || el instanceof SVGSVGElement).slice(0, limit);
    },

    sample(sel, props) {
      const out = {};
      for (const el of this.elements(sel)) {
        const cs = getComputedStyle(el);
        const v = {};
        for (const p of props) v[p] = cs[p];
        out[el.dataset.sfId] = v;
      }
      return out;
    },

    // Sample motion props over time (for entrance animations).
    async sampleOverTime(sel, durationMs, intervalMs) {
      const frames = [];
      const t0 = performance.now();
      while (performance.now() - t0 <= durationMs) {
        frames.push({ t: Math.round(performance.now() - t0), values: this.sample(sel, MOTION_PROPS) });
        await new Promise(r => setTimeout(r, intervalMs));
      }
      return frames;
    },

    // Scroll like a reader from `fromY` to `toY` over scrollMs (ease-out), sampling all along and for totalMs overall.
    async sampleWhileScrolling(sel, fromY, toY, scrollMs, totalMs, intervalMs) {
      window.scrollTo({ top: fromY, behavior: 'instant' });
      await new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)));
      const frames = [];
      const t0 = performance.now();
      let lastSample = -Infinity;
      await new Promise(resolve => {
        const tick = () => {
          const t = performance.now() - t0;
          const p = Math.min(1, t / scrollMs);
          window.scrollTo({ top: fromY + (toY - fromY) * (1 - (1 - p) ** 3), behavior: 'instant' });
          if (t - lastSample >= intervalMs) {
            lastSample = t;
            frames.push({ t: Math.round(t), scrollY: Math.round(scrollY), values: this.sample(sel, MOTION_PROPS) });
          }
          if (t < totalMs) requestAnimationFrame(tick); else resolve();
        };
        requestAnimationFrame(tick);
      });
      return frames;
    },

    // Wait for the section to exist (right after navigation), then sample from load.
    async sampleFromLoad(sel, durationMs, intervalMs) {
      const t0 = performance.now();
      while (!root(sel) && performance.now() - t0 < 10000) await new Promise(r => requestAnimationFrame(r));
      if (!root(sel)) return [];
      this.assignIds(sel);
      return this.sampleOverTime(sel, durationMs, intervalMs);
    },

    contentHash(sel) {
      const r = root(sel);
      return r ? (r.innerText || '') + '|' + [...r.querySelectorAll('*')].map(e => e.tagName).join(',') : '';
    },

    animations(sel) {
      const r = root(sel);
      if (!r) return [];
      const fix = v => (v === Infinity ? 'infinite' : v);
      return document.getAnimations()
        .filter(a => a.effect && a.effect.target && r.contains(a.effect.target))
        .map(a => {
          const t = a.effect.getComputedTiming();
          return {
            type: a.constructor.name,
            name: a.animationName || a.transitionProperty || a.id || null,
            target: a.effect.target.dataset ? a.effect.target.dataset.sfId : null,
            pseudo: a.effect.pseudoElement || null,
            timing: { duration: fix(t.duration), delay: t.delay, endDelay: t.endDelay, easing: t.easing,
              iterations: fix(t.iterations), direction: t.direction, fill: t.fill },
            keyframes: a.effect.getKeyframes().map(k => {
              const o = {};
              for (const [key, val] of Object.entries(k)) if (key !== 'computedOffset' && key !== 'composite') o[key] = val;
              return o;
            }),
            playState: a.playState,
          };
        });
    },

    // Candidates for interaction states, in DOM order.
    interactive(sel, limit = 30) {
      const r = root(sel);
      if (!r) return [];
      const q = 'a[href], button, [role="button"], [role="tab"], [role="link"], summary, input, select, textarea, [tabindex]:not([tabindex="-1"])';
      const set = new Set(r.querySelectorAll(q));
      for (const el of r.querySelectorAll('*')) {
        const cs = getComputedStyle(el);
        if (cs.cursor === 'pointer' && !(el.parentElement && getComputedStyle(el.parentElement).cursor === 'pointer')) set.add(el);
      }
      return [...set].filter(el => {
        const b = el.getBoundingClientRect();
        return b.width > 0 && b.height > 0 && getComputedStyle(el).visibility !== 'hidden';
      }).slice(0, limit).map(el => el.dataset.sfId);
    },

    // Styles of an element and its first descendants, for state deltas.
    stateStyles(id, maxDesc = 25) {
      const el = document.querySelector(`[data-sf-id="${id}"]`);
      if (!el) return {};
      const out = {};
      for (const e of [el, ...el.querySelectorAll('[data-sf-id]')].slice(0, maxDesc + 1)) {
        const cs = getComputedStyle(e);
        const v = {};
        for (const p of STATE_PROPS) v[p] = cs[p];
        out[e.dataset.sfId] = v;
      }
      return out;
    },

    // Sample an element's state styles over time (JS-driven hovers have no CSS transition to read).
    async sampleState(id, durationMs, intervalMs) {
      const frames = [];
      const t0 = performance.now();
      while (performance.now() - t0 <= durationMs) {
        frames.push({ t: Math.round(performance.now() - t0), values: this.stateStyles(id, 6) });
        await new Promise(r => setTimeout(r, intervalMs));
      }
      return frames;
    },

    transitionOf(id) {
      const el = document.querySelector(`[data-sf-id="${id}"]`);
      if (!el) return null;
      const cs = getComputedStyle(el);
      return { property: cs.transitionProperty, duration: cs.transitionDuration, easing: cs.transitionTimingFunction, delay: cs.transitionDelay };
    },

    center(id) {
      const el = document.querySelector(`[data-sf-id="${id}"]`);
      if (!el) return null;
      el.scrollIntoView({ block: 'center', behavior: 'instant' });
      const b = el.getBoundingClientRect();
      return { x: b.left + b.width / 2, y: b.top + b.height / 2 };
    },

    // Insert a focusable probe just before the section so Tab enters it next.
    focusProbe(sel) {
      const r = root(sel);
      const probe = document.createElement('a');
      probe.href = '#';
      probe.setAttribute('data-sf-probe', '');
      probe.textContent = 'probe';
      probe.style.cssText = 'position:absolute;width:1px;height:1px;overflow:hidden;';
      r.parentNode.insertBefore(probe, r);
      probe.focus();
      return true;
    },
    removeProbe() { document.querySelectorAll('[data-sf-probe]').forEach(p => p.remove()); },

    activeInfo(sel) {
      const r = root(sel);
      const a = document.activeElement;
      if (!a || a === document.body) return { inside: false, id: null };
      const inside = r.contains(a);
      const cs = getComputedStyle(a);
      return {
        inside,
        after: !inside && !!(r.compareDocumentPosition(a) & Node.DOCUMENT_POSITION_FOLLOWING),
        id: a.dataset ? a.dataset.sfId || null : null,
        name: (a.getAttribute('aria-label') || a.textContent || '').trim().replace(/\s+/g, ' ').slice(0, 80),
        tag: a.tagName.toLowerCase(),
        focusVisible: a.matches(':focus-visible'),
        outline: { style: cs.outlineStyle, width: cs.outlineWidth, color: cs.outlineColor, offset: cs.outlineOffset },
        boxShadow: cs.boxShadow,
      };
    },
  };
  return true;
})();
