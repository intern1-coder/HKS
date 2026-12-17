"""A2-29 to A2-34 and A2-36: change password and the forced change of a temporary password."""

import asyncio
from collections.abc import Awaitable, Callable

import httpx
from sqlalchemy import text
from support import STRONG, Api

SignedIn = Callable[..., Awaitable[httpx.AsyncClient]]
NEW = "Walnut-Prairie-Lantern-902"


async def _two_sessions(
    api: Api, email: str = "sales@example.test"
) -> tuple[httpx.AsyncClient, httpx.AsyncClient]:
    await api.make_user(email, "sales")
    a, b = api.client(), api.client()
    assert (await api.login(a, email)).status_code == 200
    assert (await api.login(b, email)).status_code == 200
    return a, b


async def test_a2_29_change_password(api: Api) -> None:
    a, b = await _two_sessions(api)
    (before,) = await api.sql("select password_hash from users")
    resp = await a.post(
        "/api/auth/change-password", json={"current_password": STRONG, "new_password": NEW}
    )
    assert resp.status_code == 204
    assert resp.content == b""
    (after,) = await api.sql(
        "select password_hash, must_change_password, failed_login_count from users"
    )
    assert after[0] != before[0] and after[0].startswith("$argon2id$")
    assert NEW not in after[0]
    assert (after[1], after[2]) == (False, 0)
    assert (await a.get("/api/me")).status_code == 200  # this session stays
    assert (await b.get("/api/me")).status_code == 401  # the other one ends
    assert len(await api.sql("select 1 from sessions")) == 1
    async with api.client() as c:
        assert (await api.login(c, "sales@example.test", STRONG)).status_code == 401
        assert (await api.login(c, "sales@example.test", NEW)).status_code == 200


async def test_a2_30_wrong_current_password_counts_towards_the_lockout(api: Api) -> None:
    a, b = await _two_sessions(api)
    (before,) = await api.sql("select password_hash from users")
    for _ in range(5):
        resp = await a.post(
            "/api/auth/change-password",
            json={"current_password": "wrong-password-1", "new_password": NEW},
        )
        assert resp.status_code == 400
        err = resp.json()["error"]
        assert err["code"] == "validation_failed"
        assert [f["field"] for f in err["details"]["fields"]] == ["current_password"]
        assert "wrong-password-1" not in resp.text
    resp = await a.post(
        "/api/auth/change-password", json={"current_password": STRONG, "new_password": NEW}
    )
    assert resp.status_code == 423
    assert resp.json()["error"]["code"] == "account_locked"
    (after,) = await api.sql("select password_hash from users")
    assert after == before
    assert len(await api.sql("select 1 from sessions")) == 2
    assert (await b.get("/api/me")).status_code == 200
    async with api.client() as c:  # the lock also stops sign-in
        assert (await api.login(c, "sales@example.test", STRONG)).status_code == 423


async def test_a2_31_new_password_rules(api: Api) -> None:
    a, b = await _two_sessions(api)
    (before,) = await api.sql("select password_hash from users")
    cases = {
        "lakshmi12345": "new_password",
        "short": "new_password",
        STRONG: "new_password",  # the same as the current one
        "Aa1-" * 80: "new_password",  # over 256 characters
    }
    for new, field in cases.items():
        resp = await a.post(
            "/api/auth/change-password", json={"current_password": STRONG, "new_password": new}
        )
        assert resp.status_code == 400, new
        err = resp.json()["error"]
        assert err["code"] == "validation_failed"
        assert field in {f["field"] for f in err["details"]["fields"]}
        assert new not in resp.text
    missing = await a.post("/api/auth/change-password", json={"current_password": STRONG})
    assert missing.status_code == 400
    assert [f["field"] for f in missing.json()["error"]["details"]["fields"]] == ["new_password"]
    assert (await api.sql("select password_hash from users"))[0] == before
    assert (await b.get("/api/me")).status_code == 200


async def test_a2_32_order_of_checks(api: Api) -> None:
    a, _ = await _two_sessions(api)
    async with api.client() as anon:
        resp = await anon.post("/api/auth/change-password", json={})
        assert (resp.status_code, resp.json()["error"]["code"]) == (401, "unauthenticated")
    saved = a.headers.pop("X-CSRF-Token")
    resp = await a.post("/api/auth/change-password", json={})
    assert (resp.status_code, resp.json()["error"]["code"]) == (403, "csrf_failed")
    a.headers["X-CSRF-Token"] = saved
    resp = await a.post("/api/auth/change-password", json={})
    assert (resp.status_code, resp.json()["error"]["code"]) == (400, "validation_failed")


async def test_a2_33_forced_change_blocks_every_other_route(api: Api) -> None:
    await api.make_user("owner@example.test", "owner")
    owner = api.client()
    await api.login(owner, "owner@example.test")
    temp = "Orchard-Saddle-Meteor-615"
    resp = await owner.post(
        "/api/users",
        json={
            "email": "office@example.test",
            "full_name": "Office Person",
            "role": "office",
            "temporary_password": temp,
        },
    )
    assert resp.status_code == 201 and resp.json()["must_change_password"] is True
    uid = resp.json()["id"]

    user = api.client()
    login = await api.login(user, "office@example.test", temp)
    assert login.status_code == 200
    assert login.json()["user"]["must_change_password"] is True

    blocked = [
        await user.get("/api/users"),
        await user.post("/api/users", json={}),
        await user.patch(f"/api/users/{uid}", json={"full_name": "X"}),
        await user.get("/api/enquiries"),  # a route that does not exist yet is simply 404
        await user.get("/api/dashboard"),
        await user.get("/api/settings"),
    ]
    for r in (*blocked[:3], *blocked[4:]):
        assert r.status_code == 403, r.text
        assert r.json()["error"]["code"] == "password_change_required"
    assert blocked[3].status_code == 404

    # 401 and csrf_failed come before the forced change
    async with api.client() as anon:
        assert (await anon.get("/api/users")).status_code == 401
    saved = user.headers.pop("X-CSRF-Token")
    assert (await user.post("/api/users", json={})).json()["error"]["code"] == "csrf_failed"
    user.headers["X-CSRF-Token"] = saved

    me = await user.get("/api/me")
    assert me.status_code == 200 and me.json()["must_change_password"] is True
    resp = await user.post(
        "/api/auth/change-password", json={"current_password": temp, "new_password": NEW}
    )
    assert resp.status_code == 204
    me = await user.get("/api/me")
    assert me.json()["must_change_password"] is False
    after = await user.get("/api/users")
    assert after.status_code == 403  # now the role decides
    assert after.json()["error"]["code"] == "forbidden_role"

    # a reset by the owner sets the flag again
    reset = await owner.patch(
        f"/api/users/{uid}", json={"reset_password": "Basil-Anchor-Violet-27"}
    )
    assert reset.status_code == 200
    again = api.client()
    login = await api.login(again, "office@example.test", "Basil-Anchor-Violet-27")
    assert login.json()["user"]["must_change_password"] is True
    assert (await again.get("/api/users")).json()["error"]["code"] == "password_change_required"
    assert (await again.post("/api/auth/logout")).status_code == 204


async def test_a2_34_flag_in_login_and_me(api: Api) -> None:
    await api.make_user("flagged@example.test", "sales", must_change=True)
    await api.make_user("plain@example.test", "sales")
    for email, expected in (("flagged@example.test", True), ("plain@example.test", False)):
        async with api.client() as c:
            login = await api.login(c, email)
            assert login.json()["user"]["must_change_password"] is expected
            assert (await c.get("/api/me")).json()["must_change_password"] is expected


async def test_a2_30_parallel_wrong_attempts_still_lock_the_account(api: Api) -> None:
    """Six wrong current passwords sent at the same moment from one session: the row lock must
    make every attempt see the real count (a stale copy would let them all count as the first)."""
    a, _ = await _two_sessions(api)
    body = {"current_password": "wrong-password-1", "new_password": NEW}
    results = await asyncio.gather(
        *[a.post("/api/auth/change-password", json=body) for _ in range(6)]
    )
    assert sorted(r.status_code for r in results) == [400, 400, 400, 400, 400, 423]
    (row,) = await api.sql("select locked_until is not null, failed_login_count from users")
    assert row == (True, 0)


async def test_a2_33_a_stale_actor_row_is_not_trusted(api: Api) -> None:
    """The row the guard loaded must be re-read under the lock: an owner demoting themselves
    while another owner commits a change to the same row must see that change."""
    await api.make_user("a@example.test", "owner")
    await api.make_user("b@example.test", "owner")
    a = api.client()
    await api.login(a, "a@example.test")
    ida = (await api.sql("select id from users where email = 'a@example.test'"))[0][0]
    async with api.maker() as other:
        await other.execute(text("select id from users where role = 'owner' for update"))
        await other.execute(
            text("update users set full_name = 'Changed Meanwhile' where id = :i"), {"i": ida}
        )
        waiting = asyncio.create_task(a.patch(f"/api/users/{ida}", json={"phone": "+919876543210"}))
        await asyncio.sleep(0.5)
        assert not waiting.done()
        await other.commit()
    assert (await waiting).json()["full_name"] == "Changed Meanwhile"
    await a.aclose()
