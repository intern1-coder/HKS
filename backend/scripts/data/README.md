# Seed data

`sample_catalog.json` is **DUMMY (sample) data** (decision D38): made-up items modelled on what an Indian
stainless steel shop stocks, so development can start before the owner's item list arrives. Nothing in it is
Lakshmi Enterprises' real item, size, weight or price. Local and test only.

Edit `../build_dummy_catalog.py` and run `uv run python scripts/build_dummy_catalog.py`; do not hand-edit the JSON.

## Shape
- `is_sample`, `notice`: keep `true` and the word SAMPLE while the data is placeholder.
- `categories[]`: `slug`, `name`, `description`, `sort_order`, `is_published` (docs/DATABASE.md).
- `products[]`: `category` (a category slug), `slug`, `name`, `description`, `grade`, `finish`,
  `selling_unit` (`pcs`, `sheet`, `length`, `kg`, `sqft`, `rft`, `job`), `pricing_basis`
  (`per_unit`, `per_kg`), `default_rate_paise`, `specs` (free JSON; `sample: true`, `dummy: true` here),
  `is_published`, `variants[]`.
- `variants[]`: `label`, `size_mm`, `thickness_mm`, `length_option` (`12ft`, `20ft`, required
  for `length`), `sheet_width_mm`, `sheet_length_mm` (required for `sheet`),
  `default_rate_paise`, `approx_grams_per_unit`, `sort_order`.
- Money is integer **paise** (₹260.00 = 26000). Weight is integer **grams** (4.410 kg = 4410).
  A float in either is rejected.

## Weight formulas used by the dummy data
Density 7.93 g/cm3; sizes in mm. Round pipe kg/m = (OD - t) x t x 0.02491. Square or rectangular pipe
kg/m = 2 x (a + b - 2t) x t x 0.00793. Round bar kg/m = d x d x 0.006228. Square bar kg/m =
a x a x 0.00793. Flat bar kg/m = w x t x 0.00793. Angle kg/m = (a + b - t) x t x 0.00793. Channel kg/m =
(h + 2 x (b - t)) x t x 0.00793. Sheet kg = width m x length m x t x 7.93. Lengths: 12 ft = 3.6576 m,
20 ft = 6.096 m.

## Replacing it with the owner's list
1. Put the owner's list (Excel or paper) into the same shape as `catalog.json`, with
   `"is_sample": false`, real names, sizes and rates (or `null` rates if staff always type them).
2. Check it: `uv run python scripts/seed.py --catalog scripts/data/catalog.json --skip-db`.
3. Update `docs/PRODUCT_CATALOG.md` and point the seed default at the new file.
4. Remove `sample_catalog.json` and adjust `tests/unit/test_sample_catalog.py` to the real file.
