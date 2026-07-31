import math

from ._add import add_points
from ._format import js_num_to_str
from ._math import distance, interpolate_points, is_finite_number, polygon_centroid
from ._normalize import normalize_ring
from ._polygon import polygon_length


def from_circle(x, y, radius, to_shape, max_segment_length=10, string=True):
    return _from_shape(
        circle_points(x, y, radius),
        to_shape,
        circle_path(x, y, radius),
        2 * math.pi * radius,
        max_segment_length=max_segment_length,
        string=string,
    )


def to_circle(from_shape, x, y, radius, max_segment_length=10, string=True):
    interpolator = from_circle(
        x, y, radius, from_shape, max_segment_length=max_segment_length, string=string
    )
    return lambda t: interpolator(1 - t)


def from_rect(x, y, width, height, to_shape, max_segment_length=10, string=True):
    return _from_shape(
        rect_points(x, y, width, height),
        to_shape,
        rect_path(x, y, width, height),
        2 * width + 2 * height,
        max_segment_length=max_segment_length,
        string=string,
    )


def to_rect(from_shape, x, y, width, height, max_segment_length=10, string=True):
    interpolator = from_rect(
        x, y, width, height, from_shape,
        max_segment_length=max_segment_length, string=string,
    )
    return lambda t: interpolator(1 - t)


def _from_shape(
    from_fn, to_shape, original, perimeter, max_segment_length=10, string=True
):
    to_ring = normalize_ring(to_shape, max_segment_length)

    # Enforce max_segment_length on circle/rect perimeter too
    if (
        is_finite_number(perimeter)
        and len(to_ring) < perimeter / max_segment_length
    ):
        add_points(
            to_ring, math.ceil(perimeter / max_segment_length - len(to_ring))
        )

    from_ring = from_fn(to_ring)
    interpolator = interpolate_points(from_ring, to_ring, string)

    if string:
        return lambda t: original if t < 1e-4 else interpolator(t)

    return interpolator


def circle_points(x, y, radius):
    def points(ring):
        centroid = polygon_centroid(ring)
        perimeter = polygon_length(list(ring) + [ring[0]])
        starting_angle = math.atan2(
            ring[0][1] - centroid[1], ring[0][0] - centroid[0]
        )
        along = 0

        result = []
        for i, point in enumerate(ring):
            if i:
                along += distance(point, ring[i - 1])
            angle = starting_angle + 2 * math.pi * (
                along / perimeter if perimeter else i / len(ring)
            )
            result.append(
                [math.cos(angle) * radius + x, math.sin(angle) * radius + y]
            )
        return result

    return points


# TODO splice in exact corners?
def rect_points(x, y, width, height):
    def points(ring):
        centroid = polygon_centroid(ring)
        perimeter = polygon_length(list(ring) + [ring[0]])
        starting_angle = math.atan2(
            ring[0][1] - centroid[1], ring[0][0] - centroid[0]
        )
        along = 0

        if starting_angle < 0:
            starting_angle = 2 * math.pi + starting_angle

        starting_progress = starting_angle / (2 * math.pi)

        result = []
        for i, point in enumerate(ring):
            if i:
                along += distance(point, ring[i - 1])
            relative = _rect_point(
                (
                    starting_progress
                    + (along / perimeter if perimeter else i / len(ring))
                )
                % 1
            )
            result.append([x + relative[0] * width, y + relative[1] * height])
        return result

    return points


# TODO don't do this
def _rect_point(progress):
    if progress <= 1 / 8:
        return [1, 0.5 + progress * 4]
    if progress <= 3 / 8:
        return [1.5 - 4 * progress, 1]
    if progress <= 5 / 8:
        return [0, 2.5 - 4 * progress]
    if progress <= 7 / 8:
        return [4 * progress - 2.5, 0]
    return [1, 4 * progress - 3.5]


def circle_path(x, y, radius):
    l = js_num_to_str(x - radius) + "," + js_num_to_str(y)
    r = js_num_to_str(x + radius) + "," + js_num_to_str(y)
    pre = "A" + js_num_to_str(radius) + "," + js_num_to_str(radius) + ",0,1,1,"

    return "M" + l + pre + r + pre + l + "Z"


def rect_path(x, y, width, height):
    right = js_num_to_str(x + width)
    bottom = js_num_to_str(y + height)
    x_str = js_num_to_str(x)
    y_str = js_num_to_str(y)

    return (
        "M" + x_str + "," + y_str
        + "L" + right + "," + y_str
        + "L" + right + "," + bottom
        + "L" + x_str + "," + bottom
        + "Z"
    )
