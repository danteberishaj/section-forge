# Design verdicts

Builds the user looked at and judged, with what worked or failed and the rule each verdict became. Three verdicts:

- **good**: the reference. Learn *why* it works; never copy its concept, layouts or palette (the novelty rules keep
  its territory out of the next builds anyway). A new build must reach this level.
- **fine, not good**: a failure that looks like a success. A new build must clearly beat it.
- **rejected**: never repeat it.

C v1 failed loud and cheap, B failed tidy and dull, D got it right: bold *and* refined. **Read this before choosing
the concept, type, colour and layouts** (design-research step 2, color-palette, site-builder steps 5–7), and check the
finished screenshots against it in the design review. Each verdict gets an entry here, a screenshot in
`docs/verdicts/`, a record in `docs/design-verdicts.json` (validated by `schemas/design-verdicts.schema.json`) and,
where it can be measured, a check in `build/review.py`. The JSON feeds the agent: concept drafting lowers a territory
whose concept failed and lifts one behind a good build (`research/concept.py`), and the design review shows every
new build's scorecard next to each rated build's ("Against rated builds").

---

## Whiskerwood D, "Life on Mill Lane" (2026-12-17): "this is good"

![Whiskerwood D, tour at 1440 px](verdicts/whiskerwood-d.jpg)
![Whiskerwood D, the hero title sequence as you scroll](verdicts/whiskerwood-d-hero.jpg)

**Verdict: good.** The first build the user approved, after C v1 (rejected) and B (fine) on the same brief, content
and ten photos. The user gave the verdict without reasons: the reasons below are the agent's reading of what D does
that B and C v1 didn't. Treat them as strong hypotheses, to be confirmed or corrected by the next verdicts.

What it is: the pet shop as a nature documentary ("your dog is the wildlife; Whiskerwood is the watering hole").
Bricolage Grotesque at weight 800, tight (−0.04 em), mixed case, with Instrument Sans for everything else. An ink
green-black ground with one coral accent, a forest-green band and a cream band. Sections: an opening title sequence
(the title lifts away and a small frame between the words opens to the full shop photo), a reel of four departments on
a coral field (one frame open, three slim strips, auto-advancing with a pause button), a pinned grooming scene (the
photo changes per service while the cards scroll past and a rail fills), giant coral step numerals, shop facts as TV
lower-thirds over a photo, a quote track, a light price section with a size switch, credits for the visit section and
a giant coral wordmark in the footer.

**Why it works**

1. **The concept comes from a medium with time in it.** A film has a title sequence, scenes, a reel and end credits,
   so every scroll effect *means* something: the frame opens because a film opens; the grooming scene holds because a
   scene holds. B's motion was decoration added to a still idea (a scrapbook); D's motion is the idea.
2. **Pinned story scenes are the signature moments.** Two sections hold still while scrolling changes them (the title
   sequence and the grooming room). Nothing just fades or rises into place.
3. **One clean, vivid colour, used big.** Coral as a whole section ground, as giant numerals and as the footer
   wordmark, plus the one primary button. Everywhere else the ground is deep and calm. Only 5.8 % of the pixels are
   coral, yet the page reads as colourful because the colour comes in fields. Neither muddy (B) nor garish (C v1).
4. **One confident type voice.** A heavy, tight grotesk in mixed case at 11 vw, and a plain sans for reading. No
   serif cosiness, no capitals, no shadows, no badges.
5. **Photos as full-bleed frames.** No borders, tilts, polaroids or stickers: 0 tilted elements (B had 8). The ten
   photos look like footage, not like a collage about photos.
6. **The concept is in the words, lightly.** Episode labels, a timecode, credits and one closing joke ("No animals were
   bored in the making of this website") carry the film more than any ornament does.
7. **Finish.** Every section was checked in screenshots at 1440, 768 and 390 before showing, and every collision,
   clipped label and squeezed line was fixed. QA: axe 0, Lighthouse mobile 99/100/96/100, CLS 0.

**The numbers don't tell fine from good.** B outscored D on most creativity counts: hero type 15.6 vw against 11.1,
18 overlaps against 11, 41 scroll moments against 25, 17 load animations against 4. What separates them is pinned
scenes (D 2, B 0) and tilts (D 0, B 8), plus things a count can't see: motion that tells the concept, colour in fields
rather than sprinkled, no decoration that isn't about the content.

**Weak spots it still has** (the agent's review, not the user's): the about and visit sections are the plainest
layouts on the page; one grooming photo appears twice; on phones the pinned scenes fall back to a plain stack.

**Rules it became**

- **Pick concepts that give motion a story.** Prefer territories from media with time or sequence in them (film,
  broadcast, theatre, a journey, a recipe in steps, a match, a performance), or say in the concept how the scroll
  tells this concept's story. "Things animate in" is not a motion signature.
- **At least one pinned story scene at bold, two at wild,** and make it the signature moment: a stage that holds while
  scrolling changes it (frames, subtitles, a counter, a reveal). The review counts them (`pinned_scenes`).
- **Colour in fields.** At bold, the accent paints at least one whole section ground or giant element (`accent_fields`),
  against a calm, deep or clean ground; keep the pixel share low.
- **Tilt is a tell in numbers.** At most 3 tilted elements at bold, 6 at wild (`max_rotated`), unless the concept is
  about tilt and the judgement says why.
- **Photos as frames, not objects.** Full-bleed or cleanly cropped, with type over or beside them; no frames, tape or
  rotation as the main treatment.
- **Copy carries the concept.** One or two labels and a closing line in the concept's voice beat ornament; they go in
  `copy.ts` for approval.
- **"Good" is the bar now.** Judge each new build side by side with D (and B) at 1440 and 390 before showing it, and
  say in the review which rated build it beats and why. Reaching D with a different concept is the goal; copying D is
  not.

---

## Whiskerwood C v1, "Hand-painted shopfront" (2026-12-17): "very, very ugly"

![Whiskerwood C v1, 1440 px](verdicts/whiskerwood-c-v1.jpg)

The concept (the website as the shopfront: fascia, window bays, hanging price tickets, the door) was approved and is
not what failed. The execution read as a cheap western saloon or sports-bar menu, not a crafted local shop.

**What failed**

1. **Kitsch lettering.** A heavy slab (Alfa Slab One) in capitals, with a gold edge *and* a dark offset drop shadow, on
   the hero, the footer, "SINCE 2014", the step numbers and "COME AND SAY HELLO". Drop shadows on display type are a
   1990s sign-shop cliché, not sign-writing.
2. **One loud face doing every job.** The same slab in capitals for the fascia, every section label, every h2, h3,
   price, stat and footer heading. Nothing was quiet, so nothing was loud.
3. **A badge on every heading.** Each section opened with a boxed "sign board" (fill, inner moulding line, capitals):
   the page became a row of clip-art badges. A device repeated on every section stops being a set piece.
4. **Colour.** Navy with saturated mustard (#d9a93f) on a yellow cream (#fbf3df): everything looked yellow and dated.
   Mustard filled buttons, boards, tickets, stickers, stats and quote marks, so the accent was no longer scarce.
5. **Broken details a screenshot shows at once:** "1,400+" overflowed its stat box; the giant quote mark collided
   with the heading under it; the "Most booked" flag was clipped by the ticket's perforation mask; the FAQ toggle
   read as an "i" and a minus sign; a big empty plaster area and a floating sign in the hero.
6. **Heavy frames.** 10–14 px navy borders on every photo made the windows look like clip-art.

**Rules it became**

- **Sign-writing is refined, not shouty.** Real shop lettering is letter-spaced capitals or a warm serif in flat gold
  or cream on paint: no drop shadows, no bevels, no outlines on display type (design-principles §2, §13).
- **Capitals are for one or two moments** (a fascia, a label), not every heading. Headings are mixed case.
- **A device is a set piece only where it is rare.** Boards, stickers, roundels: at most two or three on a page.
- **Muted metallics, not saturated yellows.** Brass or gold accents stay muted (OKLCH chroma ≤ 0.10) and scarce; the
  page ground is paper, not yellow (chroma ≤ 0.02).
- **Look at the full-page screenshots before review** at 1440 and 390, section by section, and fix what is ugly or
  broken. The review now measures text that overflows its box, text that collides with other text, labels clipped by
  their parent, drop-shadowed display type and all-caps headings (`build/review.py`, "Taste and finish").
- **Test type before building.** For any concept whose type voice is unusual, render a specimen (the fascia word, a
  heading, a price, a button) in 3–4 candidate faces on the palette and pick by eye; don't pick a face from its name.

---

## Whiskerwood B, "Snapshot collage" (2026-12-17): "a fine design but not good"

![Whiskerwood B, 1440 px](verdicts/whiskerwood-b.jpg)

**Verdict: fine, not good.** This is the bar, not a model. A new build must clearly beat it; reaching its level is not
success, and copying its moves is not allowed.

What it is: a scrapbook of tilted snapshot prints with cream borders over a giant-word hero (Playfair Display with
Manrope), a terracotta / apricot / brick palette (Design Seeds' Mineral), a pausable marquee, a horizontal department
accordion, a tilted testimonial deck, a price menu board and a ruled FAQ, with expressive CSS scroll motion. It passed
every QA check and the creativity scorecard (7 of 7). So passing the gate and the scorecard is not the same as being good.

**Why it is only fine, in the user's words:** "the colors are dull, the sections are not modern enough, the feel
feels AI slop, not creative enough, the animations don't make me feel anything. I would not win any prize with this,
nor wows."

So "fine" means: competent, tidy, and forgettable. The user's bar is a site that could win an award (Awwwards Site of
the Day level) and makes them say "wow".

**What failed**

1. **Dull colour.** Muddy, low-energy earth tones (terracotta, brick, apricot on cream) everywhere at the same weight.
   Nothing glows; no colour moment. (Note C v1 failed the other way: cheap saturated mustard on yellow. The answer is
   neither muddy nor garish: a clean, confident colour used in big deliberate fields, against a calm ground.)
2. **Dated sections.** Heading-left / content-right rows, card rows and a ruled FAQ: the layouts of a 2019 template,
   re-skinned. Nothing a visitor hasn't seen a hundred times.
3. **"AI slop" feel.** The generated-site tells: tilted polaroids and round stickers, cream paper with a serif, a
   "cosy local shop" collage, decoration that isn't about the content, every section built the same way.
4. **Motion with no feeling.** Things rise, fade and swing into place as you scroll. Correct, smooth and inert: no
   moment that surprises, delights or tells the story.
5. **No wow.** No first-viewport moment and no signature interaction someone would screenshot or send to a friend.

**Rules it became**

- **The award bar.** Before showing a build, answer in the review: what is the wow in the first viewport? What is the
  one signature moment someone would screenshot? Which award-winning site (named, real) is this as good as, and
  why? If you can't answer all three with a straight face, it is not ready.
- **Colour with energy.** At least one confident, clean colour used as a large field or a lighting moment (a full
  band, a hero ground, a reveal), not sprinkled. No muddy earth-tone palettes as the whole story.
- **Modern composition.** At least two sections built with patterns from current award-level sites rather than
  template rows: pinned scroll storytelling, a horizontal scroll run, full-bleed type and image interplay, a
  masked or clipped image reveal, a bento or editorial grid with real scale contrast, a sticky stack.
- **Motion that makes you feel something.** Choreographed, not uniform: a load sequence for the hero, scroll moments
  that tell the content (images unmask, type scrubs, a scene pins while it changes), and at least one interaction
  that responds to the visitor (pointer, hover, drag). "Fade/rise into place" is the default to beat, never the goal.
- **No AI-slop tells.** No tilted polaroids, round stickers, cream-paper-and-serif cosiness or decorative collage as
  the main idea; no decoration that isn't about the content; no two sections built the same way.
- Passing QA and the creativity scorecard is the floor, never evidence that a design is good. The judgement in the
  review must say what makes this build better than the best previous one for the same brief, with screenshots.
- A variant of a brief that already has a "fine" build is judged side by side with it at 1440 and 390 before it is
  shown to the user.
