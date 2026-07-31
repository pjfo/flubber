"""Port of the svg-path-properties subset flubber uses.

Provides arc-length parameterization of an SVG path string:
svg_path_properties(d).get_total_length() / .get_point_at_length(l).

This library has its own path parser (distinct from _svgpath's) and a few
long-standing quirks that are ported verbatim for output parity with the JS
build: the `t` command updates cur[1] from cur[0], Q/q degenerate-curve
detection uses `and` where you'd expect `or`, and Arc keeps per-curve
(non-cumulative) partial lengths. JS's out-of-bounds array reads return
undefined and fall out of the backward-scan loops; the Python loops guard
the index explicitly to match.
"""

import math
import re

_SEGMENT = re.compile(r"([astvzqmhlc])([^astvzqmhlc]*)", re.I)
_NUMBER = re.compile(r"-?[0-9]*\.?[0-9]+(?:e[-+]?\d+)?", re.I)

_LENGTH = {"a": 7, "c": 6, "h": 1, "l": 2, "m": 2, "q": 4, "s": 4, "t": 2, "v": 1, "z": 0}

_TAU = math.pi * 2


def _parse(path):
    data = []
    for match in _SEGMENT.finditer(path):
        command = match.group(1)
        type_ = command.lower()
        args = [float(v) for v in _NUMBER.findall(match.group(2))]

        # overloaded moveTo
        if type_ == "m" and len(args) > 2:
            data.append([command] + args[:2])
            args = args[2:]
            type_ = "l"
            command = "l" if command == "m" else "L"

        while True:
            if len(args) == _LENGTH[type_]:
                data.append([command] + args)
                break
            if len(args) < _LENGTH[type_]:
                raise ValueError("malformed path data")
            data.append([command] + args[: _LENGTH[type_]])
            args = args[_LENGTH[type_]:]
    return data


# --- Bezier arc length (Legendre-Gauss quadrature) ---

_T_VALUES_20 = [
    -0.0765265211334973337546404093988382110047, 0.0765265211334973337546404093988382110047,
    -0.2277858511416450780804961953685746247430, 0.2277858511416450780804961953685746247430,
    -0.3737060887154195606725481770249272373957, 0.3737060887154195606725481770249272373957,
    -0.5108670019508270980043640509552509984254, 0.5108670019508270980043640509552509984254,
    -0.6360536807265150254528366962262859367433, 0.6360536807265150254528366962262859367433,
    -0.7463319064601507926143050703556415903107, 0.7463319064601507926143050703556415903107,
    -0.8391169718222188233945290617015206853296, 0.8391169718222188233945290617015206853296,
    -0.9122344282513259058677524412032981130491, 0.9122344282513259058677524412032981130491,
    -0.9639719272779137912676661311972772219120, 0.9639719272779137912676661311972772219120,
    -0.9931285991850949247861223884713202782226, 0.9931285991850949247861223884713202782226,
]
_C_VALUES_20 = [
    0.1527533871307258506980843319550975934919, 0.1527533871307258506980843319550975934919,
    0.1491729864726037467878287370019694366926, 0.1491729864726037467878287370019694366926,
    0.1420961093183820513292983250671649330345, 0.1420961093183820513292983250671649330345,
    0.1316886384491766268984944997481631349161, 0.1316886384491766268984944997481631349161,
    0.1181945319615184173123773777113822870050, 0.1181945319615184173123773777113822870050,
    0.1019301198172404350367501354803498761666, 0.1019301198172404350367501354803498761666,
    0.0832767415767047487247581432220462061001, 0.0832767415767047487247581432220462061001,
    0.0626720483341090635695065351870416063516, 0.0626720483341090635695065351870416063516,
    0.0406014298003869413310399522749321098790, 0.0406014298003869413310399522749321098790,
    0.0176140071391521183118619623518528163621, 0.0176140071391521183118619623518528163621,
]

_BINOMIALS = [[1], [1, 1], [1, 2, 1], [1, 3, 3, 1]]


def _get_derivative(derivative, t, vs):
    n = len(vs) - 1
    if n == 0:
        return 0

    if derivative == 0:
        value = 0
        for k in range(n + 1):
            value += (
                _BINOMIALS[n][k] * (1 - t) ** (n - k) * t ** k * vs[k]
            )
        return value

    _vs = [n * (vs[k + 1] - vs[k]) for k in range(n)]
    return _get_derivative(derivative - 1, t, _vs)


def _b(xs, ys, t):
    xbase = _get_derivative(1, t, xs)
    ybase = _get_derivative(1, t, ys)
    return math.sqrt(xbase * xbase + ybase * ybase)


def get_cubic_arc_length(xs, ys, t=1):
    z = t / 2
    total = 0
    for i in range(20):
        corrected_t = z * _T_VALUES_20[i] + z
        total += _C_VALUES_20[i] * _b(xs, ys, corrected_t)
    return z * total


def get_quadratic_arc_length(xs, ys, t=1):
    ax = xs[0] - 2 * xs[1] + xs[2]
    ay = ys[0] - 2 * ys[1] + ys[2]
    bx = 2 * xs[1] - 2 * xs[0]
    by = 2 * ys[1] - 2 * ys[0]

    a = 4 * (ax * ax + ay * ay)
    b_ = 4 * (ax * bx + ay * by)
    c = bx * bx + by * by

    if a == 0:
        return t * math.sqrt((xs[2] - xs[0]) ** 2 + (ys[2] - ys[0]) ** 2)

    b = b_ / (2 * a)
    c = c / a
    u = t + b
    k = c - b * b

    u_term = math.sqrt(u * u + k)
    b_term = math.sqrt(b * b + k)
    return (math.sqrt(a) / 2) * (
        u * u_term
        - b * b_term
        + k * math.log(abs((u + u_term) / (b + b_term)))
    )


def quadratic_point(xs, ys, t):
    x = (1 - t) * (1 - t) * xs[0] + 2 * (1 - t) * t * xs[1] + t * t * xs[2]
    y = (1 - t) * (1 - t) * ys[0] + 2 * (1 - t) * t * ys[1] + t * t * ys[2]
    return (x, y)


def cubic_point(xs, ys, t):
    s = 1 - t
    x = s * s * s * xs[0] + 3 * s * s * t * xs[1] + 3 * s * t * t * xs[2] + t * t * t * xs[3]
    y = s * s * s * ys[0] + 3 * s * s * t * ys[1] + 3 * s * t * t * ys[2] + t * t * t * ys[3]
    return (x, y)


def _t2length(length, total_length, func, xs, ys):
    error = 1
    t = length / total_length
    step = (length - func(xs, ys, t)) / total_length

    # JS loops unbounded; the cap only fires where JS would hang.
    for _ in range(10000):
        if error <= 0.001:
            break
        increased_t_length = func(xs, ys, t + step)
        decreased_t_length = func(xs, ys, t - step)
        increased_t_error = abs(length - increased_t_length) / total_length
        decreased_t_error = abs(length - decreased_t_length) / total_length
        if increased_t_error < error:
            error = increased_t_error
            t += step
        elif decreased_t_error < error:
            error = decreased_t_error
            t -= step
        else:
            step /= 2

    return t


class Bezier:
    def __init__(self, ax, ay, bx, by, cx, cy, dx=None, dy=None):
        self.a = (ax, ay)
        self.b = (bx, by)
        self.c = (cx, cy)
        self.d = (dx, dy)

        if dx is not None and dy is not None:
            self._get_arc_length = get_cubic_arc_length
            self._get_point = cubic_point
        else:
            self._get_arc_length = get_quadratic_arc_length
            self._get_point = quadratic_point

        self.length = self._get_arc_length(self._xs(), self._ys())

    def _xs(self):
        return [self.a[0], self.b[0], self.c[0], self.d[0]]

    def _ys(self):
        return [self.a[1], self.b[1], self.c[1], self.d[1]]

    def get_total_length(self):
        return self.length

    def get_point_at_length(self, length):
        xs = self._xs()
        ys = self._ys()
        t = _t2length(length, self.length, self._get_arc_length, xs, ys)
        return self._get_point(xs, ys, t)


# --- Elliptical arc -> cubic beziers (fontello a2c) ---

def _unit_vector_angle(ux, uy, vx, vy):
    sign = -1 if ux * vy - uy * vx < 0 else 1
    dot = ux * vx + uy * vy

    # rounding errors, e.g. -1.0000000000000002 can screw this up
    if dot > 1.0:
        dot = 1.0
    if dot < -1.0:
        dot = -1.0

    return sign * math.acos(dot)


def _get_arc_center(x1, y1, x2, y2, fa, fs, rx, ry, sin_phi, cos_phi):
    x1p = cos_phi * (x1 - x2) / 2 + sin_phi * (y1 - y2) / 2
    y1p = -sin_phi * (x1 - x2) / 2 + cos_phi * (y1 - y2) / 2

    rx_sq = rx * rx
    ry_sq = ry * ry
    x1p_sq = x1p * x1p
    y1p_sq = y1p * y1p

    radicant = (rx_sq * ry_sq) - (rx_sq * y1p_sq) - (ry_sq * x1p_sq)
    if radicant < 0:
        # due to rounding errors it might be e.g. -1.38e-17
        radicant = 0

    radicant /= (rx_sq * y1p_sq) + (ry_sq * x1p_sq)
    radicant = math.sqrt(radicant) * (-1 if fa == fs else 1)

    cxp = radicant * rx / ry * y1p
    cyp = radicant * -ry / rx * x1p

    cx = cos_phi * cxp - sin_phi * cyp + (x1 + x2) / 2
    cy = sin_phi * cxp + cos_phi * cyp + (y1 + y2) / 2

    v1x = (x1p - cxp) / rx
    v1y = (y1p - cyp) / ry
    v2x = (-x1p - cxp) / rx
    v2y = (-y1p - cyp) / ry

    theta1 = _unit_vector_angle(1, 0, v1x, v1y)
    delta_theta = _unit_vector_angle(v1x, v1y, v2x, v2y)

    if fs == 0 and delta_theta > 0:
        delta_theta -= _TAU
    if fs == 1 and delta_theta < 0:
        delta_theta += _TAU

    return cx, cy, theta1, delta_theta


def _approximate_unit_arc(theta1, delta_theta):
    alpha = 4 / 3 * math.tan(delta_theta / 4)

    x1 = math.cos(theta1)
    y1 = math.sin(theta1)
    x2 = math.cos(theta1 + delta_theta)
    y2 = math.sin(theta1 + delta_theta)

    return [
        x1, y1,
        x1 - y1 * alpha, y1 + x1 * alpha,
        x2 + y2 * alpha, y2 - x2 * alpha,
        x2, y2,
    ]


def _a2c(x1, y1, rx, ry, phi, fa, fs, x2, y2):
    sin_phi = math.sin(phi * _TAU / 360)
    cos_phi = math.cos(phi * _TAU / 360)

    x1p = cos_phi * (x1 - x2) / 2 + sin_phi * (y1 - y2) / 2
    y1p = -sin_phi * (x1 - x2) / 2 + cos_phi * (y1 - y2) / 2

    if x1p == 0 and y1p == 0:
        # we're asked to draw line to itself
        return []

    if rx == 0 or ry == 0:
        # one of the radii is zero
        return []

    rx = abs(rx)
    ry = abs(ry)

    lam = (x1p * x1p) / (rx * rx) + (y1p * y1p) / (ry * ry)
    if lam > 1:
        rx *= math.sqrt(lam)
        ry *= math.sqrt(lam)

    cx, cy, theta1, delta_theta = _get_arc_center(
        x1, y1, x2, y2, fa, fs, rx, ry, sin_phi, cos_phi
    )

    result = []
    segments = max(math.ceil(abs(delta_theta) / (_TAU / 4)), 1)
    delta_theta /= segments

    for _ in range(segments):
        result.append(_approximate_unit_arc(theta1, delta_theta))
        theta1 += delta_theta

    for curve in result:
        for i in range(0, len(curve), 2):
            x = curve[i] * rx
            y = curve[i + 1] * ry

            xp = cos_phi * x - sin_phi * y
            yp = sin_phi * x + cos_phi * y

            curve[i] = xp + cx
            curve[i + 1] = yp + cy

    return result


class Arc:
    def __init__(self, x0, y0, rx, ry, x_axis_rotate, large_arc_flag, sweep_flag, x, y):
        length = 0
        partial_lengths = []
        curves = []
        for d in _a2c(x0, y0, rx, ry, x_axis_rotate, large_arc_flag, sweep_flag, x, y):
            curve = Bezier(d[0], d[1], d[2], d[3], d[4], d[5], d[6], d[7])
            curve_length = curve.get_total_length()
            length += curve_length
            partial_lengths.append(curve_length)
            curves.append(curve)
        self.length = length
        # per-curve lengths, NOT cumulative — matches svg-path-properties
        self.partial_lengths = partial_lengths
        self.curves = curves

    def get_total_length(self):
        return self.length

    def get_point_at_length(self, fraction_length):
        if fraction_length < 0:
            fraction_length = 0
        elif fraction_length > self.length:
            fraction_length = self.length

        i = len(self.partial_lengths) - 1
        while (
            i >= 0
            and self.partial_lengths[i] >= fraction_length
            and self.partial_lengths[i] > 0
        ):
            i -= 1
        if i < len(self.partial_lengths) - 1:
            i += 1

        length_offset = 0
        for j in range(i):
            length_offset += self.partial_lengths[j]

        return self.curves[i].get_point_at_length(fraction_length - length_offset)


class LinearPosition:
    def __init__(self, x0, x1, y0, y1):
        self.x0 = x0
        self.x1 = x1
        self.y0 = y0
        self.y1 = y1

    def get_total_length(self):
        return math.sqrt(
            (self.x0 - self.x1) ** 2 + (self.y0 - self.y1) ** 2
        )

    def get_point_at_length(self, pos):
        total = math.sqrt((self.x0 - self.x1) ** 2 + (self.y0 - self.y1) ** 2)
        # JS divides by zero to NaN here; a zero-length segment can only be
        # asked for position 0, so pin the fraction instead.
        fraction = pos / total if total else 0

        new_delta_x = (self.x1 - self.x0) * fraction
        new_delta_y = (self.y1 - self.y0) * fraction
        return (self.x0 + new_delta_x, self.y0 + new_delta_y)


class svg_path_properties:
    """Port of svgPathProperties(d): total length + point-at-length."""

    def __init__(self, string):
        self._length = 0
        self._partial_lengths = []
        self._functions = []

        parsed = _parse(string)
        cur = [0, 0]
        prev_point = [0, 0]
        curve = None
        ring_start = [0, 0]

        for i, seg in enumerate(parsed):
            cmd = seg[0]
            if cmd == "M":
                cur = [seg[1], seg[2]]
                ring_start = [cur[0], cur[1]]
                self._functions.append(None)
            elif cmd == "m":
                cur = [seg[1] + cur[0], seg[2] + cur[1]]
                ring_start = [cur[0], cur[1]]
                self._functions.append(None)
            elif cmd == "L":
                self._length += math.sqrt(
                    (cur[0] - seg[1]) ** 2 + (cur[1] - seg[2]) ** 2
                )
                self._functions.append(LinearPosition(cur[0], seg[1], cur[1], seg[2]))
                cur = [seg[1], seg[2]]
            elif cmd == "l":
                self._length += math.sqrt(seg[1] ** 2 + seg[2] ** 2)
                self._functions.append(
                    LinearPosition(cur[0], seg[1] + cur[0], cur[1], seg[2] + cur[1])
                )
                cur = [seg[1] + cur[0], seg[2] + cur[1]]
            elif cmd == "H":
                self._length += abs(cur[0] - seg[1])
                self._functions.append(LinearPosition(cur[0], seg[1], cur[1], cur[1]))
                cur[0] = seg[1]
            elif cmd == "h":
                self._length += abs(seg[1])
                self._functions.append(
                    LinearPosition(cur[0], cur[0] + seg[1], cur[1], cur[1])
                )
                cur[0] = seg[1] + cur[0]
            elif cmd == "V":
                self._length += abs(cur[1] - seg[1])
                self._functions.append(LinearPosition(cur[0], cur[0], cur[1], seg[1]))
                cur[1] = seg[1]
            elif cmd == "v":
                self._length += abs(seg[1])
                self._functions.append(
                    LinearPosition(cur[0], cur[0], cur[1], cur[1] + seg[1])
                )
                cur[1] = seg[1] + cur[1]
            elif cmd in ("z", "Z"):
                self._length += math.sqrt(
                    (ring_start[0] - cur[0]) ** 2 + (ring_start[1] - cur[1]) ** 2
                )
                self._functions.append(
                    LinearPosition(cur[0], ring_start[0], cur[1], ring_start[1])
                )
                cur = [ring_start[0], ring_start[1]]
            elif cmd == "C":
                curve = Bezier(cur[0], cur[1], seg[1], seg[2], seg[3], seg[4], seg[5], seg[6])
                self._length += curve.get_total_length()
                cur = [seg[5], seg[6]]
                self._functions.append(curve)
            elif cmd == "c":
                curve = Bezier(
                    cur[0], cur[1],
                    cur[0] + seg[1], cur[1] + seg[2],
                    cur[0] + seg[3], cur[1] + seg[4],
                    cur[0] + seg[5], cur[1] + seg[6],
                )
                self._length += curve.get_total_length()
                cur = [seg[5] + cur[0], seg[6] + cur[1]]
                self._functions.append(curve)
            elif cmd == "S":
                if i > 0 and parsed[i - 1][0] in ("C", "c", "S", "s"):
                    prev = parsed[i - 1]
                    curve = Bezier(
                        cur[0], cur[1],
                        2 * cur[0] - prev[len(prev) - 4],
                        2 * cur[1] - prev[len(prev) - 3],
                        seg[1], seg[2], seg[3], seg[4],
                    )
                else:
                    curve = Bezier(
                        cur[0], cur[1], cur[0], cur[1], seg[1], seg[2], seg[3], seg[4]
                    )
                self._length += curve.get_total_length()
                cur = [seg[3], seg[4]]
                self._functions.append(curve)
            elif cmd == "s":
                if i > 0 and parsed[i - 1][0] in ("C", "c", "S", "s"):
                    curve = Bezier(
                        cur[0], cur[1],
                        cur[0] + curve.d[0] - curve.c[0],
                        cur[1] + curve.d[1] - curve.c[1],
                        cur[0] + seg[1], cur[1] + seg[2],
                        cur[0] + seg[3], cur[1] + seg[4],
                    )
                else:
                    curve = Bezier(
                        cur[0], cur[1], cur[0], cur[1],
                        cur[0] + seg[1], cur[1] + seg[2],
                        cur[0] + seg[3], cur[1] + seg[4],
                    )
                self._length += curve.get_total_length()
                cur = [seg[3] + cur[0], seg[4] + cur[1]]
                self._functions.append(curve)
            elif cmd == "Q":
                if cur[0] != seg[1] and cur[1] != seg[2]:
                    curve = Bezier(cur[0], cur[1], seg[1], seg[2], seg[3], seg[4])
                else:
                    curve = LinearPosition(seg[1], seg[3], seg[2], seg[4])
                self._length += curve.get_total_length()
                self._functions.append(curve)
                cur = [seg[3], seg[4]]
                prev_point = [seg[1], seg[2]]
            elif cmd == "q":
                if not (seg[1] == 0 and seg[2] == 0):
                    curve = Bezier(
                        cur[0], cur[1],
                        cur[0] + seg[1], cur[1] + seg[2],
                        cur[0] + seg[3], cur[1] + seg[4],
                    )
                else:
                    curve = LinearPosition(
                        cur[0] + seg[1], cur[0] + seg[3],
                        cur[1] + seg[2], cur[1] + seg[4],
                    )
                self._length += curve.get_total_length()
                prev_point = [cur[0] + seg[1], cur[1] + seg[2]]
                cur = [seg[3] + cur[0], seg[4] + cur[1]]
                self._functions.append(curve)
            elif cmd == "T":
                if i > 0 and parsed[i - 1][0] in ("Q", "q", "T", "t"):
                    curve = Bezier(
                        cur[0], cur[1],
                        2 * cur[0] - prev_point[0], 2 * cur[1] - prev_point[1],
                        seg[1], seg[2],
                    )
                else:
                    curve = LinearPosition(cur[0], seg[1], cur[1], seg[2])
                self._functions.append(curve)
                self._length += curve.get_total_length()
                prev_point = [2 * cur[0] - prev_point[0], 2 * cur[1] - prev_point[1]]
                cur = [seg[1], seg[2]]
            elif cmd == "t":
                if i > 0 and parsed[i - 1][0] in ("Q", "q", "T", "t"):
                    curve = Bezier(
                        cur[0], cur[1],
                        2 * cur[0] - prev_point[0], 2 * cur[1] - prev_point[1],
                        cur[0] + seg[1], cur[1] + seg[2],
                    )
                else:
                    curve = LinearPosition(
                        cur[0], cur[0] + seg[1], cur[1], cur[1] + seg[2]
                    )
                self._length += curve.get_total_length()
                prev_point = [2 * cur[0] - prev_point[0], 2 * cur[1] - prev_point[1]]
                # NB: upstream updates cur[1] from cur[0] here (library bug),
                # kept for parity
                cur = [seg[1] + cur[0], seg[2] + cur[0]]
                self._functions.append(curve)
            elif cmd == "A":
                curve = Arc(
                    cur[0], cur[1], seg[1], seg[2], seg[3], seg[4], seg[5], seg[6], seg[7]
                )
                self._length += curve.get_total_length()
                cur = [seg[6], seg[7]]
                self._functions.append(curve)
            elif cmd == "a":
                curve = Arc(
                    cur[0], cur[1], seg[1], seg[2], seg[3], seg[4], seg[5],
                    cur[0] + seg[6], cur[1] + seg[7],
                )
                self._length += curve.get_total_length()
                cur = [cur[0] + seg[6], cur[1] + seg[7]]
                self._functions.append(curve)

            self._partial_lengths.append(self._length)

    def get_total_length(self):
        return self._length

    def get_point_at_length(self, fraction_length):
        fraction, i = self._get_part_at_length(fraction_length)
        return self._functions[i].get_point_at_length(fraction)

    def _get_part_at_length(self, fraction_length):
        if fraction_length < 0:
            fraction_length = 0
        elif fraction_length > self._length:
            fraction_length = self._length

        i = len(self._partial_lengths) - 1
        while (
            i >= 0
            and self._partial_lengths[i] >= fraction_length
            and self._partial_lengths[i] > 0
        ):
            i -= 1
        i += 1
        prev = self._partial_lengths[i - 1] if i > 0 else 0
        return fraction_length - prev, i
