from refurbarb.fees import estimate_net_proceeds, margin_vs_target


def test_estimate_net_proceeds():
    summary = estimate_net_proceeds(1000.0, 0.12, 25.0)
    assert round(summary.net_after_fees, 2) == 880.0
    assert round(summary.net_after_shipping, 2) == 855.0
    assert round(summary.fees, 2) == 120.0


def test_margin_vs_target():
    summary = estimate_net_proceeds(900.0, 0.1, 20.0)
    margin = margin_vs_target(summary.net_after_shipping, 700.0)
    assert round(margin, 2) == round(summary.net_after_shipping - 700.0, 2)
