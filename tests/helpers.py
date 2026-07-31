"""Port of test/utils.js — recursive approximate-equality comparator."""


def in_delta(actual, expected, delta=1e-6):
    if isinstance(expected, (list, tuple)):
        if len(actual) != len(expected):
            return False
        return all(
            in_delta(a, e, delta) for a, e in zip(actual, expected)
        )
    return expected - delta <= actual <= expected + delta
