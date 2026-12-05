---
name: Phyla Technologies
description: MLOps and data infrastructure for life sciences, in the lineage of natural-products science.
---

# Design System: Phyla Technologies

## 1. Overview

**Creative North Star: "The Naturalist's Press"**

Phyla's interface should feel like a contemporary natural-history monograph from a working press (Princeton Architectural Press, MIT Press classics, the Wellcome Collection catalogues, Phaidon's *Living Earth*) crossed with the working pages of a field-naturalist's notebook. Not a biotech AI startup, not a tech consultancy, not a wellness brand. A modern publication that knows it sits inside a centuries-old tradition of cataloguing the living world, and presents its work with the careful weight of that lineage.

The system is built from a small specimen palette (paper, ink, peat, olive, lichen and mineral blue) set in IBM Plex Sans. There is no serif costume, no display italic, no glass surface. Surfaces are flat as paper. Motion is reserved for one considered moment per page; the rest of the interface holds still on the assumption that good evidence does not need to perform.

Above all, the system rejects the visual reflexes of the categories Phyla touches: AI-startup neon (which the previous version of this site leaned into), SaaS gradient hero, big-consultancy navy and grey, pre-professional academic homepage. Phyla's site lives in the gap between those, where a careful contemporary monograph would.

**Key Characteristics:**

- Peat and lichen palette: paper + ink + a few named roles. No rainbow gradients, no neon accents, no glow.
- IBM Plex Sans throughout, weight contrast doing the hierarchy work.
- Flat surfaces at rest. No glassmorphism, no decorative shadow, no backdrop-filter blur.
- Restrained motion baseline plus exactly one deliberate page-load or scroll moment.
- Earth-toned, taxonomic, careful: modern in execution, ancient in lineage.

## 2. Colors: The Peat and Lichen Palette

Resolved in PHY-72 to match the business cards and brochure (PHY-67). The earlier tannin, parchment and ochre palette read as warm cream and terracotta; this one is cooler and greener, pulled from peat, lichen and slate. Tokens live in `styles.css`.

### Neutral
- **Paper** `#ffffff` (`--paper`): The page surface is white, like the card fronts. Insets and cards shift along a pale green-grey ladder: `--paper-pale` `#f8f9f4`, `--paper-mid` `#f1f3eb`, `--paper-deep` `#d3dbbd`.
- **Ink** `#2a2420` (`--ink`): Body type and primary text. Secondary text `#5c544c` (`--ink-soft`). Hairlines are ink-soft at 18% and 32%.
- **Peat** `#3d3129` (`--peat`): The dark ground (the back of the card). Also the output layer of the logo mark.

### Primary
- **Olive** `#5e6b43` (`--olive`, deep `#4a5535`): Emphasis in headlines, primary buttons, links, the CTA. `--olive-light` `#6f7d4f` is for the logo's edges and the wordmark's TECHNOLOGIES line, not for small text (it falls under 4.5:1 on paper).

### Secondary
- **Mineral blue** `#3e5a6c` (`--mineral`, light `#8fb0c4`): Eyebrows, state, success messages, focus rings. The input layer of the logo mark.

### Supporting
- **Lichen** `#9aa679`, `#b5bf9a`, soft `#d3dbbd` (`--lichen`, `--lichen-light`, `--lichen-soft`): The hidden layer of the logo mark and data fills. Too light for text on paper.

### Dark theme: peat at night

The site follows the visitor's system setting, and a single quiet icon in the footer steps through light, dark and match system to override it; the icons turn into one another and the logo eases between its full-colour and reversed colours. The choice is kept in `localStorage` under `phyla-theme`, applied by a one-line script in each page's head before first paint, and wired up by `theme.js`. Dark values live beside the light ones in `styles.css`; pages use the same token names, so most components need nothing extra.

- **Ground** `#1c1814` (`--paper`), a deep peat. Insets step lighter: `#241f1a`, `#2c2620`; bar tracks `#3a3b2d`.
- **Ink** `#f1f3eb` (paper mid), 15.4:1. Secondary `#bcb4a9`, 8.6:1. Hairlines are ink at 14% and 28%.
- **Accent** olive hands its role to lichen `#9aa679` (6.8:1), hover lichen light `#b5bf9a`. Olive itself is too dark to read on peat.
- **Mineral** roles use mineral light `#8fb0c4` (8.1:1), which is also the focus ring.
- **Logo** swaps to the reversed logo's colours through the `--logo-*` tokens: mineral light inputs, lichen hidden layer, paper outputs, white wordmark, lichen-soft edges.
- **Figures** use `--viz-1` to `--viz-12`, re-picked so every step is at least 3:1 on the dark ground.
- Peat stays peat, for the brand page's reversed-logo tiles. The full-colour logo tiles on the brand page stay paper in both themes.

### Named Rules

**The Specimen Rule.** Every color earns a name and a job. If a swatch on the page can't be assigned to one of the named roles, it doesn't belong. No rainbow gradients, no neon.

**The Paper-First Rule.** The dominant background is paper. If a section needs to feel different, shift along the paper ladder before reaching for a new color.

**The Olive Restraint Rule.** Olive is the committed accent, but committed does not mean dominant. Its gravity comes from contrast, not coverage.

## 3. Typography

**Family:** IBM Plex Sans, as in the brochure (variable, loaded from Google Fonts). It carries everything on the site: wordmark, headlines, body, labels, numbers and buttons. Labels and buttons are sentence case, not tracked uppercase. (The business cards also use IBM Plex Mono for contact details; the site does not.)

**Tagline:** "MLOps for Biotech".

### Hierarchy
- **Display** (weight 700, fluid `clamp()` to large sizes, line-height ~1.0 to 1.05, tight tracking): Hero headline only. One per page.
- **Headline** (weight 600, ~32 to 40px, line-height ~1.2): Section openers.
- **Title** (weight 500 to 600, ~17 to 24px, line-height ~1.3): Sub-section openings, card titles, team names.
- **Body** (weight 400, 16 to 17px, line-height ~1.55, max 65 to 75ch): Long-form prose. Cap line length on every viewport.
- **Label** (Plex Sans 500, ~13px, sentence case, ink-soft): Metadata, form labels, citation tags. No numbered section labels (the old "§ 01" style) and no eyebrow above page titles; the headline opens the section.

### Named Rules

**The One-Family Rule.** Plex Sans for everything. If a moment seems to need a second family, the answer is weight, size or color.

**The No-Italic-Display Rule.** Headlines are upright; emphasis inside them is olive, not italic. Italic is for genuine italic content such as Latin binomials (*Cinchona officinalis*).

**The 75ch Rule.** Body copy never exceeds 75ch line length. Even in wide hero sections. The eye is the limit, not the viewport.

## 4. Elevation

The system is **flat by default**. Surfaces sit on paper. Depth is conveyed through tonal layering of the paper ladder (paper-mid over paper, hairline ink rules) rather than through cast shadows.

Shadow is a state, not a default: a hover treatment, a focus ring, the exception that signals interactivity. Shadows are never decorative, never used to "lift a card", never used as a section divider. The card sits where it sits.

Backdrop-filter blur is forbidden as a default surface. It is permitted only as a sticky-header technique over a dense ink section, and even then must be subtle enough that the page does not read as glassy.

### Named Rules

**The Flat-By-Default Rule.** Surfaces are flat at rest. Depth is ladder, not shadow. Glassmorphism is forbidden as a default surface treatment.

**The State-Only Shadow Rule.** Shadows respond to a user action: hover, focus, drag. They never sit there at rest, and they never carry brand color (no glowing teal or violet halos). Shadow color is a darker tint of ink, never an accent color.

## 5. Components

[Components section omitted in seed mode: no production components exist in the new direction yet. Re-run `/impeccable document` after the redesign lands to capture the real button, card, navigation, input, and any signature components, with a sidecar for the live panel.]

## 6. Do's and Don'ts

### Do:
- **Do** anchor every surface to the palette: paper (dominant background), ink (body), olive (primary accent), mineral blue (secondary accent), lichen for marks and data, peat for dark grounds.
- **Do** keep the page white and the text a warm near-black (never `#000`). Tinted insets come from the paper ladder.
- **Do** use IBM Plex Sans only. Weight, size, and color do the hierarchy work.
- **Do** keep body line length at or below 75ch on every viewport.
- **Do** keep surfaces flat at rest. Ladder paper for depth, never shadow.
- **Do** reserve motion for one deliberate page-load or scroll moment per route. The rest of the page holds still.
- **Do** italicize Latin binomials and book titles as genuine italic content.
- **Do** treat the Impact page (live OpenAlex citation data) as the proof-of-work moment. The data is the design's load-bearing element; the rest of the visual system should yield to it on that page.
- **Do** use ink hairlines (1px ink at low opacity) and paper-ladder shifts as the primary section dividers.

### Don't:
- **Don't** ship the current AI-generated boilerplate aesthetic: dark slate background, teal-cyan-blue-violet rainbow gradients, glassmorphic cards with neon glow, animated mesh-gradient hero. Every one of those is the explicit wrong direction (PRODUCT.md anti-reference: *Crypto / Web3 / AI-startup neon*).
- **Don't** drift into the SaaS-landing reflex: gradient blob hero, logo wall, big-number stat row, identical card grids of icon + heading + 2 lines (PRODUCT.md anti-reference: *Generic SaaS landing*).
- **Don't** drift into corporate-consultancy aesthetics: navy and grey, stock photos of diverse teams pointing at laptops, "global solutions" copy (PRODUCT.md anti-reference: *Big-consultancy corporate*).
- **Don't** drift into academic / lab-homepage aesthetics: Times New Roman, sidebar publications list, 1998 university CSS (PRODUCT.md anti-reference: *Academic / lab homepage*). Rooted in tradition is not the same as looking unfunded.
- **Don't** slip into the within-lane traps the natural-products direction creates: Whole Foods / Aveda spa-aesthetic, Etsy hand-crafted folk, hipster apothecary cliché, wellness-brand sage-and-cream. Phyla is a working scientific press, not a wellness brand. If the layout could host a "Shop our serums" CTA, rework it.
- **Don't** use display serif italic as the headline voice. That is the editorial-magazine second-order reflex. The display is upright sans.
- **Don't** use `border-left` or `border-right` greater than 1px as a colored stripe on cards, list items, callouts, or alerts. Ever.
- **Don't** use `background-clip: text` on a gradient. (The current site does this on the hero "MLOps" word; remove it in the redesign.)
- **Don't** use glassmorphism (`backdrop-filter: blur` on default surfaces). The current site uses it on the header, the cards, and the tree-nav nodes; remove it.
- **Don't** reach for a modal as a first thought. Inline and progressive alternatives first.
- **Don't** use em dashes in copy. Commas, colons, semicolons, periods, parentheses do the work.
- **Don't** use icon + heading + 2-line-of-copy card grids as a feature listing. The previous site does this for services; the new layout finds a different shape (asymmetric, list-based, a single committed illustration, or a working specimen-card pattern that earns the form).
