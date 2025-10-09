"""Fee and margin calculations."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(slots=True)
class FeeSummary:
    gross: float
    fee_rate: float
    ship_cost: float
    net_after_fees: float
    net_after_shipping: float

    @property
    def fees(self) -> float:
        return self.gross * self.fee_rate


def estimate_net_proceeds(price: float, fee_rate: float, ship_cost: float) -> FeeSummary:
    gross = float(price)
    net_after_fees = gross * (1 - fee_rate)
    net_after_shipping = net_after_fees - ship_cost
    return FeeSummary(
        gross=gross,
        fee_rate=fee_rate,
        ship_cost=ship_cost,
        net_after_fees=net_after_fees,
        net_after_shipping=net_after_shipping,
    )


def margin_vs_target(net_after_shipping: float, apple_price: float) -> float:
    return float(net_after_shipping - apple_price)


__all__ = ["FeeSummary", "estimate_net_proceeds", "margin_vs_target"]
