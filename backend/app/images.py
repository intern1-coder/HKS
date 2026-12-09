"""Product image processing: validate, strip metadata, flatten, resize, re-encode as JPEG.

The browser's file is never stored as sent. A decoded and re-encoded JPEG carries no EXIF (so no
GPS position or camera data), no embedded script and no surprises, and is at most 1600 px on its
longest side.
"""

import io

from PIL import Image, ImageOps, UnidentifiedImageError

MAX_UPLOAD_BYTES = 10 * 1024 * 1024
MAX_PIXELS = 50_000_000
MAX_SIDE = 1600
JPEG_QUALITY = 85
# MPO is a JPEG with extra pictures attached (many phone cameras write it); re-encoding keeps
# only the first picture.
ALLOWED_FORMATS = {"JPEG", "MPO", "PNG", "WEBP"}
NOT_AN_IMAGE = "must be a JPEG, PNG or WebP picture"


class ImageRejected(Exception):
    """The upload is not an acceptable picture; the message names the rule, never the content."""


def process_image(raw: bytes) -> bytes:
    if len(raw) > MAX_UPLOAD_BYTES:
        raise ImageRejected("is larger than 10 MB")
    try:
        img: Image.Image = Image.open(io.BytesIO(raw))
        if img.format not in ALLOWED_FORMATS:
            raise ImageRejected(NOT_AN_IMAGE)
        width, height = img.size
        if width < 1 or height < 1 or width * height > MAX_PIXELS:
            raise ImageRejected("has too many pixels (50 megapixels at most)")
        img.load()
        img = ImageOps.exif_transpose(img)
        if img.mode in ("RGBA", "LA") or "transparency" in img.info:
            rgba = img.convert("RGBA")
            flat = Image.new("RGB", rgba.size, (255, 255, 255))
            flat.paste(rgba, mask=rgba.getchannel("A"))
            img = flat
        else:
            img = img.convert("RGB")
        img.thumbnail((MAX_SIDE, MAX_SIDE), Image.Resampling.LANCZOS)  # never enlarges
        out = io.BytesIO()
        img.save(out, format="JPEG", quality=JPEG_QUALITY, optimize=True)
    except ImageRejected:
        raise
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError):
        raise ImageRejected(NOT_AN_IMAGE) from None
    return out.getvalue()
