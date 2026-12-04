---
name: Papyrus
description: Any file in, agent-ready Markdown out, shown as a white-card model on a model-maker's bench.
colors:
  mat: "#22543d"
  mat-deep: "#173b2a"
  mat-ink: "#e9f1ec"
  mat-faint: "#b9cfc2"
  mat-line: "rgba(233, 241, 236, 0.16)"
  mat-line-soft: "rgba(233, 241, 236, 0.07)"
  bass: "#d8b682"
  bass-front: "#c49a60"
  bass-side: "#b0864d"
  bass-ink: "#7a5523"
  bass-wash: "rgba(216, 182, 130, 0.22)"
  board: "#f5f4f0"
  board-raised: "#fbfaf7"
  board-sunk: "#ebe9e3"
  shade: "#e4e1d9"
  shade-deep: "#d3cfc5"
  ink: "#1b1c1e"
  ink-soft: "#4a4c50"
  ink-faint: "#6b6d71"
  rule: "rgba(27, 28, 30, 0.16)"
  rule-soft: "rgba(27, 28, 30, 0.08)"
typography:
  display:
    fontFamily: "Archivo, Helvetica Neue, Arial, sans-serif"
    fontSize: "clamp(2.6rem, 5.5vw, 4.7rem)"
    fontWeight: 800
    lineHeight: 0.94
    letterSpacing: "-0.035em"
    fontVariation: "'wdth' 110"
  headline:
    fontFamily: "Archivo, Helvetica Neue, Arial, sans-serif"
    fontSize: "clamp(1.9rem, 3.8vw, 3rem)"
    fontWeight: 760
    lineHeight: 1.02
    letterSpacing: "-0.03em"
    fontVariation: "'wdth' 112"
  title:
    fontFamily: "Archivo, Helvetica Neue, Arial, sans-serif"
    fontSize: "1.1rem"
    fontWeight: 720
    lineHeight: 1.3
    letterSpacing: "-0.01em"
    fontVariation: "'wdth' 108"
  lede:
    fontFamily: "Archivo, Helvetica Neue, Arial, sans-serif"
    fontSize: "clamp(1.05rem, 1.5vw, 1.22rem)"
    fontWeight: 400
    lineHeight: 1.55
  body:
    fontFamily: "Archivo, Helvetica Neue, Arial, sans-serif"
    fontSize: "17px"
    fontWeight: 400
    lineHeight: 1.6
  label:
    fontFamily: "Archivo, Helvetica Neue, Arial, sans-serif"
    fontSize: "0.8rem"
    fontWeight: 600
    lineHeight: 1.3
    fontVariation: "'wdth' 110"
  mono:
    fontFamily: "JetBrains Mono, ui-monospace, SF Mono, Menlo, monospace"
    fontSize: "0.8rem"
    fontWeight: 400
    lineHeight: 1.7
    fontFeature: "'liga' 0, 'calt' 0"
rounded:
  none: "0px"
  sm: "3px"
  md: "4px"
spacing:
  gutter: "clamp(1rem, 4vw, 4rem)"
  band: "clamp(4rem, 9vw, 7rem)"
  section-head: "clamp(2.25rem, 4vw, 3.25rem)"
  seam: "30px"
components:
  button-primary:
    backgroundColor: "{colors.mat}"
    textColor: "{colors.mat-ink}"
    typography: "{typography.label}"
    rounded: "{rounded.sm}"
    padding: "0.62rem 1rem"
  button-ghost:
    backgroundColor: "{colors.board-raised}"
    textColor: "{colors.ink}"
    rounded: "{rounded.sm}"
    padding: "0.62rem 1rem"
  button-small:
    rounded: "{rounded.sm}"
    padding: "0.36rem 0.65rem"
  button-on-mat:
    backgroundColor: "{colors.board-raised}"
    textColor: "{colors.ink}"
    rounded: "{rounded.sm}"
    padding: "0.62rem 1rem"
  button-ghost-on-mat:
    textColor: "{colors.mat-ink}"
    rounded: "{rounded.sm}"
    padding: "0.62rem 1rem"
  tab:
    textColor: "{colors.ink-soft}"
    rounded: "{rounded.sm}"
    padding: "0.3rem 0.65rem"
  tab-selected:
    backgroundColor: "{colors.board}"
    textColor: "{colors.ink}"
    rounded: "{rounded.sm}"
    padding: "0.3rem 0.65rem"
  tag:
    backgroundColor: "{colors.board-raised}"
    textColor: "{colors.ink}"
    typography: "{typography.mono}"
    rounded: "{rounded.none}"
    padding: "6px 9px"
  tag-wood:
    backgroundColor: "{colors.bass}"
    textColor: "{colors.ink}"
    rounded: "{rounded.none}"
    padding: "6px 9px"
  card:
    backgroundColor: "{colors.board-raised}"
    textColor: "{colors.ink}"
    rounded: "{rounded.none}"
  mat-plate:
    backgroundColor: "{colors.mat}"
    textColor: "{colors.mat-ink}"
    rounded: "{rounded.md}"
  warning:
    backgroundColor: "{colors.bass-wash}"
    textColor: "{colors.ink}"
    rounded: "{rounded.sm}"
    padding: "0.55rem 0.75rem"
  recovered-line:
    backgroundColor: "{colors.bass-wash}"
    textColor: "{colors.bass-ink}"
    typography: "{typography.mono}"
    rounded: "{rounded.sm}"
    padding: "0.45rem 0.65rem"
  inline-code:
    backgroundColor: "{colors.board-sunk}"
    textColor: "{colors.ink}"
    rounded: "{rounded.sm}"
    padding: "0.05em 0.35em"
---

# Design System: Papyrus

## Overview

**Creative North Star: "The Card Model Studio"**

The page is a model-maker's bench under daylight. Everything is cut from the same white mount board, edged with a hard ink line, and lit by one raking light from the upper left, so every shadow falls down and to the right. A file is a solid white-card model; Papyrus lifts it into labelled floors you can count. The look is physical and exact, closer to an architecture school pin-up than to a developer tool: light only, no dark mode, no code-window hero.

Three materials carry all meaning. White board is the ground and every card. Basswood is the Document IR, the one part everything meets at, and by extension the structure Papyrus recovered in its output. The green cutting mat is where files are dropped, and the only colour an action or an active state takes. Depth is built, not painted: 3D objects are assembled from one slab primitive with a lit top face, a front edge and a shaded side edge.

Density is calm and editorial: wide bands between sections, a margin rail of plate labels, ruled lists instead of boxed cards. Motion steps rather than glides.

**Key Characteristics:**
- White mount board ground, every surface edged in a 1.5px ink line.
- One light, upper left; every shadow offsets down and to the right.
- Basswood means structure (the IR and anything recovered from it).
- Cutting-mat green means action or active state, and file-drop surfaces.
- Archivo on its width axis: expanded and heavy for display, normal width for text.
- Square-cut cards; small 3px radii only on controls.

## Colors

A warm off-white board with near-black ink, one natural wood, and one deep green mat.

### Primary
- **Cutting-Mat Green** (mat): every primary button, the focus ring, the text caret, the file-drop pane and the hero's card-model plate. Drawn as a surface with a two-scale grid of its own light lines (mat-line every 120px, mat-line-soft every 24px).
- **Mat Shadow Green** (mat-deep): the border of mat-coloured objects (primary button, model plate).
- **Mat Chalk** (mat-ink): text and strong lines on the mat; the drop zone's solid border when a file is over it.
- **Mat Sage** (mat-faint): secondary text, pane heads, hex dump and the dashed drop-zone border on the mat.

### Secondary
- **Basswood** (bass): the Document IR. The IR block in the pipeline, the seam between converter panes, wood-tone floor tags, the IR stage key, text selection, and the hero-note bullet offcuts.
- **Basswood Edge / Side** (bass-front, bass-side): the front and side faces of a wood slab, stepped darker away from the light.
- **Basswood Ink** (bass-ink): recovered structure in text. Headings and tables in the Markdown output, string literals in code cards, the first column of ledgers, the IR stage title, warning borders and strike-throughs in the "lost" comparison.
- **Basswood Wash** (bass-wash): the fill of warning notes and the recovered-line strip.

### Neutral
- **Mount Board** (board): page background, sticky nav, selected tab fill.
- **Raised Board** (board-raised): every card's top face: converter, code cards, the kept comparison sheet, tags, ghost buttons, output pane.
- **Sunk Board** (board-sunk): recessed surfaces: the "lost" comparison sheet and inline code.
- **Board Shade / Deep Shade** (shade, shade-deep): the front and side edges of white slabs; scrollbar thumb.
- **Ink** (ink): text, every cut-edge line, the wordmark.
- **Soft Ink** (ink-soft): ledes, secondary copy, pane heads, nav links at rest.
- **Faint Ink** (ink-faint): version marks, code comments, frontmatter, de-emphasised mono notes.
- **Rule / Soft Rule** (rule, rule-soft): hairline dividers between rows, sections and panes.

### Named Rules
**The One Action Colour Rule.** Mat green is reserved for actions, active and focus states, and file-drop surfaces. The single non-interactive use in the build is the hero's answer line ("Markdown out."), which takes the mat's green as the visual answer to the headline; do not extend that exception.

**The Basswood Means Structure Rule.** Wood tone marks the IR and only what Papyrus recovered from a document. Never use it as general decoration or a second accent.

**The Inverse-On-Mat Rule.** On the mat, the primary button becomes a white card laid on it (board-raised fill, ink text and border), and ghost controls go transparent with sage borders.

## Typography

**Display Font:** Archivo variable (wght 100–900, wdth 62–125), with Helvetica Neue, Arial
**Body Font:** Archivo at normal width
**Label/Mono Font:** JetBrains Mono (wght 100–800), with ui-monospace, SF Mono, Menlo

**Character:** One grotesque does all the reading, pushed wide and heavy for presentation-board lettering and left at normal width for text. Mono appears only for what is literally code, data, or a measurement.

### Hierarchy
- **Display** (800, wdth 110–118, clamp(2.6rem, 5.5vw, 4.7rem), line-height 0.94, -0.035em): the hero headline only. Balanced wrapping.
- **Headline** (760, wdth 112, clamp(1.9rem, 3.8vw, 3rem), line-height 1.02, -0.03em): section headings, max 20ch. The closing title runs larger (clamp(2.1rem, 4.4vw, 3.4rem), max 16ch).
- **Title** (700–760, wdth 108–112, 1.08–1.3rem, -0.01em): pipeline stage names, job and FAQ headings, the drop-zone prompt.
- **Lede** (400, clamp(1.05rem, 1.5vw, 1.22rem), line-height 1.55, max 52ch, soft ink): the paragraph under each heading.
- **Body** (400, 17px, line-height 1.6): running copy; secondary paragraphs at 0.92–0.98rem in soft ink, max 60ch.
- **Label** (600–700, wdth 106–112, 0.8–0.9rem, sentence case): plate labels, pane heads, table headers, button text, job keys. Never uppercase, never tracked out.
- **Mono** (400, 0.72–0.82rem, line-height 1.65–1.75): code, Markdown output, hex dumps, file facts, floor tags, stage keys, byte counts (tabular numerals).

### Named Rules
**The Width-Axis Rule.** Hierarchy comes from weight and the wdth axis (expanded 108–125% for display and labels, 100% for text), not from a second display family.

**The No-Ligature Code Rule.** All `pre` and `code` disable ligatures and contextual alternates, so `--` in Markdown and HTML comments is shown as typed.

## Layout

A single centred shell (max 1280px, gutter clamp(1rem, 4vw, 4rem)) holds every band. Sections are separated by a 1px rule and padded by the band spacing.

Each section is a **sheet**: a two-column grid with a 9.5rem margin rail on the left holding a sticky plate label (sentence case, ink rule above it, top 92px), and the content beside it. The plate label never sits over the heading. Below 900px the rail is dropped and the plate is hidden.

The hero is a two-by-two grid: copy (1.1fr) beside the card-model plate (0.9fr), with the converter spanning the full width underneath and starting inside the first viewport. Below 980px it stacks copy, converter, then model. On short laptop screens (wider than 981px, at most 860px tall) the hero tightens its padding, type and plate height (300px) so the converter's primary action stays above the fold.

Content groups use ruled grids, not boxes: jobs and FAQ in two columns (one below 720px), comparison sheets side by side (stacked below 780px), code cards in two columns (one below 760px), the pipeline in five columns that become a ruled list with the object at left below 1060px. The converter's panes sit either side of a 30px basswood seam, stacking with the seam hidden below 860px.

The sticky nav is 64px tall with an ink rule beneath; optional links drop below 640px.

## Elevation & Depth

Depth is physical. Flat cards cast directional shadows from one upper-left light, and 3D objects are real CSS-3D slabs with lit top faces and darker edge faces. Every shadow is offset positive x and positive y; nothing glows and nothing is centred under its object.

### Shadow Vocabulary
- **Lift 1** (`2px 3px 6px -2px rgba(27, 28, 30, 0.22)`): buttons and floor tags, things resting just above the board.
- **Lift 2** (`6px 10px 22px -10px rgba(27, 28, 30, 0.32)`): code cards and the card-model plate.
- **Lift 3** (`12px 20px 40px -18px rgba(27, 28, 30, 0.36)`): the converter and the kept comparison sheet, the most raised surfaces.
- **Cast shadow** (blurred dark fill offset down-right under a 3D ground): sits under the card model and each pipeline object.

### Named Rules
**The One Light Rule.** All shadows fall down and to the right; any new shadow keeps the positive x/y offset and the ink-tinted colour.

**The Lifted Sheet Rule.** A surface that matters more is raised more (Lift 3 and a small up-left translate); a surface that lost something is sunk (board-sunk, soft rule, no shadow).

## Shapes

Cards are cut square: converter, code cards, comparison sheets and tags have no radius. Controls and small fills (buttons, tabs, drop zone, warnings, inline code) take a 3px radius; the mat plate takes 4px. Every cut edge is a 1.5px solid ink line; hairline dividers are 1px rules. Dashed borders mark an empty or waiting surface (drop zone, empty floors). The hero-note bullet is a 9px basswood square turned 45°, edged in ink.

## Components

### Buttons
- **Shape:** gently squared (3px), 1.5px border, Lift 1 shadow.
- **Primary:** mat fill, mat-ink text, mat-deep border; label weight 650, wdth 106, 0.9rem; padding 0.62rem 1rem.
- **Hover / Active:** the button lifts toward the light (translate -1px, -1px, a deeper shadow), then presses flat on active (no translate, no shadow). 120ms ease-out.
- **Ghost:** raised-board fill, ink text, ink border.
- **Small:** padding 0.36rem 0.65rem, 0.8rem.
- **On the mat:** primary becomes a white card on the mat; ghost goes transparent with sage border, chalk on hover.
- **Disabled:** 50% opacity, no lift.

### Tabs
- **Style:** transparent, soft ink, 1.5px transparent border, 3px radius, 0.78rem weight 600.
- **Selected:** ink border, ink text, board fill.

### Cards / Containers
- **Corner Style:** square.
- **Background:** raised board, with a bar beneath the head separated by a 1px rule.
- **Shadow Strategy:** Lift 2 (code cards) or Lift 3 (converter).
- **Border:** 1.5px ink.

### Inputs / Drop Zone
- **Style:** dashed 1.5px sage border inside the mat pane, 3px radius, centred prompt.
- **Drag over:** border turns solid chalk and the fill lightens with a faint chalk wash. 160ms ease-out.
- **Focus:** global 2px mat outline, 3px offset.

### Navigation
- Sticky board bar with an ink rule beneath. Wordmark in Archivo 820 at full width (125%) with a faint mono version mark. Links are weight 500 soft ink, ink and underlined on hover.

### Slab (signature)
One piece of card in one of two tones, card or wood, with three faces: lit top (board-raised or basswood), front edge (shade or bass-front), side edge turned from the light (shade-deep or bass-side), each outlined in ink. Every 3D object on the page is assembled from slabs, so light, line and thickness agree everywhere.

### Card Model (signature)
A slab stack on the mat plate, viewed from rotateX 56° / rotateZ -38°. Each floor's top face is drawn with what it holds (headings, tables, text lines, an empty dashed floor). On conversion the floors lift in whole card-thickness steps, overshoot once and settle (1150ms); floor tags (mono, square, ink-edged, wood tone for the IR floor) sit flat on the plate, pinned to each floor's front-right corner by a white leader with an ink pin, and fade in only after the floors settle. Tags always sit to the right of their pin (at least 14px out), aligned in one column. A tag may carry a secondary detail (the provenance floor reads "provenance · sha256"); that detail drops away when the plate is 380px wide or less, so the tag keeps its pin. Reduced motion shows the settled model.

### Converter Seam (signature)
The basswood strip between source and output is a minimap of the recovered structure: one ink tick per heading at its height in the document, scaled by heading depth, thicker basswood-ink ticks for tables. A basswood sweep runs down it while a file is being read.

### Pipeline Objects
Each stage is drawn as the object it handles (a sheet of bytes, a fanned stack, a thick basswood IR block, a printed sheet, cut chunks), with its key as a small mono plate annotation at the lower right; the IR stage's key and title take basswood. In the narrow list layout (below 1060px) only the object scales down (to 0.72); its key stays at full size (0.72rem) so it reads as a plate tag.

### Recovered Line
The headline Papyrus recovered from a file, shown above the output: mono at 0.76rem in basswood ink on a basswood wash, 1px translucent basswood-ink border (rgba(122, 85, 35, 0.35)), 3px radius. It is recovered structure, so it takes wood, never mat.

### Warning Note
Basswood-ink 1.5px border, basswood wash fill, 3px radius, ink text at 0.86rem.

## Do's and Don'ts

### Do:
- **Do** build every new 3D object from the slab primitive, at the same viewing angle (rotateX 56°, rotateZ -38°).
- **Do** edge every cut surface with a 1.5px ink line and offset every shadow down and to the right.
- **Do** colour recovered structure (headings, tables) in basswood ink wherever Papyrus output is shown.
- **Do** step motion in whole increments with at most one overshoot, and render the settled state under reduced motion.
- **Do** keep labels in sentence case, weight 600–700, and widen them with the wdth axis rather than letter-spacing.

### Don't:
- **Don't** use mat green on anything that isn't an action, active state, focus, or file-drop surface (the hero answer line is the only exception).
- **Don't** introduce a dark theme; the world is light only (`color-scheme: light`).
- **Don't** round cards; radius belongs to controls only (3px) and the mat plate (4px).
- **Don't** stack a label over a section heading; section labels live in the margin rail.
- **Don't** let floor tags ride inside the 3D scene; they sit flat on the plate, anchored to the floor corners, never left of their pin.
- **Don't** shrink a plate annotation along with its object; scale the object, keep the key legible.
- **Don't** centre or colour shadows, or add glows.
