# Product catalog taxonomy

Starting taxonomy for seeding categories, based on what SS traders in India typically stock
plus what the owner described. **Owner and office must confirm** which ones Lakshmi
Enterprises actually sells, sizes and grades, before go-live data entry (step 7) [D24].

Columns: selling unit and pricing basis drive the quantity input in the quotation editor
(`BUSINESS_RULES.md` §1, `DATABASE.md`).

| # | Category | Sub-categories / examples | Typical attributes | Selling unit | Pricing basis |
|---|---|---|---|---|---|
| 1 | **SS Pipes** | Round, square, rectangular; decorative (ornamental) and industrial (seamless/ERW) | grade (202, 304, 316), OD (½" to 4"+), wall thickness / gauge, finish (mirror, satin/hairline, matt), length 12 ft / 20 ft | length | per kg |
| 2 | **SS Rods / Bars** | Round bright bars, square bars, hex bars | grade, diameter (mm), length | length | per kg |
| 3 | **SS Sheets & Plates** | Cold rolled sheets, hot rolled plates, chequered, perforated, coloured/PVD, designer/etched | grade, thickness (0.3 mm to 6 mm+), size (8×4 ft, 10×4 ft), finish (2B, No.4, BA, mirror 8K, hairline) | sheet | per kg or per sheet |
| 4 | **SS Coils & Strips** | Coils, slit strips | grade, thickness, width | kg | per kg |
| 5 | **SS Structural sections** | Angles, flats, channels, T-sections | grade, size, thickness, length | length | per kg |
| 6 | **SS Pipe fittings** | Elbows (90°/45°), tees, reducers, end caps, sockets, flanges, unions | grade, size, type | pcs | per unit |
| 7 | **Railing fittings & hardware** | Base plates/flanges, glass clamps, glass spigots, handrail brackets, connectors, end caps, cover plates, balls/finials, screws and anchors | grade, size, finish | pcs | per unit |
| 8 | **Railing pillars & balusters** | Ready pillars (round/square), designer balusters, staircase posts | height, pipe size, design, grade | pcs | per unit |
| 9 | **Glass railings** | Toughened glass panels, spigot systems, U-channel systems, handrail + glass sets | glass thickness (8/10/12 mm), height, system type | rft or pcs | per unit |
| 10 | **SS Gates & grills** | Main gates, sliding gates, compound gates, window grills, safety doors | design, size, grade | pcs or sqft | per unit |
| 11 | **HPL sheets** | Decorative HPL laminates (1 mm), compact HPL (6/8/12 mm), exterior cladding HPL, toilet cubicle panels, wall panels | thickness, size (8×4 ft etc.), shade/code, finish (gloss/matt/texture) | sheet | per unit |
| 12 | **SS Furniture** | Tables, chairs, benches, kitchen tables/racks, display racks | model, size | pcs | per unit |
| 13 | **Services** | Buffing/polishing, cutting, bending, fabrication | job type | job / rft / sqft | per unit |
| 14 | **Accessories & consumables** | Buffing wheels/compounds, welding rods, cutting discs, SS cleaner | type, size | pcs | per unit |

## Website use

Each category gets a page with a short explainer (what it is, grades, common uses in homes,
hotels, hospitals, industry), product cards, and a "Request a quotation" button. Copy is a
content task in milestone C5.

## Grades quick reference (for guide content)

- **202**: lower nickel, economical, indoor decorative use.
- **304**: most common, good corrosion resistance, kitchens, railings, food use.
- **316**: added molybdenum, coastal/chemical/marine environments.
- **430**: ferritic, magnetic, budget sheets and appliances.

## Seed file: SAMPLE placeholder catalog (P0)

> **Placeholder data.** The owner has not sent the item list yet (D38). Until then the seed uses
> `backend/scripts/data/sample_catalog.json`, a **SAMPLE** catalog built from what Indian
> stainless steel traders commonly stock (public supplier listings checked 2026-12-08). Its
> names, sizes, weights and rates are examples, not Lakshmi Enterprises' items or prices.
> Every product carries `specs.sample = true` and the file has `"is_sample": true`.

What it holds: the 14 categories above, 50 products and 119 sizes, for example SS 304 and 202
round pipes (¾" to 2", 0.9 to 1.5 mm, 12 ft and 20 ft), square and rectangular pipes, 316 and
seamless Sch 10 pipes, bright bars (6 to 20 mm), sheets 8 × 4 ft (0.5 to 3 mm; 2B, hairline,
mirror, PVD gold, chequered), coils, angles and flats, elbows, tees, end caps and reducers,
base covers, glass clamps and spigots, handrail brackets, modular bends, pillars, toughened
glass, gates and grills (per sqft), HPL laminates, compact and exterior HPL, SS furniture,
buffing, cutting and bending, and consumables.

Sample weights are estimates for the "Estimate" line until the bill's actual kg.gm (density
7.93 g/cm³): round pipe kg/m = (OD − t) × t × 0.02491; square/rectangular pipe kg/m =
2 × (a + b − 2t) × t × 0.00793; round bar kg/m = d² × 0.006228; sheet kg = width m × length m ×
t mm × 7.93. Sample rates are rough market levels (for example ₹260/kg for 304 pipe).

`backend/scripts/seed.py` validates the file (P0) and inserts it from A3. `tests/unit/test_sample_catalog.py`
checks the rules (integer paise and grams, allowed units, 12 ft/20 ft lengths on pipes, sheet
sizes, every product flagged as sample).

**Replacing it with the owner's list:** edit the taxonomy table above first, then write
`backend/scripts/data/catalog.json` in the same shape with `"is_sample": false` (steps in
`backend/scripts/data/README.md`), run `uv run python scripts/seed.py --catalog scripts/data/catalog.json --skip-db`,
and delete the sample file once nothing points to it.
