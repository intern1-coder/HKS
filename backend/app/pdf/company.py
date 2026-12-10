"""Company details and fixed texts printed on quotations, as on the owner's reference PDFs (D59).

The `settings` screen makes them editable in A6.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class Company:
    name: str = "Lakshmi Enterprises"
    phone: str = "9784656493"
    address: tuple[str, str] = (
        "2844, Halladakeri Main Rd, Lashkar Mohalla,",
        "Mandi Mohalla, Mysuru, Karnataka 570001",
    )
    email: str = "lakshmienterprises8998@gmail.com"
    note: tuple[str, ...] = (
        "Pipe and rod amounts are finalized after weighing at delivery.",
        "Rates are valid for 15 days.",
    )
    terms: tuple[str, ...] = (
        "Please verify grade, size and quantity before confirming the order.",
        "Delivery timelines are subject to stock availability.",
        "Order confirmation is subject to acceptance of this quotation.",
    )


COMPANY = Company()
