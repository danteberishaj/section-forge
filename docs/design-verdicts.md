# Design verdicts

Builds the user looked at and judged, with what worked or failed and the rule each verdict became. Three kinds of verdict:

- **good**: the reference. Learn *why* it works; never copy its concept, layouts or palette (the novelty rules keep
  its territory out of the next builds anyway). A new build must reach this level.
- **fine, not good**: a failure that looks like a success. A new build must clearly beat it.
- **rejected**: never repeat it.

C v1 failed loud and cheap, B failed tidy and dull, D got it right: bold *and* refined. Snaxx Tech failed on the
approach: a "slight" theme turned into the whole site, drawn as a literal machine. Its serious restart, the Keynote, failed the other way: minimal, photo-less and forgettable ("not wow"). The third try, Still Life, was rated good: one art-directed photograph holding every product, opened by the scroll like a camera. **Read this before choosing
the concept, type, colour and layouts** (design-research step 2, color-palette, site-builder steps 5–7), and check the
finished screenshots against it in the design review. Each verdict gets an entry here, a screenshot in
`docs/verdicts/`, a record in `docs/design-verdicts.json` (validated by `schemas/design-verdicts.schema.json`) and,
where it can be measured, a check in `build/review.py`. The JSON feeds the agent: concept drafting lowers a territory
whose concept failed and lifts one behind a good build (`research/concept.py`), and the design review shows every
new build's scorecard next to each rated build's ("Against rated builds").

---

## Snaxx Tech, "Still Life" (2026-12-18): "It's good"

![Still Life, desktop and mobile, every scene at its final state](verdicts/snaxx-tech-still-life.jpg)
![Still Life, the hero and the push-in to Kiwii Menu's café as you scroll](verdicts/snaxx-tech-still-life-hero.jpg)

**Verdict: good.** The third Snaxx Tech concept, after the vending machine (rejected: a literal object) and the
Keynote (rejected: minimal, no photos, no idea). The second build the user has approved, and the first on a company
site. As with D, the user gave no reasons: the ones below are the agent's reading, to be confirmed by later verdicts.

What it is: "everything Snaxx Tech makes, on one table". The hero is one art-directed still life on magenta paper
holding an object for each product (a table stand for Kiwii Menu, a laptop for LeakScan, a paper-plane formation for
Arrows, wooden blocks for Block Destroy, a brass globe for Geo Guesser, letter tiles for FJALË), each with a numbered
callout to its chapter. Scrolling pushes the camera into the stand (6.5×) and Kiwii Menu's café opens out of it as a
growing circle; every other chapter opens the same way from its own object, with the product's name sliding in at
22 vw, then continues on its photo's backdrop colour with the real product screen, facts and link. A split studio
section (photo beside the three principles on cobalt), contact back on the magenta, a giant-wordmark footer.
Bricolage Grotesque at 75 % width, weight 800, for display; Geist for reading. Eight photos generated with the
user's approval in one art direction (hard sun, saturated seamless paper, medium format, no text); six upscaled to
4K for full-bleed at 2×. QA: axe 0, Lighthouse 100/100/100/100 on mobile and desktop.

**Why it works**

1. **An idea, not a format.** The table is specific to this company: it only works because Snaxx Tech makes six
   different things. Swap the name and it no longer fits (the Keynote test).
2. **The photograph is the navigation.** The objects are the index; nothing is drawn as a machine or a device. The
   hero is a picture worth looking at and a menu at the same time.
3. **Motion is a camera, so it tells something.** Push in through an object, arrive in that product's world. As in D,
   the scroll effect is the concept (a medium with movement in it: a camera), not decoration added to a still idea.
4. **Colour from the photographs, in fields.** Every chapter's ground is sampled from its own photo's backdrop
   (terracotta café, navy night desk, white wall, orange, sand, red felt, cobalt), so the page changes colour as the
   circles open and nothing clashes with the pictures. One action colour (cobalt, from the leading paper plane).
5. **Serious in words, bold in design.** Plain factual copy, no snack jokes; the boldness is in scale, photography,
   colour and motion. The Keynote rule ("serious is not minimal") held.
6. **The process.** Photo set (approved prompts and cost) → concept built on the photos → hero still plus a motion
   study approved → build. Approving motion before building is what the Keynote verdict asked for.

**The counters undersell it.** Hero display 7.6 vw (the giant names come later), 0 accent fields (the fields come
from the photos, not the button colour), 0 scroll moments (the scenes are driven by CSSOM custom properties, which
the counter doesn't see), 2 pinned scenes counted (there are seven pinned stages). Like D against B, the numbers
don't decide good: idea, photography and motion that tells do.

**Weak spots it still has** (the agent's review): the photos are generated, so faces are avoided and the studio
photo shows only hands; on phones the hero crops to three of the six objects (the callouts become a row of chips);
the reduced-motion version is a plainer stack of photo, name and body.

**Rules it became**

- **For a company with several products, find the one image that holds them all.** A still life, a desk, a shelf, a
  map: one art-directed photograph where each product has an object, used as the hero and the index.
- **Give each product its own world.** A full-bleed photo per product, opened from its object, then the real product
  on that photo's colour. Real screens stay; photography supplies the atmosphere.
- **Sample colour fields from the photography.** When the imagery is art-directed, the palette's fields come from it;
  the accent stays for actions only.
- **Labels on a photo are callouts, not buttons.** A numbered dot, text and a leader line; filled pills compete with
  the one primary action (the review counts them).
- **Keep the photo-first process for every redesign:** photo set → concept → still and motion study → build.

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

## Snaxx Tech, "The Keynote" (2026-12-18): "not wow, uncreative, not bold, no photos"

![The Keynote, desktop and mobile](verdicts/snaxx-tech-keynote.jpg)

The restart after the vending machine, built to "be more serious and bold". What it was: a near-black stage, "Small
studio. Serious software." in Schibsted Grotesk 800 at 10.4 vw, the six products as a row of thumbnails under it,
then six full-height sticky scenes (name set huge, a fact list, the product's own screen or artwork on the right, a
progress rail), one magenta field ("We keep what we ship."), a contact block and a giant-wordmark footer. Stills of
the hero and the LeakScan scene were approved before the build; the user rejected the built site before review and QA.

The user's words: **"not wow. uncreative, not bold, generate better photos, no photos".** The causes (the last two are
the user's; the first three are the agent's reading of "not wow, uncreative, not bold"):

1. **Serious was read as minimal.** The agent answered "more serious" by taking everything out: one face, one colour,
   a dark ground, no imagery but product screenshots. What was left was the default dark-SaaS template (big white
   grotesk on navy, pill buttons, hairline fact tables). Serious is a tone of voice, not an absence of design.
2. **No idea, only a format.** "Keynote" is a presentation format every tech site already uses. Nothing on the page
   was ownable by Snaxx Tech: swap the name and it fits any studio. Award-level work needs an idea the visitor
   remembers, and this one had a layout instead.
3. **The motion did not move anyone.** One sticky stack (cards recede as the next slides over) and a word-by-word
   load rise: zero scroll moments in the review count, against 25 for D. The approved stills could not show motion,
   so approving them did not approve the experience.
4. **No photos.** The only imagery was six product screenshots and illustrations, small and on a dark ground. Without
   photography the page had no atmosphere, no people, no world around the products: nothing to make it feel alive.
5. **The images it had were not good enough.** The user asked for better photos to be generated: art direction is
   part of the design, and screenshots alone cannot carry a company site.

**Rules it became**

- **Serious and bold is not minimal.** A company site can be serious in its words and still loud in its design:
  real art-directed photography, a big idea, scale, colour fields and motion that tells something. If the page
  could be any company's site with the name swapped, it is not done.
- **Every company site needs art-directed photography.** Plan a photo set (hero and each product's world: places,
  hands, objects, light) in the concept step. When the client has none, propose generated photos with prompts and
  cost and get approval before generating; never ship screenshots alone as the imagery.
- **Approve motion, not just stills.** For the next redesign, show the hero still *and* a short motion study (a
  few frames or a clip of the signature scroll moment) before building.
- **A format is not a concept.** "Keynote", "portfolio grid", "landing page" are formats. The concept needs an
  idea specific to this company. Concept drafting now scores the `keynote` territory down hard and the quiet
  alternatives offered next to it (`museum-label`, `swiss-poster`) at half.

## Snaxx Tech, "The Snaxx Machine" (2026-12-17): "I hate this approach"

![Snaxx Tech, the whole home page at 1440 px](verdicts/snaxx-tech.jpg)
![Snaxx Tech, the first viewport](verdicts/snaxx-tech-hero.jpg)

**Verdict: rejected, and the approach itself is at fault** (`territory_at_fault: true`). The brief was a redesign of
a real company site (snaxxtech.com: a small studio with two web products and four games). The user asked for "as
creative and bold as possible", "a company website", and "a slight theme of snacks".

What it was: the whole site drawn as a vending machine. The hero was a vermilion machine front with a glass window, six
products as crimped snack packs on coils, and an LED strip. Scrolling made the A1 coil turn and drop its pack into the
tray. Products were picked with a keypad (A1–C2) that "vended" a pack and slid out a slip. "How we work" was a snack
bag tearing open, the promises were three keycaps, contact was a coin slot and a drop tray, and the 404 was "sold out".
The display face was Archivo at 125 % width and weight 850, on red, aubergine glass and lilac. It passed the QA gate
(Lighthouse 98–100) and every review check. Passing changed nothing: the user hated the approach.

The next day the user said what they want instead: **"be more serious and bold, this is a company website".** That
confirms cause 3 below and settles the direction: serious *and* bold, never playful. Causes 1, 2, 4 and 5 are still the
agent's reading:

1. **The "slight" theme became the whole concept.** The user asked for a *slight* snack theme. The agent turned it into
   the page's structure: the machine, packs, coils, keypad, tray, coin slot, the torn bag and "sold out". A seasoning
   was served as the meal.
2. **The site as a literal physical object.** Every section was a drawing of a thing (machine front, pack, keycap,
   coin slot) rather than a layout for the content. This is the third concept in a row that dressed the website up as
   an object (C v1 the shopfront, B the scrapbook, now the vending machine). The approved build, D, borrowed a
   *medium* (film) and kept the page itself clean.
3. **Gimmick over company** (confirmed by the user). A studio's site has to make clients and players trust the work. Here the products shrank
   into toy packs with thumbnail screens, and the "interface" (codes, keypad, vending) stood between the visitor and the
   products. It read as a toy or a game menu, not a company.
4. **Skeuomorphic chrome everywhere.** Glass gradients, crimped zigzag edges, coils, rails, rivets and an LED strip
   added a lot of decoration that is about the metaphor rather than the content: the B "slop" tell in a new costume.
5. **Loud and heavy.** Ultra-wide fat letters on a big red machine, then a red numbers band, a red bag and red frames.
   The colour was in fields as the rules ask, but the fields were the props.

**Rules it became**

- **A company website is serious and bold.** Boldness comes from scale, contrast, colour fields, real product screens
  and confident motion, never from a playful costume or a pun on the company's name. Playful concepts (toys,
  machines, packaging, games as the interface) are out for company sites unless the user asks for play by name.
- **The user's dose words are limits.** "Slight", "a hint of", "a touch of", "subtle": a theme asked for this way is
  seasoning. It lives in copy, one small detail and at most one moment, never in the concept or the page structure.
  The concept comes from the business and its audience, not from a pun on its name.
- **Never draw the website as a literal object or machine.** No vending machines, shopfronts, packaging,
  scrapbooks or panels as the page's main structure. Borrow a *medium's* grammar (film, broadcast, editorial,
  exhibition, a journey) and keep the page a clean, modern layout. Concept drafting now scores the `vending-machine`
  territory down hard and `packaging` and `control-panel` at half (`related_territories`).
- **A company site shows the work first.** Real product screens large and legible, with what each product is and who
  it is for, before any playful device. Interaction must make the products easier to see, not hide them behind a game
  (a keypad, codes, vending).
- **Decoration has to be about the content.** If an ornament (glass, coils, crimps, rivets) exists only to sell the
  metaphor, cut it.
- **For a redesign, show the direction before building.** When the brief is an existing company, render the hero and
  one product section as a still and get a yes before building the whole site. A full build of a concept the user
  hates is the most expensive way to find out.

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
