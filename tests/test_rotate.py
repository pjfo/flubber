from flubber._rotate import rotate

from . import shapes


def offset_ring(arr, n):
    for _ in range(n):
        arr.append(arr.pop(0))
    return arr


def test_rotate_squares_successfully():
    square = shapes.square1()

    for i in range(4):
        off = offset_ring(shapes.square1(), i)

        # Rings don't match (except offset 0)
        assert (square == off) == (i == 0)

        rotate(off, square)

        # Equal post-rotation
        assert square == off

        # Square hasn't changed
        assert square == shapes.square1()


def test_min_distance():
    triangle = shapes.triangle1()
    alt = shapes.triangle2()

    for i in range(3):
        off = offset_ring(shapes.triangle2(), i)

        # Rings don't match (except offset 0)
        assert (alt == off) == (i == 0)

        rotate(off, triangle)

        # Expected post-rotation
        assert alt == off

        # Triangle hasn't changed
        assert triangle == shapes.triangle1()
