"""Build `scripts/data/sample_catalog.json`: a DUMMY catalog of a realistic stainless steel shop.

Everything it writes is made-up example data (names, sizes, weights, rates): it is NOT Lakshmi
Enterprises' item list or price list and must be replaced by the owner's list (decision D38). The
file is committed; this script only exists so the long size tables stay correct and repeatable.

Usage (from backend/): uv run python scripts/build_dummy_catalog.py

Weights are estimates from the formulas in `scripts/data/README.md` (density 7.93 g/cm3):
round pipe kg/m = (OD - t) x t x 0.02491; square or rectangular pipe kg/m = 2 x (a + b - 2t) x t x
0.00793; round bar kg/m = d x d x 0.006228; square bar kg/m = a x a x 0.00793; flat bar kg/m =
w x t x 0.00793; angle kg/m = (a + b - t) x t x 0.00793; sheet kg = width m x length m x t mm x 7.93.
Money is integer paise (100 paise = Rs 1), weight integer grams.
"""

import json
from pathlib import Path
from typing import Any

OUT = Path(__file__).resolve().parent / "data" / "sample_catalog.json"
FT = {"12ft": 3.6576, "20ft": 6.096}  # metres
NOTICE = (
    "DUMMY DATA (SAMPLE CATALOG). Made-up example items for a stainless steel shop: the names, sizes, "
    "weights and rates are NOT Lakshmi Enterprises' own item list or prices (decision D38). Replace "
    "this file when the owner sends the real list; see backend/scripts/data/README.md."
)

# Rs per kg, rough market levels used only as dummy numbers.
KG_RATE = {"202": 190, "304": 252, "316": 420, "430": 125}
INCH = {
    12.7: '1/2"',
    15.9: '5/8"',
    19.05: '3/4"',
    22.2: '7/8"',
    25.4: '1"',
    31.75: '1 1/4"',
    38.1: '1 1/2"',
    50.8: '2"',
    63.5: '2 1/2"',
    76.2: '3"',
    101.6: '4"',
}


def paise(rupees: float) -> int:
    return round(rupees * 100)


def num(x: float) -> str:
    return f"{x:g}"


def variant(label: str, order: int, **kw: Any) -> dict[str, Any]:
    base: dict[str, Any] = {
        "label": label,
        "size_mm": None,
        "thickness_mm": None,
        "length_option": None,
        "sheet_width_mm": None,
        "sheet_length_mm": None,
        "default_rate_paise": None,
        "approx_grams_per_unit": None,
        "sort_order": order,
    }
    base.update(kw)
    return base


def product(
    category: str,
    slug: str,
    name: str,
    description: str,
    unit: str,
    basis: str,
    variants: list[dict[str, Any]],
    *,
    grade: str | None = None,
    finish: str | None = None,
    rate: int | None = None,
) -> dict[str, Any]:
    return {
        "category": category,
        "slug": slug,
        "name": name,
        "description": description,
        "grade": grade,
        "finish": finish,
        "selling_unit": unit,
        "pricing_basis": basis,
        "default_rate_paise": rate,
        "specs": {"sample": True, "dummy": True},
        "is_published": True,
        "variants": variants,
    }


def grams(kg_per_m: float, length: str) -> int:
    return round(kg_per_m * FT[length] * 1000)


# ---- pipes and bars (sold by length, priced per kg) --------------------------------------------
ROUND_T = {  # wall thickness options by outside diameter
    12.7: [0.7, 0.9, 1.2],
    15.9: [0.7, 0.9, 1.2],
    19.05: [0.9, 1.2, 1.5],
    22.2: [0.9, 1.2, 1.5],
    25.4: [0.9, 1.2, 1.5, 2.0],
    31.75: [1.0, 1.2, 1.5, 2.0],
    38.1: [1.2, 1.5, 2.0],
    50.8: [1.2, 1.5, 2.0, 2.5],
    63.5: [1.5, 2.0, 2.5],
    76.2: [1.5, 2.0, 2.5, 3.0],
    101.6: [2.0, 2.5, 3.0],
}


def round_pipe(slug: str, name: str, grade: str, finish: str) -> dict[str, Any]:
    vs: list[dict[str, Any]] = []
    for od, ts in ROUND_T.items():
        for t in ts:
            for length in ("12ft", "20ft"):
                kg_m = (od - t) * t * 0.02491
                label = f"{INCH[od]} OD x {num(t)} mm x {length[:-2]} ft"
                vs.append(
                    variant(
                        label,
                        len(vs) + 1,
                        size_mm=od,
                        thickness_mm=t,
                        length_option=length,
                        approx_grams_per_unit=grams(kg_m, length),
                    )
                )
    return product(
        "ss-pipes",
        slug,
        name,
        "Decorative round pipe for railings, grills, gates and furniture.",
        "length",
        "per_kg",
        vs,
        grade=grade,
        finish=finish,
        rate=paise(KG_RATE[grade] + (8 if finish == "Mirror" else 0)),
    )


def box_pipe(
    slug: str, name: str, grade: str, finish: str, sizes: list[tuple[float, float]]
) -> dict[str, Any]:
    vs: list[dict[str, Any]] = []
    for a, b in sizes:
        for t in (1.0, 1.2, 1.5, 2.0):
            for length in ("12ft", "20ft"):
                kg_m = 2 * (a + b - 2 * t) * t * 0.00793
                shape = f"{num(a)} x {num(a)}" if a == b else f"{num(a)} x {num(b)}"
                vs.append(
                    variant(
                        f"{shape} mm x {num(t)} mm x {length[:-2]} ft",
                        len(vs) + 1,
                        size_mm=a,
                        thickness_mm=t,
                        length_option=length,
                        approx_grams_per_unit=grams(kg_m, length),
                    )
                )
    kind = "Square" if sizes[0][0] == sizes[0][1] else "Rectangular"
    return product(
        "ss-pipes",
        slug,
        name,
        f"{kind} pipe for frames, gates, grills and structures.",
        "length",
        "per_kg",
        vs,
        grade=grade,
        finish=finish,
        rate=paise(KG_RATE[grade] + 5),
    )


def seamless_pipe() -> dict[str, Any]:
    rows = [  # nominal bore, OD mm, wall mm (Sch 10 style)
        ('1/2"', 21.3, 2.11),
        ('3/4"', 26.7, 2.11),
        ('1"', 33.4, 2.77),
        ('1 1/4"', 42.2, 2.77),
        ('1 1/2"', 48.3, 2.77),
        ('2"', 60.3, 2.77),
        ('3"', 88.9, 3.05),
        ('4"', 114.3, 3.05),
    ]
    vs: list[dict[str, Any]] = []
    for nb, od, t in rows:
        kg_m = (od - t) * t * 0.02491
        vs.append(
            variant(
                f"{nb} NB Sch 10 x 20 ft",
                len(vs) + 1,
                size_mm=od,
                thickness_mm=t,
                length_option="20ft",
                approx_grams_per_unit=grams(kg_m, "20ft"),
            )
        )
    return product(
        "ss-pipes",
        "ss-316-seamless-pipe-sch10",
        "SS 316 Seamless Pipe Sch 10",
        "Industrial seamless pipe for process lines.",
        "length",
        "per_kg",
        vs,
        grade="316",
        finish="Pickled",
        rate=paise(KG_RATE["316"] + 60),
    )


def bars() -> list[dict[str, Any]]:
    out = []
    for slug, name, grade in (
        ("ss-304-round-bar-bright", "SS 304 Round Bar (Bright)", "304"),
        ("ss-316-round-bar-bright", "SS 316 Round Bar (Bright)", "316"),
        ("ss-202-round-bar", "SS 202 Round Bar", "202"),
    ):
        vs: list[dict[str, Any]] = []
        for d in (6, 8, 10, 12, 14, 16, 18, 20, 25, 32):
            for length in ("12ft", "20ft"):
                vs.append(
                    variant(
                        f"{d} mm x {length[:-2]} ft",
                        len(vs) + 1,
                        size_mm=d,
                        length_option=length,
                        approx_grams_per_unit=grams(d * d * 0.006228, length),
                    )
                )
        out.append(
            product(
                "ss-rods-bars",
                slug,
                name,
                "Round bright bar for shafts, fasteners and fabrication.",
                "length",
                "per_kg",
                vs,
                grade=grade,
                finish="Bright",
                rate=paise(KG_RATE[grade] + 15),
            )
        )
    vs = []
    for a in (6, 8, 10, 12, 16, 20, 25):
        for length in ("12ft", "20ft"):
            vs.append(
                variant(
                    f"{a} x {a} mm x {length[:-2]} ft",
                    len(vs) + 1,
                    size_mm=a,
                    length_option=length,
                    approx_grams_per_unit=grams(a * a * 0.00793, length),
                )
            )
    out.append(
        product(
            "ss-rods-bars",
            "ss-304-square-bar",
            "SS 304 Square Bar",
            "Square bar for grills, gates and machine parts.",
            "length",
            "per_kg",
            vs,
            grade="304",
            finish="Bright",
            rate=paise(KG_RATE["304"] + 12),
        )
    )
    return out


# ---- sheets, plates, coils, strips -------------------------------------------------------------
SHEET_SIZES = {"8 x 4 ft": (2438, 1219), "10 x 4 ft": (3048, 1219)}
SHEET_T = [0.5, 0.6, 0.8, 1.0, 1.2, 1.5, 2.0, 2.5, 3.0, 4.0, 5.0, 6.0]


def sheet(
    category: str,
    slug: str,
    name: str,
    grade: str,
    finish: str,
    extra: float,
    thicknesses: list[float],
) -> dict[str, Any]:
    vs: list[dict[str, Any]] = []
    for label, (length, width) in SHEET_SIZES.items():
        for t in thicknesses:
            if label.startswith("10") and t < 0.8:
                continue
            kg = (length / 1000) * (width / 1000) * t * 7.93
            vs.append(
                variant(
                    f"{label} x {num(t)} mm",
                    len(vs) + 1,
                    thickness_mm=t,
                    sheet_width_mm=width,
                    sheet_length_mm=length,
                    approx_grams_per_unit=round(kg * 1000),
                )
            )
    return product(
        category,
        slug,
        name,
        f"{grade} sheet, {finish} finish, priced per kg of the actual weight.",
        "sheet",
        "per_kg",
        vs,
        grade=grade,
        finish=finish,
        rate=paise(KG_RATE[grade] + extra),
    )


def pvd_sheet(slug: str, name: str, colour: str, premium: float) -> dict[str, Any]:
    vs: list[dict[str, Any]] = []
    for t in (0.8, 1.0, 1.2, 1.5):
        length, width = SHEET_SIZES["8 x 4 ft"]
        vs.append(
            variant(
                f"8 x 4 ft x {num(t)} mm",
                len(vs) + 1,
                thickness_mm=t,
                sheet_width_mm=width,
                sheet_length_mm=length,
                # per sheet: the 2B price per kg plus a coating premium per kg
                default_rate_paise=paise(
                    round(length / 1000 * width / 1000 * t * 7.93 * (KG_RATE["304"] + 5 + premium))
                ),
            )
        )
    return product(
        "ss-sheets-plates",
        slug,
        name,
        f"Coloured ({colour}) PVD finish sheet for interiors, priced per sheet.",
        "sheet",
        "per_unit",
        vs,
        grade="304",
        finish=f"PVD {colour}",
    )


def sheets() -> list[dict[str, Any]]:
    out = [
        sheet(
            "ss-sheets-plates", "ss-304-sheet-2b", "SS 304 Sheet 2B", "304", "2B", 5, SHEET_T[:10]
        ),
        sheet(
            "ss-sheets-plates",
            "ss-304-sheet-hairline",
            "SS 304 Sheet Hairline (No.4)",
            "304",
            "Hairline",
            18,
            SHEET_T[1:9],
        ),
        sheet(
            "ss-sheets-plates",
            "ss-304-sheet-mirror-8k",
            "SS 304 Sheet Mirror 8K",
            "304",
            "Mirror 8K",
            35,
            SHEET_T[1:8],
        ),
        sheet(
            "ss-sheets-plates", "ss-202-sheet-2b", "SS 202 Sheet 2B", "202", "2B", 5, SHEET_T[:9]
        ),
        sheet(
            "ss-sheets-plates",
            "ss-202-sheet-hairline",
            "SS 202 Sheet Hairline (No.4)",
            "202",
            "Hairline",
            15,
            SHEET_T[1:8],
        ),
        sheet(
            "ss-sheets-plates", "ss-316-sheet-2b", "SS 316 Sheet 2B", "316", "2B", 8, SHEET_T[2:10]
        ),
        sheet(
            "ss-sheets-plates",
            "ss-304-chequered-plate",
            "SS 304 Chequered Plate",
            "304",
            "Chequered",
            20,
            [1.5, 2.0, 3.0, 4.0, 5.0],
        ),
        sheet(
            "ss-sheets-plates",
            "ss-304-hot-rolled-plate",
            "SS 304 Hot Rolled Plate",
            "304",
            "HR No.1",
            0,
            [6.0, 8.0, 10.0, 12.0],
        ),
        pvd_sheet("ss-304-pvd-gold-sheet", "SS 304 PVD Gold Sheet", "Gold", 90),
        pvd_sheet("ss-304-pvd-rose-gold-sheet", "SS 304 PVD Rose Gold Sheet", "Rose Gold", 100),
        pvd_sheet("ss-304-pvd-black-sheet", "SS 304 PVD Black Sheet", "Black", 110),
    ]
    return out


def coils_and_strips() -> list[dict[str, Any]]:
    out = []
    for slug, name, grade in (
        ("ss-304-coil-2b", "SS 304 Coil 2B", "304"),
        ("ss-202-coil-2b", "SS 202 Coil 2B", "202"),
    ):
        vs = [
            variant(f"{num(t)} mm x {w} mm coil", i + 1, thickness_mm=t, sheet_width_mm=w)
            for i, (t, w) in enumerate(
                (t, w) for t in (0.4, 0.5, 0.6, 0.8, 1.0, 1.2, 1.5, 2.0) for w in (1000, 1219)
            )
        ]
        out.append(
            product(
                "ss-coils-strips",
                slug,
                name,
                "Cold rolled coil, sold by weight.",
                "kg",
                "per_kg",
                vs,
                grade=grade,
                finish="2B",
                rate=paise(KG_RATE[grade] + 3),
            )
        )
    vs = [
        variant(f"{w} mm x {num(t)} mm strip", i + 1, thickness_mm=t, sheet_width_mm=w)
        for i, (w, t) in enumerate(
            (w, t) for w in (25, 38, 50, 75, 100, 150) for t in (0.5, 0.8, 1.0, 1.2)
        )
    ]
    out.append(
        product(
            "ss-coils-strips",
            "ss-304-slit-strip",
            "SS 304 Slit Strip",
            "Slit strip cut from coil, sold by weight.",
            "kg",
            "per_kg",
            vs,
            grade="304",
            finish="2B",
            rate=paise(KG_RATE["304"] + 12),
        )
    )
    return out


def structural() -> list[dict[str, Any]]:
    out = []
    vs: list[dict[str, Any]] = []
    for a, t in ((25, 3), (32, 3), (40, 4), (50, 5), (65, 6), (75, 6)):
        for length in ("12ft", "20ft"):
            vs.append(
                variant(
                    f"{a} x {a} x {t} mm x {length[:-2]} ft",
                    len(vs) + 1,
                    size_mm=a,
                    thickness_mm=t,
                    length_option=length,
                    approx_grams_per_unit=grams((2 * a - t) * t * 0.00793, length),
                )
            )
    out.append(
        product(
            "ss-structural",
            "ss-304-equal-angle",
            "SS 304 Equal Angle",
            "Equal angle for frames and supports.",
            "length",
            "per_kg",
            vs,
            grade="304",
            finish="Mill",
            rate=paise(KG_RATE["304"] + 10),
        )
    )
    vs = []
    for w, t in ((25, 3), (25, 5), (32, 5), (40, 5), (50, 5), (50, 6), (65, 6), (75, 8)):
        for length in ("12ft", "20ft"):
            vs.append(
                variant(
                    f"{w} x {t} mm x {length[:-2]} ft",
                    len(vs) + 1,
                    size_mm=w,
                    thickness_mm=t,
                    length_option=length,
                    approx_grams_per_unit=grams(w * t * 0.00793, length),
                )
            )
    out.append(
        product(
            "ss-structural",
            "ss-304-flat-bar",
            "SS 304 Flat Bar",
            "Flat bar for grills, brackets and frames.",
            "length",
            "per_kg",
            vs,
            grade="304",
            finish="Mill",
            rate=paise(KG_RATE["304"] + 8),
        )
    )
    vs = []
    for h, b, t in ((40, 20, 3), (50, 25, 4), (75, 40, 5), (100, 50, 5)):
        for length in ("12ft", "20ft"):
            vs.append(
                variant(
                    f"{h} x {b} x {t} mm x {length[:-2]} ft",
                    len(vs) + 1,
                    size_mm=h,
                    thickness_mm=t,
                    length_option=length,
                    approx_grams_per_unit=grams((h + 2 * (b - t)) * t * 0.00793, length),
                )
            )
    out.append(
        product(
            "ss-structural",
            "ss-304-channel",
            "SS 304 Channel",
            "Channel section for frames and supports.",
            "length",
            "per_kg",
            vs,
            grade="304",
            finish="Mill",
            rate=paise(KG_RATE["304"] + 14),
        )
    )
    return out


# ---- items sold by the piece -------------------------------------------------------------------
FIT_SIZES = [12.7, 19.05, 25.4, 31.75, 38.1, 50.8, 63.5, 76.2, 101.6]


def fitting(
    slug: str, name: str, desc: str, grade: str, base: float, per: float, factor: float = 1.0
) -> dict[str, Any]:
    """`base` rupees for the smallest size; each size costs `factor` times more per mm of OD."""
    vs = [
        variant(
            f"{INCH[od]} ({num(od)} mm)",
            i + 1,
            size_mm=od,
            default_rate_paise=paise((base + (od - 12.7) * per) * factor),
        )
        for i, od in enumerate(FIT_SIZES)
    ]
    return product(
        "ss-pipe-fittings", slug, name, desc, "pcs", "per_unit", vs, grade=grade, finish="Mirror"
    )


def pcs(
    category: str,
    slug: str,
    name: str,
    desc: str,
    items: list[tuple[str, float]],
    grade: str | None = "304",
    finish: str | None = None,
) -> dict[str, Any]:
    vs = [
        variant(label, i + 1, default_rate_paise=paise(price))
        for i, (label, price) in enumerate(items)
    ]
    return product(category, slug, name, desc, "pcs", "per_unit", vs, grade=grade, finish=finish)


def per_unit(
    category: str,
    slug: str,
    name: str,
    desc: str,
    unit: str,
    items: list[tuple[str, float]],
    grade: str | None = None,
    finish: str | None = None,
) -> dict[str, Any]:
    vs = [
        variant(label, i + 1, default_rate_paise=paise(price))
        for i, (label, price) in enumerate(items)
    ]
    return product(category, slug, name, desc, unit, "per_unit", vs, grade=grade, finish=finish)


def fittings() -> list[dict[str, Any]]:
    return [
        fitting(
            "ss-304-elbow-90",
            "SS 304 Elbow 90",
            "90 degree elbow, welded and polished.",
            "304",
            45,
            2.6,
        ),
        fitting(
            "ss-202-elbow-90",
            "SS 202 Elbow 90",
            "90 degree elbow, economical grade.",
            "202",
            45,
            2.6,
            0.72,
        ),
        fitting(
            "ss-304-elbow-45",
            "SS 304 Elbow 45",
            "45 degree elbow, welded and polished.",
            "304",
            42,
            2.4,
        ),
        fitting("ss-304-tee", "SS 304 Tee", "Equal tee for railings and frames.", "304", 70, 3.6),
        pcs(
            "ss-pipe-fittings",
            "ss-304-reducer",
            "SS 304 Reducer",
            "Concentric reducer.",
            [
                ('3/4" x 1/2"', 65),
                ('1" x 3/4"', 85),
                ('1 1/2" x 1"', 130),
                ('2" x 1 1/2"', 180),
                ('3" x 2"', 320),
                ('4" x 3"', 480),
            ],
            finish="Mirror",
        ),
        fitting(
            "ss-304-end-cap", "SS 304 End Cap", "Round end cap, mirror polished.", "304", 18, 1.2
        ),
        fitting("ss-304-socket", "SS 304 Socket", "Pipe socket (coupling).", "304", 35, 1.8),
        fitting(
            "ss-304-pipe-flange",
            "SS 304 Pipe Flange",
            "Round flange plate with bore.",
            "304",
            85,
            4.2,
        ),
        fitting("ss-304-union", "SS 304 Union", "Threaded union.", "304", 140, 5.5),
        fitting(
            "ss-304-modular-bend",
            "SS 304 Modular Bend",
            "Bend for modular railing and furniture.",
            "304",
            95,
            3.8,
        ),
    ]


def railing_and_glass() -> list[dict[str, Any]]:
    return [
        pcs(
            "railing-fittings",
            "ss-304-base-plate-round",
            "SS 304 Base Plate (Round)",
            "Round base plate with cover.",
            [
                ('2" base plate', 95),
                ('2 1/2" base plate', 130),
                ('3" base plate', 170),
                ('4" base plate', 240),
            ],
            finish="Satin",
        ),
        pcs(
            "railing-fittings",
            "ss-304-base-cover",
            "SS 304 Base Cover",
            "Cover for base plate or pillar bottom.",
            [('1" cover', 22), ('1 1/2" cover', 38), ('2" cover', 55), ('2 1/2" cover', 75)],
            finish="Mirror",
        ),
        pcs(
            "railing-fittings",
            "ss-304-glass-clamp-square",
            "SS 304 Glass Clamp (Square)",
            "Clamp for 8 to 12 mm toughened glass.",
            [
                ("45 x 45 mm, 8-12 mm glass", 210),
                ("50 x 50 mm, 8-12 mm glass", 260),
                ("63 x 63 mm, 8-12 mm glass", 340),
            ],
            finish="Satin",
        ),
        pcs(
            "railing-fittings",
            "ss-304-handrail-bracket",
            "SS 304 Handrail Bracket",
            "Wall bracket for handrail.",
            [('1 1/2" bracket', 120), ('2" bracket', 160), ('2 1/2" bracket', 210)],
            finish="Satin",
        ),
        pcs(
            "railing-fittings",
            "ss-304-wall-flange",
            "SS 304 Wall Flange",
            "Wall mounting flange for pipe.",
            [('1 1/2" flange', 90), ('2" flange', 125)],
            finish="Mirror",
        ),
        pcs(
            "railing-fittings",
            "ss-304-end-cap-flat",
            "SS 304 Flat End Cap",
            "Flat end cap for handrails.",
            [('1 1/2" cap', 30), ('2" cap', 45), ('2 1/2" cap', 62)],
            finish="Mirror",
        ),
        pcs(
            "railing-fittings",
            "ss-304-cover-plate",
            "SS 304 Cover Plate",
            "Cover plate for pillar and wall joints.",
            [("50 mm round", 35), ("75 mm round", 55), ("100 mm round", 80)],
            finish="Satin",
        ),
        pcs(
            "railing-fittings",
            "ss-304-rod-holder",
            "SS 304 Rod Holder",
            "Rod holder for cable and rod railings.",
            [("10 mm rod", 65), ("12 mm rod", 80), ("16 mm rod", 110)],
            finish="Satin",
        ),
        pcs(
            "railing-fittings",
            "ss-anchor-bolt-set",
            "SS Anchor Bolt Set",
            "Anchor bolts with washers, packet of 4.",
            [("M10 x 100 mm", 95), ("M12 x 120 mm", 150), ("M12 x 150 mm", 180)],
            grade="304",
        ),
        pcs(
            "railing-pillars",
            "ss-304-pillar-round-38",
            "SS 304 Pillar Round 38 mm",
            "Ready railing pillar, 1.5 mm wall.",
            [("900 mm", 520), ("1000 mm", 570), ("1050 mm", 595), ("1100 mm", 620)],
            finish="Mirror",
        ),
        pcs(
            "railing-pillars",
            "ss-304-pillar-round-50",
            "SS 304 Pillar Round 50 mm",
            "Ready railing pillar, 1.5 mm wall.",
            [("900 mm", 760), ("1000 mm", 830), ("1050 mm", 870), ("1100 mm", 905)],
            finish="Mirror",
        ),
        pcs(
            "railing-pillars",
            "ss-304-pillar-square-40",
            "SS 304 Pillar Square 40 mm",
            "Ready square railing pillar.",
            [("900 mm", 640), ("1000 mm", 700), ("1050 mm", 735)],
            finish="Satin",
        ),
        pcs(
            "railing-pillars",
            "ss-304-designer-baluster",
            "SS 304 Designer Baluster",
            "Decorative baluster for staircases.",
            [
                ("Twist, 900 mm", 380),
                ("Diamond, 900 mm", 420),
                ("Ring, 900 mm", 450),
                ("Flower, 900 mm", 520),
            ],
            finish="Mirror",
        ),
        pcs(
            "railing-pillars",
            "ss-304-staircase-post",
            "SS 304 Staircase Post",
            "Newel post for stair railings.",
            [("Round 63 mm, 1000 mm", 1450), ("Square 50 mm, 1000 mm", 1320)],
            finish="Satin",
        ),
        per_unit(
            "glass-railings",
            "toughened-glass-panel",
            "Toughened Glass Panel",
            "Clear toughened glass cut to size, priced per sq ft.",
            "sqft",
            [
                ("8 mm clear", 140),
                ("10 mm clear", 175),
                ("12 mm clear", 215),
                ("10 mm tinted", 210),
            ],
        ),
        pcs(
            "glass-railings",
            "ss-304-glass-spigot",
            "SS 304 Glass Spigot",
            "Core drilled spigot for glass.",
            [("Round 50 mm, 8-12 mm glass", 1250), ("Square 50 mm, 10-12 mm glass", 1350)],
            finish="Satin",
        ),
        per_unit(
            "glass-railings",
            "ss-304-u-channel",
            "SS 304 U Channel System",
            "Base U channel for frameless glass, per running foot.",
            "rft",
            [("Base channel 8-12 mm", 520), ("Base channel 12-16 mm", 610)],
            grade="304",
            finish="Satin",
        ),
        per_unit(
            "glass-railings",
            "glass-handrail-set",
            "Glass Railing Set with Handrail",
            "Glass, handrail and fittings, per running foot.",
            "rft",
            [("10 mm glass, 2 inch handrail", 1750), ("12 mm glass, 2 inch handrail", 1950)],
            grade="304",
        ),
    ]


def gates_and_more() -> list[dict[str, Any]]:
    return [
        per_unit(
            "ss-gates-grills",
            "ss-main-gate",
            "SS Main Gate",
            "Fabricated main gate, priced per sq ft of the opening.",
            "sqft",
            [("Plain design", 850), ("Designer", 1250), ("Laser cut panel", 1600)],
            grade="304",
        ),
        per_unit(
            "ss-gates-grills",
            "ss-sliding-gate",
            "SS Sliding Gate",
            "Sliding gate with rail and wheels, per sq ft.",
            "sqft",
            [("Plain design", 950), ("Designer", 1400)],
            grade="304",
        ),
        per_unit(
            "ss-gates-grills",
            "ss-window-grill",
            "SS Window Grill",
            "Window grill, per sq ft.",
            "sqft",
            [("Square bar 12 mm", 520), ("Round pipe 1 inch", 620), ("Designer", 780)],
            grade="304",
        ),
        per_unit(
            "ss-gates-grills",
            "ss-balcony-grill",
            "SS Balcony Grill",
            "Balcony safety grill, per sq ft.",
            "sqft",
            [("Round pipe design", 700), ("Designer", 880)],
            grade="304",
        ),
        pcs(
            "ss-gates-grills",
            "ss-safety-door",
            "SS Safety Door",
            "Single leaf safety door with lock plate.",
            [("3 x 7 ft plain", 14500), ("3 x 7 ft designer", 18500), ("4 x 7 ft designer", 23500)],
            grade="304",
        ),
        pcs(
            "ss-gates-grills",
            "ss-compound-gate-small",
            "SS Compound Gate Set",
            "Pair of compound gates with latch.",
            [("8 ft opening", 38000), ("10 ft opening", 47500), ("12 ft opening", 56500)],
            grade="304",
        ),
        pcs(
            "hpl-sheets",
            "hpl-laminate-1mm",
            "Decorative HPL Laminate 1 mm",
            "Decorative laminate 8 x 4 ft, 1 mm.",
            [
                ("Gloss white", 1450),
                ("Matt white", 1450),
                ("Woodgrain walnut", 1750),
                ("Woodgrain oak", 1750),
                ("Stone grey texture", 1850),
                ("Solid black gloss", 1650),
            ],
            grade=None,
        ),
        pcs(
            "hpl-sheets",
            "hpl-compact-board",
            "Compact HPL Board",
            "Compact laminate board for cubicles and counters, 8 x 4 ft.",
            [("6 mm", 7800), ("8 mm", 9900), ("12 mm", 14200)],
            grade=None,
        ),
        pcs(
            "hpl-sheets",
            "hpl-exterior-cladding",
            "Exterior Cladding HPL",
            "Weather resistant exterior HPL, 8 x 4 ft, 8 mm.",
            [("Woodgrain", 11500), ("Stone finish", 12500), ("Solid colour", 10800)],
            grade=None,
        ),
        pcs(
            "hpl-sheets",
            "hpl-toilet-cubicle-set",
            "Toilet Cubicle Panel Set",
            "Compact HPL cubicle set with SS fittings.",
            [("Single cubicle", 32000), ("Cubicle with urinal screens", 41000)],
            grade=None,
        ),
        pcs(
            "ss-furniture",
            "ss-dining-table",
            "SS Dining Table",
            "SS frame table, glass or marble top extra.",
            [("4 seater", 14500), ("6 seater", 19500), ("8 seater", 26500)],
            grade="304",
        ),
        pcs(
            "ss-furniture",
            "ss-bench",
            "SS Bench",
            "Waiting or garden bench.",
            [("3 seater", 9800), ("4 seater", 12800)],
            grade="304",
        ),
        pcs(
            "ss-furniture",
            "ss-chair",
            "SS Chair",
            "Cafe or restaurant chair.",
            [("Plain", 2900), ("With arm", 3800)],
            grade="304",
        ),
        pcs(
            "ss-furniture",
            "ss-kitchen-rack",
            "SS Kitchen Rack",
            "Wall or floor kitchen rack.",
            [("2 shelf", 5200), ("3 shelf", 7400), ("4 shelf", 9600)],
            grade="304",
        ),
        pcs(
            "ss-furniture",
            "ss-display-rack",
            "SS Display Rack",
            "Shop display rack.",
            [("4 feet, 4 shelf", 8800), ("6 feet, 5 shelf", 13200)],
            grade="304",
        ),
        pcs(
            "ss-furniture",
            "ss-work-table",
            "SS Work Table",
            "Commercial kitchen work table with undershelf.",
            [("4 x 2 ft", 11500), ("5 x 2 ft", 13800), ("6 x 2.5 ft", 17800)],
            grade="304",
        ),
        per_unit(
            "services",
            "buffing-polishing",
            "Buffing and Polishing",
            "Mirror or satin polishing of SS items.",
            "sqft",
            [("Satin finish", 18), ("Mirror finish", 32), ("Re-polish old item", 28)],
        ),
        per_unit(
            "services",
            "pipe-buffing",
            "Pipe Buffing",
            "Buffing of pipes, per running foot.",
            "rft",
            [("Up to 2 inch", 6), ("Above 2 inch", 9)],
        ),
        per_unit(
            "services",
            "cutting-service",
            "Cutting Service",
            "Cutting of sheet, pipe or bar to size.",
            "job",
            [
                ("Pipe cutting, per cut", 15),
                ("Sheet shearing, per cut", 40),
                ("Laser cutting, per job", 600),
            ],
        ),
        per_unit(
            "services",
            "bending-service",
            "Bending Service",
            "Pipe and sheet bending.",
            "job",
            [("Pipe bend, per bend", 60), ("Sheet bend, per bend", 90), ("Rolling, per job", 450)],
        ),
        per_unit(
            "services",
            "fabrication-work",
            "Fabrication Work",
            "Fabrication of railings, gates and furniture to drawing.",
            "job",
            [("Labour only, per day", 1200), ("Argon welding, per joint", 35)],
        ),
        pcs(
            "accessories",
            "buffing-wheel",
            "Buffing Wheel",
            "Cotton or sisal buffing wheel.",
            [
                ("Cotton 6 x 1 inch", 180),
                ("Cotton 8 x 1 inch", 260),
                ("Sisal 8 x 1 inch", 340),
                ("Sisal 10 x 2 inch", 620),
            ],
            grade=None,
        ),
        pcs(
            "accessories",
            "buffing-compound",
            "Buffing Compound Bar",
            "Black and white compound bars.",
            [
                ("Black (cutting), 1 kg", 240),
                ("White (finishing), 1 kg", 260),
                ("Green (mirror), 1 kg", 300),
            ],
            grade=None,
        ),
        pcs(
            "accessories",
            "welding-rod",
            "SS Welding Rod",
            "Electrodes, packet of 5 kg.",
            [("E308 2.5 mm", 1650), ("E309 3.15 mm", 1850), ("E316 3.15 mm", 2150)],
            grade=None,
        ),
        pcs(
            "accessories",
            "cutting-disc",
            "Cutting Disc",
            "4 inch cutting and grinding discs, box of 25.",
            [("Cutting 1 mm", 950), ("Grinding 4 mm", 1250), ("Flap disc 80 grit", 1600)],
            grade=None,
        ),
        pcs(
            "accessories",
            "ss-cleaner",
            "SS Cleaner and Polish",
            "Cleaner for stainless steel surfaces.",
            [("500 ml", 160), ("1 litre", 290), ("5 litre", 1250)],
            grade=None,
        ),
    ]


def build() -> dict[str, Any]:
    categories = [
        (
            "ss-pipes",
            "SS Pipes",
            "Round, square and rectangular stainless steel pipes, decorative and industrial, in 12 ft and 20 ft.",
        ),
        ("ss-rods-bars", "SS Rods & Bars", "Round and square bright bars in 12 ft and 20 ft."),
        (
            "ss-sheets-plates",
            "SS Sheets & Plates",
            "Sheets by thickness in 2B, hairline, mirror and PVD finishes, chequered and hot rolled plates.",
        ),
        ("ss-coils-strips", "SS Coils & Strips", "Coils and slit strips sold by weight."),
        ("ss-structural", "SS Structural Sections", "Angles, flats and channels."),
        (
            "ss-pipe-fittings",
            "SS Pipe Fittings",
            "Elbows, tees, reducers, caps, sockets, flanges and unions.",
        ),
        (
            "railing-fittings",
            "Railing Fittings & Hardware",
            "Base plates, clamps, brackets, flanges and anchors for railings.",
        ),
        (
            "railing-pillars",
            "Railing Pillars & Balusters",
            "Ready pillars, designer balusters and staircase posts.",
        ),
        (
            "glass-railings",
            "Glass Railings",
            "Toughened glass, spigots, channels and railing sets.",
        ),
        ("ss-gates-grills", "SS Gates & Grills", "Gates, window and balcony grills, safety doors."),
        (
            "hpl-sheets",
            "HPL Sheets",
            "Decorative and compact laminates, exterior cladding, cubicles.",
        ),
        ("ss-furniture", "SS Furniture", "Tables, benches, chairs and racks."),
        ("services", "Services", "Buffing, polishing, cutting, bending and fabrication."),
        (
            "accessories",
            "Accessories & Consumables",
            "Buffing wheels and compounds, welding rods, discs and cleaners.",
        ),
    ]
    products: list[dict[str, Any]] = [
        round_pipe("ss-304-round-pipe-mirror", "SS 304 Round Pipe (Mirror)", "304", "Mirror"),
        round_pipe("ss-304-round-pipe-satin", "SS 304 Round Pipe (Satin)", "304", "Satin"),
        round_pipe("ss-202-round-pipe-mirror", "SS 202 Round Pipe (Mirror)", "202", "Mirror"),
        round_pipe("ss-202-round-pipe-satin", "SS 202 Round Pipe (Satin)", "202", "Satin"),
        round_pipe("ss-316-round-pipe-satin", "SS 316 Round Pipe (Satin)", "316", "Satin"),
        box_pipe(
            "ss-304-square-pipe",
            "SS 304 Square Pipe",
            "304",
            "Satin",
            [
                (12.7, 12.7),
                (19.05, 19.05),
                (25.4, 25.4),
                (31.75, 31.75),
                (38.1, 38.1),
                (50.8, 50.8),
            ],
        ),
        box_pipe(
            "ss-202-square-pipe",
            "SS 202 Square Pipe",
            "202",
            "Satin",
            [(12.7, 12.7), (19.05, 19.05), (25.4, 25.4), (38.1, 38.1), (50.8, 50.8)],
        ),
        box_pipe(
            "ss-304-rectangular-pipe",
            "SS 304 Rectangular Pipe",
            "304",
            "Satin",
            [(25.4, 12.7), (38.1, 19.05), (50.8, 25.4), (76.2, 38.1)],
        ),
        box_pipe(
            "ss-202-rectangular-pipe",
            "SS 202 Rectangular Pipe",
            "202",
            "Satin",
            [(25.4, 12.7), (38.1, 19.05), (50.8, 25.4)],
        ),
        seamless_pipe(),
        *bars(),
        *sheets(),
        *coils_and_strips(),
        *structural(),
        *fittings(),
        *railing_and_glass(),
        *gates_and_more(),
    ]
    return {
        "is_sample": True,
        "notice": NOTICE,
        "version": 2,
        "money": "default_rate_paise is integer paise (100 paise = Rs 1). per_kg rates are per kg; per_unit rates are per selling unit.",
        "weight": "approx_grams_per_unit is integer grams per selling unit, estimated with the formulas in README.md (density 7.93 g/cm3).",
        "categories": [
            {
                "slug": slug,
                "name": name,
                "description": desc,
                "sort_order": i + 1,
                "is_published": True,
            }
            for i, (slug, name, desc) in enumerate(categories)
        ],
        "products": products,
    }


def main() -> None:
    data = build()
    OUT.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    variants = sum(len(p["variants"]) for p in data["products"])
    print(
        f"wrote {OUT.name}: {len(data['categories'])} categories, {len(data['products'])} products, {variants} variants"
    )


if __name__ == "__main__":
    main()
