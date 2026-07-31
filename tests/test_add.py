from flubber._add import add_points, bisect

from . import shapes
from .helpers import in_delta


def test_add_points():
    added = shapes.square1()
    add_points(added, 4)
    assert in_delta(
        added,
        [
            [0, 0],
            [50, 0],
            [100, 0],
            [100, 50],
            [100, 100],
            [50, 100],
            [0, 100],
            [0, 50],
        ],
    )

    added = shapes.square1()
    add_points(added, 3)
    assert in_delta(
        added,
        [
            [0, 0],
            [100 * 2 / 3, 0],
            [100, 0],
            [100, 100],
            [100, 100],
            [0, 100],
            [0, 100 * 2 / 3],
        ],
    )


def test_bisect_segments():
    added = shapes.square1()
    rect = shapes.rect()
    once = [
        [0, 0],
        [50, 0],
        [100, 0],
        [100, 50],
        [100, 100],
        [50, 100],
        [0, 100],
        [0, 50],
    ]
    twice = [
        [0, 0],
        [25, 0],
        [50, 0],
        [75, 0],
        [100, 0],
        [100, 25],
        [100, 50],
        [100, 75],
        [100, 100],
        [75, 100],
        [50, 100],
        [25, 100],
        [0, 100],
        [0, 75],
        [0, 50],
        [0, 25],
    ]

    bisect(added, 150)
    assert added == shapes.square1()

    bisect(added, 75)
    assert added == once

    bisect(added, 50)
    assert added == once

    bisect(added, 49)
    assert added == twice

    bisect(added, 25)
    assert added == twice

    bisect(rect, 30)
    assert rect == [
        [0, 0],
        [1, 0],
        [1, 25],
        [1, 50],
        [1, 75],
        [1, 100],
        [0, 100],
        [0, 75],
        [0, 50],
        [0, 25],
    ]


def test_zero_length_handling():
    original = {
        "all": [[0, 0], [0, 0], [0, 0]],
        "partial": [[0, 0], [1, 1], [1, 1], [1, 1]],
        "single": [[0, 0]],
    }

    added = {}
    for key, ring in original.items():
        added[key] = [p[:] for p in ring]
        add_points(added[key], 2)

    assert in_delta(added["all"], [[0, 0], [0, 0], [0, 0], [0, 0], [0, 0]])
    assert in_delta(added["single"], [[0, 0], [0, 0], [0, 0]])
    assert in_delta(
        added["partial"],
        [[0, 0], [0.5, 0.5], [1, 1], [1, 1], [1, 1], [0.5, 0.5]],
    )


def test_line_segment():
    original = [[0, 0], [100, 0]]

    added = [p[:] for p in original]
    add_points(added, 1)
    assert in_delta(added, [[0, 0], [100, 0], [100, 0]])

    added = [p[:] for p in original]
    add_points(added, 2)
    assert in_delta(added, [[0, 0], [50, 0], [100, 0], [50, 0]])
