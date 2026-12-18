"""Added items and the star (docs/BUSINESS_RULES.md section 5a, D62).

An added item is a quotation or bill line without a catalogue product. The owner's goes into the
catalogue at once; anyone else's stays `pending` on its line until the owner approves it.
"""

import re
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Category, Product
from app.models.bill import BillItem
from app.models.quotation import QuotationItem

NEW_ITEMS_SLUG = "new-items"
NEW_ITEMS_NAME = "New items"
PENDING, APPROVED = "pending", "approved"


def _slug(text: str) -> str:
    base = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:60].strip("-")
    return f"{base or 'item'}-{uuid4().hex[:8]}"


async def _new_items_category(db: AsyncSession) -> Category:
    found = await db.scalar(select(Category).where(Category.slug == NEW_ITEMS_SLUG))
    if found is not None:
        return found
    # Not published, so the website does not show it until the owner chooses to (D62).
    category = Category(
        id=uuid4(), name=NEW_ITEMS_NAME, slug=NEW_ITEMS_SLUG, description="", is_published=False
    )
    db.add(category)
    await db.flush()
    return category


async def came_from_here(db: AsyncSession, product_id: UUID) -> bool:
    """True when the product was made from an added item (it is in the "New items" category)."""
    found = await db.scalar(
        select(Category.id)
        .join(Product, Product.category_id == Category.id)
        .where(Product.id == product_id, Category.slug == NEW_ITEMS_SLUG)
    )
    return found is not None


async def add_to_catalogue(db: AsyncSession, values: dict[str, Any]) -> UUID:
    """Make a catalogue product (category "New items") from an added line; return its id."""
    category = await _new_items_category(db)
    product = Product(
        id=uuid4(),
        category_id=category.id,
        name=values["description"][:200],
        slug=_slug(values["description"]),
        selling_unit=values["unit"],
        pricing_basis=values["pricing_basis"],
        default_rate_paise=values["rate_paise"] or None,
        is_published=False,
    )
    db.add(product)
    await db.flush()
    return product.id


async def approve_line(db: AsyncSession, item: QuotationItem | BillItem) -> bool:
    """Approve a pending line: it joins the catalogue, loses its star. False if no change."""
    if item.item_status != PENDING:
        return False
    values = {
        "description": item.description,
        "unit": item.unit,
        "pricing_basis": item.pricing_basis,
        "rate_paise": item.rate_paise,
    }
    item.product_id = await add_to_catalogue(db, values)
    item.item_status = APPROVED
    return True
