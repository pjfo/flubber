"""Port of the d3-polygon subset flubber uses: signed area, centroid, length.

Sign convention matters: polygon_area is positive for counterclockwise input
in a y-down (screen) coordinate system per d3's formula; normalize_ring
reverses rings whose area is > 0 to force clockwise winding.
"""

import math


def polygon_area(polygon):
    n = len(polygon)
    b = polygon[n - 1]
    area = 0.0
    for i in range(n):
        a = b
        b = polygon[i]
        area += a[1] * b[0] - a[0] * b[1]
    return area / 2


def polygon_centroid(polygon):
    n = len(polygon)
    x = 0.0
    y = 0.0
    b = polygon[n - 1]
    k = 0.0
    for i in range(n):
        a = b
        b = polygon[i]
        c = a[0] * b[1] - b[0] * a[1]
        k += c
        x += (a[0] + b[0]) * c
        y += (a[1] + b[1]) * c
    k *= 3
    return [x / k, y / k]


def polygon_length(polygon):
    n = len(polygon)
    b = polygon[n - 1]
    xb = b[0]
    yb = b[1]
    perimeter = 0.0
    for i in range(n):
        xa = xb
        ya = yb
        b = polygon[i]
        xb = b[0]
        yb = b[1]
        xa -= xb
        ya -= yb
        perimeter += math.sqrt(xa * xa + ya * ya)
    return perimeter
