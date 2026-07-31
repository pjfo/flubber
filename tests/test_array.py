import math

from flubber._format import to_path_string
from flubber._interpolate import interpolate
from flubber._multiple import combine, separate

from . import shapes
from .helpers import in_delta


def test_interpolate_single_array():
    interpolator = interpolate(
        shapes.square1(), shapes.square2(), string=False, max_segment_length=math.inf
    )

    assert interpolator(0) == shapes.square1()
    assert interpolator(1) == shapes.square2()
    assert interpolator(0.5) == [[50, 0], [150, 0], [150, 100], [50, 100]]


def test_interpolate_single_array_as_string():
    interpolator = interpolate(
        shapes.square1(), shapes.square2(), max_segment_length=math.inf
    )

    assert interpolator(0) == to_path_string(shapes.square1())
    assert interpolator(1) == to_path_string(shapes.square2())
    assert interpolator(0.5) == to_path_string(
        [[50, 0], [150, 0], [150, 100], [50, 100]]
    )


def test_separate_combine_arrays():
    separator = separate(
        shapes.square1(),
        [shapes.triangle1(), shapes.square2()],
        max_segment_length=math.inf,
        string=False,
    )

    combiner = combine(
        [shapes.triangle1(), shapes.square2()],
        shapes.square1(),
        max_segment_length=math.inf,
        string=False,
    )

    assert in_delta(separator[0](0), [[0, 0], [100, 100], [0, 100]])
    assert in_delta(
        separator[1](0), [[0, 0], [100, 0], [100, 70.7], [100, 100]], 0.1
    )
    assert in_delta(separator[0](0), combiner[0](1))
    assert in_delta(separator[1](0), combiner[1](1))


def test_separate_combine_arrays_single():
    separator = separate(
        shapes.square1(),
        [shapes.triangle1(), shapes.square2()],
        max_segment_length=math.inf,
        single=True,
        string=False,
    )

    assert in_delta(
        separator(0),
        [
            [[0, 0], [100, 100], [0, 100]],
            [[0, 0], [100, 0], [100, 70.7], [100, 100]],
        ],
        0.1,
    )


def test_mix_and_match_string_ring():
    separator = separate(
        shapes.square1(),
        [shapes.triangle1(), to_path_string(shapes.square2())],
        max_segment_length=math.inf,
        single=True,
        string=False,
    )

    combiner = combine(
        [shapes.triangle1(), shapes.square2()],
        to_path_string(shapes.square1()),
        max_segment_length=math.inf,
        single=True,
        string=False,
    )

    assert in_delta(
        separator(0),
        [
            [[0, 0], [100, 100], [0, 100]],
            [[0, 0], [100, 0], [100, 70.7], [100, 100]],
        ],
        0.1,
    )
    assert separator(0) == combiner(1)


def test_separate_combine_arrays_with_too_few_points():
    separator = separate(
        shapes.triangle1(),
        [shapes.square1(), shapes.square2()],
        max_segment_length=math.inf,
        string=False,
    )

    assert len(separator) == 2

    for fn in separator:
        assert isinstance(fn(0.5), list) and len(fn(0.5)) == 4
