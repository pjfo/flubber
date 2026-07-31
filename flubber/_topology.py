from ._polygon import polygon_area
from ._topojson import feature, merge_arcs, neighbors


# TODO use TopoJSON native instead?
def create_topology(triangles, ring):
    arc_indices = {}
    topology = {
        "type": "Topology",
        "objects": {
            "triangles": {"type": "GeometryCollection", "geometries": []}
        },
        "arcs": [],
    }

    for triangle in triangles:
        geometry = []

        for arc in triangle:
            slug = (
                (arc[0], arc[1]) if arc[0] < arc[1] else (arc[1], arc[0])
            )
            coordinates = [ring[point_index] for point_index in arc]

            if slug in arc_indices:
                geometry.append(~arc_indices[slug])
            else:
                arc_indices[slug] = len(topology["arcs"])
                geometry.append(arc_indices[slug])
                topology["arcs"].append(coordinates)

        topology["objects"]["triangles"]["geometries"].append(
            {
                "type": "Polygon",
                "area": abs(polygon_area([ring[d[0]] for d in triangle])),
                "arcs": [geometry],
            }
        )

    # Sort smallest first
    # TODO sorted insertion?
    topology["objects"]["triangles"]["geometries"].sort(key=lambda d: d["area"])

    return topology


def collapse_topology(topology, num_pieces):
    geometries = topology["objects"]["triangles"]["geometries"]

    while len(geometries) > num_pieces:
        _merge_smallest_feature(topology, geometries)

    if num_pieces > len(geometries):
        # The JS original raises RangeError here
        raise ValueError(
            "Can't collapse topology into " + str(num_pieces) + " pieces."
        )

    features = feature(topology, topology["objects"]["triangles"])["features"]
    rings = []
    for f in features:
        coordinates = f["geometry"]["coordinates"][0]
        coordinates.pop()
        rings.append(coordinates)
    return rings


def _merge_smallest_feature(topology, geometries):
    smallest = geometries[0]
    neighbor_index = neighbors(geometries)[0][0]
    neighbor = geometries[neighbor_index]
    merged = merge_arcs(topology, [smallest, neighbor])

    # MultiPolygon -> Polygon
    merged["area"] = smallest["area"] + neighbor["area"]
    merged["type"] = "Polygon"
    merged["arcs"] = merged["arcs"][0]

    # Delete smallest and its chosen neighbor
    del geometries[neighbor_index]
    geometries.pop(0)

    # Add new merged shape in sorted order
    geometries.insert(_bisect_left_by_area(geometries, merged["area"]), merged)


def _bisect_left_by_area(geometries, area):
    lo = 0
    hi = len(geometries)
    while lo < hi:
        mid = (lo + hi) >> 1
        if geometries[mid]["area"] < area:
            lo = mid + 1
        else:
            hi = mid
    return lo
