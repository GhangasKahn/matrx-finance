"""Cash-flow-neutral returns with a same-flow, frictionless BTC shadow."""

from decimal import Decimal, localcontext

from .values import ValidationError, amount, decimal_text, fields, timestamp


def benchmark(points: list[dict]) -> dict:
    """NAV is after the flow; each flow occurs at its observation's BTC price.

    The first NAV is opening capital and its flow must be zero. Every later
    contribution/redemption requires a contemporaneous NAV observation. Full
    liquidation ends a series; restart it rather than inventing a unit price.
    """
    if not isinstance(points, list) or not points:
        raise ValidationError("At least one NAV observation is required")
    rows = []
    previous_at = None
    with localcontext() as ctx:
        ctx.prec = 60
        units = initial_btc = shadow_btc = None
        for index, point in enumerate(points):
            fields(point, {"at", "nav_usd", "btc_usd", "external_flow_usd"})
            at = timestamp(point["at"])
            if previous_at is not None and at <= previous_at:
                raise ValidationError("NAV observations must be strictly chronological")
            nav = amount(point["nav_usd"], positive=True)
            btc = amount(point["btc_usd"], positive=True)
            flow = amount(point["external_flow_usd"])
            if index == 0:
                if flow:
                    raise ValidationError("First NAV is opening capital; first external flow must be 0")
                units, initial_btc, shadow_btc = nav, btc, nav / btc
                unit_nav = Decimal(1)
            else:
                pre_flow_nav = nav - flow
                if pre_flow_nav <= 0:
                    raise ValidationError("NAV before flow must be positive")
                unit_nav = pre_flow_nav / units
                units += flow / unit_nav
                if shadow_btc is not None:
                    shadow_btc += flow / btc
                    if shadow_btc < 0:
                        # An investor can withdraw more than the shadow holds.
                        # A negative hypothetical BTC holding would imply borrowing.
                        shadow_btc = None
            relative_growth = unit_nav * initial_btc / btc
            rows.append({
                "at": at, "nav_usd": decimal_text(nav), "external_flow_usd": decimal_text(flow),
                "units": decimal_text(units), "unit_nav_usd": decimal_text(unit_nav),
                "usd_time_weighted_return": decimal_text(unit_nav - 1),
                "btc_relative_return": decimal_text(relative_growth - 1),
                "active_log_return": decimal_text(relative_growth.ln()),
                "btc_shadow_nav_usd": decimal_text(shadow_btc * btc) if shadow_btc is not None else None,
                "btc_shadow_status": "funded" if shadow_btc is not None else "exhausted",
            })
            previous_at = at
    return {
        "schema_version": 1, "mode": "read_only", "live_enabled": False,
        "flow_timing": "end_of_interval_at_observed_nav_and_btc_price",
        "shadow_costs": "frictionless; not an executable portfolio",
        "points": rows,
    }
