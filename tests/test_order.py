import random

from flubber._order import best_order

START = list(range(6))


def test_best_order():
    rng = random.Random(42)
    for _ in range(3):
        end = START[:]
        rng.shuffle(end)
        distances = [[abs(a - b) for b in end] for a in START]
        order = best_order(START, end, distances)
        ordered = [START[d] for d in order]
        assert ordered == end
