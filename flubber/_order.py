import math

from ._math import distance, polygon_centroid


# With 8 or fewer shapes, find the best permutation
# Skip if the list is huge (9+ shapes)
def piece_order(start, end):
    if len(start) > 8:
        return list(range(len(start)))
    distances = [
        [_squared_distance(p1, p2) for p2 in end] for p1 in start
    ]
    return best_order(start, end, distances)


def best_order(start, end, distances):
    min_sum = math.inf
    best = list(range(len(start)))

    def permute(arr, order=None, total=0):
        nonlocal min_sum, best
        if order is None:
            order = []
        i = 0
        while i < len(arr):
            cur = [arr.pop(i)]
            dist = distances[cur[0]][len(order)]
            if total + dist < min_sum:
                if arr:
                    permute(arr[:], order + cur, total + dist)
                else:
                    min_sum = total + dist
                    best = order + cur
            if arr:
                arr.insert(i, cur[0])
            i += 1

    permute(best)
    return best


def _squared_distance(p1, p2):
    d = distance(polygon_centroid(p1), polygon_centroid(p2))
    return d * d
