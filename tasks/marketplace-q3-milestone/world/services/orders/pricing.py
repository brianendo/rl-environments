"""Customer-facing price displays."""
from __future__ import annotations

from libs.money import Money

from services.orders.payouts import PLATFORM_FEE_BPS


def fee_preview(amount: Money, fee_bps: int = PLATFORM_FEE_BPS) -> Money:
    """Conservative fee estimate shown at checkout.

    Estimates round down so we never show a customer a fee higher than what
    is ultimately charged (see the money package README).
    """
    return amount.percent_of(fee_bps)
