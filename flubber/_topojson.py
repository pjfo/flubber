"""Port of the topojson-client subset flubber uses:
feature(), merge_arcs(), neighbors() and their internals.

Topologies are plain dicts shaped like TopoJSON. Negative arc indexes use
the TopoJSON `~i` convention (traverse arc i backwards); Python's `~` on
ints behaves identically to JS's.

JS-specific idioms translated:
- stitch() keys fragments by point arrays coerced to strings; here dict
  keys are point tuples (numerically equal points compare equal, including
  -0.0 == 0.0, matching the JS string coercion).
- merge_arcs() marks visited polygons with a `polygon._` property; here a
  set of id()s (the polygon lists are shared by reference, so identity is
  the same notion).
"""


def _identity(x):
    return x


def _transformer(transform):
    if transform is None:
        return lambda input_, i=None: input_

    kx = transform["scale"][0]
    ky = transform["scale"][1]
    dx = transform["translate"][0]
    dy = transform["translate"][1]
    state = {"x0": 0, "y0": 0}

    def transform_point(input_, i=None):
        if not i:
            state["x0"] = state["y0"] = 0
        state["x0"] += input_[0]
        state["y0"] += input_[1]
        output = [state["x0"] * kx + dx, state["y0"] * ky + dy]
        output.extend(input_[2:])
        return output

    return transform_point


def _reverse(array, n):
    j = len(array)
    i = j - n
    j -= 1
    while i < j:
        array[i], array[j] = array[j], array[i]
        i += 1
        j -= 1


def feature(topology, o):
    if o["type"] == "GeometryCollection":
        return {
            "type": "FeatureCollection",
            "features": [_feature(topology, g) for g in o["geometries"]],
        }
    return _feature(topology, o)


def _feature(topology, o):
    id_ = o.get("id")
    bbox = o.get("bbox")
    properties = o.get("properties") or {}
    geometry = _object(topology, o)
    if id_ is None and bbox is None:
        return {"type": "Feature", "properties": properties, "geometry": geometry}
    if bbox is None:
        return {
            "type": "Feature",
            "id": id_,
            "properties": properties,
            "geometry": geometry,
        }
    return {
        "type": "Feature",
        "id": id_,
        "bbox": bbox,
        "properties": properties,
        "geometry": geometry,
    }


def _object(topology, o):
    transform_point = _transformer(topology.get("transform"))
    arcs = topology["arcs"]

    def arc(i, points):
        if points:
            points.pop()
        a = arcs[~i if i < 0 else i]
        n = len(a)
        for k in range(n):
            points.append(transform_point(a[k], k))
        if i < 0:
            _reverse(points, n)

    def point(p):
        return transform_point(p)

    def line(arcs_):
        points = []
        for i in arcs_:
            arc(i, points)
        if len(points) < 2:
            # This should never happen per the specification.
            points.append(points[0])
        return points

    def ring(arcs_):
        points = line(arcs_)
        while len(points) < 4:
            # This may happen if an arc has only two points.
            points.append(points[0])
        return points

    def polygon(arcs_):
        return [ring(r) for r in arcs_]

    def geometry(o_):
        type_ = o_["type"]
        if type_ == "GeometryCollection":
            return {
                "type": type_,
                "geometries": [geometry(g) for g in o_["geometries"]],
            }
        if type_ == "Point":
            coordinates = point(o_["coordinates"])
        elif type_ == "MultiPoint":
            coordinates = [point(p) for p in o_["coordinates"]]
        elif type_ == "LineString":
            coordinates = line(o_["arcs"])
        elif type_ == "MultiLineString":
            coordinates = [line(a) for a in o_["arcs"]]
        elif type_ == "Polygon":
            coordinates = polygon(o_["arcs"])
        elif type_ == "MultiPolygon":
            coordinates = [polygon(a) for a in o_["arcs"]]
        else:
            return None
        return {"type": type_, "coordinates": coordinates}

    return geometry(o)


class _Fragment(list):
    __slots__ = ("start", "end")

    def __init__(self, iterable=(), start=None, end=None):
        super().__init__(iterable)
        self.start = start
        self.end = end


def _point_key(p):
    return (p[0], p[1])


def stitch(topology, arcs):
    stitched_arcs = {}
    fragment_by_start = {}
    fragment_by_end = {}
    fragments = []
    empty_index = -1

    # Stitch empty arcs first, since they may be subsumed by other arcs.
    for j in range(len(arcs)):
        i = arcs[j]
        arc = topology["arcs"][~i if i < 0 else i]
        if len(arc) < 3 and not arc[1][0] and not arc[1][1]:
            empty_index += 1
            arcs[empty_index], arcs[j] = i, arcs[empty_index]

    def ends(i):
        arc = topology["arcs"][~i if i < 0 else i]
        p0 = arc[0]
        if topology.get("transform"):
            p1 = [0, 0]
            for dp in arc:
                p1[0] += dp[0]
                p1[1] += dp[1]
        else:
            p1 = arc[-1]
        return (p1, p0) if i < 0 else (p0, p1)

    for i in arcs:
        start, end = ends(i)
        start_key = _point_key(start)
        end_key = _point_key(end)

        f = fragment_by_end.get(start_key)
        if f is not None:
            fragment_by_end.pop(_point_key(f.end), None)
            f.append(i)
            f.end = end
            g = fragment_by_start.get(end_key)
            if g is not None:
                fragment_by_start.pop(_point_key(g.start), None)
                fg = f if g is f else _Fragment(f + g)
                fg.start = f.start
                fg.end = g.end
                fragment_by_start[_point_key(fg.start)] = fg
                fragment_by_end[_point_key(fg.end)] = fg
            else:
                fragment_by_start[_point_key(f.start)] = f
                fragment_by_end[_point_key(f.end)] = f
            continue

        f = fragment_by_start.get(end_key)
        if f is not None:
            fragment_by_start.pop(_point_key(f.start), None)
            f.insert(0, i)
            f.start = start
            g = fragment_by_end.get(start_key)
            if g is not None:
                fragment_by_end.pop(_point_key(g.end), None)
                gf = f if g is f else _Fragment(g + f)
                gf.start = g.start
                gf.end = f.end
                fragment_by_start[_point_key(gf.start)] = gf
                fragment_by_end[_point_key(gf.end)] = gf
            else:
                fragment_by_start[_point_key(f.start)] = f
                fragment_by_end[_point_key(f.end)] = f
            continue

        f = _Fragment([i], start=start, end=end)
        fragment_by_start[_point_key(start)] = f
        fragment_by_end[_point_key(end)] = f

    def flush(fragment_by_end_, fragment_by_start_):
        for f in list(fragment_by_end_.values()):
            fragment_by_start_.pop(_point_key(f.start), None)
            f.start = None
            f.end = None
            for i in f:
                stitched_arcs[~i if i < 0 else i] = 1
            fragments.append(f)

    flush(fragment_by_end, fragment_by_start)
    flush(fragment_by_start, fragment_by_end)
    for i in arcs:
        if not stitched_arcs.get(~i if i < 0 else i):
            fragments.append(_Fragment([i]))

    return fragments


def _planar_ring_area(ring):
    n = len(ring)
    b = ring[n - 1]
    area = 0
    for i in range(n):
        a = b
        b = ring[i]
        area += a[0] * b[1] - a[1] * b[0]
    return abs(area)  # Note: doubled area!


def merge_arcs(topology, objects):
    polygons_by_arc = {}
    polygons = []
    groups = []

    def geometry(o):
        type_ = o["type"]
        if type_ == "GeometryCollection":
            for g in o["geometries"]:
                geometry(g)
        elif type_ == "Polygon":
            extract(o["arcs"])
        elif type_ == "MultiPolygon":
            for a in o["arcs"]:
                extract(a)

    def extract(polygon):
        for ring in polygon:
            for arc in ring:
                arc = ~arc if arc < 0 else arc
                polygons_by_arc.setdefault(arc, []).append(polygon)
        polygons.append(polygon)

    def area(ring):
        return _planar_ring_area(
            _object(topology, {"type": "Polygon", "arcs": [ring]})["coordinates"][0]
        )

    for o in objects:
        geometry(o)

    visited = set()
    for polygon in polygons:
        if id(polygon) not in visited:
            group = []
            neighbors_stack = [polygon]
            visited.add(id(polygon))
            groups.append(group)
            while neighbors_stack:
                polygon = neighbors_stack.pop()
                group.append(polygon)
                for ring in polygon:
                    for arc in ring:
                        for other in polygons_by_arc[~arc if arc < 0 else arc]:
                            if id(other) not in visited:
                                visited.add(id(other))
                                neighbors_stack.append(other)

    merged_arcs = []
    for group_polygons in groups:
        arcs = []

        # Extract the exterior (unique) arcs.
        for polygon in group_polygons:
            for ring in polygon:
                for arc in ring:
                    if len(polygons_by_arc[~arc if arc < 0 else arc]) < 2:
                        arcs.append(arc)

        # Stitch the arcs into one or more rings.
        arcs = stitch(topology, arcs)

        # If more than one ring is returned,
        # at most one of these rings can be the exterior;
        # choose the one with the greatest absolute area.
        n = len(arcs)
        if n > 1:
            k = area(arcs[0])
            for i in range(1, n):
                ki = area(arcs[i])
                if ki > k:
                    arcs[0], arcs[i] = arcs[i], arcs[0]
                    k = ki

        if arcs:
            merged_arcs.append(arcs)

    return {"type": "MultiPolygon", "arcs": merged_arcs}


def _bisect(a, x):
    lo = 0
    hi = len(a)
    while lo < hi:
        mid = (lo + hi) >> 1
        if a[mid] < x:
            lo = mid + 1
        else:
            hi = mid
    return lo


def neighbors(objects):
    indexes_by_arc = {}  # arc index -> list of object indexes
    result = [[] for _ in objects]

    def line(arcs, i):
        for a in arcs:
            if a < 0:
                a = ~a
            indexes_by_arc.setdefault(a, []).append(i)

    def polygon(arcs, i):
        for arc in arcs:
            line(arc, i)

    def geometry(o, i):
        type_ = o["type"]
        if type_ == "GeometryCollection":
            for g in o["geometries"]:
                geometry(g, i)
        elif type_ == "LineString":
            line(o["arcs"], i)
        elif type_ in ("MultiLineString", "Polygon"):
            polygon(o["arcs"], i)
        elif type_ == "MultiPolygon":
            for arc in o["arcs"]:
                polygon(arc, i)

    for i, o in enumerate(objects):
        geometry(o, i)

    for indexes in indexes_by_arc.values():
        m = len(indexes)
        for j in range(m):
            for k in range(j + 1, m):
                ij = indexes[j]
                ik = indexes[k]
                n = result[ij]
                pos = _bisect(n, ik)
                # JS reads n[pos] out of bounds (undefined) when inserting
                # at the tail; guard the index explicitly.
                if pos == len(n) or n[pos] != ik:
                    n.insert(pos, ik)
                n = result[ik]
                pos = _bisect(n, ij)
                if pos == len(n) or n[pos] != ij:
                    n.insert(pos, ij)

    return result
