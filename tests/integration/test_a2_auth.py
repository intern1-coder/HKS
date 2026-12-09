"""A2 cases: sign-in, sessions, CSRF, lockout, roles and users on the real API (mock off)."""

import asyncio
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime, timedelta

import httpx
import pytest
from sqlalchemy import text
from support import STRONG, Api

from app.domain.permissions import permissions_for

SignedIn = Callable[..., Awaitable[httpx.AsyncClient]]
ROLES = ("owner", "sales", "office", "accountant")


def utcnow() -> datetime:
    return datetime.now(UTC)


# ---- sign-in ---------------------------------------------------------------------------------


async def test_a2_01_me_without_cookie_is_401(api: Api) -> None:
    async with api.client() as c:
        resp = await c.get("/api/me")
    assert resp.status_code == 401
    assert resp.json()["error"]["code"] == "unauthenticated"


@pytest.mark.parametrize("role", ROLES)
async def test_a2_02_me_lists_the_permissions_of_the_role(
    api: Api, signed_in: SignedIn, role: str
) -> None:
    c = await signed_in(f"{role}@example.test", role)
    body = (await c.get("/api/me")).json()
    assert body["role"] == role
    assert body["permissions"] == permissions_for(role)  # type: ignore[arg-type]
    assert "password_hash" not in body


@pytest.mark.parametrize("role", ROLES)
async def test_a2_10_login_each_role(api: Api, role: str) -> None:
    await api.make_user(f"{role}@example.test", role)
    async with api.client() as c:
        resp = await c.post(
            "/api/auth/login", json={"email": f"  {role.upper()}@Example.test ", "password": STRONG}
        )
    assert resp.status_code == 200
    body = resp.json()
    assert set(body) == {"csrf_token", "user"}
    assert body["user"]["role"] == role
    assert body["user"]["permissions"] == permissions_for(role)  # type: ignore[arg-type]
    assert "lakshmi_session=" in resp.headers["set-cookie"]
    assert "hash" not in resp.text.lower()
    (row,) = await api.sql(
        "select last_login_at from users where email = :e", e=f"{role}@example.test"
    )
    assert row[0] is not None


async def test_a2_09_cookie_flags_and_stored_hashes(api: Api) -> None:
    await api.make_user("sales@example.test")
    async with api.client() as c:
        resp = await api.login(c, "sales@example.test")
    cookie = resp.headers["set-cookie"].lower()
    assert "httponly" in cookie
    assert "samesite=lax" in cookie
    assert "max-age=2592000" in cookie  # 30 days
    token = resp.cookies["lakshmi_session"]
    csrf = resp.json()["csrf_token"]
    rows = await api.sql("select token_hash, csrf_hash from sessions")
    assert len(rows) == 1
    for stored in rows[0]:
        assert stored not in (token, csrf)
        assert len(stored) == 64  # hex SHA-256
    (pw,) = await api.sql("select password_hash from users")
    assert pw[0].startswith("$argon2id$")
    assert STRONG not in pw[0]


async def test_a2_09_secure_flag_follows_cookie_secure(
    api: Api, monkeypatch: pytest.MonkeyPatch
) -> None:
    from app.config import get_settings

    await api.make_user("sales@example.test")
    monkeypatch.setenv("COOKIE_SECURE", "true")
    get_settings.cache_clear()
    try:
        async with api.client() as c:
            resp = await c.post(
                "/api/auth/login", json={"email": "sales@example.test", "password": STRONG}
            )
    finally:
        monkeypatch.undo()
        get_settings.cache_clear()
    assert "secure" in resp.headers["set-cookie"].lower().split("; ")


async def test_a2_11_logout_ends_the_session(api: Api, signed_in: SignedIn) -> None:
    c = await signed_in("sales@example.test")
    old_cookie = c.cookies["lakshmi_session"]
    resp = await c.post("/api/auth/logout")
    assert resp.status_code == 204
    assert "lakshmi_session" in resp.headers["set-cookie"]
    assert await api.sql("select 1 from sessions") == []
    async with api.client() as other:
        other.cookies.set("lakshmi_session", old_cookie)
        assert (await other.get("/api/me")).status_code == 401


async def test_a2_11_logout_needs_the_csrf_header(api: Api, signed_in: SignedIn) -> None:
    c = await signed_in("sales@example.test")
    del c.headers["X-CSRF-Token"]
    resp = await c.post("/api/auth/logout")
    assert resp.status_code == 403
    assert resp.json()["error"]["code"] == "csrf_failed"
    assert len(await api.sql("select 1 from sessions")) == 1


async def test_a2_12_same_401_for_unknown_wrong_and_inactive(api: Api) -> None:
    await api.make_user("sales@example.test")
    await api.make_user("gone@example.test", active=False)
    bodies = []
    async with api.client() as c:
        for email, pw in (
            ("nobody@example.test", STRONG),
            ("sales@example.test", "wrong-password-value"),
            ("gone@example.test", STRONG),
        ):
            resp = await c.post("/api/auth/login", json={"email": email, "password": pw})
            assert resp.status_code == 401
            bodies.append(resp.json())
            assert email not in resp.text
    assert bodies[0] == bodies[1] == bodies[2]
    assert bodies[0]["error"]["code"] == "unauthenticated"


async def test_a2_07_a2_13_lockout(api: Api) -> None:
    await api.make_user("sales@example.test")
    async with api.client() as c:
        for _ in range(5):
            resp = await c.post(
                "/api/auth/login",
                json={"email": "sales@example.test", "password": "wrong-one-1234"},
            )
            assert resp.status_code == 401
        before = utcnow()
        resp = await c.post(
            "/api/auth/login", json={"email": "sales@example.test", "password": STRONG}
        )
        assert resp.status_code == 423
        err = resp.json()["error"]
        assert err["code"] == "account_locked"
        until = datetime.fromisoformat(err["details"]["locked_until"])
        assert timedelta(minutes=14) < until - before < timedelta(minutes=16)
        # a wrong password during the lock is 423 as well
        resp = await c.post(
            "/api/auth/login", json={"email": "sales@example.test", "password": "wrong-one-1234"}
        )
        assert resp.status_code == 423
        # after the lock ends the account works and the count is 0
        await api.sql("update users set locked_until = now() - interval '1 minute'")
        assert (await api.login(c, "sales@example.test")).status_code == 200
        assert (await api.sql("select failed_login_count, locked_until from users"))[0] == (0, None)


async def test_a2_13_success_resets_the_failure_count(api: Api) -> None:
    await api.make_user("sales@example.test")
    async with api.client() as c:
        for _ in range(3):
            await c.post(
                "/api/auth/login", json={"email": "sales@example.test", "password": "bad-one-12345"}
            )
        assert (await api.login(c, "sales@example.test")).status_code == 200
        await c.post(
            "/api/auth/login", json={"email": "sales@example.test", "password": "bad-one-12345"}
        )
    assert (await api.sql("select failed_login_count from users"))[0][0] == 1


# ---- sessions ----------------------------------------------------------------------------------


async def test_a2_14_session_lifetime_and_tampering(api: Api, signed_in: SignedIn) -> None:
    c = await signed_in("sales@example.test")
    (row,) = await api.sql("select created_at, expires_at from sessions")
    assert abs((row[1] - row[0]) - timedelta(days=30)) < timedelta(seconds=5)
    assert (await c.get("/api/me")).status_code == 200
    # expired
    await api.sql("update sessions set expires_at = now() - interval '1 second'")
    assert (await c.get("/api/me")).status_code == 401
    # 29 days old, still alive
    await api.sql("update sessions set expires_at = now() + interval '1 day'")
    assert (await c.get("/api/me")).status_code == 200
    # tampered cookie
    token = c.cookies["lakshmi_session"]
    async with api.client() as other:
        other.cookies.set("lakshmi_session", token[:-1] + ("A" if token[-1] != "A" else "B"))
        assert (await other.get("/api/me")).status_code == 401
    # deleted user (cascade removes the session)
    await api.sql("delete from users")
    assert (await c.get("/api/me")).status_code == 401


async def test_a2_04_deactivated_user_session_stops_working(api: Api, signed_in: SignedIn) -> None:
    owner = await signed_in("owner@example.test", "owner")
    sales = await signed_in("sales@example.test", "sales")
    (row,) = await api.sql("select id from users where email = 'sales@example.test'")
    resp = await owner.patch(f"/api/users/{row[0]}", json={"is_active": False})
    assert resp.status_code == 200
    assert (await sales.get("/api/me")).status_code == 401
    assert (
        await api.sql(
            "select 1 from sessions s join users u on u.id = s.user_id where u.role = 'sales'"
        )
        == []
    )
    async with api.client() as c:
        assert (await api.login(c, "sales@example.test")).status_code == 401


# ---- CSRF and the order of checks --------------------------------------------------------------

NEW_USER = {
    "email": "new.person@example.test",
    "full_name": "New Person",
    "role": "office",
    "temporary_password": "Walnut-Lantern-Prairie-58",
}


async def test_a2_08_a2_15_order_of_checks(api: Api, signed_in: SignedIn) -> None:
    async with api.client() as anon:
        resp = await anon.post("/api/users", json={})
        assert (resp.status_code, resp.json()["error"]["code"]) == (401, "unauthenticated")

    owner = await signed_in("owner@example.test", "owner")
    sales = await signed_in("sales@example.test", "sales")

    saved = owner.headers.pop("X-CSRF-Token")
    resp = await owner.post("/api/users", json=NEW_USER)
    assert (resp.status_code, resp.json()["error"]["code"]) == (403, "csrf_failed")
    owner.headers["X-CSRF-Token"] = "wrong-token"
    resp = await owner.post("/api/users", json=NEW_USER)
    assert (resp.status_code, resp.json()["error"]["code"]) == (403, "csrf_failed")
    owner.headers["X-CSRF-Token"] = saved

    # a sales user with a valid CSRF token and an invalid body: 403 before any 400
    resp = await sales.post("/api/users", json={"email": 5})
    err = resp.json()["error"]
    assert (resp.status_code, err["code"]) == (403, "forbidden_role")
    assert err["details"] == {"permission": "users.manage"}

    # the CSRF token of another session is not accepted
    owner.headers["X-CSRF-Token"] = sales.headers["X-CSRF-Token"]
    resp = await owner.post("/api/users", json=NEW_USER)
    assert resp.json()["error"]["code"] == "csrf_failed"
    owner.headers["X-CSRF-Token"] = saved

    resp = await owner.post("/api/users", json={"email": 5})
    assert (resp.status_code, resp.json()["error"]["code"]) == (400, "validation_failed")
    assert (await owner.post("/api/users", json=NEW_USER)).status_code == 201


@pytest.mark.parametrize("role", ["sales", "office", "accountant"])
async def test_a2_03_a2_17_only_the_owner_manages_users(
    api: Api, signed_in: SignedIn, role: str
) -> None:
    c = await signed_in(f"{role}@example.test", role)
    for resp in (
        await c.get("/api/users"),
        await c.post("/api/users", json=NEW_USER),
        await c.patch("/api/users/00000000-0000-0000-0000-000000000000", json={"is_active": False}),
    ):
        assert resp.status_code == 403
        err = resp.json()["error"]
        assert err["code"] == "forbidden_role"
        assert err["details"]["permission"] == "users.manage"


# ---- users ---------------------------------------------------------------------------------------


async def test_a2_17_owner_lists_users_without_secrets(api: Api, signed_in: SignedIn) -> None:
    owner = await signed_in("owner@example.test", "owner")
    await api.make_user("sales@example.test")
    resp = await owner.get("/api/users")
    assert resp.status_code == 200
    body = resp.json()
    assert body["total"] == 2
    assert {u["email"] for u in body["items"]} == {"owner@example.test", "sales@example.test"}
    text = resp.text.lower()
    for forbidden in ("hash", "failed_login", "locked_until", "argon2"):
        assert forbidden not in text


async def test_a2_16_create_user_and_sign_in_with_the_temporary_password(
    api: Api, signed_in: SignedIn
) -> None:
    owner = await signed_in("owner@example.test", "owner")
    resp = await owner.post("/api/users", json={**NEW_USER, "email": "  New.Person@Example.TEST "})
    assert resp.status_code == 201
    body = resp.json()
    assert body["email"] == "new.person@example.test"
    assert body["must_change_password"] is True
    assert body["is_active"] is True
    assert NEW_USER["temporary_password"] not in resp.text
    (row,) = await api.sql(
        "select password_hash from users where email = 'new.person@example.test'"
    )
    assert row[0].startswith("$argon2id$")
    assert NEW_USER["temporary_password"] not in row[0]
    async with api.client() as c:
        resp = await api.login(c, "new.person@example.test", NEW_USER["temporary_password"])
        assert resp.status_code == 200
        assert resp.json()["user"]["role"] == "office"
    dup = await owner.post("/api/users", json={**NEW_USER, "email": "NEW.PERSON@example.test"})
    assert dup.status_code == 400
    err = dup.json()["error"]
    assert err["code"] == "validation_failed"
    assert [f["field"] for f in err["details"]["fields"]] == ["email"]


async def test_a2_16_create_user_validation(api: Api, signed_in: SignedIn) -> None:
    owner = await signed_in("owner@example.test", "owner")
    resp = await owner.post(
        "/api/users",
        json={
            **NEW_USER,
            "email": "not-an-email",
            "phone": "12345",
            "temporary_password": "lakshmi12345",
        },
    )
    assert resp.status_code == 400
    fields = {f["field"] for f in resp.json()["error"]["details"]["fields"]}
    assert fields == {"email", "phone", "temporary_password"}
    assert "lakshmi12345" not in resp.text
    assert len(await api.sql("select 1 from users")) == 1


async def test_a2_18_role_change_ends_sessions_and_changes_permissions(
    api: Api, signed_in: SignedIn
) -> None:
    owner = await signed_in("owner@example.test", "owner")
    sales = await signed_in("sales@example.test", "sales")
    (row,) = await api.sql("select id from users where email = 'sales@example.test'")
    resp = await owner.patch(
        f"/api/users/{row[0]}", json={"role": "accountant", "full_name": "  New Name "}
    )
    assert resp.status_code == 200
    assert resp.json()["role"] == "accountant"
    assert resp.json()["full_name"] == "New Name"
    assert (await sales.get("/api/me")).status_code == 401
    async with api.client() as c:
        me = (await api.login(c, "sales@example.test")).json()["user"]
    assert me["role"] == "accountant"
    assert me["permissions"] == permissions_for("accountant")
    missing = await owner.patch(
        "/api/users/00000000-0000-0000-0000-000000000000", json={"role": "sales"}
    )
    assert (missing.status_code, missing.json()["error"]["code"]) == (404, "not_found")
    del owner.headers["X-CSRF-Token"]
    assert (await owner.patch(f"/api/users/{row[0]}", json={"role": "sales"})).status_code == 403


async def test_a2_19_reset_password(api: Api, signed_in: SignedIn) -> None:
    owner = await signed_in("owner@example.test", "owner")
    await signed_in("sales@example.test", "sales")
    async with api.client() as second:
        await api.login(second, "sales@example.test")
    (row,) = await api.sql("select id from users where email = 'sales@example.test'")
    assert len(await api.sql("select 1 from sessions where user_id = :u", u=row[0])) == 2
    await api.sql(
        "update users set failed_login_count = 3, must_change_password = false,"
        " locked_until = now() + interval '10 minutes' where id = :u",
        u=row[0],
    )

    weak = await owner.patch(f"/api/users/{row[0]}", json={"reset_password": "password1234"})
    assert weak.status_code == 400
    assert weak.json()["error"]["details"]["fields"][0]["field"] == "reset_password"
    assert "password1234" not in weak.text
    assert len(await api.sql("select 1 from sessions where user_id = :u", u=row[0])) == 2

    new = "Copper-Meadow-Orbit-3141"
    resp = await owner.patch(f"/api/users/{row[0]}", json={"reset_password": new})
    assert resp.status_code == 200
    assert resp.json()["must_change_password"] is True
    assert new not in resp.text
    assert await api.sql("select 1 from sessions where user_id = :u", u=row[0]) == []
    assert (
        await api.sql("select failed_login_count, locked_until from users where id = :u", u=row[0])
    )[0] == (0, None)
    async with api.client() as c:
        assert (await api.login(c, "sales@example.test", STRONG)).status_code == 401
        assert (await api.login(c, "sales@example.test", new)).status_code == 200


# ---- last-owner guard ----------------------------------------------------------------------------


async def _id(api: Api, email: str) -> str:
    return str((await api.sql("select id from users where email = :e", e=email))[0][0])


async def test_a2_05_a2_20_sole_owner_is_protected(api: Api, signed_in: SignedIn) -> None:
    owner = await signed_in("owner@example.test", "owner")
    me = await _id(api, "owner@example.test")
    for payload, reason in (({"is_active": False}, "self"), ({"role": "sales"}, "last_owner")):
        resp = await owner.patch(f"/api/users/{me}", json=payload)
        assert resp.status_code == 409
        err = resp.json()["error"]
        assert err["code"] == "owner_protected"
        assert err["details"]["reason"] == reason
    (row,) = await api.sql("select role, is_active from users")
    assert row == ("owner", True)
    assert (await owner.get("/api/me")).status_code == 200


async def test_a2_20_two_owners(api: Api, signed_in: SignedIn) -> None:
    first = await signed_in("owner1@example.test", "owner")
    await api.make_user("owner2@example.test", "owner")
    one, two = await _id(api, "owner1@example.test"), await _id(api, "owner2@example.test")
    # an owner cannot deactivate themselves even when another owner exists
    resp = await first.patch(f"/api/users/{one}", json={"is_active": False})
    assert (resp.status_code, resp.json()["error"]["details"]["reason"]) == (409, "self")
    # the other owner can be deactivated while this one stays
    assert (await first.patch(f"/api/users/{two}", json={"is_active": False})).status_code == 200
    # ...and brought back, then demoted while the first stays an owner
    assert (await first.patch(f"/api/users/{two}", json={"is_active": True})).status_code == 200
    assert (await first.patch(f"/api/users/{two}", json={"role": "office"})).status_code == 200
    resp = await first.patch(f"/api/users/{one}", json={"role": "sales"})
    assert (resp.status_code, resp.json()["error"]["details"]["reason"]) == (409, "last_owner")


async def test_a2_28_concurrent_demotions_never_leave_no_owner(api: Api) -> None:
    for round_no in range(10):
        await api.sql("delete from sessions")
        await api.sql("delete from users")
        await api.make_user("a@example.test", "owner")
        await api.make_user("b@example.test", "owner")
        a, b = api.client(), api.client()
        await api.login(a, "a@example.test")
        await api.login(b, "b@example.test")
        ida, idb = await _id(api, "a@example.test"), await _id(api, "b@example.test")
        r1, r2 = await asyncio.gather(
            a.patch(f"/api/users/{idb}", json={"role": "sales"}),
            b.patch(f"/api/users/{ida}", json={"role": "sales"}),
        )
        codes = sorted(r.status_code for r in (r1, r2))
        # the loser is refused: 409 at the lock, 403 if it lost the owner role while waiting,
        # or 401 if its session already ended
        assert codes[0] == 200 and codes[1] in (401, 403, 409), f"round {round_no}: {codes}"
        owners = await api.sql("select 1 from users where role = 'owner' and is_active")
        assert len(owners) == 1
        await a.aclose()
        await b.aclose()


async def test_a2_28_waiting_demotion_sees_the_committed_change(api: Api) -> None:
    """Deterministic version: a request waits on the owner lock while another transaction
    demotes the second owner; when that commits, the waiting request must refuse (409)."""
    await api.make_user("a@example.test", "owner")
    await api.make_user("b@example.test", "owner")
    a = api.client()
    await api.login(a, "a@example.test")
    ida = await _id(api, "a@example.test")
    async with api.maker() as other:
        await other.execute(text("select id from users where role = 'owner' for update"))
        await other.execute(text("update users set role = 'sales' where email = 'b@example.test'"))
        waiting = asyncio.create_task(a.patch(f"/api/users/{ida}", json={"role": "sales"}))
        await asyncio.sleep(0.5)
        assert not waiting.done(), "the request did not wait for the owner lock"
        await other.commit()
    resp = await waiting
    assert resp.status_code == 409
    assert resp.json()["error"]["details"]["reason"] == "last_owner"
    assert (await api.sql("select role from users where email = 'a@example.test'"))[0][0] == "owner"
    await a.aclose()


async def test_a2_14_last_seen_is_refreshed_when_stale(api: Api, signed_in: SignedIn) -> None:
    c = await signed_in("sales@example.test")
    await api.sql("update sessions set last_seen_at = now() - interval '1 hour'")
    assert (await c.get("/api/me")).status_code == 200
    (row,) = await api.sql("select now() - last_seen_at from sessions")
    assert row[0] < timedelta(minutes=1)


async def test_a2_12_overlong_passwords_are_refused_before_hashing(
    api: Api, signed_in: SignedIn
) -> None:
    async with api.client() as c:
        resp = await c.post(
            "/api/auth/login", json={"email": "a@example.test", "password": "x" * 300}
        )
    assert resp.status_code == 400
    owner = await signed_in("owner@example.test", "owner")
    resp = await owner.post("/api/users", json={**NEW_USER, "temporary_password": "Aa1-" * 80})
    assert resp.status_code == 400
    assert len(await api.sql("select 1 from users")) == 1


async def test_a2_20_an_owner_demoted_while_waiting_is_refused(api: Api) -> None:
    """Actor staleness: the acting owner loses the role while the request waits for the lock."""
    await api.make_user("a@example.test", "owner")
    await api.make_user("b@example.test", "owner")
    a = api.client()
    await api.login(a, "a@example.test")
    idb = await _id(api, "b@example.test")
    async with api.maker() as other:
        await other.execute(text("select id from users where role = 'owner' for update"))
        await other.execute(text("update users set role = 'sales' where email = 'a@example.test'"))
        waiting = asyncio.create_task(a.patch(f"/api/users/{idb}", json={"full_name": "Renamed"}))
        await asyncio.sleep(0.5)
        await other.commit()
    resp = await waiting
    assert resp.status_code in (401, 403)
    assert (await api.sql("select full_name from users where email = 'b@example.test'"))[0][
        0
    ] == "Sample Person"
    await a.aclose()


@pytest.mark.parametrize("blank", ["", "   ", "\t", " \n "])
async def test_a2_37_blank_full_name_is_a_400(api: Api, signed_in: SignedIn, blank: str) -> None:
    owner = await signed_in("owner@example.test", "owner")
    resp = await owner.post("/api/users", json={**NEW_USER, "full_name": blank})
    assert resp.status_code == 400
    err = resp.json()["error"]
    assert err["code"] == "validation_failed"
    assert "full_name" in {f["field"] for f in err["details"]["fields"]}
    assert len(await api.sql("select 1 from users")) == 1

    await api.make_user("sales@example.test", "sales", full_name="Keep Me")
    uid = await _id(api, "sales@example.test")
    resp = await owner.patch(f"/api/users/{uid}", json={"full_name": blank})
    assert resp.status_code == 400
    assert "full_name" in {f["field"] for f in resp.json()["error"]["details"]["fields"]}
    assert (await api.sql("select full_name from users where id = :i", i=uid))[0][0] == "Keep Me"


async def test_a2_37_padded_full_name_is_saved_stripped(api: Api, signed_in: SignedIn) -> None:
    owner = await signed_in("owner@example.test", "owner")
    resp = await owner.post("/api/users", json={**NEW_USER, "full_name": "  Asha Rao  "})
    assert resp.status_code == 201
    assert resp.json()["full_name"] == "Asha Rao"
    resp = await owner.patch(f"/api/users/{resp.json()['id']}", json={"full_name": " Asha K Rao "})
    assert resp.json()["full_name"] == "Asha K Rao"
