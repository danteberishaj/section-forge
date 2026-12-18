---
name: design-research
description: Picks website sections for a new build. Reads the brief like a creative director, sets a design direction, searches the Section Library first, crawls Framer marketplace Trending / Best templates only to fill gaps, scores candidates against a design rubric, checks the user's images against what each section needs, and writes a section plan explaining how the user's content and product fit each section. Use as step 1 of every site build, before section-reverse-engineer.
---

# Design Research

You are acting as a **creative director**, not a template picker. You choose sections because they serve *this* content, *this* audience and *this* brand, and because together they make one coherent, distinctive page.

**Be bold by default.** The brief's `creative.boldness` is `bold` unless it says `safe` or `wild` (design-principles §15). You pick a concept from outside web design, you choose set pieces people will remember, and you push every section with creative moves. You never trade away accessibility, performance or the QA gate to do it.

**Read first, every time:**
- `docs/design-principles.md`: the standard you judge against
- `docs/design-verdicts.md`: every build the user judged, and why. Never repeat a failure there; a "fine" build is a failure to beat; a "good" build (Whiskerwood D) shows the level to reach: a concept whose motion tells a story, pinned scenes as signature moments, colour in fields. Reach it with a different concept; never copy it
- `references/section-rubric.md`: how to score a candidate section
- `references/page-narratives.md`: page arcs per site category

## Inputs
- `projects/<name>/brief.json` (validates against `schemas/content-brief.schema.json`)
- The user's assets folder, if any (`projects/<name>/assets/`)

## Tooling
The mechanical parts are one command; your judgement goes in between its runs.

```
uv run sf research concept projects/<name>/brief.json        # step 2: three contrasting concepts → plan/concept.json + concept.md
uv run sf research concept projects/<name>/brief.json --pick <id>   # the user swapped the concept
uv run sf research slots projects/<name>/brief.json          # step 3: slots + content shapes + mood tags
uv run sf research run   projects/<name>/brief.json          # steps 4 + 7 draft: library, gap crawls, plan
uv run sf research run   projects/<name>/brief.json --pick hero=<id> --pick pricing=<id>   # after scoring
uv run sf research validate projects/<name>/plan/section-plan.json
```

`run` writes into `projects/<name>/plan/`:
- `candidates.json` and `candidates/<nn>-<slot>.jpg`, a numbered contact sheet per slot. **Look at these before choosing.**
- `section-plan.json`, a draft with picks, fit-note drafts, capacity checks, operators, each section's expressiveness and creative moves, the page's set-piece check (`creative`) and the novelty result.
- `section-plan.md`, the approval document with thumbnails.
- `image-report.md`, the media each picked section needs vs the user's assets.

It re-reads `plan/direction.json` (`{"mood_tags": [], "avoid_tags": [], "density": "airy|balanced|dense"}`), `direction.md` and `concept.json` on every run, prefers sections you rated ≥ 65, and never swaps away a `--pick`. Search favours bold-looking sections by the boldness level, and the composer swaps picks (within a small score margin) until the page has its set pieces and no long run of plain sections; what it can't fix is listed under `creative.unmet` for you to solve with moves or `--pick`. Re-run it as often as you like: crawls only happen while slots still have gaps.

## Outputs
- `projects/<name>/plan/concept.json` + `concept.md`: the three concepts and the pick (step 2, validates against `schemas/concept.schema.json`)
- `projects/<name>/plan/direction.md` + `direction.json`: the design direction (step 2)
- `projects/<name>/plan/section-plan.json` (validates against `schemas/section-plan.schema.json`)
- `projects/<name>/plan/section-plan.md`: human summary with a thumbnail, score and fit note per section
- `projects/<name>/plan/image-report.md`: from the `image-audit` skill (step 6)

---

## Step 1: Understand the brief

Extract and write down (in `direction.md`):
- **The single job of the site**, in one sentence: who, what outcome, what action.
- **Audience sophistication:** expert (show specifics, density, data) or newcomer (show outcomes, simplicity, reassurance).
- **Awareness stage** (problem-unaware → product-aware): it decides whether the hero leads with the pain, the promise, or the product.
- **Top 3 objections** the visitor will have, and where the page answers each.
- **Proof inventory:** what real proof exists (logos, testimonials, numbers, press, awards, case studies). Never plan a section the proof can't fill.
- **Content inventory per page:** headings, paragraph counts, feature count, testimonials count, pricing tiers, FAQ count, media available.
- **Asset inventory:** list every image, video, logo and screenshot the user has, with its role. Mark gaps.

If something essential is missing (no product imagery at all, no proof, unclear CTA), ask the user before continuing.

## Step 2: Pick a concept, then set the direction

**Concept first.** Run `sf research concept`. It drafts three concepts from different territories outside web design (shop signs, seed packets, gig posters, museum labels, menu boards, tickets, packaging, broadsheets, instrument panels, scrapbooks, lookbooks, Swiss posters), chosen to fit the brief's words and to differ from each other and from the last five builds. The drafts are generic: **rewrite each one for this brief** in `concept.json` with a big idea a client would repeat, a type voice, layout devices, colour behaviour, image treatment, a motion signature and 2–4 set pieces in this brand's own content. Invent a territory when none of the listed ones fits.
**Two rejections to respect (docs/design-verdicts.md, Snaxx Tech):** a theme the user asks for with a dose word ("slight", "a hint of", "a touch of", "subtle") is seasoning: copy, one detail, at most one moment, never the concept or the page structure. And never draw the website as a literal object or machine (vending machine, shopfront, packaging, scrapbook, panel): borrow a medium's grammar and keep the page a clean, modern layout that shows the work first. For a redesign of an existing company site, render the hero and one product section as stills and get the user's yes before building the rest.

Then **pick the boldest concept that still fits** the brand and audience. Set `picked_by: "agent"`, write the `rationale` (why this one, why the other two lost, what would make you switch) and re-render `concept.md` (`section_forge.research.concept.write`). The user can veto it at plan approval (`--pick <id>`).

Then write a short direction in `direction.md` before searching anything, so taste drives retrieval and not the other way round:
- **Mood:** 3 adjectives (e.g. *calm, precise, premium*) and 3 it must not be (e.g. *playful, loud, corporate*).
- **Signature:** how the concept shows up. Name the 2–3 set pieces and the slots they go in (the hero is always one at bold and wild).
- **Density:** airy / balanced / dense.
- **Imagery mode:** product UI, photography, illustration, 3D, typographic-only, or a stated mix (the concept's image treatment).
- **Motion intensity:** follows the boldness (§7, §15): safe = subtle, bold = expressive on set pieces, wild = expressive throughout. Name the motion signature.
- **Type direction:** the concept's type voice (families are chosen in the build).
- **Anti-references:** what competitors in this category look like, so you can avoid it.

Then write `direction.json` with the library tags this direction implies, e.g. calm/precise/warm on cream →
`{"mood_tags": ["light", "airy", "muted", "warm"], "avoid_tags": ["vivid", "dense"], "density": "airy"}`.
Without it, `sf research` maps the brand's mood words (see `MOOD_WORDS` in `src/section_forge/research/brief.py`) plus the concept's tags.

## Step 3: Derive slots

For each page, list slots in narrative order using `references/page-narratives.md`. `sf research slots` does this from the brief: it follows the category's arc, leaves out slots the brief can't fill (no proof → no proof section), and honours `required_slots`. Check its output against your direction and override with `required_slots` if the argument needs a different order. For each slot record its **content shape**:
- job (hook, explain, prove, reassure, convert)
- item count and copy lengths (real numbers from the brief)
- media needed (type, count, aspect, whether the user has it)
- interaction needed (tabs, carousel, accordion, toggle)

## Step 4: Library first, crawl only for gaps

`sf research run` does all of this: it searches every slot, crawls a small batch of not-yet-captured templates (the brief's Framer category, then Trending, then Best) only while slots still have gaps, ingests them, and searches again until the gaps close or `--budget` templates are used. Gaps left after the budget are listed in the plan; widen the budget or accept fewer candidates. The manual equivalent:

1. Call `coverage_report(category, project_id)` on the `section-library` MCP to see which archetypes are thin.
2. For each slot, in page order, call `search_sections(slot, content_shape, mood, project_id, selected=<ids picked so far>, plan_size=<sections on the page>)`. Never crawl before searching.
   - `content_shape` uses the numbers from step 3, e.g. `{"headings": 1, "items": 3, "words": 60, "images": 1, "price": true}`.
   - `mood` uses the direction's tags: tone `dark|light|mid-tone`, colour `muted|vivid|balanced-colour`, `warm|cool`, `airy|dense`, `image-led|text-led|video`, `motion:subtle|rich`, plus your own tags from earlier ratings.
   - Results are already filtered (nothing from the last 5 projects, no source over 40 %) and carry score `components`. Open the `screenshot` of the top few before choosing.
   - A slot has a **gap** when the result says `gap: true` (fewer than 6 left) or the best candidates are `stale`.
3. For gaps only, run a targeted crawl:
   `uv run sf capture crawl --list trending,best --category <category> --max-templates 5 --skip <slugs already in the library>`
   Framer's lists are **Trending** (`/marketplace/templates/`) and **Best** (`/explore/best/`); `featured` and `top-rated` are accepted as aliases. Categories: portfolio, software, agency, ecommerce, professional-services, health, publishing, real-estate, hospitality, events. For each template it opens the "Show Preview" site, splits the home page into sections and saves `data/crawls/<run>/<slug>/sections.json` (selector, archetype guess, outline, size) with a 1440 px screenshot per section. Look at the screenshots: archetype guesses come from Framer layer names and structure and can be wrong. From M2 these are upserted into the library; then search again.
   To segment one page you already know: `uv run sf capture segment <url>`.
4. Crawl politely: robots.txt is checked per URL, 3 s between requests to the same host, max templates capped per run. Prefer templates you haven't captured before.

## Step 5: Score candidates

Open `plan/candidates/<nn>-<slot>.jpg` for each slot. Score every shortlisted candidate (top ~8 per slot) with `references/section-rubric.md`:
- Look at the **screenshots at all 4 breakpoints**, not just desktop.
- Score the 14 criteria, apply the weights, and record the score and one-line reason per criterion in the plan.
- **Hard rejects:** any section failing an accessibility gate that can't be fixed in the spec; any section whose structure needs content the user doesn't have and can't get; any section that would add a 3rd "template look" red flag (design-principles §13).

## Step 6: Check images against slots

Run the **`image-audit` skill** in *fit mode* with the user's assets and the media needs of the top candidates:
- Which candidates the user's images can actually fill (resolution, aspect, quality, consistency, rights).
- Which candidates depend on imagery the user lacks. Penalise them in the rubric (criterion 6) or pick a variant that doesn't need it (typographic, product-UI, illustration-free).
- Record gaps and options in `image-report.md` (shoot, capture product screenshots, generate with user approval, or redesign the slot). Never plan placeholders for the final site.

## Step 7: Compose the page

The draft plan already applies the hard rules: ≥ 3 sources, ≤ 40 % per source, different sources for neighbouring sections where scores allow, rubric-rejected sections last, and novelty swaps (max 5 rounds). Your job is the judgement. Override picks with `--pick slot=id` and re-run. Choose one candidate per slot so the **page works as a whole**:
- **Narrative:** the sections follow the arc in `page-narratives.md`; each answers the question the previous one raised.
- **Rhythm:** alternate density and layout (e.g. split → full-bleed → grid → quote → bento); no two adjacent sections share archetype or alignment; at most 1 full-bleed moment per 3 sections.
- **Set pieces and the concept:** the page has the set pieces its boldness asks for (§15; the plan's `creative` block counts them), and the concept shows up in every section through its moves, not only in the set pieces. No more plain sections in a row than the level allows.
- **Diversity rules:** ≥ 3 distinct source sites per page; no source site > 40% of the plan; don't take a template's section sequence.
- **Coherence check:** could these sections share one type system, one spacing scale and one colour system after re-skinning? If one fights the rest (e.g. one brutalist section among soft rounded ones), swap it.
- **Cache your scoring:** after scoring a candidate with the rubric, call `rate_section(section_id, score, notes, tags, archetype?)` so the next build reuses it (and fixes a wrong archetype guess).
- **Novelty:** call `check_novelty(plan, project_id)` with `{"pages": {"home": [{"section_id", "slot"}]}}`. If `ok` is false, fix any `rule_problems`, then replace `suggest_swap` with the next candidate for that slot (max 5 rounds), then report.

## Step 8: Fit notes

The draft fit notes are measured facts: capacity vs the brief, media the user lacks, density, avoided traits, copy-length risk. They are a starting point. Rewrite each one in `section-plan.json` so that a builder could follow it without asking you anything, then set `"status": "reviewed"` and validate:
- **Content mapping:** slot → exact brief content (headline, items, media file).
- **Capacity check:** source capacity vs. real content (e.g. "source fits 6 features, brief has 4 → re-grid to 2×2").
- **Changes:** structural edits and variation operators (`mirror`, `re-grid`, `media-swap`, `density`, `motion-swap`, `surface`) plus the creative moves the draft assigned (`oversize-type`, `break-grid`, `overlap`, `tilt`, `color-block`, `collage`, `sticker`, `marquee`, `deck`, `stagger-layout`, `scroll-moment`). Say concretely what each move does here ("the word GROOMING at 14 vw behind the price list"), and name one crafted detail in `creative.crafted_detail`.
- **Principles applied:** which design-principles rules drive the changes (e.g. "§1 one primary action: demote the source's 2nd filled button").
- **Risks:** what could go wrong (long German translations overflow, dark image under light text…).

## Step 9: Present for approval

`section-plan.md` shows the concept and boldness (set pieces, swaps, anything unmet), then per page the narrative arc, then per section a thumbnail, source, score, expressiveness and moves, fit note and image status. End with the direction summary and the novelty result. Show the picked concept with one line on each alternative so the user can veto it. Wait for the user's approval (or edits) before handing over to `section-reverse-engineer`; set `concept.json` `status: approved` with the plan.

---

## Don'ts
- Don't pick a whole template's section sequence or more than 40% from one source.
- Don't plan to reuse source copy, images, logos, icons or font files.
- Don't pick a section because it's pretty: every pick needs a score and a fit note tied to the brief.
- Don't let screenshots of desktop alone decide: mobile is half the audience.
- Don't plan sections that need proof or images the user doesn't have.
