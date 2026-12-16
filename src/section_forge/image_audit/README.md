# section_forge.image_audit

Image checks used by the [`image-audit` skill](../../../.claude/skills/image-audit/SKILL.md). Rules and thresholds: [image-checklist.md](../../../.claude/skills/image-audit/references/image-checklist.md).

## Files: `sf image-audit files`

```
uv run sf image-audit files <files|dirs...> [options]
uv run sf image-audit files --manifest projects/acme/plan/image-manifest.json
```

| Option | Meaning |
|---|---|
| `--manifest file.json` | Map files to slots (`schemas/image-manifest.schema.json`); may include `palette` |
| `--min-width N` | Minimum source width (= largest rendered CSS width × 2) |
| `--aspect 16:9` | Slot aspect ratio; checks crop loss and width after cropping |
| `--role hero` | hero, full-bleed, content, product, proof, mood, human, decorative, thumbnail, avatar, logo, icon |
| `--palette "#0b0b0f,#ff5a1f"` | Brand colours for palette harmony (ΔE in CIELAB) |
| `--stage source\|export` | `export` enforces weight budgets and modern formats |
| `--json` | Machine-readable report |

Checks: resolution (after crop), aspect/crop loss, sharpness (Laplacian variance), exposure, animated GIFs, colour space (ICC), EXIF/GPS metadata, orientation, logo vector/transparency, format, weight budget, palette harmony, rights. Flat graphics and logos skip sharpness/exposure. Exit code 1 if anything fails.

Python API: `from section_forge.image_audit import audit_image, audit_manifest`.

## Rendered pages: `sf image-audit rendered`

```
uv run sf image-audit rendered http://localhost:3000/ --widths 390,768,1024,1440 --dpr 2
```

Opens the page in Chromium at each width, scrolls through it so lazy images load, then evaluates [`rendered_audit.js`](rendered_audit.js) in the page. Checks: broken images, alt text (missing / file-name-like / too long), resolution vs. rendered size × DPR, oversize without srcset, missing dimensions (CLS), srcset/sizes, lazy-loading above/below the fold, LCP image priority, text over images (flagged for a screenshot contrast check), meaningful CSS backgrounds, inline SVG naming, video autoplay/sound/poster/pause.

## Tests

`tests/test_image_audit_files.py` generates sample images; `tests/test_image_audit_rendered.py` runs against `tests/fixtures/images/fixture.html`, which plants one problem per element and one clean image (`team.jpg`) that must produce no findings.
