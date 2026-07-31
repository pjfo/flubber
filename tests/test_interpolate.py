from flubber._format import to_path_string
from flubber._interpolate import interpolate_ring
from flubber._math import interpolate_points

from . import shapes


def test_interpolate_points():
    square1 = shapes.square1()
    square2 = shapes.square2()
    interpolate_array = interpolate_points(square1, square2)
    interpolate_string = interpolate_points(square1, square2, True)

    assert interpolate_array(0) == square1
    assert interpolate_array(0.5) == [[50, 0], [150, 0], [150, 100], [50, 100]]
    assert interpolate_array(1) == square2
    assert interpolate_string(0) == to_path_string(square1)
    assert interpolate_string(0.5) == to_path_string(
        [[50, 0], [150, 0], [150, 100], [50, 100]]
    )
    assert interpolate_string(1) == to_path_string(square2)


def test_interpolate_ring():
    square = shapes.square1()
    triangle = shapes.triangle1()
    interpolator = interpolate_ring(square, triangle)

    assert interpolator(0) == [[100, 0], [100, 100], [0, 100], [0, 0]]
    assert interpolator(0.5) == [[52.5, 0], [55, 100], [2.5, 100], [0, 50]]
    assert interpolator(1) == [[5, 0], [10, 100], [5, 100], [0, 100]]
