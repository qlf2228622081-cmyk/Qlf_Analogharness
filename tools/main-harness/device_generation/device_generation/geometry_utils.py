"""Small geometry helpers that do not depend on gdspy."""


def pick_shape_near_x_edge(shapes, edge="right"):
    if not shapes:
        raise ValueError("shapes must not be empty")
    if edge not in {"left", "right"}:
        raise ValueError(f"unsupported edge: {edge}")

    if edge == "right":
        return max(shapes, key=lambda shape: (shape[1][0], shape[2][0] - shape[1][0]))
    return min(shapes, key=lambda shape: (shape[2][0], -(shape[2][0] - shape[1][0])))


def pick_corner_for_pin(shapes, cell_x1, cell_x2, default_edge="right"):
    if not shapes:
        raise ValueError("shapes must not be empty")
    if default_edge not in {"left", "right"}:
        raise ValueError(f"unsupported default_edge: {default_edge}")

    left_shape = pick_shape_near_x_edge(shapes, edge="left")
    right_shape = pick_shape_near_x_edge(shapes, edge="right")
    left_gap = abs(left_shape[1][0] - cell_x1)
    right_gap = abs(cell_x2 - right_shape[2][0])
    if left_gap < right_gap:
        return "left"
    if right_gap < left_gap:
        return "right"
    return default_edge


def dogleg_around_horizontal_blocker(
    lower_shape,
    upper_shape,
    blocker_shape,
    width,
    spacing,
    side="left",
):
    """Return three rectangles joining lower/upper shapes around a wide blocker.

    Shapes use the Pin representation ``[layer, [xl, yl], [xh, yh]]``.
    The returned rectangles are ``[[xl, yl], [xh, yh]]`` pairs.
    """

    if width <= 0 or spacing < 0:
        raise ValueError("width must be positive and spacing must be non-negative")
    if side not in {"left", "right"}:
        raise ValueError(f"unsupported side: {side}")

    _, lower_ll, lower_ur = lower_shape
    _, upper_ll, upper_ur = upper_shape
    _, blocker_ll, blocker_ur = blocker_shape
    if lower_ur[1] > blocker_ll[1] or upper_ll[1] < blocker_ur[1]:
        raise ValueError("lower/upper shapes do not bracket the horizontal blocker")

    if side == "left":
        detour_x0 = min(lower_ll[0], upper_ll[0], blocker_ll[0]) - spacing - width
        detour_x1 = detour_x0 + width
        lower_arm = [[detour_x0, lower_ll[1]], [lower_ll[0] + width, lower_ur[1]]]
        upper_arm = [[detour_x0, upper_ll[1]], [upper_ll[0] + width, upper_ur[1]]]
    else:
        detour_x1 = max(lower_ur[0], upper_ur[0], blocker_ur[0]) + spacing + width
        detour_x0 = detour_x1 - width
        lower_arm = [[lower_ur[0] - width, lower_ll[1]], [detour_x1, lower_ur[1]]]
        upper_arm = [[upper_ur[0] - width, upper_ll[1]], [detour_x1, upper_ur[1]]]
    vertical = [[detour_x0, lower_ll[1]], [detour_x1, upper_ur[1]]]
    return [lower_arm, vertical, upper_arm]
