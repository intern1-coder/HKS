"""Page layout numbers shared by the quotation and the bill PDF, and the logo slot (D61).

Change the row counts here and nothing else; both PDFs read them.
"""

import base64
from pathlib import Path

PDF_DIR = Path(__file__).parent

# Rows on page 1 of a PDF with more than one page. Fixed.
ROWS_ON_PAGE_1 = 12
# Rows on page 2 and every later page. The owner tunes this between 16 and 18; the row height on
# those pages shrinks as far as it must for them to end above the footer.
ROWS_ON_LATER_PAGES = 16
LATER_PAGES_RANGE = (16, 18)
assert LATER_PAGES_RANGE[0] <= ROWS_ON_LATER_PAGES <= LATER_PAGES_RANGE[1]

# The owner's logo (the original is `docs/Lakshmi Enterprises Logo.png`; this copy is cropped and
# shrunk so a PDF stays small). Both PDFs print it. Set this to None to print no logo: the quotation
# then has nothing in the slot and the bill shows its drawn LE monogram. PNG or SVG.
LOGO_FILE: Path | None = PDF_DIR / "assets" / "logo.png"


def logo_uri(path: Path | None = None) -> str | None:
    """The logo as a data URI for the templates, or None when there is no logo file."""
    path = path if path is not None else LOGO_FILE
    if path is None:
        return None
    kind = {".png": "image/png", ".svg": "image/svg+xml"}[path.suffix.lower()]
    return f"data:{kind};base64,{base64.b64encode(path.read_bytes()).decode()}"
