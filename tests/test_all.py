import math
import re

import pytest

from flubber._errors import INVALID_INPUT_ALL
from flubber._multiple import interpolate_all

from . import shapes
from .test_svg import BEZIER, HALFCIRCLE, SQUARE

IS_PATH_STR = re.compile(r"^M.+Z$")

ERR = re.compile(re.escape(INVALID_INPUT_ALL[25:50]))


def test_all_with_array_inputs():
    interpolators = interpolate_all(
        [shapes.square1(), shapes.square2()],
        [shapes.triangle1(), shapes.triangle2()],
        max_segment_length=math.inf,
    )
    interpolators_array = interpolate_all(
        [shapes.square1(), shapes.square2()],
        [shapes.triangle1(), shapes.triangle2()],
        max_segment_length=math.inf,
        string=False,
    )

    assert len(interpolators) == 2
    assert all(callable(fn) for fn in interpolators)
    assert all(IS_PATH_STR.match(fn(0)) for fn in interpolators)
    assert all(IS_PATH_STR.match(fn(0.5)) for fn in interpolators)
    assert all(IS_PATH_STR.match(fn(1)) for fn in interpolators)

    assert len(interpolators_array) == 2
    assert all(callable(fn) for fn in interpolators_array)
    assert all(len(fn(0)) == 4 for fn in interpolators_array)
    assert all(len(fn(0.5)) == 4 for fn in interpolators_array)
    assert all(len(fn(1)) == 4 for fn in interpolators_array)


def test_all_with_string_inputs():
    interpolators = interpolate_all(
        [SQUARE, HALFCIRCLE], [BEZIER, SQUARE], max_segment_length=10
    )
    interpolators_array = interpolate_all(
        [SQUARE, HALFCIRCLE],
        [BEZIER, SQUARE],
        max_segment_length=math.inf,
        string=False,
    )

    assert len(interpolators) == 2
    assert all(callable(fn) for fn in interpolators)
    assert all(IS_PATH_STR.match(fn(0.5)) for fn in interpolators)
    assert interpolators[0](0) == SQUARE
    assert interpolators[1](0) == HALFCIRCLE
    assert interpolators[0](1) == BEZIER
    assert interpolators[1](1) == SQUARE

    assert len(interpolators_array) == 2
    assert all(callable(fn) for fn in interpolators_array)
    assert all(len(fn(0)) == 4 for fn in interpolators_array)
    assert all(len(fn(0.5)) == 4 for fn in interpolators_array)
    assert all(len(fn(1)) == 4 for fn in interpolators_array)


def test_all_with_array_inputs_single():
    interpolator = interpolate_all(
        [shapes.square1(), shapes.square2()],
        [shapes.triangle1(), shapes.triangle2()],
        max_segment_length=math.inf,
        single=True,
    )
    interpolator_array = interpolate_all(
        [shapes.square1(), shapes.square2()],
        [shapes.triangle1(), shapes.triangle2()],
        max_segment_length=math.inf,
        string=False,
        single=True,
    )

    assert callable(interpolator)
    assert IS_PATH_STR.match(interpolator(0))
    assert IS_PATH_STR.match(interpolator(0.5))
    assert IS_PATH_STR.match(interpolator(1))
    assert len(interpolator(0).split(" ")) == 2
    assert len(interpolator(0.5).split(" ")) == 2
    assert len(interpolator(1).split(" ")) == 2

    assert callable(interpolator_array)
    assert len(interpolator_array(0)) == 2
    assert len(interpolator_array(0.5)) == 2
    for ring in interpolator_array(0.5):
        assert len(ring) == 4
        for point in ring:
            assert len(point) == 2
            assert isinstance(point[0], (int, float))
            assert isinstance(point[1], (int, float))
    assert len(interpolator_array(1)) == 2


def test_all_with_string_inputs_single():
    interpolator = interpolate_all(
        [SQUARE, HALFCIRCLE], [BEZIER, SQUARE], single=True
    )
    interpolator_array = interpolate_all(
        [SQUARE, HALFCIRCLE],
        [BEZIER, SQUARE],
        max_segment_length=math.inf,
        string=False,
        single=True,
    )

    assert callable(interpolator)
    assert IS_PATH_STR.match(interpolator(0))
    assert IS_PATH_STR.match(interpolator(0.5))
    assert IS_PATH_STR.match(interpolator(1))
    assert interpolator(0) == " ".join([SQUARE, HALFCIRCLE])
    assert len(interpolator(0.5).split(" ")) == 2
    assert interpolator(1) == " ".join([BEZIER, SQUARE])

    assert callable(interpolator_array)
    assert len(interpolator_array(0)) == 2
    assert len(interpolator_array(0.5)) == 2
    for ring in interpolator_array(0.5):
        for point in ring:
            assert len(point) == 2
            assert isinstance(point[0], (int, float))
            assert isinstance(point[1], (int, float))
    assert len(interpolator_array(1)) == 2


def test_mix_and_match():
    interpolators = interpolate_all(
        [HALFCIRCLE, shapes.square1()], [shapes.square2(), BEZIER]
    )

    assert interpolators[0](0) == HALFCIRCLE
    assert interpolators[1](0) != shapes.square1()
    assert interpolators[0](1) != shapes.square2()
    assert interpolators[1](1) == BEZIER


def test_errors():
    ring = [[0, 0], [1, 1], [2, 2]]

    with pytest.raises(TypeError, match=ERR):
        interpolate_all(1, 1)
    with pytest.raises(TypeError, match=ERR):
        interpolate_all([SQUARE, SQUARE], [SQUARE])
    with pytest.raises(TypeError, match=ERR):
        interpolate_all([], [])
    with pytest.raises(TypeError, match=ERR):
        interpolate_all([SQUARE, SQUARE], [SQUARE, SQUARE, SQUARE])

    # Does not throw
    interpolate_all([SQUARE, SQUARE], [SQUARE, SQUARE])
    interpolate_all([SQUARE, ring, SQUARE], [ring, SQUARE, ring])
