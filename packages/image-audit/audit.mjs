#!/usr/bin/env node
// File-level image audit for Section Forge.
// Usage:
//   node audit.mjs <files|dirs...> [--min-width N] [--aspect 16:9] [--role hero]
//                  [--manifest image-manifest.json] [--palette "#0b0b0f,#f5f3ee,#ff5a1f"]
//                  [--stage source|export] [--json]
// Exit code: 1 if any check fails, else 0.

import sharp from 'sharp';
import { readdir, stat, readFile } from 'node:fs/promises';
import path from 'node:path';

const IMAGE_EXT = new Set(['.jpg', '.jpeg', '.png', '.webp', '.avif', '.gif', '.tif', '.tiff', '.svg', '.heic', '.heif']);

// Exported-file weight budgets in KB, by role.
const BUDGET_KB = {
  hero: 250, 'full-bleed': 250,
  content: 150, product: 150, proof: 150, mood: 150, human: 150, decorative: 150,
  thumbnail: 40, avatar: 40,
  logo: 15, icon: 15,
};
const PHOTO_ROLES = new Set(['hero', 'full-bleed', 'content', 'mood', 'human', 'proof', 'thumbnail', 'avatar', 'decorative']);
const MODERN = new Set(['avif', 'webp', 'svg']);

const SHARP_BLUR = 30;   // Laplacian variance below this: fail
const SHARP_SOFT = 80;   // below this: warn

// ---------- args ----------
function parseArgs(argv) {
  const opts = { paths: [], stage: 'source', json: false };
  for (let i = 0; i < argv.length; i++) {
    const a = argv[i];
    const next = () => argv[++i];
    if (a === '--json') opts.json = true;
    else if (a === '--min-width') opts.minWidth = Number(next());
    else if (a === '--aspect') opts.aspect = next();
    else if (a === '--role') opts.role = next();
    else if (a === '--manifest') opts.manifest = next();
    else if (a === '--palette') opts.palette = next().split(',').map(s => s.trim()).filter(Boolean);
    else if (a === '--stage') opts.stage = next();
    else if (a === '-h' || a === '--help') opts.help = true;
    else opts.paths.push(a);
  }
  return opts;
}

// ---------- colour helpers ----------
function hexToRgb(hex) {
  const h = hex.replace('#', '');
  const full = h.length === 3 ? h.split('').map(c => c + c).join('') : h;
  const n = parseInt(full, 16);
  return [(n >> 16) & 255, (n >> 8) & 255, n & 255];
}
function rgbToHex([r, g, b]) {
  return '#' + [r, g, b].map(v => Math.round(v).toString(16).padStart(2, '0')).join('');
}
function rgbToLab([r, g, b]) {
  const lin = v => { v /= 255; return v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; };
  const [R, G, B] = [lin(r), lin(g), lin(b)];
  const X = (R * 0.4124 + G * 0.3576 + B * 0.1805) / 0.95047;
  const Y = (R * 0.2126 + G * 0.7152 + B * 0.0722) / 1.0;
  const Z = (R * 0.0193 + G * 0.1192 + B * 0.9505) / 1.08883;
  const f = t => (t > 0.008856 ? Math.cbrt(t) : 7.787 * t + 16 / 116);
  const [fx, fy, fz] = [f(X), f(Y), f(Z)];
  return [116 * fy - 16, 500 * (fx - fy), 200 * (fy - fz)];
}
function deltaE(a, b) {
  const [l1, a1, b1] = rgbToLab(a), [l2, a2, b2] = rgbToLab(b);
  return Math.hypot(l1 - l2, a1 - a2, b1 - b2);
}
function parseAspect(s) {
  if (s == null) return undefined;
  if (typeof s === 'number') return s;
  const m = String(s).match(/^(\d+(?:\.\d+)?)\s*[:/x]\s*(\d+(?:\.\d+)?)$/);
  return m ? Number(m[1]) / Number(m[2]) : Number(s);
}

// ---------- analysis ----------
async function sharpnessAndLuma(file) {
  const { data, info } = await sharp(file, { failOn: 'none' })
    .rotate().flatten({ background: '#ffffff' }).greyscale()
    .resize({ width: 512, withoutEnlargement: true })
    .raw().toBuffer({ resolveWithObject: true });
  const { width: w, height: h } = info;
  let sum = 0, sumSq = 0, n = 0, lumaSum = 0;
  for (let i = 0; i < data.length; i++) lumaSum += data[i];
  for (let y = 1; y < h - 1; y++) {
    for (let x = 1; x < w - 1; x++) {
      const i = y * w + x;
      const lap = data[i - w] + data[i + w] + data[i - 1] + data[i + 1] - 4 * data[i];
      sum += lap; sumSq += lap * lap; n++;
    }
  }
  const mean = n ? sum / n : 0;
  return { sharpness: n ? sumSq / n - mean * mean : 0, luma: lumaSum / data.length / 255 };
}

async function dominantColours(file, k = 5) {
  const { data } = await sharp(file, { failOn: 'none' })
    .rotate().resize(64, 64, { fit: 'inside' }).ensureAlpha()
    .raw().toBuffer({ resolveWithObject: true });
  const buckets = new Map();
  let total = 0;
  for (let i = 0; i < data.length; i += 4) {
    if (data[i + 3] < 128) continue; // ignore transparent pixels
    const key = ((data[i] >> 4) << 8) | ((data[i + 1] >> 4) << 4) | (data[i + 2] >> 4);
    const b = buckets.get(key) || { r: 0, g: 0, b: 0, n: 0 };
    b.r += data[i]; b.g += data[i + 1]; b.b += data[i + 2]; b.n++;
    buckets.set(key, b);
    total++;
  }
  const sorted = [...buckets.values()].sort((a, b) => b.n - a.n);
  // Share of pixels in the 8 most common colours: near 1 means a flat graphic (logo, illustration, UI block).
  const top8Share = total ? sorted.slice(0, 8).reduce((a, b) => a + b.n, 0) / total : 1;
  const colours = sorted.slice(0, k).map(b => ({
    rgb: [b.r / b.n, b.g / b.n, b.b / b.n],
    hex: rgbToHex([b.r / b.n, b.g / b.n, b.b / b.n]),
    share: total ? b.n / total : 0,
  }));
  return { colours, flat: top8Share > 0.9 };
}

async function auditOne(entry, opts) {
  const { file } = entry;
  const role = entry.role || opts.role;
  const minWidth = entry.min_width ?? opts.minWidth;
  const aspect = parseAspect(entry.aspect ?? opts.aspect);
  const stage = entry.stage || opts.stage;
  const checks = [];
  const add = (id, status, message, value) => checks.push({ id, status, message, ...(value !== undefined ? { value } : {}) });

  const bytes = (await stat(file)).size;
  let meta;
  try {
    meta = await sharp(file, { failOn: 'none' }).metadata();
  } catch (e) {
    return { file, slot: entry.slot, role, status: 'fail', checks: [{ id: 'readable', status: 'fail', message: `Cannot read image: ${e.message}` }] };
  }
  const isSvg = meta.format === 'svg';
  const rotated = (meta.orientation ?? 1) >= 5;
  const width = rotated ? meta.height : meta.width;
  const height = rotated ? meta.width : meta.height;
  const ratio = width / height;

  // Aspect ratio + effective width after cropping to the slot.
  let effectiveWidth = width;
  if (aspect && !isSvg) {
    const diff = Math.abs(ratio - aspect) / aspect;
    if (diff <= 0.03) add('aspect', 'pass', `Aspect ${ratio.toFixed(3)} matches slot ${aspect.toFixed(3)}`);
    else {
      const keep = ratio > aspect ? aspect / ratio : ratio / aspect;
      if (ratio > aspect) effectiveWidth = Math.round(height * aspect);
      const msg = `Aspect ${ratio.toFixed(3)} vs slot ${aspect.toFixed(3)}: crop keeps ${(keep * 100).toFixed(0)}% of the image`;
      add('aspect', keep >= 0.6 ? 'warn' : 'fail', keep >= 0.6 ? `${msg}. Check the focal point survives.` : `${msg}. Too much is lost; pick another image or slot.`, keep);
    }
  }

  // Resolution.
  if (minWidth && !isSvg) {
    const r = effectiveWidth / minWidth;
    if (r >= 1) add('resolution', 'pass', `${effectiveWidth}px wide (needs ${minWidth})`, effectiveWidth);
    else if (r >= 1 / 1.5) add('resolution', 'warn', `${effectiveWidth}px wide, needs ${minWidth}: upscaling ${(1 / r).toFixed(2)}× (max 1.5×) or a larger source`, effectiveWidth);
    else add('resolution', 'fail', `${effectiveWidth}px wide, needs ${minWidth}: too small (would need ${(1 / r).toFixed(2)}× upscale)`, effectiveWidth);
  }

  // Dominant colours (also tells us whether this is a flat graphic).
  let dominants, flat = false;
  if (!isSvg) ({ colours: dominants, flat } = await dominantColours(file));
  const graphicRole = role === 'logo' || role === 'icon';

  // Sharpness + exposure (raster photos; flat graphics and logos skip these).
  if (!isSvg && (flat || graphicRole)) {
    add('sharpness', 'info', 'Flat graphic or logo: sharpness/exposure not measured; check edges by eye at 2×');
  } else if (!isSvg) {
    const { sharpness, luma } = await sharpnessAndLuma(file);
    const s = Math.round(sharpness);
    if (s < SHARP_BLUR) add('sharpness', 'fail', `Looks blurry (Laplacian variance ${s} < ${SHARP_BLUR}). Flat illustrations can score low: check by eye.`, s);
    else if (s < SHARP_SOFT) add('sharpness', 'warn', `Looks soft (Laplacian variance ${s} < ${SHARP_SOFT}). Check by eye at rendered size.`, s);
    else add('sharpness', 'pass', `Sharp (Laplacian variance ${s})`, s);
    if (luma < 0.08) add('exposure', 'warn', `Very dark (mean luminance ${luma.toFixed(2)}). Intentional?`, luma);
    else if (luma > 0.92) add('exposure', 'warn', `Very bright (mean luminance ${luma.toFixed(2)}). Intentional?`, luma);
    else add('exposure', 'pass', `Mean luminance ${luma.toFixed(2)}`, luma);
  }

  // Animated.
  if ((meta.pages ?? 1) > 1) add('animated', 'warn', `Animated (${meta.pages} frames): use MP4/WebM video or animated AVIF/WebP instead of GIF`);

  // Colour space, metadata, orientation.
  if (!isSvg) {
    if (meta.space && !['srgb', 'b-w', 'rgb16'].includes(meta.space)) add('colourspace', 'warn', `Colour space ${meta.space}: convert to sRGB`);
    else add('colourspace', 'pass', `Colour space ${meta.space ?? 'unknown'}`);
    if (meta.exif) add('metadata', 'warn', 'Contains EXIF metadata (may include GPS/camera data): strip on export');
    if ((meta.orientation ?? 1) > 1) add('orientation', 'warn', `EXIF orientation ${meta.orientation}: apply rotation on export`);
  }

  // Transparency for logos / icons.
  if ((role === 'logo' || role === 'icon') && !isSvg) {
    add('vector', 'warn', `${role} should be SVG`);
    if (!meta.hasAlpha) add('transparency', 'warn', `${role} has no transparency: it will show a box on coloured surfaces`);
  }

  // Format + weight (enforced only for exported files).
  const budget = BUDGET_KB[role] ?? 150;
  const kb = bytes / 1024;
  if (stage === 'export') {
    if (!MODERN.has(meta.format) && PHOTO_ROLES.has(role ?? 'content')) add('format', 'warn', `${meta.format}: export photos as AVIF/WebP`);
    if (kb > budget) add('weight', 'fail', `${kb.toFixed(0)} KB > ${budget} KB budget for role "${role ?? 'content'}"`, Math.round(kb));
    else add('weight', 'pass', `${kb.toFixed(0)} KB (budget ${budget} KB)`, Math.round(kb));
  } else {
    add('weight', 'info', `${kb.toFixed(0)} KB source (budget after export: ${budget} KB)`, Math.round(kb));
  }

  // Palette harmony.
  if (dominants) {
    if (opts.palette?.length) {
      const pal = opts.palette.map(hexToRgb);
      const weighted = dominants.reduce((acc, d) => acc + d.share * Math.min(...pal.map(p => deltaE(d.rgb, p))), 0)
        / Math.max(1e-6, dominants.reduce((a, d) => a + d.share, 0));
      const strict = role === 'mood' || role === 'decorative' || role === 'hero';
      const status = weighted > 40 && strict ? 'warn' : 'info';
      add('palette', status, `Avg ΔE to brand palette ${weighted.toFixed(1)}${status === 'warn' ? ': colours clash with the brand; consider another image or a gentle grade' : ''}`, Number(weighted.toFixed(1)));
    }
  }

  // Rights (from manifest).
  if (entry.rights !== undefined) {
    const ok = ['owned', 'licensed', 'generated', 'user-supplied'].includes(entry.rights);
    add('rights', ok ? 'pass' : 'fail', ok ? `Rights: ${entry.rights}` : `Rights unknown ("${entry.rights}"): confirm with the user before use`);
  }

  const order = { fail: 3, warn: 2, info: 1, pass: 0 };
  const status = checks.reduce((w, c) => (order[c.status] > order[w] ? c.status : w), 'pass');
  return {
    file, slot: entry.slot, role, status,
    width, height, format: meta.format, bytes, hasAlpha: !!meta.hasAlpha,
    dominant: dominants?.map(d => ({ hex: d.hex, share: Number(d.share.toFixed(3)) })),
    checks,
  };
}

async function collect(p) {
  const s = await stat(p);
  if (s.isFile()) return IMAGE_EXT.has(path.extname(p).toLowerCase()) ? [p] : [];
  const out = [];
  for (const name of await readdir(p)) out.push(...await collect(path.join(p, name)));
  return out;
}

async function main() {
  const opts = parseArgs(process.argv.slice(2));
  if (opts.help || (!opts.paths.length && !opts.manifest)) {
    console.log('Usage: node audit.mjs <files|dirs...> [--manifest m.json] [--min-width N] [--aspect 16:9] [--role hero] [--palette "#hex,..."] [--stage source|export] [--json]');
    process.exit(opts.help ? 0 : 2);
  }

  const entries = [];
  if (opts.manifest) {
    const m = JSON.parse(await readFile(opts.manifest, 'utf8'));
    const base = path.dirname(opts.manifest);
    if (!opts.palette && m.palette) opts.palette = m.palette;
    for (const img of m.images ?? []) entries.push({ ...img, file: path.resolve(base, img.file) });
  }
  for (const p of opts.paths) for (const file of await collect(p)) entries.push({ file });

  const results = [];
  for (const e of entries) results.push(await auditOne(e, opts));
  const summary = results.reduce((s, r) => { s[r.status] = (s[r.status] || 0) + 1; return s; }, {});

  if (opts.json) {
    console.log(JSON.stringify({ summary, results }, null, 2));
  } else {
    const icon = { pass: '✅', info: 'ℹ️ ', warn: '⚠️ ', fail: '❌' };
    const show = f => { const rel = path.relative(process.cwd(), f); return rel.startsWith('..') ? f : rel; };
    for (const r of results) {
      console.log(`\n${icon[r.status]} ${show(r.file)}${r.slot ? `  → ${r.slot}` : ''}${r.role ? ` (${r.role})` : ''}`);
      if (r.width) console.log(`   ${r.width}×${r.height} ${r.format}, ${(r.bytes / 1024).toFixed(0)} KB${r.dominant ? `, dominant ${r.dominant.slice(0, 3).map(d => d.hex).join(' ')}` : ''}`);
      for (const c of r.checks) if (c.status !== 'pass') console.log(`   ${icon[c.status]} ${c.id}: ${c.message}`);
    }
    console.log(`\nSummary: ${Object.entries(summary).map(([k, v]) => `${v} ${k}`).join(', ')}`);
  }
  process.exit(results.some(r => r.status === 'fail') ? 1 : 0);
}

main().catch(e => { console.error(e); process.exit(2); });
