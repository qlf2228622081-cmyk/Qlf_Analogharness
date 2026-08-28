"""Geometry helpers for top-metal power-pin access."""


def compact_power_stack_shape(x_lo, y_lo, x_hi, y_hi):
    """Compact only a laterally wide power bus to a centered square landing.

    Vertical power rails are useful routing access and do not span adjacent
    source terminals in the failure mode this helper addresses, so preserve
    them exactly.
    """

    if x_lo >= x_hi or y_lo >= y_hi:
        raise ValueError("power pin shape must have positive width and height")
    width = x_hi - x_lo
    height = y_hi - y_lo
    if width <= height:
        return [x_lo, y_lo, x_hi, y_hi]
    side = height
    center_x = (x_lo + x_hi) // 2
    center_y = (y_lo + y_hi) // 2
    compact_x_lo = center_x - side // 2
    compact_y_lo = center_y - side // 2
    return [
        compact_x_lo,
        compact_y_lo,
        compact_x_lo + side,
        compact_y_lo + side,
    ]
