"""Port of the svgpath subset flubber uses: parse, .abs(), .to_string().

Only the parser, relative->absolute conversion, and the serializer are
ported; the transform stack (matrix/translate/scale/rotate/unarc/...) is
never used by flubber and is omitted. Segment representation matches
svgpath: each segment is a list ["M", x, y]-style; H/V carry a single
coordinate in slot 1.

The serializer reproduces svgpath's output byte-for-byte ("M1 2L3 4Z"
style), which flubber's split_path_string contract depends on.
"""

import re

from ._format import js_num_to_str

_PARAM_COUNTS = {
    "a": 7, "c": 6, "h": 1, "l": 2, "m": 2, "r": 4,
    "q": 4, "s": 4, "t": 2, "v": 1, "z": 0,
}

_SPECIAL_SPACES = frozenset([
    0x1680, 0x180E, 0x2000, 0x2001, 0x2002, 0x2003, 0x2004, 0x2005, 0x2006,
    0x2007, 0x2008, 0x2009, 0x200A, 0x202F, 0x205F, 0x3000, 0xFEFF,
])


def _is_space(ch):
    return (
        ch in (0x0A, 0x0D, 0x2028, 0x2029)  # line terminators
        or ch in (0x20, 0x09, 0x0B, 0x0C, 0xA0)  # white spaces
        or (ch >= 0x1680 and ch in _SPECIAL_SPACES)
    )


def _is_command(code):
    return (code | 0x20) in (
        0x6D, 0x7A, 0x6C, 0x68, 0x76, 0x63, 0x73, 0x71, 0x74, 0x61, 0x72,
    )  # m z l h v c s q t a r


def _is_digit(code):
    return 48 <= code <= 57


def _is_digit_start(code):
    return 48 <= code <= 57 or code in (0x2B, 0x2D, 0x2E)  # 0-9 + - .


class _State:
    def __init__(self, path):
        self.index = 0
        self.path = path
        self.max = len(path)
        self.result = []
        self.param = 0.0
        self.err = ""
        self.segment_start = 0
        self.data = []

    def char(self, i):
        return ord(self.path[i]) if i < self.max else 0


def _skip_spaces(state):
    while state.index < state.max and _is_space(state.char(state.index)):
        state.index += 1


def _scan_param(state):
    start = state.index
    index = start
    max_ = state.max
    zero_first = False
    has_ceiling = False
    has_decimal = False
    has_dot = False

    if index >= max_:
        state.err = "SvgPath: missed param (at pos %d)" % index
        return
    ch = state.char(index)

    if ch in (0x2B, 0x2D):  # + -
        index += 1
        ch = state.char(index)

    if not _is_digit(ch) and ch != 0x2E:
        state.err = (
            "SvgPath: param should start with 0..9 or `.` (at pos %d)" % index
        )
        return

    if ch != 0x2E:  # .
        zero_first = ch == 0x30
        index += 1
        ch = state.char(index)

        if zero_first and index < max_:
            # decimal number starts with '0' such as '09' is illegal.
            if ch and _is_digit(ch):
                state.err = (
                    "SvgPath: numbers started with `0` such as `09` "
                    "are illegal (at pos %d)" % start
                )
                return

        while index < max_ and _is_digit(state.char(index)):
            index += 1
            has_ceiling = True
        ch = state.char(index)

    if ch == 0x2E:  # .
        has_dot = True
        index += 1
        while _is_digit(state.char(index)):
            index += 1
            has_decimal = True
        ch = state.char(index)

    if ch in (0x65, 0x45):  # e E
        if has_dot and not has_ceiling and not has_decimal:
            state.err = "SvgPath: invalid float exponent (at pos %d)" % index
            return

        index += 1
        ch = state.char(index)
        if ch in (0x2B, 0x2D):
            index += 1
        if index < max_ and _is_digit(state.char(index)):
            while index < max_ and _is_digit(state.char(index)):
                index += 1
        else:
            state.err = "SvgPath: invalid float exponent (at pos %d)" % index
            return

    state.index = index
    state.param = float(state.path[start:index])


def _finalize_segment(state):
    # Process duplicated commands (without command name)
    cmd = state.path[state.segment_start]
    cmd_lc = cmd.lower()
    params = state.data

    if cmd_lc == "m" and len(params) > 2:
        state.result.append([cmd, params[0], params[1]])
        params = params[2:]
        cmd_lc = "l"
        cmd = "l" if cmd == "m" else "L"

    if cmd_lc == "r":
        state.result.append([cmd] + params)
    else:
        while len(params) >= _PARAM_COUNTS[cmd_lc]:
            take = _PARAM_COUNTS[cmd_lc]
            state.result.append([cmd] + params[:take])
            params = params[take:]
            if not take:
                break


def _scan_segment(state):
    max_ = state.max
    state.segment_start = state.index
    cmd_code = state.char(state.index)

    if not _is_command(cmd_code):
        state.err = "SvgPath: bad command %s (at pos %d)" % (
            state.path[state.index],
            state.index,
        )
        return

    need_params = _PARAM_COUNTS[state.path[state.index].lower()]

    state.index += 1
    _skip_spaces(state)

    state.data = []

    if not need_params:
        # Z
        _finalize_segment(state)
        return

    comma_found = False

    while True:
        for _ in range(need_params, 0, -1):
            _scan_param(state)
            if state.err:
                return
            state.data.append(state.param)

            _skip_spaces(state)
            comma_found = False

            if state.index < max_ and state.char(state.index) == 0x2C:  # ,
                state.index += 1
                _skip_spaces(state)
                comma_found = True

        # after ',' param is mandatory
        if comma_found:
            continue

        if state.index >= state.max:
            break

        # Stop on next segment
        if not _is_digit_start(state.char(state.index)):
            break

    _finalize_segment(state)


def path_parse(svg_path):
    """Returns (err, segments) where each segment is [command, p1, p2, ...]."""
    state = _State(svg_path)
    max_ = state.max

    _skip_spaces(state)

    while state.index < max_ and not state.err:
        _scan_segment(state)

    if state.err:
        state.result = []
    elif state.result:
        if state.result[0][0] not in ("m", "M"):
            state.err = "SvgPath: string should start with `M` or `m`"
            state.result = []
        else:
            state.result[0][0] = "M"

    return state.err, state.result


class SvgPath:
    def __init__(self, path):
        self.err, self.segments = path_parse(path)

    def iterate(self, iterator):
        segments = self.segments
        replacements = {}
        need_replace = False
        last_x = 0
        last_y = 0
        contour_start_x = 0
        contour_start_y = 0

        for index, s in enumerate(segments):
            res = iterator(s, index, last_x, last_y)

            if isinstance(res, list):
                replacements[index] = res
                need_replace = True

            is_relative = s[0] == s[0].lower()

            cmd = s[0]
            if cmd in ("m", "M"):
                last_x = s[1] + (last_x if is_relative else 0)
                last_y = s[2] + (last_y if is_relative else 0)
                contour_start_x = last_x
                contour_start_y = last_y
            elif cmd in ("h", "H"):
                last_x = s[1] + (last_x if is_relative else 0)
            elif cmd in ("v", "V"):
                last_y = s[1] + (last_y if is_relative else 0)
            elif cmd in ("z", "Z"):
                # That makes sense for multiple contours
                last_x = contour_start_x
                last_y = contour_start_y
            else:
                last_x = s[-2] + (last_x if is_relative else 0)
                last_y = s[-1] + (last_y if is_relative else 0)

        if not need_replace:
            return self

        new_segments = []
        for i, seg in enumerate(segments):
            if i in replacements:
                new_segments.extend(replacements[i])
            else:
                new_segments.append(seg)
        self.segments = new_segments
        return self

    def abs(self):
        def iterator(s, index, x, y):
            name = s[0]
            name_uc = name.upper()

            # Skip absolute commands
            if name == name_uc:
                return None

            s[0] = name_uc

            if name == "v":
                # v has shifted coords parity
                s[1] += y
            elif name == "a":
                # ARC: ['A', rx, ry, rotation, large-arc, sweep, x, y]
                # touch x, y only
                s[6] += x
                s[7] += y
            else:
                for i in range(1, len(s)):
                    s[i] += x if i % 2 else y  # odd slots are X, even are Y

            return None

        self.iterate(iterator)
        return self

    def to_string(self):
        elements = []
        for i, seg in enumerate(self.segments):
            # remove repeating command names
            cmd = seg[0]
            skip_cmd = (
                i > 0
                and cmd not in ("m", "M")
                and cmd == self.segments[i - 1][0]
            )
            elements.extend(seg[1:] if skip_cmd else seg)

        joined = " ".join(
            e if isinstance(e, str) else js_num_to_str(e) for e in elements
        )
        # Optimizations: remove spaces around commands & before `-`
        joined = re.sub(r" ?([achlmqrstvz]) ?", r"\1", joined, flags=re.I)
        joined = joined.replace(" -", "-")
        # workaround for FontForge SVG importing bug
        joined = joined.replace("zm", "z m")
        return joined
