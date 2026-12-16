# Image Checklist

✅ pass · ⚠️ warn (review) · ❌ fail (must fix). "Auto" = checked by `sf image-audit files` / `sf image-audit rendered`; "Eye" = you judge it by looking.

## File level

| Check | Rule | How |
|---|---|---|
| Resolution | width ≥ slot `min_width` (= largest rendered CSS width × 2). ⚠️ if 0.67–1×, ❌ below | Auto |
| Aspect ratio | within ±3% of slot aspect ✅; otherwise croppable if the focal point survives ⚠️ | Auto + Eye |
| Sharpness | Laplacian variance on a 512 px greyscale copy: ❌ < 30, ⚠️ < 80 (calibrate per image type; flat illustrations score low legitimately) | Auto |
| Exposure | mean luminance not crushed (< 0.08) or blown (> 0.92) unless intentional ⚠️ | Auto |
| Weight (exported) | hero/full-bleed ≤ 250 KB, content images ≤ 150 KB, thumbnails/avatars ≤ 40 KB, logos (SVG) ≤ 15 KB | Auto |
| Format | photos → AVIF/WebP; UI screenshots → WebP/AVIF (lossless-ish) or PNG; logos/icons → SVG; transparency only when needed | Auto |
| Colour space | sRGB (convert others; P3 only with sRGB fallback) | Auto |
| Metadata | EXIF/GPS stripped on export (privacy + bytes) | Auto |
| Orientation | EXIF orientation applied, pixels upright | Auto |
| Transparency | logos/cut-outs have alpha; photos don't need it | Auto |
| Palette harmony | dominant colours vs. brand palette (ΔE): far-off dominants ⚠️ for mood images (fine for product UI) | Auto + Eye |
| Job | the image does its slot's job (product / proof / mood / human / decorative) | Eye |
| Focal point | subject stays visible in every breakpoint crop | Eye |
| Consistency | same lighting, grade, perspective, background, treatment across the set | Eye |
| Clichés | no generic stock clichés (design-principles §6) | Eye |
| Text in image | none that should be live text | Eye |
| Watermarks / artefacts | none (JPEG blocks, banding, halos, AI artefacts: hands, text, warped UI) | Eye |
| Screenshots | current UI, 2× density, cropped to the claim, no personal/real customer data | Eye |
| Rights | `owned` / `licensed` (+ ref) / `generated` (approved) / `user-supplied`; never from a source template | Manifest |

## Logos (logo clouds, footers)
- SVG, monochrome version available (and a light/dark pair if surfaces vary)
- Normalise by **visual weight**, not width: match optical area (tall marks get smaller width)
- Consistent clear space; aligned on a shared baseline/centre line
- Customer logos only with permission (the brief must say so)

## Rendered level (built site)

| Check | Rule | Severity |
|---|---|---|
| Broken | `naturalWidth === 0` after load | ❌ |
| Alt | present on every `<img>`; meaningful for content images; `alt=""` for decorative; not the file name; ≤ 150 chars | ❌ missing, ⚠️ suspicious |
| Resolution | `naturalWidth ≥ renderedWidth × DPR` | ❌ < 0.75×, ⚠️ < 1× |
| Oversize | `naturalWidth ≤ renderedWidth × DPR × 2.5` (or a `srcset` exists) | ⚠️ |
| Layout shift | `width`+`height` attributes or CSS `aspect-ratio` | ❌ |
| Lazy loading | below-the-fold images `loading="lazy"`; above-the-fold **not** lazy | ⚠️ |
| LCP | largest above-the-fold image: not lazy, `fetchpriority="high"`, preloaded if CSS background | ❌ |
| Responsive | images rendered > 400 px wide have `srcset` + `sizes` (or `<picture>`) | ⚠️ |
| Decoding | `decoding="async"` on non-LCP images | ⚠️ |
| Text over image | contrast ≥ 4.5:1 (≥ 3:1 large) at the worst crop; verify with screenshot sampling | ❌ |
| Background images | meaningful CSS background images have a text alternative nearby | ⚠️ |
| SVG | decorative inline SVG `aria-hidden="true"` and `focusable="false"`; meaningful SVG has `role="img"` + `<title>`/`aria-label` | ⚠️ |
| Video | poster image, `muted` if autoplay, pause control, captions if speech | ❌ autoplay with sound |
