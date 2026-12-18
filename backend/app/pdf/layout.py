"""Page layout numbers shared by the quotation and the bill PDF, and the logo slot (D61).

Change the row counts here and nothing else; both PDFs read them.
"""

import base64
from pathlib import Path

PDF_DIR = Path(__file__).parent

# Rows on page 1 of a PDF with more than one page. Fixed.
ROWS_ON_PAGE_1 = 12
# Rows on page 2 and every later page. The owner tunes this between 15 and 18; the row height on
# those pages shrinks as far as it must for them to end above the footer.
ROWS_ON_LATER_PAGES = 16
LATER_PAGES_RANGE = (15, 18)
assert LATER_PAGES_RANGE[0] <= ROWS_ON_LATER_PAGES <= LATER_PAGES_RANGE[1]

# The logo is not supplied yet. When it is, put the file in `app/pdf/assets/` and set this to its
# path (PNG or SVG). Until then no logo is printed: the quotation has nothing in the slot and the
# bill keeps its drawn LE monogram. A logo is a picture, so the owner must first allow it against
# the "no images" rule (D40, D61).
LOGO_FILE: Path | None = None


def logo_uri(path: Path | None = None) -> str | None:
    """The logo as a data URI for the templates, or None when there is no logo file."""
    path = path if path is not None else LOGO_FILE
    if path is None:
        return None
    kind = {".png": "image/png", ".svg": "image/svg+xml"}[path.suffix.lower()]
    return f"data:{kind};base64,{base64.b64encode(path.read_bytes()).decode()}"
