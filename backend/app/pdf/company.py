"""Company details and fixed texts printed on quotations, as on the owner's reference PDFs (D59).

The details stay fixed. Settings only chooses which of them a PDF prints (`show_*`, D60).
"""

from dataclasses import dataclass, replace
from typing import Protocol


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
    show_name: bool = True
    show_address: bool = True
    show_phone: bool = True
    show_email: bool = True
    terms: tuple[str, ...] = (
        "Please verify grade, size and quantity before confirming the order.",
        "Delivery timelines are subject to stock availability.",
        "Order confirmation is subject to acceptance of this quotation.",
    )


COMPANY = Company()


class DisplaySwitches(Protocol):
    show_company_name: bool
    show_address: bool
    show_phone: bool
    show_email: bool


def with_switches(switches: DisplaySwitches) -> Company:
    """The fixed company details with the owner's print switches from Settings."""
    return replace(
        COMPANY,
        show_name=switches.show_company_name,
        show_address=switches.show_address,
        show_phone=switches.show_phone,
        show_email=switches.show_email,
    )
