from ._earcut import earcut
from ._topology import collapse_topology, create_topology


def triangulate(ring, num_pieces):
    return collapse_topology(create_topology(cut(ring), ring), num_pieces)


def cut(ring):
    data = []
    for point in ring:
        data.append(point[0])
        data.append(point[1])

    cuts = earcut(data)
    triangles = []

    for i in range(0, len(cuts), 3):
        # Save each triangle as segments [a, b], [b, c], [c, a]
        triangles.append(
            [
                [cuts[i], cuts[i + 1]],
                [cuts[i + 1], cuts[i + 2]],
                [cuts[i + 2], cuts[i]],
            ]
        )

    return triangles
