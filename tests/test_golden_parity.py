"""Parity tests against golden outputs generated from the original JS build.

tests/golden/parity.json was produced by running the JS flubber bundle
(build/flubber.js at the time of the port) under Node across a matrix of
shapes, options, and t values.

Comparison policy: cases whose pipeline is pure arithmetic (polygon rings,
M/L-only path strings) must match the JS output EXACTLY — byte-for-byte for
strings, float-for-float for arrays. Cases that sample curves or use
trigonometry (arcs, beziers, circle/rect) may differ from V8 in the last
ulp of a transcendental (Math.pow/log/sin/cos are not correctly rounded in
V8's fdlibm port), so they are compared structurally: identical command
skeleton, every number within 1e-9.
"""

import copy
import json
import math
import os
import re

import flubber
from flubber._format import js_num_to_str

from .test_svg import BEZIER, HALFCIRCLE, SQUARE

HERE = os.path.dirname(__file__)

_SHAPES = {
    "SQUARE": SQUARE,
    "HALFCIRCLE": HALFCIRCLE,
    "BEZIER": BEZIER,
    "square1": [[0, 0], [100, 0], [100, 100], [0, 100]],
    "square2": [[100, 0], [200, 0], [200, 100], [100, 100]],
    "triangle1": [[5, 0], [10, 100], [0, 100]],
    "triangle2": [[10, 100], [6, 1000], [0, 100]],
}

# Shapes whose processing involves curve sampling (elliptical arc / bezier
# measurement) and therefore transcendental functions.
_CURVED = {"HALFCIRCLE", "BEZIER"}

_METHODS = {
    "toCircle": flubber.to_circle,
    "fromCircle": flubber.from_circle,
    "toRect": flubber.to_rect,
    "fromRect": flubber.from_rect,
}

_NUMBER = re.compile(r"-?\d*\.?\d+(?:e[-+]?\d+)?", re.I)


def _load():
    with open(os.path.join(HERE, "golden", "parity.json")) as f:
        return json.load(f)


GOLDEN = _load()
T_VALUES = GOLDEN["tValues"]


def _shape(name):
    value = _SHAPES[name]
    return value if isinstance(value, str) else copy.deepcopy(value)


def _kwargs(options):
    kwargs = {}
    for key, value in options.items():
        if value == "Infinity":
            value = math.inf
        if key == "maxSegmentLength":
            kwargs["max_segment_length"] = value
        elif key == "string":
            kwargs["string"] = value
        elif key == "single":
            kwargs["single"] = value
        else:
            raise KeyError(key)
    return kwargs


def _numbers_close(a, b):
    return math.isclose(a, b, rel_tol=1e-9, abs_tol=1e-9)


def _almost_equal(got, expected):
    if isinstance(expected, str):
        if not isinstance(got, str):
            return False
        if got == expected:
            return True
        got_nums = [float(m) for m in _NUMBER.findall(got)]
        exp_nums = [float(m) for m in _NUMBER.findall(expected)]
        if len(got_nums) != len(exp_nums):
            return False
        if _NUMBER.sub("#", got) != _NUMBER.sub("#", expected):
            return False
        return all(_numbers_close(a, b) for a, b in zip(got_nums, exp_nums))
    if isinstance(expected, list):
        if not isinstance(got, list) or len(got) != len(expected):
            return False
        return all(_almost_equal(g, e) for g, e in zip(got, expected))
    return _numbers_close(got, expected)


def _check_sweep(fn, expected, label, exact):
    for t in T_VALUES:
        key = js_num_to_str(t)
        got = fn(t)
        if exact:
            assert got == expected[key], f"{label} at t={t} (exact)"
        else:
            assert _almost_equal(got, expected[key]), f"{label} at t={t}"


def _is_exact(*shape_names):
    return not any(name in _CURVED for name in shape_names)


def test_interpolate_parity():
    for case in GOLDEN["interpolate"]:
        fn = flubber.interpolate(
            _shape(case["from"]), _shape(case["to"]), **_kwargs(case["options"])
        )
        _check_sweep(
            fn,
            case["results"],
            f"interpolate({case['from']}, {case['to']}, {case['options']})",
            _is_exact(case["from"], case["to"]),
        )


def _check_multi(fns, case, label, exact):
    if case["options"].get("single"):
        _check_sweep(fns, case["results"][0], label, exact)
    else:
        assert len(fns) == len(case["results"])
        for i, fn in enumerate(fns):
            _check_sweep(fn, case["results"][i], f"{label}[{i}]", exact)


def test_separate_parity():
    for case in GOLDEN["separate"]:
        fns = flubber.separate(
            _shape(case["from"]),
            [_shape(s) for s in case["to"]],
            **_kwargs(case["options"]),
        )
        _check_multi(
            fns,
            case,
            f"separate({case['from']}, {case['to']}, {case['options']})",
            _is_exact(case["from"], *case["to"]),
        )


def test_combine_parity():
    for case in GOLDEN["combine"]:
        fns = flubber.combine(
            [_shape(s) for s in case["from"]],
            _shape(case["to"]),
            **_kwargs(case["options"]),
        )
        _check_multi(
            fns,
            case,
            f"combine({case['from']}, {case['to']}, {case['options']})",
            _is_exact(case["to"], *case["from"]),
        )


def test_interpolate_all_parity():
    for case in GOLDEN["interpolateAll"]:
        fns = flubber.interpolate_all(
            [_shape(s) for s in case["from"]],
            [_shape(s) for s in case["to"]],
            **_kwargs(case["options"]),
        )
        _check_multi(
            fns,
            case,
            f"interpolate_all({case['from']}, {case['to']}, {case['options']})",
            _is_exact(*case["from"], *case["to"]),
        )


def test_shape_parity():
    for case in GOLDEN["shape"]:
        method = _METHODS[case["method"]]
        args = [_shape(a) if isinstance(a, str) else a for a in case["args"]]
        fn = method(*args, **_kwargs(case["options"]))
        # circle/rect parameterization uses atan2/cos/sin — never exact
        _check_sweep(
            fn,
            case["results"],
            f"{case['method']}({case['args']}, {case['options']})",
            exact=False,
        )


def test_split_path_string_parity():
    for case in GOLDEN["splitPathString"]:
        assert flubber.split_path_string(case["input"]) == case["output"], (
            f"split_path_string({case['input']!r})"
        )


def test_ca_outline_parity():
    """A 614-point real-world ring through separate() into 3 pieces.

    Exercises the earcut z-order hash path (>80 points) and the full
    create/collapse topology merge chain. Pure arithmetic — exact.
    """
    with open(os.path.join(HERE, "fixtures", "ca.geo.json")) as f:
        ca_ring = json.load(f)["coordinates"][0]

    case = GOLDEN["ca"]
    fns = flubber.separate(
        ca_ring,
        [_shape(s) for s in case["targets"]],
        max_segment_length=case["maxSegmentLength"],
    )
    assert len(fns) == len(case["results"])
    for i, fn in enumerate(fns):
        _check_sweep(fn, case["results"][i], f"ca separate[{i}]", exact=True)


def test_end_to_end_sanity():
    """t-sweeps: valid path strings, finite coords, bounded frame steps."""
    is_path = re.compile(r"^M.+[Zz]$")

    for a, b in [(SQUARE, HALFCIRCLE), (HALFCIRCLE, BEZIER)]:
        fn = flubber.interpolate(a, b)
        assert fn(0.0) == a
        assert fn(1.0) == b

        ring_fn = flubber.interpolate(a, b, string=False)
        prev = None
        for i in range(101):
            t = i / 100
            assert is_path.match(fn(t))
            ring = ring_fn(t)
            assert all(math.isfinite(x) and math.isfinite(y) for x, y in ring)
            if prev is not None:
                max_step = max(
                    math.hypot(x1 - x0, y1 - y0)
                    for (x0, y0), (x1, y1) in zip(prev, ring)
                )
                # 1/100 of the total morph per frame; generous bound
                assert max_step < 50
            prev = ring
