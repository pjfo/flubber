import math

from ._math import distance


def rotate(ring, vs):
    """Rotate `ring` in place to the cyclic offset best aligned with `vs`."""
    length = len(ring)
    min_sum = math.inf
    best_offset = None

    for offset in range(length):
        sum_of_squares = 0
        for i, p in enumerate(vs):
            d = distance(ring[(offset + i) % length], p)
            sum_of_squares += d * d

        if sum_of_squares < min_sum:
            min_sum = sum_of_squares
            best_offset = offset

    if best_offset:
        spliced = ring[:best_offset]
        del ring[:best_offset]
        ring.extend(spliced)
