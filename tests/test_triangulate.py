import pytest

from flubber._topology import collapse_topology, create_topology
from flubber._triangulate import cut

from . import shapes


def test_triangulate_a_square():
    square = shapes.square1()

    assert cut(square) == [[[2, 3], [3, 0], [0, 2]], [[0, 1], [1, 2], [2, 0]]]


def test_create_collapse_a_triangulation():
    square = shapes.square1()
    cuts = cut(square)

    topology = create_topology(cuts, square)

    assert topology == {
        "type": "Topology",
        "objects": {
            "triangles": {
                "type": "GeometryCollection",
                "geometries": [
                    {"type": "Polygon", "area": 5000, "arcs": [[0, 1, 2]]},
                    {"type": "Polygon", "area": 5000, "arcs": [[3, 4, -3]]},
                ],
            }
        },
        "arcs": [
            [[100, 100], [0, 100]],
            [[0, 100], [0, 0]],
            [[0, 0], [100, 100]],
            [[0, 0], [100, 0]],
            [[100, 0], [100, 100]],
        ],
    }

    # Don't change anything
    collapsed = collapse_topology(topology, 2)

    assert collapsed == [
        [[100, 100], [0, 100], [0, 0]],
        [[0, 0], [100, 0], [100, 100]],
    ]
    assert len(topology["objects"]["triangles"]["geometries"]) == 2

    collapsed = collapse_topology(topology, 1)
    assert collapsed == [[[100, 100], [0, 100], [0, 0], [100, 0]]]
    assert len(topology["objects"]["triangles"]["geometries"]) == 1

    with pytest.raises(ValueError):
        collapse_topology(topology, 2)
