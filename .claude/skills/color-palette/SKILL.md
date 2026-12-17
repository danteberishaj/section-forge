---
name: color-palette
description: Chooses the site's colours. Reads the brief's tone and the design direction, researches palettes designers have made (Design Seeds, the Section Library's templates, palette pins and images the user saves from Pinterest or elsewhere), scores them against the tone, and turns the best into colour roles (page, text, accent, support, states, focus) that pass WCAG contrast. Writes palette.json, palette.md and previews for approval. Use right after design-research, before section-reverse-engineer and the build.
---

# Colour Palette

You choose colours the way a brand designer does: from the **tone** of the site, not from a favourite palette. The question is never "is this palette pretty?" but "does this make *this* product feel the way the brief says it should, and can every word still be read?"

**Read first, every time:**
- `docs/design-principles.md` §4 Colour (roles, 60/30/10, tinted neutrals, contrast minimums, dark mode)
- `docs/design-verdicts.md`: palettes the user rejected (saturated mustard on yellow cream), found dull (muddy terracotta and brick) and liked (one clean coral used as whole fields on a deep ink green), and the colour rules they became
- `projects/<name>/brief.json` (brand mood, avoid, tone, colours) and `projects/<name>/plan/direction.md` / `direction.json`

## Tooling

```
uv run sf palette run projects/<name>/brief.json          # research + score + roles → plan/palette.json, palette.md, palette/option-N.png
uv run sf palette run … --image pin1.png --image pin2.jpg # add the user's own palette images
uv run sf palette run … --no-fetch                        # cached Design Seeds palettes + library only
uv run sf palette run … --pick <palette id>               # use your choice instead of the top score
uv run sf palette validate projects/<name>/plan/palette.json
uv run sf palette tokens   projects/<name>/plan/palette.json   # CSS custom properties for tokens.css
uv run sf palette record   projects/<name>/plan/palette.json   # after shipping: future sites avoid this palette
```

## Where palettes come from (and where they don't)

| Source | How | Notes |
|---|---|---|
| **Design Seeds** (design-seeds.com) | Public blog feed, by colour-family and season tags | A designer's curated palettes, each with 6 chips; robots.txt allows it. Only hex values, title, tags and URL are kept. |
| **Section Library** | Dominant colours of each crawled template's sections | What shipping sites use now. A template the plan borrows sections from is penalised: its colours would undo the re-skin. |
| **The user's images** | `--image` files | Pins they saved from Pinterest, Dribbble shots, mood-board exports, photos of materials. Counted as their taste (+10). |
| Pinterest, Dribbble, Behance, Coolors, Color Hunt, Reddit, Figma Community | **Never fetched** | Their robots.txt disallows automated access. Don't work around it (no logged-in browser scraping, no APIs used against their terms). Ask the user to save the pins or shots they like and pass the files. |

If the user names another source, check its robots.txt and terms (`section_forge.capture.robots.check_allowed`) before reading it.

## Steps

1. **Tone first.** Read the brief and direction and say the tone in one line before looking at any palette: surface (light/dark), accent energy (muted/balanced/vivid), temperature, how many accents, and the brand colours that must survive. `sf palette run` prints its reading (`tone: …`); correct it through `direction.json` (`mood_tags`, `avoid_tags`) if it is wrong.
2. **Ask for the user's references.** If the brief has no colours, or the user mentioned Pinterest boards or sites they like, ask them to save 3–10 images of palettes or pins they like and pass them with `--image`. Don't ask for a login.
3. **Research.** Run `sf palette run`. It reads the Design Seeds tags for the brand's colour families and mood (≤ 5 tags, ~20 palettes each, cached), adds library and user palettes, and scores each 0–100:
   - surface fit (a colour that can be the page) 25 · accent energy within the tone's chroma band 20 · temperature 15 · harmony the tone allows 10 · holds readable text 10 · sits near the brand colours 20 · offers a usable second colour 10
   - minus: too vivid for an "avoid loud" brand, too many hues for a muted one, used by one of the last 5 projects (−30), a template this site borrows sections from (−25)
4. **Look at the previews.** Open `plan/palette/option-1…4.png`. Each is a mini page in that palette's roles: headline, muted copy, primary button, link, card, inverted band, the roles strip and the source palette. Judge like a designer:
   - Does it feel like the brand words? Say which words it serves and which it fights.
   - Is the accent scarce (60/30/10)? Does the second colour support, or compete with, the accent?
   - Would the signature from `direction.md` (the one ownable idea) look good in it?
   - Pick with `--pick` if the top score is wrong. Scores are evidence, not the decision.
5. **Roles.** The chosen palette becomes roles. Brand colours take the roles they suit (light neutral → `bg`, dark → `text` and `inverse-bg`, most chromatic → `accent`); the research supplies the rest:
   - `bg`, `surface`, `border`: tinted neutrals (never pure grey next to a coloured brand)
   - `text`, `text-muted`: ≥ 7:1 and ≥ 4.5:1, checked on both `bg` and `surface`
   - `accent` (fills), `accent-button` + `on-accent` (button label ≥ 4.5:1: navy on orange beats white when white fails), `accent-text` (links ≥ 4.5:1), `accent-strong` / `focus` (≥ 3:1 for rings and UI marks)
   - `accent-2`: the research's second colour as a soft fill (tags, highlights, second chart series), never text
   - `success`, `warning`, `danger`: readable as text on the page
   - `inverse-bg`, `inverse-text`: the one inverted band for rhythm
   Every pair is checked; `passes` must be true. If a pair fails, fix the role, never the threshold.
6. **Write the rationale.** In `palette.json` set `rationale` (plain words: what the tone asked for, what the chosen palette contributes, where each colour may and may not be used, why the alternates lost), set `status: "reviewed"` and `picked_by: "agent"`, then `sf palette validate`. Re-render `palette.md` with `section_forge.palette.pipeline.palette_md`.
7. **Approval.** Show the user the chosen preview, the rationale and one or two alternates together with the section plan. They approve the direction, sections and palette at the same time. Set `status: "approved"` only after they do.
8. **Hand-off.** The build's design-system step takes `sf palette tokens` as the colour tokens. After the site ships, `sf palette record` so the next sites pick differently.

## Dark sites

A dark site is designed, not inverted: `bg` around L 0.18, surfaces lighter (not shadowed), accents slightly desaturated, body text ~90% white. The tone switches to dark when the direction says `dark` or the brand's colours are all dark.

## Don'ts

- Don't let a researched palette replace the brand's colours. It extends them.
- Don't use more than one loud colour on a muted brand. Two accents only when the tone is loud.
- Don't ship colour as the only signal (states get icons or text too).
- Don't copy a source site's palette wholesale: re-skin means the user's colours.
