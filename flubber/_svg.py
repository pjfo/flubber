import math

from ._errors import INVALID_INPUT
from ._format import to_path_string  # noqa: F401  (re-exported public API)
from ._math import is_finite_number
from ._pathmeasure import svg_path_properties
from ._svgpath import SvgPath


def _parse(string):
    return SvgPath(string).abs()


def _split(parsed):
    out = []
    for i, d in enumerate(parsed.to_string().split("M")):
        d = d.strip()
        if i and d:
            d = "M" + d
        if d:
            out.append(d)
    return out


def split_path_string(string):
    return _split(_parse(string))


def path_string_to_ring(string, max_segment_length):
    parsed = _parse(string)
    return _exact_ring(parsed) or _approximate_ring(parsed, max_segment_length)


def _exact_ring(parsed):
    segments = parsed.segments or []
    ring = []

    if not segments or segments[0][0] != "M":
        return None

    for i, segment in enumerate(segments):
        command = segment[0]
        x = segment[1] if len(segment) > 1 else None
        y = segment[2] if len(segment) > 2 else None
        if (command == "M" and i) or command == "Z":
            break
        elif command in ("M", "L"):
            ring.append([x, y])
        elif command == "H":
            ring.append([x, ring[-1][1]])
        elif command == "V":
            # svgpath stores V's sole (y) coordinate in slot 1
            ring.append([ring[-1][0], x])
        else:
            return None

    return {"ring": ring} if ring else None


def _approximate_ring(parsed, max_segment_length):
    parts = _split(parsed)
    ring_path = parts[0] if parts else None
    ring = []
    num_points = 3

    if not ring_path:
        raise TypeError(INVALID_INPUT)

    m = _measure(ring_path)
    length = m.get_total_length()

    if (
        max_segment_length
        and is_finite_number(max_segment_length)
        and max_segment_length > 0
    ):
        num_points = max(num_points, math.ceil(length / max_segment_length))

    for i in range(num_points):
        p = m.get_point_at_length(length * i / num_points)
        ring.append([p[0], p[1]])

    return {"ring": ring, "skipBisect": True}


def _measure(d):
    # The JS original prefers a browser DOM <path> when available; in Python
    # the svg-path-properties port is always the measurer.
    return svg_path_properties(d)
