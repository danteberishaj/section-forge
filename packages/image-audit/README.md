# @section-forge/image-audit

Image checks used by the [`image-audit` skill](../../.claude/skills/image-audit/SKILL.md). Rules and thresholds: [image-checklist.md](../../.claude/skills/image-audit/references/image-checklist.md).

```
cd packages/image-audit && npm install
```

## 1. File-level: `audit.mjs`

```
node audit.mjs <files|dirs...> [options]
node audit.mjs --manifest projects/acme/plan/image-manifest.json
```

| Option | Meaning |
|---|---|
| `--manifest file.json` | Map files to slots (schema: `schemas/image-manifest.schema.json`); may include `palette` |
| `--min-width N` | Minimum source width (= largest rendered CSS width × 2) |
| `--aspect 16:9` | Slot aspect ratio; checks crop loss and width after cropping |
| `--role hero` | hero, full-bleed, content, product, proof, mood, human, decorative, thumbnail, avatar, logo, icon |
| `--palette "#0b0b0f,#ff5a1f"` | Brand colours for palette harmony (ΔE in CIELAB) |
| `--stage source\|export` | `export` enforces weight budgets and modern formats |
| `--json` | Machine-readable report |

Checks: resolution (after crop), aspect/crop loss, sharpness (Laplacian variance), exposure, animated GIFs, colour space, EXIF/GPS metadata, orientation, logo vector/transparency, format, weight budget, palette harmony, rights. Flat graphics and logos skip sharpness/exposure. Exit code 1 if anything fails.

## 2. Rendered: `rendered-audit.js`

Evaluate in the built page after scrolling to the bottom and back (so lazy images load):

```js
const report = await page.evaluate(fs.readFileSync('packages/image-audit/rendered-audit.js', 'utf8'));
```

Checks: broken images, alt text (missing / file-name-like / too long), resolution vs. rendered size × DPR, oversize without srcset, missing dimensions (CLS), srcset/sizes, lazy-loading above/below the fold, LCP image priority, text over images (flags for screenshot contrast check), meaningful CSS backgrounds, inline SVG naming, video autoplay/sound/poster/pause.

## Test fixture

`test/fixture.html` plants one problem per element. Run `node test/serve.mjs` (port 4317), open it, evaluate `rendered-audit.js`: expect 6 fails, 8 warnings and no findings for the clean image at the bottom.
