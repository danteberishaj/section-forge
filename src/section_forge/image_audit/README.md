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

## Export: `sf image-audit export`

```
uv run sf image-audit export projects/acme/plan/image-manifest.json projects/acme/app/public/images
uv run sf image-audit files --manifest projects/acme/plan/image-manifest.export.json --stage export
```

Pre-build export of the approved set. For each manifest image: AVIF and WebP at the standard widths `[480, 768, 1024, 1440, 1920, 2560]`, capped at the source width and the image's `max_width` (never upscaled), converted to sRGB, metadata stripped. Each file must fit its role's weight budget (hero 250 KB, content, product, mood and human 150 KB, thumbnail 40 KB, logo and icon 15 KB). Quality steps down to a floor (AVIF 38, WebP 58). A width that still doesn't fit is dropped for that format rather than shipped over budget, so the two formats may list different widths. The command refuses images whose rights are missing or `unknown`. It writes:

- `images.json` in the output folder (per image: widths by format, intrinsic size, alt, focal point), which the site's `Photo` component reads;
- `image-manifest.export.json` next to the manifest (one entry per exported file, with role and rights), which `--stage export` audits and the QA gate's `no-unapproved-media` check treats as the approved list.

Python API: `from section_forge.image_audit.export import export_image, export_manifest`.

## Rendered pages: `sf image-audit rendered`

```
uv run sf image-audit rendered http://localhost:3000/ --widths 390,768,1024,1440 --dpr 2
```

Opens the page in Chromium at each width, scrolls through it so lazy images load, then evaluates [`rendered_audit.js`](rendered_audit.js) in the page. Checks: broken images, alt text (missing / file-name-like / too long), resolution vs. rendered size × DPR (for a `w`-descriptor srcset it uses the chosen candidate's declared width, since `naturalWidth` is density-corrected there), oversize without srcset, missing dimensions (CLS), srcset/sizes, lazy-loading above/below the fold, LCP image priority, text over images (flagged for a screenshot contrast check), meaningful CSS backgrounds, inline SVG naming, video autoplay/sound/poster/pause.

## Tests

`tests/test_image_audit_files.py` generates sample images; `tests/test_image_audit_rendered.py` runs against `tests/fixtures/images/fixture.html`, which plants one problem per element and one clean image (`team.jpg`) that must produce no findings.
