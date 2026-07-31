from ._add import add_points
from ._errors import INVALID_INPUT_ALL
from ._interpolate import interpolate_ring
from ._normalize import normalize_ring
from ._order import piece_order
from ._triangulate import triangulate


def separate(
    from_shape, to_shapes, max_segment_length=10, string=True, single=False
):
    from_ring = normalize_ring(from_shape, max_segment_length)

    if len(from_ring) < len(to_shapes) + 2:
        add_points(from_ring, len(to_shapes) + 2 - len(from_ring))

    from_rings = triangulate(from_ring, len(to_shapes))
    to_rings = [normalize_ring(d, max_segment_length) for d in to_shapes]

    t0 = from_shape if isinstance(from_shape, str) else None
    t1 = None

    if not single or all(isinstance(s, str) for s in to_shapes):
        t1 = list(to_shapes)

    return _interpolate_sets(
        from_rings, to_rings, match=True, string=string, single=single, t0=t0, t1=t1
    )


def combine(
    from_shapes, to_shape, max_segment_length=10, string=True, single=False
):
    interpolators = separate(
        to_shape,
        from_shapes,
        max_segment_length=max_segment_length,
        string=string,
        single=single,
    )
    if single:
        return lambda t: interpolators(1 - t)
    return [
        (lambda fn: lambda t: fn(1 - t))(fn) for fn in interpolators
    ]


def interpolate_all(
    from_shapes, to_shapes, max_segment_length=10, string=True, single=False
):
    if (
        not isinstance(from_shapes, (list, tuple))
        or not isinstance(to_shapes, (list, tuple))
        or len(from_shapes) != len(to_shapes)
        or not len(from_shapes)
    ):
        raise TypeError(INVALID_INPUT_ALL)

    from_rings = [normalize_ring(s, max_segment_length) for s in from_shapes]
    to_rings = [normalize_ring(s, max_segment_length) for s in to_shapes]
    t0 = None
    t1 = None

    if single:
        if all(isinstance(s, str) for s in from_shapes):
            t0 = list(from_shapes)
        if all(isinstance(s, str) for s in to_shapes):
            t1 = list(to_shapes)
    else:
        t0 = list(from_shapes)
        t1 = list(to_shapes)

    return _interpolate_sets(
        from_rings, to_rings, string=string, single=single, t0=t0, t1=t1, match=False
    )


def _interpolate_sets(
    from_rings, to_rings, string=False, single=False, t0=None, t1=None, match=False
):
    order = (
        piece_order(from_rings, to_rings)
        if match
        else list(range(len(from_rings)))
    )
    interpolators = [
        interpolate_ring(from_rings[d], to_rings[i], string)
        for i, d in enumerate(order)
    ]

    if match and isinstance(t0, list):
        t0 = [t0[d] for d in order]

    if single and string:
        if isinstance(t0, list):
            t0 = " ".join(t0)
        if isinstance(t1, list):
            t1 = " ".join(t1)

    if single:
        if string:
            def multi_interpolator(t):
                return " ".join(fn(t) for fn in interpolators)
        else:
            def multi_interpolator(t):
                return [fn(t) for fn in interpolators]

        if string and (t0 or t1):
            def string_preserving(t):
                if t < 1e-4 and t0:
                    return t0
                if 1 - t < 1e-4 and t1:
                    return t1
                return multi_interpolator(t)

            return string_preserving
        return multi_interpolator

    if string:
        t0 = (
            [d if isinstance(d, str) else None for d in t0]
            if isinstance(t0, list)
            else []
        )
        t1 = (
            [d if isinstance(d, str) else None for d in t1]
            if isinstance(t1, list)
            else []
        )

        def wrap(fn, s0, s1):
            if not s0 and not s1:
                return fn

            def string_preserving(t):
                if t < 1e-4 and s0:
                    return s0
                if 1 - t < 1e-4 and s1:
                    return s1
                return fn(t)

            return string_preserving

        return [
            wrap(
                fn,
                t0[i] if i < len(t0) else None,
                t1[i] if i < len(t1) else None,
            )
            for i, fn in enumerate(interpolators)
        ]

    return interpolators
