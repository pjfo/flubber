from flubber._multiple import combine, separate

from .test_svg import BEZIER, HALFCIRCLE, SQUARE


def test_separate_combine_single_preserve_string_at_ends():
    separator = separate(SQUARE, [HALFCIRCLE, BEZIER], single=True)
    combiner = combine([HALFCIRCLE, BEZIER], SQUARE, single=True)

    assert separator(0) == SQUARE
    assert separator(1) == " ".join([HALFCIRCLE, BEZIER])
    assert separator(0) == combiner(1)
    assert separator(1) == combiner(0)


def test_separate_combine_preserve_string_at_t1():
    separator = separate(SQUARE, [HALFCIRCLE, BEZIER])
    combiner = combine([HALFCIRCLE, BEZIER], SQUARE)

    assert separator[0](1) == HALFCIRCLE
    assert separator[1](1) == BEZIER
    assert separator[0](1) == combiner[0](0)
    assert separator[1](1) == combiner[1](0)
    assert len(separator) == len(combiner)
    assert all(isinstance(fn(0.5), str) for fn in separator)
