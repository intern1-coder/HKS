"""Password policy for passwords the owner sets (temporary and reset passwords).

Returns reasons only; a reason never repeats the password.
"""

import re

MIN_LENGTH = 12
MIN_DISTINCT = 6

# Fragments no staff password may contain, compared after lower-casing and dropping separators.
BANNED_FRAGMENTS = (
    "password",
    "lakshmi",
    "harekrishna",
    "admin",
    "qwerty",
    "letmein",
    "welcome",
    "changeme",
    "123456",
    "abcdef",
    "iloveyou",
)


def _squash(value: str) -> str:
    return re.sub(r"[^a-z0-9]", "", value.lower())


def password_problems(password: str, *, email: str | None = None) -> list[str]:
    found: list[str] = []
    if len(password) < MIN_LENGTH:
        found.append(f"must be at least {MIN_LENGTH} characters")
    squashed = _squash(password)
    if any(fragment in squashed for fragment in BANNED_FRAGMENTS):
        found.append("contains a common or default word")
    if len(set(password)) < MIN_DISTINCT:
        found.append(f"must use at least {MIN_DISTINCT} different characters")
    if email:
        local = _squash(email.split("@", 1)[0])
        if len(local) >= 3 and local in squashed:
            found.append("must not contain the email name")
    return found
