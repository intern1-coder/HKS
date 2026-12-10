"""Company details and fixed texts printed on quotations.

PLACEHOLDERS: the contact details are made up. The owner provides the real ones (D27) and the
`settings` screen makes them editable in A6. The note is the wording of D52. The terms are those of
the supplied template without its delivery line (no delivery step, D48).
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class Company:
    name: str = "Lakshmi Enterprises"
    phone: str = "+91 90000 00000"
    address: tuple[str, str] = ("Sample Address Line, Sample Road,", "Mysuru, Karnataka 570000")
    email: str = "office@example.test"
    note: tuple[str, ...] = (
        "Pipe and rod amounts are final after weighing (kg.gm) when the bill is made.",
        "Rates are valid for 15 days.",
    )
    terms: tuple[str, ...] = (
        "Please verify grade, size and quantity before confirming the order.",
        "Order confirmation is subject to acceptance of this quotation.",
    )


COMPANY = Company()
