# Interaction Catalog

What to record for each pattern, the quality bar (design-principles §7), and the accessible behaviour the spec must require.

## Universal: every interactive element
- States as **deltas** from rest: hover, focus-visible, active/pressed, disabled, selected/current, expanded.
- Transition per state: properties, duration, easing, delay.
- Target size (≥ 24×24, aim 44×44 on touch), cursor, and what is clickable (whole card vs. link only).
- Focus indicator: style, offset, contrast ≥ 3:1.

## Buttons and links
Record: fill/border/text colour per state, lift or scale on hover (usually ≤ 2px / ≤ 1.03), icon motion (arrow nudge 2–4 px), press feedback (scale 0.97–0.98, ≤ 100 ms).
Require: `<button>` for actions, `<a>` for navigation; label = verb + object; loading state for async actions.

## Navigation / header
Record: height, sticky/hide-on-scroll behaviour (threshold px, direction), background change on scroll (transparent → solid, blur), active link indicator, mobile menu (trigger, panel type, animation, scroll lock).
Require: skip link; menu button with `aria-expanded` and `aria-controls`; Esc closes; focus moves into panel and returns to trigger; sticky header never covers focused elements (scroll-padding-top).

## Entrance animations (in-view)
Record: trigger threshold (% visible), properties from → to (e.g. `opacity 0→1, translateY 24→0`), duration, easing, stagger (order + ms), once vs. every time.
Require: content visible without JS; reduced-motion = no transform (opacity only or none); total ≤ 800 ms.

## Scroll-linked effects
Record: scroll range (start/end in % of viewport or section), property curves sampled every 5%, pinning (start, end, pin spacing), parallax factor.
Require: no scroll hijacking (native speed); parallax ≤ 20%; pinned sections ≤ 2 viewport heights; reduced-motion = static layout with all content visible.

## Tabs / feature switchers
Record: trigger (click vs. hover vs. auto-rotate interval), indicator animation, panel transition, auto-advance timing and progress bar.
Require: `tablist`/`tab`/`tabpanel` roles, arrow-key navigation, auto-rotate pauses on hover/focus and has a pause control, no auto-rotate under reduced motion.

## Accordion / FAQ
Record: expand animation (height via `grid-template-rows` or measured), icon rotation, single vs. multiple open, default open item.
Require: `<button aria-expanded>` per header (or `<details>/<summary>`), content reachable by find-in-page (`hidden="until-found"` where possible).

## Carousel / slider
Record: slides per view per breakpoint, gap, snap behaviour, drag/swipe, arrows/dots, autoplay interval, loop, transition timing.
Require: visible prev/next buttons with labels, pause control if autoplay, autoplay ≥ 5 s and stops on interaction, `aria-roledescription="carousel"`, slide labels "n of N", works with keyboard; prefer CSS scroll-snap.

## Marquee / logo ticker
Record: speed (px/s), direction, pause on hover, fade masks at edges, duplicated track.
Require: pause on hover and focus, static under reduced motion, duplicates `aria-hidden`.

## Cards (clickable)
Record: hover lift/shadow/border/image zoom (≤ 1.05 over 300–500 ms), which element is the link.
Require: one link per card (stretched link pattern), no nested interactive elements competing, focus style on the card.

## Pricing toggle (monthly/yearly)
Record: control type, price change animation (number roll, crossfade), savings badge.
Require: `role="switch"` or radio group, price change announced (`aria-live="polite"`), tabular figures.

## Media (video, Lottie, 3D)
Record: autoplay, muted, loop, poster, controls, play-on-view, file weight.
Require: no autoplay with sound; pause control for anything moving > 5 s; poster image; captions for speech; static fallback under reduced motion and on save-data.

## Modals / lightboxes
Record: open/close animation, backdrop, scroll lock.
Require: `<dialog>` or `role="dialog"` + `aria-modal`, focus trap, Esc closes, focus returns to trigger, labelled by its heading.

## Cursor effects / magnetic buttons
Record: follow easing, radius, scale.
Require: purely decorative, disabled on touch and reduced motion. Usually a candidate for removal (§7 "motion for its own sake").
