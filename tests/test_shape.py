"""Behavior tests for the circle/rect module (untested in the JS original;
numerical parity is covered by test_golden_parity.test_shape_parity)."""

import math

from flubber._shape import (
    circle_path,
    from_circle,
    from_rect,
    rect_path,
    to_circle,
    to_rect,
)

from . import shapes
from .helpers import in_delta


def test_paths():
    assert circle_path(50, 50, 25) == "M25,50A25,25,0,1,1,75,50A25,25,0,1,1,25,50Z"
    assert rect_path(10, 10, 80, 60) == "M10,10L90,10L90,70L10,70Z"


def test_original_path_at_ends():
    square = shapes.square1()

    # from_* return the exact circle/rect path string at t=0
    assert from_circle(50, 50, 25, square)(0) == circle_path(50, 50, 25)
    assert from_rect(10, 10, 80, 60, square)(0) == rect_path(10, 10, 80, 60)

    # to_* are the time-reversed interpolators
    assert to_circle(shapes.square1(), 50, 50, 25)(1) == circle_path(50, 50, 25)
    assert to_rect(shapes.square1(), 10, 10, 80, 60)(1) == rect_path(10, 10, 80, 60)


def test_reaches_target_ring():
    square = shapes.square1()
    fn = to_circle(shapes.square1(), 50, 50, 25, string=False)

    # t=1 lands on the circle: every point at distance 25 from (50, 50)
    for x, y in fn(1):
        assert in_delta(math.hypot(x - 50, y - 50), 25, 1e-6)

    # t=0 is the (densified) square: every point on the square's boundary
    for x, y in fn(0):
        on_edge = (
            in_delta(x, 0, 1e-6)
            or in_delta(x, 100, 1e-6)
            or in_delta(y, 0, 1e-6)
            or in_delta(y, 100, 1e-6)
        )
        assert on_edge
    assert square == shapes.square1()


def test_perimeter_densification():
    # max_segment_length is enforced against the circle perimeter too:
    # circumference 2*pi*25 ~ 157, so at least ~16 points at length 10
    ring = to_circle(shapes.square1(), 50, 50, 25, string=False)(1)
    assert len(ring) >= math.ceil(2 * math.pi * 25 / 10)

    # a huge max_segment_length keeps the input ring's 4 points
    ring = to_circle(shapes.square1(), 50, 50, 25, max_segment_length=1000, string=False)(1)
    assert len(ring) == 4
