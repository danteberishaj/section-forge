# Section Rubric

Score each candidate section 0–5 on every criterion, multiply by the weight for the brief's boldness, and sum (max 100 after normalising). Record a one-line reason per criterion. `§` refers to `docs/design-principles.md`.

Weights depend on the brief's `creative.boldness` (§15; default **bold**). Every column sums to 100; accessibility keeps its weight at every level and its hard reject never relaxes.

| # | Criterion | safe | **bold** | wild | 5 = excellent | 0–1 = reject-level |
|---|---|---|---|---|---|---|
| 1 | **Content fit** | 14 | **13** | 12 | Real brief content fills it naturally; capacity matches ±1 item | Needs content the user doesn't have, or heavy padding/cutting |
| 2 | **Hierarchy** (§1) | 10 | **9** | 8 | One obvious focal point; squint test passes; one primary action | Competing focal points; two equal CTAs |
| 3 | **Typography** (§2) | 9 | **8** | 7 | Decisive scale, good measure and leading, refined tracking | Cramped leading, > 90ch lines, weak size contrast |
| 4 | **Space & grid** (§3) | 9 | **8** | 7 | Consistent scale, clear grouping by proximity, few alignment axes | Random gaps, many edges, cramped |
| 5 | **Composition** (§5) | 7 | **6** | 5 | Balanced, purposeful, groups via Gestalt not boxes | Cluttered, everything carded/bordered |
| 6 | **Imagery dependency** (§6) | 8 | **7** | 7 | Works with the user's actual images (per image-audit) or needs none | Only looks good with photography the user lacks |
| 7 | **Interaction quality** (§7) | 6 | **5** | 5 | Every control has all states; touch-friendly; no hover-only content | Hover-only reveals, missing states |
| 8 | **Motion taste** (§7) | 5 | **4** | 4 | Motion explains, gives feedback or carries the concept; reduced-motion path is obvious | Motion for its own sake; scroll hijack |
| 9 | **Accessibility baseline** (§8) | 8 | **8** | 8 | Semantic, keyboard-able, contrast passes; any issues are fixable in spec | Unfixable issue (e.g. info only in animation or colour) → **hard reject** |
| 10 | **Responsive quality** (§11) | 8 | **7** | 7 | Mobile is a recomposed design, not a squeeze; 320 px works | Mobile breaks, overflows or just stacks badly |
| 11 | **Distinctiveness** (§13) | 6 | **8** | 10 | Has a fresh, ownable move; no template red flags | Generic; adds red flags |
| 12 | **Brand compatibility** | 4 | **3** | 3 | Re-skins cleanly into the direction's mood | Its look is inseparable from its original brand |
| 13 | **Performance cost** (§12) | 3 | **3** | 3 | CSS-only effects, light media | Heavy video/WebGL with no fallback |
| 14 | **Implementability** | 3 | **2** | 2 | Clear structure, buildable from a spec with standard CSS | Relies on canvas tricks or platform-specific features |
| 15 | **Memorability** (§15) | 0 | **5** | 7 | Someone could describe it a day later: a giant word, a deck, a colour field, a surprise | Interchangeable with the sections around it |
| 16 | **Concept carry** (§15) | 0 | **4** | 5 | The picked concept's type voice, devices or set pieces fit its structure naturally | Fights the concept; would need rebuilding to carry it |

For 15, start from the search result's `components.expressive` (0–1, how bold the screenshot looks against the rest of the library, from `library/expressive.py`; ≥ 0.65 is a set piece) and correct it by eye. Tag a section `set-piece` or `plain` with `rate_section` when the measure is wrong: tags override it.

**Score = Σ (score × weight) / 5.** Thresholds:
- **≥ 80:** strong pick
- **65–79:** acceptable if it's the best fit for the slot; note what the spec must improve
- **< 65:** don't pick, unless it's the only candidate, in which case trigger a crawl for more

**Hard rejects** regardless of score: criterion 9 unfixable; criterion 1 ≤ 1; adds a 3rd template-look red flag to the page.

## Quick visual checks (do them on the screenshots)

1. **Squint:** blur to ~8 px. Focal point and CTA still obvious?
2. **Grayscale:** hierarchy survives without colour?
3. **Swap test:** replace the source logo with any other. Does it still look designed (good) or become generic (bad)?
4. **Mobile first glance:** at 390 px, is the first screen useful (headline + action visible)?
5. **Content stress:** imagine the brief's longest headline and the shortest list. Does it hold?
6. **Neighbour test:** placed after the previous planned section, does the page rhythm improve?
