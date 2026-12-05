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
  ink-faint: "#646669"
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
  frame-title:
    fontFamily: "Archivo, Helvetica Neue, Arial, sans-serif"
    fontSize: "clamp(1.7rem, 3vw, 2.4rem)"
    fontWeight: 850
    lineHeight: 1.08
    fontVariation: "'wdth' 112"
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
  band: "clamp(3rem, 6.5vw, 5.5rem)"
  section-head: "clamp(2.25rem, 4vw, 3.25rem)"
  seam: "30px"
  frame-pad: "clamp(1.4rem, 3vw, 2.4rem)"
  dot-screen: "7px"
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
  button-large:
    rounded: "{rounded.sm}"
    padding: "0.85rem 1.35rem"
  frame:
    backgroundColor: "{colors.board-raised}"
    textColor: "{colors.ink}"
    rounded: "{rounded.none}"
    padding: "{spacing.frame-pad}"
  section-ground-sunk:
    backgroundColor: "{colors.board-sunk}"
  well:
    backgroundColor: "{colors.board-sunk}"
    textColor: "{colors.ink}"
    typography: "{typography.mono}"
    rounded: "{rounded.sm}"
    padding: "0.7rem 0.95rem"
  command-tab-selected:
    backgroundColor: "{colors.board-sunk}"
    textColor: "{colors.ink}"
    rounded: "{rounded.none}"
    padding: "0.85rem 0.9rem"
  rail-label:
    backgroundColor: "{colors.mat}"
    textColor: "{colors.mat-ink}"
    typography: "{typography.mono}"
    padding: "0.35rem 0.5rem 0.35rem 0.7rem"
  rail-label-wood:
    backgroundColor: "{colors.mat}"
    textColor: "{colors.bass}"
    typography: "{typography.mono}"
  site-footer:
    backgroundColor: "{colors.board-sunk}"
    textColor: "{colors.ink-soft}"
---

# Design System: Papyrus

## Overview

**Creative North Star: "The Card Model Studio"**

The page is a model-maker's bench under daylight. Everything is cut from the same white mount board, edged with a hard ink line, and lit by one raking light from the upper left, so every shadow falls down and to the right. A file is a solid white-card model; Papyrus lifts it into labelled floors you can count. The look is physical and exact, closer to an architecture school pin-up than to a developer tool: light only, no dark mode, no code-window hero.

Three materials carry all meaning. White board is the ground and every card. Basswood is the Document IR, the one part everything meets at, and by extension the structure Papyrus recovered in its output. The green cutting mat is where files are dropped, and the only colour an action or an active state takes. Depth is built, not painted: 3D objects are assembled from one slab primitive with a lit top face, a front edge and a shaded side edge, and flat cards show their cut edge and a soft lift under the same light.

Density is calm and editorial: wide bands between sections, a margin rail of plate labels, ruled lists instead of boxed cards. Sections alternate between plain board and board pressed down under a fine dot screen, and each one is a flat raised sheet with registration marks at its corners. Motion steps rather than glides.

**Key Characteristics:**
- White mount board ground; every card edged in a 1.5px ink line, every section sheet in a hairline rule.
- One light, upper left; every shadow offsets down and to the right, soft and stacked, never a hard stepped offset.
- Basswood means structure (the IR and anything recovered from it).
- Cutting-mat green means action or active state, file-drop surfaces, and the answer line of a page hero.
- Archivo on its width axis: expanded and heavy for display, normal width for text.
- Square-cut cards; small 3px radii only on controls, 4px on the mat plate.

## Colors

A warm off-white board with near-black ink, one natural wood, and one deep green mat.

### Primary
- **Cutting-Mat Green** (mat): every primary button, the focus ring, the text caret, the file-drop pane, the card-model and exploded-model plates, the selected command and hosting-table column, and the answer line of every page hero. Drawn as a surface with a two-scale grid of its own light lines (mat-line every 120px, mat-line-soft every 24px).
- **Mat Shadow Green** (mat-deep): the border of mat-coloured objects (primary button, model plates).
- **Mat Chalk** (mat-ink): text and strong lines on the mat; the drop zone's solid border when a file is over it; the dashed leaders of the exploded model.
- **Mat Sage** (mat-faint): secondary text, pane heads, rail notes, hex dump and the dashed drop-zone border on the mat.

### Secondary
- **Basswood** (bass): the Document IR. The IR floor of every exploded model and its rail label, the seam between converter panes, wood-tone floor tags, text selection, and the hero-note bullet offcuts.
- **Basswood Edge / Side** (bass-front, bass-side): the front and side faces of a wood slab, stepped darker away from the light.
- **Basswood Ink** (bass-ink): recovered structure in text. Headings and tables in the Markdown output, string literals in code cards, the first column of ledgers, warning borders and strike-throughs in the "lost" comparison.
- **Basswood Wash** (bass-wash): the fill of warning notes and the recovered-line strip.

### Neutral
- **Mount Board** (board): page background, the plain section ground, sticky nav (at 94% under a light blur), selected tab fill.
- **Raised Board** (board-raised): every card's top face and every section frame: converter, code cards, the kept comparison sheet, tags, ghost buttons, output pane, product tiles, the products menu.
- **Sunk Board** (board-sunk): recessed surfaces: the alternate section ground (under the dot screen), wells (install command, terminal body, selected command tab), the footer, the "lost" comparison sheet and inline code.
- **Board Shade / Deep Shade** (shade, shade-deep): the front and side edges of white slabs; shade-deep is also the 1px cut edge under every flat card; scrollbar thumb.
- **Ink** (ink): text, every cut-edge line, the wordmark.
- **Soft Ink** (ink-soft): ledes, secondary copy, pane heads, nav and footer links at rest.
- **Faint Ink** (ink-faint): version marks, code comments, frontmatter, de-emphasised mono notes, frame registration marks.
- **Rule / Soft Rule** (rule, rule-soft): hairline dividers between rows, sections and panes; the border of every section frame.

### Named Rules
**The One Action Colour Rule.** Mat green is reserved for actions, active and focus states, and file-drop surfaces. The single non-interactive use is the answer line of a page hero: the second line of the h1, set in mat green as the visual answer to the claim. It appears on every page hero (home, Core, Cloud, Dev, Tools, Pricing) and nowhere else; it is still the only non-action use of mat green, so do not extend it to section headings, tiles or body copy.

**The Basswood Means Structure Rule.** Wood tone marks the IR and only what Papyrus recovered from a document. Never use it as general decoration or a second accent.

**The Inverse-On-Mat Rule.** On the mat, the primary button becomes a white card laid on it (board-raised fill, ink text and border), and ghost controls go transparent with sage borders.

## Typography

**Display Font:** Archivo variable (wght 100–900, wdth 62–125), with Helvetica Neue, Arial
**Body Font:** Archivo at normal width
**Label/Mono Font:** JetBrains Mono (wght 100–800), with ui-monospace, SF Mono, Menlo

**Character:** One grotesque does all the reading, pushed wide and heavy for presentation-board lettering and left at normal width for text. Mono appears only for what is literally code, data, or a measurement.

### Hierarchy
- **Display** (800, wdth 110–118, clamp(2.6rem, 5.5vw, 4.7rem), line-height 0.94, -0.035em): the home hero headline. Product and pricing heroes run it at clamp(2.3–2.6rem, 5vw, 4.4rem), wdth 116. Balanced wrapping; the second line is the mat-green answer line.
- **Headline** (760, wdth 112, clamp(1.9rem, 3.8vw, 3rem), line-height 1.02, -0.03em): section headings on the home sheets, max 20ch. The closing title runs larger (clamp(2.1rem, 4.4vw, 3.4rem), max 16ch).
- **Frame Title** (850, wdth 112, clamp(1.7rem, 3vw, 2.4rem), line-height 1.08): the heading inside a section frame on product and pricing pages, head block max 44rem.
- **Title** (700–850, wdth 108–114, 1.02–1.3rem, -0.01em): FAQ headings, product tile and plan names, menu column heads, the drop-zone prompt.
- **Lede** (400, clamp(1.05rem, 1.5vw, 1.22rem), line-height 1.55, max 52ch, soft ink): the paragraph under each heading.
- **Body** (400, 17px, line-height 1.6): running copy; secondary paragraphs at 0.86–0.98rem in soft ink, max 60ch.
- **Label** (600–700, wdth 106–112, 0.8–0.95rem, sentence case): plate labels, pane heads, table headers, button text, footer column headings. Never uppercase, never tracked out.
- **Mono** (400–600, 0.72–0.86rem, line-height 1.6–1.75): code, Markdown output, hex dumps, file facts, floor tags, rail labels, surface shortcuts, byte counts (tabular numerals).

### Named Rules
**The Width-Axis Rule.** Hierarchy comes from weight and the wdth axis (expanded 108–125% for display and labels, 100% for text), not from a second display family.

**The No-Ligature Code Rule.** All `pre` and `code` disable ligatures and contextual alternates, so `--` in Markdown and HTML comments is shown as typed.

**The Archivo Headings Rule.** Footer column headings and menu heads are Archivo labels (weight 700–800, wdth 110–112), not mono. Mono is for code and data only, never for navigation structure.

## Layout

A single centred shell (max 1280px, gutter clamp(1rem, 4vw, 4rem)) holds every band. Sections are separated by a 1px rule and padded by the band spacing (`--band`, clamp(3rem, 6.5vw, 5.5rem)). Because every section also changes ground, the band stays a step tighter than a single-ground page would need. The rhythm is two intervals: heading to content is the section-head step, section to section is twice the band. The three product tiles and the pricing plans belong to the hero above them, so they sit without a rule, a short step under it, and get a full band before the next ground. A closing section's own band is the footer's room: the footer adds no margin after one.

Each section is a **sheet**: a two-column grid with a 9.5rem margin rail on the left holding a sticky plate label (sentence case, ink rule above it, top 92px), and the content beside it. The plate label never sits over the heading. Below 900px the rail is dropped and the plate is hidden.

On product and pricing pages each sheet's content is a **frame** (see Components), and the sections themselves alternate grounds: odd sections are board-sunk under a dot screen (1px ink dots at 13% on a 7px grid) with a hairline rule inset at top and bottom; even sections stay plain board. The plate label on a sunk ground takes the sunk fill so the dots stop behind it.

The home hero is a two-by-two grid: copy (1.1fr) beside the card-model plate (0.9fr), with the converter spanning the full width underneath and starting inside the first viewport. Below 980px it stacks copy, converter, then model. On short laptop screens (wider than 981px, at most 860px tall) the hero tightens so the converter's primary action stays above the fold. A row of three product tiles follows the hero.

A **product hero** is two columns: the claim, lede and one action in a column of at most 33rem, and the exploded model beside it. It stacks below 960px.

Content groups use ruled grids, not boxes: FAQ and pricing questions in two columns (one below 720–960px), comparison sheets side by side, code cards in two columns, the command panel as a ruled list of ways in (0.9fr) beside the terminal card (1.4fr), stacked below 960px. The hosting table collapses into labelled rows below 600px.

The sticky nav is 64px tall with an ink rule beneath. It always carries the wordmark, the Products menu, Pricing and the "Convert a file" action, including on phones; Docs, Benchmark and the GitHub label drop below 640px, and Tools and the account link below 560px. The account link is a plain link to /dashboard between GitHub and the action: the nav is static and always renders "Sign in"; after hydration it swaps to "Dashboard" when the `pd_hint` cookie is present (a plain hint set at sign-in and cleared at sign-out; it grants nothing, and /dashboard decides on the server). On phones the Products menu's Papyrus Dev column carries the same link, "Sign in or request access" or "Dashboard".

The footer is six columns (brand at 1.3fr, then Products, Developers, Resources, Legal, Tools). From 961 to 1180px the brand takes its own row above the five link columns; below 960px it becomes two columns with the brand on its own row.

## Elevation & Depth

Depth is physical, from one upper-left light. 3D objects are real CSS-3D slabs with lit top faces and darker edge faces. Flat cards show the board's thickness as a 1px shade-deep cut edge down and to the right, then a soft two-layer lift shadow beneath it. Raised things show a longer shadow, pressed things sink to one edge, and wells are cut into the board and catch the light on their lower-right lip. Every shadow is offset positive x and positive y; nothing glows and nothing is centred under its object.

### Shadow Vocabulary
- **Edge** (`--edge`, `1px 1px 0 var(--shade-deep)`): the board's cut thickness. The first layer of every depth token; never used alone as a decorative offset.
- **Depth Card** (`--depth-card`, edge plus `2px 3px 6px -2px rgba(27,28,30,0.2), 8px 14px 26px -14px rgba(27,28,30,0.3)`): cards at rest: converter, code cards, comparison sheets, product tiles, the hosting table, ghost buttons.
- **Depth Raise** (`--depth-raise`, edge plus `4px 7px 12px -5px rgba(27,28,30,0.24), 14px 24px 40px -18px rgba(27,28,30,0.38)`): a card under the pointer, the terminal card, pricing plans, the products menu.
- **Depth Press** (`--depth-press`, edge plus `1px 2px 3px -1px rgba(27,28,30,0.22)`): a card being pressed, sunk to its edge.
- **Well** (`--well`, inset `2px 2px 4px rgba(27,28,30,0.13)`, inset `1px 1px 0 rgba(27,28,30,0.1)`, inset `-1px -1px 0 rgba(255,255,255,0.75)`): surfaces cut into the board: the install command, the terminal body, the selected command tab, a ghost button on press, the GitHub star count, the menu's surfaces column.
- **Lift 1–3** (`--lift-1/2/3`): the earlier single-layer lifts, still used by the mat plates (Lift 2 on the card-model plate, Lift 3 on the exploded-model plate) and some older home cards. New cards use the depth tokens.
- **Cast shadow** (blurred dark fill offset down-right under a 3D ground): sits under the card model and the exploded model.

### Named Rules
**The One Light Rule.** All shadows fall down and to the right; any new shadow keeps the positive x/y offset and the ink-tinted colour.

**The Lifted Sheet Rule.** A surface that matters more is raised more (Depth Raise); a surface that lost something, or is cut in to hold input, is sunk (board-sunk and the well).

**The Raised Few Rule.** Inside a section frame only actions, terminal cards and tables are raised. Lists, ruled grids, copy and the frame itself stay flat on the sheet.

**The Lift-And-Press Rule.** Buttons and clickable tiles lift toward the light on hover (translate -1px to -2px on both axes, a deeper shadow) and press flat into the board on active (translate +1px, the shadow collapses to an edge or an inset). 140–160ms on cubic-bezier(0.2, 0.9, 0.3, 1).

**The Soft Stack Rule.** Shadows are soft and stacked: the 1px edge plus blurred layers. The stepped zero-blur offset shadow (a hard block of ink or shade copied down-right, one or several times) is retired; do not use it.

## Shapes

Cards are cut square: converter, code cards, comparison sheets and tags have no radius. Controls and small fills (buttons, tabs, drop zone, wells, warnings, inline code) take a 3px radius; the mat plates take 4px. Every card's cut edge is a 1.5px solid ink line; section frames and hairline dividers are 1px rules. Dashed borders mark an empty or waiting surface (drop zone, empty floors) and the leaders of the exploded model. The hero-note bullet is a 9px basswood square turned 45°, edged in ink. Section frames carry crosshair registration marks (17px, 1px ink-faint strokes) centred on each corner, as on a cutting mat.

## Components

### Buttons
- **Shape:** gently squared (3px), 1.5px border.
- **Primary:** mat fill, mat-ink text, mat-deep border; label weight 650, wdth 106, 0.9rem; padding 0.62rem 1rem; two soft stacked down-right shadows (`2px 3px 6px -2px` at 0.3 and `6px 10px 18px -10px` at 0.34).
- **Hover / Active:** lifts toward the light (translate -1px, -1px, both layers lengthen), then presses into the board on active (translate 1px, 1px, a small inset shadow). 140ms cubic-bezier(0.2, 0.9, 0.3, 1).
- **Ghost:** raised-board fill, ink text, ink border, Depth Card; Depth Raise on hover; the well on active.
- **Small:** padding 0.36rem 0.65rem, 0.8rem (0.78rem in the phone nav).
- **Large:** padding 0.85rem 1.35rem, 1rem.
- **On the mat:** primary becomes a white card on the mat; ghost goes transparent with sage border, chalk on hover.
- **Disabled:** 50% opacity, no lift.

### Tabs
- **Style:** transparent, soft ink, 1.5px transparent border, 3px radius, 0.78rem weight 600.
- **Selected:** ink border, ink text, board fill.

### Cards / Containers
- **Corner Style:** square.
- **Background:** raised board, with a bar beneath the head separated by a rule.
- **Shadow Strategy:** Depth Card at rest, Depth Raise for the terminal card and plans; clickable cards lift and press (Lift-And-Press).
- **Border:** 1.5px ink.

### Section Frame (signature)
A section cut from one sheet of board: a flat raised-board panel with a 1px rule border, padding clamp(1.4rem, 3vw, 2.4rem), no shadow, and crosshair registration marks at all four corners. Its heading block (frame title and lede) sits at the top; its label stays in the margin rail beside it, never above the heading. Frames sit on the alternating section grounds.

### Wells / Install Command
Mono command text on board-sunk with a 1px rule border, 3px radius and the well shadow, ligatures off; the Copy button sits beside it.

### Inputs / Drop Zone
- **Style:** dashed 1.5px sage border inside the mat pane, 3px radius, centred prompt.
- **Drag over:** border turns solid chalk and the fill lightens with a faint chalk wash. 160ms ease-out.
- **Focus:** global 2px mat outline, 3px offset.

### Navigation
- One sticky bar on every page: board at 94% under a light blur, ink rule beneath. Wordmark in Archivo 820 at full width (125%). Links are weight 500 soft ink, ink and underlined on hover; the current page is ink and underlined.
- **Products menu:** a disclosure ("Products" with a chevron that turns over when open) opening a raised-board panel edged in ink with Depth Raise, in four columns: Core, Cloud and Dev (each a heavy Archivo head, a one-line description and its links) and Surfaces in a sunk well column. It enters in 180ms from up-left. Below 960px it becomes a fixed two-column sheet under the nav; below 560px, one column.
- **Action:** "Convert a file" as a small primary button at the right end, always present, including on phones. The GitHub link shows a mono star count in a small well when there are stars.

### Footer
One footer on every page: a sunk-board band with a 1.5px ink rule above and a soft inset shadow at its top edge. The brand (wordmark and one line), then five link columns, Products, Developers, Resources, Legal and Tools, each headed in Archivo (700, wdth 110, 0.95rem, ink) with soft-ink links that go ink and underlined on hover. A base row below a hairline rule carries the fine print.

### Product Hero (signature)
The opening of a product page: the claim as a display h1 whose second line is the mat-green answer line, a plain lede, then the product's one action (an install well with Copy, a drop zone, or a first API call with its request button). A row of surface shortcuts sits under the action: mono links in soft ink above a hairline rule, mat green on hover, jumping to the command panel. The exploded model fills the right column.

### Exploded Model (signature)
The product pulled apart on the mat plate (4px radius, mat-deep border, the mat grid, Lift 3). Four floors, each a Slab, stand apart along z at the shared viewing angle (rotateX 56°, rotateZ -38°): card floors are 6px thick, the Document IR floor is a 14px wood slab. Each floor's top face shows what it holds (a dot field of bytes, text lines, Markdown with a heading and table, JSON braces, wood grooves, a key, a dashed drop outline). Rail labels sit right-aligned in a 12rem column on the mat (mono 0.8rem 600 in chalk, basswood for the IR floor, a sage note beneath), each pinned to its floor's corner by a dashed chalk leader ending in an ink pin. Labels show only once pinned. Hovering or focusing a label lifts its floor by 26px and turns its leader solid.
- **Entrance:** the floors start half-apart and step out one card thickness at a time with one overshoot (1000ms: 0.55, 0.72, 0.88, overshoot 1.12, settle 1). Every frame shows them apart.
- **Narrow plate** (container 520px or less): the model drops lower, leaders hide and the rail becomes a stacked list under the model.
- **Reduced motion:** static, floors already apart.

### Command Panel
The ways in on the left as a ruled list of tabs (name in Archivo 750, a one-line description); the selected tab sinks into a well and its name turns mat green. The terminal card on the right is raised (1.5px ink, Depth Raise) with a mono bar ruled in ink and a sunk well holding the code (min 19rem tall).

### Hosting Table
Core, Cloud and Dev compared in one raised table card (1.5px ink, Depth Card). Headers in Archivo 800 wdth 110 above an ink rule; row heads in soft ink. The current product's column header is mat green with a 3px mat underline. Below 600px each row becomes a block of labelled lines, the current product's label in mat green.

### Slab (signature)
One piece of card in one of two tones, card or wood, with three faces: lit top (board-raised or basswood), front edge (shade or bass-front), side edge turned from the light (shade-deep or bass-side), each outlined in ink. Every 3D object on the page is assembled from slabs, so light, line and thickness agree everywhere.

### Card Model (signature)
A slab stack on the mat plate, viewed from rotateX 56° / rotateZ -38°. Each floor's top face is drawn with what it holds (headings, tables, text lines, an empty dashed floor). On conversion the floors lift in whole card-thickness steps, overshoot once and settle (1150ms); floor tags (mono, square, ink-edged, wood tone for the IR floor) sit flat on the plate, pinned to each floor's front-right corner by a white leader with an ink pin, and fade in only after the floors settle. Tags always sit to the right of their pin (at least 14px out), aligned in one column. A tag may carry a secondary detail (the provenance floor reads "provenance · sha256"); that detail drops away when the plate is 380px wide or less, so the tag keeps its pin. Reduced motion shows the settled model.

### Converter Seam (signature)
The basswood strip between source and output is a minimap of the recovered structure: one ink tick per heading at its height in the document, scaled by heading depth, thicker basswood-ink ticks for tables. A basswood sweep runs down it while a file is being read.

### Format Page
One per format at /convert/<format>: the converter preset to that format (its name in the drop prompt, a sample first, any file still accepted), then an example (input beside the Markdown Papyrus writes), then "Keeps and limits" in a section frame. Limits are always two lines: "On this site" (the hosted file size, and the page cap for PDFs, from `web/lib/limits.ts`) and a ledger headed "Papyrus Core limits", the engine's own on your machine. /formats shows the same pair as two columns of the support matrix. The 50 MB local ceiling is never shown as the site's.

### Dashboard
/dashboard is plain frames on the board, no 3D: a header with a ghost "Sign out" button, then frames for Usage (a flat 0.9rem meter in a well with an ink-soft fill, "N of M pages used this month" as the frame title and the reset date in the lede), Keys (the create-key form, then a table of name, key prefix, created, last used and Revoke; a new key is shown once), Recent calls (the last 20), Need more / Request access, and Account (delete). Forms use the standard input and primary button; "Creating keys needs an invite" and "No verified email" use the Warning Note.

### Sign-in Page
/signin is a pricing-style head (display h1, mat answer line, lede) over one band: a single "Continue with GitHub" large primary button, a fine-print line linking Terms and Privacy, and a Warning Note when sign-in did not finish or is not configured here (then no button). It states that Papyrus Dev is a private beta and that signing in requests access; it shows no API address.

### Recovered Line
The headline Papyrus recovered from a file, shown above the output: mono at 0.76rem in basswood ink on a basswood wash, 1px translucent basswood-ink border (rgba(122, 85, 35, 0.35)), 3px radius. It is recovered structure, so it takes wood, never mat.

### Warning Note
Basswood-ink 1.5px border, basswood wash fill, 3px radius, ink text at 0.86rem.

## Do's and Don'ts

### Do:
- **Do** build every new 3D object from the slab primitive, at the same viewing angle (rotateX 56°, rotateZ -38°).
- **Do** edge every card with a 1.5px ink line and every section frame with a 1px rule, and offset every shadow down and to the right.
- **Do** give new cards their depth from the depth tokens (edge, depth-card, depth-raise, depth-press, well), never from hand-written shadows.
- **Do** make buttons and clickable tiles lift on hover and press flat on active.
- **Do** raise only actions, terminal cards and tables inside a section frame; leave everything else flat on the sheet.
- **Do** alternate section grounds between plain board and board-sunk under the dot screen, with each section's content in a flat frame with corner registration marks.
- **Do** open every product page with the product hero and the exploded model: claim and one action on the left, four floors on the mat, the IR floor in wood.
- **Do** colour recovered structure (headings, tables) in basswood ink wherever Papyrus output is shown.
- **Do** step motion in whole increments with at most one overshoot, and render the settled state under reduced motion.
- **Do** keep labels in sentence case, weight 600–700, and widen them with the wdth axis rather than letter-spacing.
- **Do** keep the one nav (with the Products menu and "Convert a file") and the one five-column footer on every page.

- **Do** lead every important label with an icon: rail plates, card and plan titles, question and comparison headings, table row heads, ways in, and buttons. Icons come from Lucide only, at stroke 2 and 1.1em, in the text's own colour (soft ink on question and row heads), sitting on the label's first line. A trailing arrow marks a tile's link. The nav links and every Products-menu head and link carry the same marks; below 960px the nav bar drops its link marks for room. Display headings (h1, h2) and footer links carry no icon.

### Don't:
- **Don't** use mat green on anything that isn't an action, active state, focus, or file-drop surface; the answer line of a page hero is the only exception.
- **Don't** introduce a dark theme; the world is light only (`color-scheme: light`).
- **Don't** round cards; radius belongs to controls only (3px) and the mat plates (4px).
- **Don't** stack a label over a section heading; section labels live in the margin rail.
- **Don't** let floor tags or rail labels ride inside the 3D scene; they sit flat on the plate, pinned to the floor corners, never left of their pin.
- **Don't** shrink a plate annotation along with its object; scale the object, keep the key legible.
- **Don't** centre or colour shadows, or add glows.
- **Don't** use stepped zero-blur offset shadows; they are retired.
- **Don't** set footer or menu headings in mono.
- **Don't** draw icons with Unicode glyphs or emoji, mix icon sets, or tint an icon mat green unless the label it leads is an action.
