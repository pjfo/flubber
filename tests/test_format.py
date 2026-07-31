import json
import math
import os

from flubber._format import js_num_to_str, to_path_string
from flubber._polygon import polygon_area

GOLDEN = os.path.join(os.path.dirname(__file__), "golden", "js_number_format.json")


def test_js_number_corpus():
    with open(GOLDEN) as f:
        corpus = json.load(f)
    assert len(corpus) > 100
    for expected, value in corpus:
        assert js_num_to_str(float(value)) == expected, (
            f"js_num_to_str({value!r}) = {js_num_to_str(float(value))!r}, "
            f"JS says {expected!r}"
        )


def test_special_values():
    assert js_num_to_str(0.0) == "0"
    assert js_num_to_str(-0.0) == "0"
    assert js_num_to_str(math.inf) == "Infinity"
    assert js_num_to_str(-math.inf) == "-Infinity"
    assert js_num_to_str(math.nan) == "NaN"
    assert js_num_to_str(100.0) == "100"
    assert js_num_to_str(1e-7) == "1e-7"
    assert js_num_to_str(1e21) == "1e+21"
    assert js_num_to_str(0.30000000000000004) == "0.30000000000000004"


def test_to_path_string():
    assert to_path_string([[1, 1], [2, 1], [1.5, 2]]) == "M1,1L2,1L1.5,2Z"


def test_polygon_area_sign():
    # y-down clockwise square must be negative (d3 convention); a flip here
    # would invert the winding of every normalized ring.
    assert polygon_area([[0, 0], [100, 0], [100, 100], [0, 100]]) == -10000
