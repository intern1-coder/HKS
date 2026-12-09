"""A3 cases that store files: image upload, resize, metadata, delete. Need the Compose SeaweedFS."""

import io
import uuid
from collections.abc import AsyncIterator, Awaitable, Callable
from typing import Any

import httpx
import pytest
from PIL import Image
from support import Api
from test_a3_catalog import fields, make_category, make_product

import app.storage as storage
from app.config import get_settings

pytestmark = pytest.mark.s3

SignedIn = Callable[..., Awaitable[httpx.AsyncClient]]


def picture(size: tuple[int, int], fmt: str = "JPEG", mode: str = "RGB", **save: Any) -> bytes:
    buf = io.BytesIO()
    Image.new(mode, size, (200, 30, 30) if mode == "RGB" else (200, 30, 30, 0)).save(
        buf, fmt, **save
    )
    return buf.getvalue()


def keys_in_bucket(prefix: str) -> list[str]:
    s3 = storage.s3_client()
    out = s3.list_objects_v2(Bucket=get_settings().s3_bucket_catalog, Prefix=prefix)
    return [o["Key"] for o in out.get("Contents", [])]


def stored(key: str) -> bytes:
    body = storage.s3_client().get_object(Bucket=get_settings().s3_bucket_catalog, Key=key)["Body"]
    data: bytes = body.read()
    return data


@pytest.fixture
async def office(api: Api, signed_in: SignedIn) -> AsyncIterator[httpx.AsyncClient]:
    c = await signed_in("office@example.test", "office")
    yield c
    # leave the bucket clean whatever the test did
    rows = await api.sql("select storage_path from product_images")
    storage.delete_catalog_objects([r[0] for r in rows])


async def upload(
    c: httpx.AsyncClient, product_id: str, data: bytes, name: str = "p.jpg"
) -> httpx.Response:
    return await c.post(
        f"/api/products/{product_id}/images", files={"file": (name, data, "image/jpeg")}
    )


async def product(c: httpx.AsyncClient) -> dict[str, Any]:
    cat = await make_category(c)
    return await make_product(c, cat["id"])


async def test_a3_03_upload_resizes_and_serves(api: Api, office: httpx.AsyncClient) -> None:
    prod = await product(office)
    resp = await upload(office, prod["id"], picture((4000, 3000)))
    assert resp.status_code == 201, resp.text
    image = resp.json()
    assert set(image) == {"id", "url", "alt_text", "sort_order"}
    assert image["sort_order"] == 0
    assert image["alt_text"] == "SS 304 Round Pipe"
    key = f"products/{prod['id']}/{image['id']}.jpg"
    assert keys_in_bucket(f"products/{prod['id']}/") == [key]
    assert image["url"].endswith(f"/lakshmi-catalog/{key}")
    data = stored(key)
    with Image.open(io.BytesIO(data)) as img:
        assert img.format == "JPEG"
        assert img.size == (1600, 1200)
    # the url serves the bytes with no session at all
    async with httpx.AsyncClient() as anon:
        got = await anon.get(image["url"])
    assert got.status_code == 200
    assert got.content == data
    (row,) = await api.sql("select storage_path from product_images")
    assert row[0] == key  # only the key is in the database
    detail = (await office.get(f"/api/products/{prod['id']}")).json()
    assert [i["id"] for i in detail["images"]] == [image["id"]]
    assert detail["thumbnail_url"] == image["url"]
    listed = (await office.get("/api/products")).json()["items"][0]
    assert listed["thumbnail_url"] == image["url"]


async def test_a3_16_formats_metadata_and_order(api: Api, office: httpx.AsyncClient) -> None:
    prod = await product(office)
    # transparent PNG is flattened onto white
    png = await upload(office, prod["id"], picture((300, 200), "PNG", "RGBA"), "t.png")
    assert png.status_code == 201
    with Image.open(io.BytesIO(stored(f"products/{prod['id']}/{png.json()['id']}.jpg"))) as img:
        assert img.format == "JPEG"
        r, g, b = img.convert("RGB").getpixel((150, 100))
        assert min(r, g, b) > 240, "transparent pixels were not flattened to white"
    # EXIF GPS and orientation 6 (rotate): the stored file is upright and carries no EXIF
    src = Image.new("RGB", (400, 100), (10, 120, 10))
    exif = Image.Exif()
    exif[0x0112] = 6
    gps = exif.get_ifd(0x8825)
    gps[1] = "N"
    gps[2] = (12.0, 18.0, 0.0)
    buf = io.BytesIO()
    src.save(buf, "JPEG", exif=exif)
    assert b"Exif" in buf.getvalue()
    jpg = await upload(office, prod["id"], buf.getvalue())
    assert jpg.status_code == 201
    out = stored(f"products/{prod['id']}/{jpg.json()['id']}.jpg")
    with Image.open(io.BytesIO(out)) as img:
        assert img.size == (100, 400)  # rotated upright
        assert len(img.getexif()) == 0
        assert not img.getexif().get_ifd(0x8825)
    assert b"Exif" not in out
    # a small picture is not enlarged; WebP is accepted
    small = await upload(office, prod["id"], picture((800, 600), "WEBP"), "s.webp")
    assert small.status_code == 201
    with Image.open(io.BytesIO(stored(f"products/{prod['id']}/{small.json()['id']}.jpg"))) as img:
        assert img.size == (800, 600)
    assert [
        i["sort_order"] for i in (await office.get(f"/api/products/{prod['id']}")).json()["images"]
    ] == [0, 1, 2]
    detail = (await office.get(f"/api/products/{prod['id']}")).json()
    assert [i["id"] for i in detail["images"]] == [
        png.json()["id"],
        jpg.json()["id"],
        small.json()["id"],
    ]


async def test_a3_16_too_many_pixels_is_refused(office: httpx.AsyncClient, api: Api) -> None:
    prod = await product(office)
    big = picture((8000, 6500), "PNG")  # 52 megapixels of one colour compresses to a few KB
    assert len(big) < 10 * 1024 * 1024
    resp = await upload(office, prod["id"], big, "big.png")
    assert resp.status_code == 400 and fields(resp) == {"file"}
    assert await api.sql("select 1 from product_images") == []
    assert keys_in_bucket(f"products/{prod['id']}/") == []


async def test_a3_18_delete_image(api: Api, office: httpx.AsyncClient, signed_in: SignedIn) -> None:
    prod = await product(office)
    a = (await upload(office, prod["id"], picture((100, 80)))).json()
    b = (await upload(office, prod["id"], picture((120, 90)))).json()
    sales = await signed_in("sales@example.test", "sales")
    denied = await sales.delete(f"/api/images/{a['id']}")
    assert denied.status_code == 403
    assert len(keys_in_bucket(f"products/{prod['id']}/")) == 2
    assert (await office.delete(f"/api/images/{a['id']}")).status_code == 204
    assert keys_in_bucket(f"products/{prod['id']}/") == [f"products/{prod['id']}/{b['id']}.jpg"]
    detail = (await office.get(f"/api/products/{prod['id']}")).json()
    assert [i["id"] for i in detail["images"]] == [b["id"]]
    assert detail["thumbnail_url"] == b["url"]
    gone = await office.delete(f"/api/images/{a['id']}")
    assert (gone.status_code, gone.json()["error"]["code"]) == (404, "not_found")
    unknown = await office.delete(f"/api/images/{uuid.uuid4()}")
    assert unknown.status_code == 404


async def test_a3_14_delete_product_removes_its_files(api: Api, office: httpx.AsyncClient) -> None:
    prod = await product(office)
    for size in ((100, 80), (110, 80)):
        assert (await upload(office, prod["id"], picture(size))).status_code == 201
    assert len(keys_in_bucket(f"products/{prod['id']}/")) == 2
    assert (await office.delete(f"/api/products/{prod['id']}")).status_code == 204
    assert keys_in_bucket(f"products/{prod['id']}/") == []
    assert await api.sql("select 1 from product_images") == []
    assert (await office.delete(f"/api/products/{prod['id']}")).status_code == 404


async def test_a3_30_multi_picture_jpeg_upload(api: Api, office: httpx.AsyncClient) -> None:
    prod = await product(office)
    base = Image.new("RGB", (640, 480), (20, 80, 160))
    buf = io.BytesIO()
    base.save(buf, "MPO", save_all=True, append_images=[Image.new("RGB", (320, 240), "red")])
    resp = await upload(office, prod["id"], buf.getvalue(), "phone.jpg")
    assert resp.status_code == 201, resp.text
    key = f"products/{prod['id']}/{resp.json()['id']}.jpg"
    with Image.open(io.BytesIO(stored(key))) as img:
        assert img.format == "JPEG"
        assert img.size == (640, 480)
