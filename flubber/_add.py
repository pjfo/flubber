import math

from ._math import distance, point_along
from ._polygon import polygon_length


def add_points(ring, num_points):
    desired_length = len(ring) + num_points
    # JS divides by zero to Infinity here; the loop then never runs because
    # the ring is already at desired_length.
    step = polygon_length(ring) / num_points if num_points else math.inf

    i = 0
    cursor = 0
    insert_at = step / 2

    while len(ring) < desired_length:
        a = ring[i]
        b = ring[(i + 1) % len(ring)]
        segment = distance(a, b)

        if insert_at <= cursor + segment:
            ring.insert(
                i + 1,
                point_along(a, b, (insert_at - cursor) / segment)
                if segment
                else a[:],
            )
            insert_at += step
            continue

        cursor += segment
        i += 1


def bisect(ring, max_segment_length=math.inf):
    i = 0
    while i < len(ring):
        a = ring[i]
        b = ring[0] if i == len(ring) - 1 else ring[i + 1]

        while distance(a, b) > max_segment_length:
            b = point_along(a, b, 0.5)
            ring.insert(i + 1, b)

        i += 1
