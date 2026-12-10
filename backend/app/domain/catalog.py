"""Catalog rules shared by the API and the seed check (docs/DATABASE.md, docs/PRODUCT_CATALOG.md).

A product's selling unit and pricing basis decide which variant fields must be present. Messages
never repeat what the user typed.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from decimal import Decimal


@dataclass(frozen=True)
class VariantFields:
    """The variant values the rules look at (sizes as Decimal, whole mm for sheets)."""

    label: str
    size_mm: Decimal | None = None
    thickness_mm: Decimal | None = None
    length_option: str | None = None
    sheet_width_mm: int | None = None
    sheet_length_mm: int | None = None
    approx_grams_per_unit: int | None = None


def variant_problems(
    selling_unit: str, pricing_basis: str, variant: VariantFields
) -> list[tuple[str, str]]:
    """(field, reason) pairs for a variant that does not fit its product."""
    found: list[tuple[str, str]] = []
    for name in ("size_mm", "thickness_mm"):
        value = getattr(variant, name)
        if value is not None and value <= 0:
            found.append((name, "must be above zero"))
    if selling_unit == "length" and variant.length_option is None:
        found.append(("length_option", "is required for pipes, rods and sections (12ft or 20ft)"))
    if selling_unit != "length" and variant.length_option is not None:
        found.append(("length_option", "is only for products sold by length"))
    if selling_unit == "sheet":
        if not variant.sheet_width_mm:
            found.append(("sheet_width_mm", "is required for sheets"))
        if not variant.sheet_length_mm:
            found.append(("sheet_length_mm", "is required for sheets"))
        if variant.thickness_mm is None:
            found.append(("thickness_mm", "is required for sheets"))
    if pricing_basis == "per_kg" and selling_unit != "kg" and variant.approx_grams_per_unit is None:
        found.append(
            ("approx_grams_per_unit", "is required when a per-kg item is sold by count or length")
        )
    return found


def duplicate_labels(labels: Sequence[str]) -> list[int]:
    """Indexes of labels that repeat an earlier one (compared without case or outer spaces)."""
    seen: set[str] = set()
    out: list[int] = []
    for i, label in enumerate(labels):
        key = label.strip().lower()
        if key in seen:
            out.append(i)
        seen.add(key)
    return out
