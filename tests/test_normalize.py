import re

import pytest

from flubber._errors import INVALID_INPUT
from flubber._normalize import normalize_ring

from . import shapes

ERR = re.compile(re.escape(INVALID_INPUT[:25]))


def test_no_closing_point():
    square = shapes.square1()
    closed = square + [square[0]]
    fuzzy = square + [[0, 1e-12]]
    normalized = normalize_ring(square)

    # Confirm copy
    assert normalized is not square
    assert square == normalized

    # Confirm remove endpoint
    assert closed != normalized
    closed.pop()
    assert closed == normalized

    # Confirm remove fuzzy endpoint
    assert fuzzy != normalized
    fuzzy.pop()
    assert fuzzy == normalized


def test_matching_order():
    square = shapes.square1()
    reversed_ = shapes.square1()[::-1]
    reversed_closed = reversed_ + [reversed_[0]]

    # Noop
    assert square == normalize_ring(square)

    # Confirm matching order
    assert square == normalize_ring(reversed_)
    assert square == normalize_ring(reversed_closed)


def test_expects_valid_ring_or_string():
    # Invalid
    with pytest.raises(TypeError, match=ERR):
        normalize_ring(1)
    with pytest.raises(TypeError, match=ERR):
        normalize_ring({})
    with pytest.raises(TypeError, match=ERR):
        normalize_ring([1, 2, 3])

    # Partially valid
    with pytest.raises(TypeError, match=ERR):
        normalize_ring([[0, 0], [1, 1], [2, 2], "x"])


def test_bisect():
    # No bisecting zero-length segments
    assert normalize_ring([[0, 0]], 1e-6) == [[0, 0]]
    assert normalize_ring([[0, 0], [0, 0], [0, 0]], 1e-6) == [[0, 0], [0, 0]]
    assert normalize_ring([[0, 0], [0, 0], [1, 0]], 0.6) == [
        [0, 0],
        [0, 0],
        [0.5, 0],
        [1, 0],
        [0.5, 0],
    ]

    assert normalize_ring([[0, 0], [1, 0]], 0.6) == [
        [0, 0],
        [0.5, 0],
        [1, 0],
        [0.5, 0],
    ]
