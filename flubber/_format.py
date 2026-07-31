"""JavaScript-compatible number formatting.

Path strings produced by flubber.js embed numbers via JS string coercion
(ECMA-262 Number::toString base 10). Reproducing that format exactly is part
of the port's output contract, so all path serialization funnels through
js_num_to_str.
"""

import math
from decimal import Decimal


def js_num_to_str(x):
    if isinstance(x, bool):
        raise TypeError("expected a number")
    x = float(x)
    if math.isnan(x):
        return "NaN"
    if x == math.inf:
        return "Infinity"
    if x == -math.inf:
        return "-Infinity"
    if x == 0:
        return "0"
    if x < 0:
        return "-" + js_num_to_str(-x)

    # repr() is shortest-round-trip, same digit sequence ECMA-262 requires.
    sign, digits, exp = Decimal(repr(x)).as_tuple()
    digits = list(digits)
    while len(digits) > 1 and digits[-1] == 0:
        digits.pop()
        exp += 1
    s = "".join(map(str, digits))
    k = len(digits)
    n = exp + k  # value == 0.<digits> * 10**n

    if k <= n <= 21:
        return s + "0" * (n - k)
    if 0 < n <= 21:
        return s[:n] + "." + s[n:]
    if -6 < n <= 0:
        return "0." + "0" * (-n) + s
    # Exponential notation
    mantissa = s[0] + ("." + s[1:] if k > 1 else "")
    e = n - 1
    return mantissa + "e" + ("+" if e >= 0 else "-") + str(abs(e))


def to_path_string(ring):
    return "M" + "L".join(
        js_num_to_str(p[0]) + "," + js_num_to_str(p[1]) for p in ring
    ) + "Z"
