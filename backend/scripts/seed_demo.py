"""Seed demo quotations and bills (local and test only; synthetic data, never production).

Run it where the PDF library (Pango) exists, because issuing a bill stores its PDF in the private
bucket: in the API container (see `make seed` / README). Needs the users and catalog from
`scripts/seed.py` first. It goes through the real API, so every number, total and PDF is made by
the same code the app uses.

Makes: a draft, a confirmed, an approved and a billed quotation; an approved one with a bill
draft; a draft whose 15 days started 16 days ago (for the auto-delete); issued, cancelled and direct
bills. Run it twice and nothing is added: it stops once its last demo customer exists. If a run
stopped halfway, delete the demo customers (phone +91987650100x) and their quotations first.

Usage: uv run python scripts/seed_demo.py
"""

import asyncio
import secrets
import sys
import uuid
from typing import Any

import httpx
from sqlalchemy import text

from app.auth.bootstrap import create_user
from app.auth.security import hash_password
from app.config import get_settings
from app.db import SessionLocal, engine
from app.main import create_app

BOT = "demo-seeder@example.test"
PHONE_PREFIX = "+9198765010"  # all demo customers are +91 98765 010xx (fake)


def customer(n: int, name: str, town: str) -> dict[str, str]:
    return {"name": name, "phone": f"{PHONE_PREFIX}{n:02d}", "town": town}


def piece(description: str, quantity: str, rate_paise: int, unit: str = "pcs") -> dict[str, Any]:
    return {
        "id": str(uuid.uuid4()),
        "description": f"SAMPLE {description}",
        "unit": unit,
        "quantity": quantity,
        "pricing_basis": "per_unit",
        "rate_paise": rate_paise,
    }


ELBOW = ("SS 304 Elbow 1 inch", "24", 8500)
FLANGE = ("SS 304 Flange 2 inch", "10", 21000)
ROD = ("SS 304 Round Bar 12 mm", "12", 48500)
CLAMP = ("SS Pipe Clamp", "100", 3500)
VALVE = ("SS Ball Valve 1 inch", "8", 64000)


async def seed_bot() -> str:
    """A user the seed signs in as. Its password is made now and never stored in plain text."""
    password = secrets.token_urlsafe(24) + "-Aa1"
    async with SessionLocal() as db:
        made = await create_user(
            db, BOT, "owner", "Demo Seeder", password, must_change_password=False
        )
        if not made:
            await db.execute(
                text(
                    "update users set password_hash = :h, must_change_password = false "
                    "where email = :e"
                ),
                {"h": hash_password(password), "e": BOT},
            )
            await db.commit()
    return password


async def already_seeded() -> bool:
    async with SessionLocal() as db:
        found = await db.execute(
            text("select 1 from customers where phone = :p"), {"p": PHONE_PREFIX + "09"}
        )
        return found.first() is not None


async def run() -> int:
    if get_settings().app_env in ("staging", "production"):
        print("Refusing to seed: sample data is for local and test only.", file=sys.stderr)
        return 2
    try:
        if await already_seeded():
            print("Demo data already there; nothing changed.")
            return 0
        password = await seed_bot()
        transport = httpx.ASGITransport(app=create_app(mock=False))
        async with httpx.AsyncClient(transport=transport, base_url="http://seed") as c:
            login = await c.post("/api/auth/login", json={"email": BOT, "password": password})
            login.raise_for_status()
            c.headers["X-CSRF-Token"] = login.json()["csrf_token"]

            async def call(method: str, url: str, **kw: Any) -> dict[str, Any]:
                resp = await c.request(method, url, **kw)
                if resp.status_code >= 400:
                    raise RuntimeError(f"{method} {url}: {resp.status_code} {resp.text}")
                return dict(resp.json()) if resp.content else {}

            async def quotation(
                who: dict[str, str],
                *lines: tuple[Any, ...],
                upto: str = "draft",
            ) -> dict[str, Any]:
                made = await call(
                    "PUT",
                    f"/api/quotations/{uuid.uuid4()}",
                    json={"customer": who, "items": [piece(*ln) for ln in lines]},
                )
                if upto in ("confirmed", "approved"):
                    made = await call("POST", f"/api/quotations/{made['id']}/confirm")
                if upto == "approved":
                    made = await call("POST", f"/api/quotations/{made['id']}/approve")
                return made

            async def issue(bill: dict[str, Any]) -> dict[str, Any]:
                return await call(
                    "POST",
                    f"/api/bills/{bill['id']}/issue",
                    json={"version": bill["version"], "checked": True},
                )

            await quotation(customer(1, "Rao Hardware", "Mysuru"), ELBOW, CLAMP)
            await quotation(
                customer(2, "Kumar Fabricators", "Mandya"), FLANGE, VALVE, upto="confirmed"
            )
            await quotation(customer(3, "Shetty Interiors", "Hunsur"), ROD, upto="approved")
            billed = await quotation(
                customer(4, "Gowda Constructions", "Mysuru"), ELBOW, FLANGE, upto="approved"
            )
            await issue(await call("POST", f"/api/quotations/{billed['id']}/bill"))
            with_draft = await quotation(
                customer(5, "Patel Dairy Works", "Nanjangud"), VALVE, CLAMP, upto="approved"
            )
            await call("POST", f"/api/quotations/{with_draft['id']}/bill")
            cancelled = await quotation(
                customer(6, "Reddy Steels", "Hassan"), ROD, ELBOW, upto="approved"
            )
            gone = await issue(await call("POST", f"/api/quotations/{cancelled['id']}/bill"))
            await call(
                "POST",
                f"/api/bills/{gone['id']}/cancel",
                json={"reason": "SAMPLE: wrong size billed"},
            )
            old = await quotation(customer(7, "Naidu Traders", "Mysuru"), CLAMP, ELBOW)
            direct = await call(
                "PUT",
                f"/api/bills/{uuid.uuid4()}",
                json={
                    "customer": customer(8, "Walk-in Sample", "Mysuru"),
                    "items": [piece(*CLAMP), piece(*ELBOW)],
                },
            )
            await issue(direct)
            await call(
                "PUT",
                f"/api/bills/{uuid.uuid4()}",
                json={
                    "customer": customer(9, "Counter Sale Sample", "Mysuru"),
                    "items": [piece(*VALVE)],
                },
            )
        async with SessionLocal() as db:  # the 16-day-old draft, so the auto-delete has work
            await db.execute(
                text("update quotations set quoted_at = now() - interval '16 days' where id = :i"),
                {"i": old["id"]},
            )
            await db.commit()
        print(
            "Demo data made: 7 quotations (draft, confirmed, approved, billed, approved with a "
            "bill draft, one whose bill was cancelled, one 16 days old); "
            "bills: 2 issued, 1 cancelled, "
            "2 drafts. Sign in as an existing sample user; the seed bot user is " + BOT
        )
        return 0
    finally:
        await engine.dispose()


if __name__ == "__main__":
    raise SystemExit(asyncio.run(run()))
