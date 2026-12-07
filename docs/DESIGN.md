# Design workflow (Google Stitch + Figma)

Stitch is for fast exploration; Figma is the single source of truth for what gets built.

## 1. Flow per screen

1. **Brief**: copy the screen's row from `UI_UX.md` (purpose, content, phase) into
   the Stitch prompt. Include: mobile 390 px, Indian rupee formatting, real product names
   (e.g. "SS 304 round pipe 1.5 in x 1.2 mm"), the brand tokens below.
2. **Explore in Stitch**: generate 2-3 variants, pick one. Do not polish here.
3. **Move to Figma**: export/paste the chosen Stitch design into the Figma file. Rebuild with
   the shared components and variables (auto layout, tokens) so it is buildable.
4. **Prototype**: link the flow (e.g. New quotation → Add item → Review → Confirm → PDF).
   Show it to the owner/sales staff on a phone; collect changes.
5. **Approve**: mark the frame "Ready for dev" in Figma. Add the frame link to the branch report.
6. **Build**: Claude Code can read the frame through the Figma MCP (`get_design_context`) and
   map it to `frontend/shared` components. Use tokens, never hard-coded colours.

## 2. Figma file structure

```
Lakshmi Enterprises (Figma)
├── 00 Cover + changelog
├── 01 Foundations     colours, type, spacing, radius, icons (as Variables)
├── 02 Components      buttons, inputs, QuantityInput, StatusBadge, cards, sheets, tab bar
├── 10 Staff app       screens S1-S20, mobile + desktop
├── 11 Staff flows     prototypes
├── 20 Website         pages, mobile + desktop
├── 30 Print           quotation PDF, loading slip (A4)
└── 99 Archive / explorations
```

Frame names match screen IDs (`S7 Quotation editor`, `W1 Home`) so code, docs and design line up.

## 3. Starting brand direction (to confirm in Figma)

- **Base**: steel greys and near-black, white surfaces (industrial, trustworthy).
- **Accent**: warm saffron/marigold for primary actions; deep maroon for headings/accents on the
  website (Marwadi warmth). Staff app stays mostly neutral for readability.
- **Type**: a clean sans for UI (e.g. Inter), a characterful serif or Devanagari-inspired
  display face for website headings only.
- **Motifs (website only)**: thin bandhani dot or leheriya wave pattern as dividers/backgrounds,
  used sparingly.
- **Status colours**: draft grey, confirmed blue, approved green, delivered teal, cancelled red,
  expiring amber.

Export Figma Variables to `frontend/shared/tokens.json` (Tokens Studio or a small script) and
generate the Tailwind preset from it, so design changes flow into code in one place.

## 4. Assets

- Product photos: shoot in the shop on a plain background, landscape, good light. Name files
  `category-product-variant-01.jpg`.
- Logo: owner to supply or design in Figma [D25].
- Store reference exports in `design/` only when code needs them (e.g. PDF sample).
