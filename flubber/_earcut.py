"""Port of earcut 2.x (ear-clipping triangulation), no-holes path only.

flubber always calls earcut with a flat 2-D coordinate list and no holes,
so the hole-elimination machinery is omitted. Everything else — including
the z-order-curve hashing used for rings with more than 80 points and the
fallback passes (filter, cure local intersections, split) — is ported
faithfully so triangle output matches the JS build index-for-index.
"""


class _Node:
    __slots__ = ("i", "x", "y", "prev", "next", "z", "prev_z", "next_z", "steiner")

    def __init__(self, i, x, y):
        self.i = i          # vertex index in coordinates array
        self.x = x
        self.y = y
        self.prev = None    # previous and next vertex nodes in a polygon ring
        self.next = None
        self.z = None       # z-order curve value
        self.prev_z = None  # previous and next nodes in z-order
        self.next_z = None
        self.steiner = False


def earcut(data, hole_indices=None, dim=2):
    if hole_indices:
        raise NotImplementedError("holes are not supported in this port")

    outer_len = len(data)
    outer_node = _linked_list(data, 0, outer_len, dim, True)
    triangles = []

    if not outer_node or outer_node.next is outer_node.prev:
        return triangles

    min_x = min_y = inv_size = None

    # if the shape is not too simple, we'll use z-order curve hash later;
    # calculate polygon bbox
    if len(data) > 80 * dim:
        min_x = max_x = data[0]
        min_y = max_y = data[1]

        for i in range(dim, outer_len, dim):
            x = data[i]
            y = data[i + 1]
            if x < min_x:
                min_x = x
            if y < min_y:
                min_y = y
            if x > max_x:
                max_x = x
            if y > max_y:
                max_y = y

        # min_x, min_y and inv_size are later used to transform coords
        # into integers for z-order calculation
        inv_size = max(max_x - min_x, max_y - min_y)
        inv_size = 1 / inv_size if inv_size != 0 else 0

    _earcut_linked(outer_node, triangles, dim, min_x, min_y, inv_size)

    return triangles


# create a circular doubly linked list from polygon points in the
# specified winding order
def _linked_list(data, start, end, dim, clockwise):
    last = None

    if clockwise == (_signed_area(data, start, end, dim) > 0):
        for i in range(start, end, dim):
            last = _insert_node(i, data[i], data[i + 1], last)
    else:
        for i in range(end - dim, start - 1, -dim):
            last = _insert_node(i, data[i], data[i + 1], last)

    if last and _equals(last, last.next):
        _remove_node(last)
        last = last.next

    return last


# eliminate colinear or duplicate points
def _filter_points(start, end=None):
    if not start:
        return start
    if not end:
        end = start

    p = start
    while True:
        again = False

        if not p.steiner and (_equals(p, p.next) or _area(p.prev, p, p.next) == 0):
            _remove_node(p)
            p = end = p.prev
            if p is p.next:
                break
            again = True
        else:
            p = p.next

        if not again and p is end:
            break

    return end


# main ear slicing loop which triangulates a polygon (given as a linked list)
def _earcut_linked(ear, triangles, dim, min_x, min_y, inv_size, pass_=0):
    if not ear:
        return

    # interlink polygon nodes in z-order
    if not pass_ and inv_size:
        _index_curve(ear, min_x, min_y, inv_size)

    stop = ear

    # iterate through ears, slicing them one by one
    while ear.prev is not ear.next:
        prev = ear.prev
        next_ = ear.next

        if (_is_ear_hashed(ear, min_x, min_y, inv_size) if inv_size else _is_ear(ear)):
            # cut off the triangle
            triangles.append(prev.i // dim)
            triangles.append(ear.i // dim)
            triangles.append(next_.i // dim)

            _remove_node(ear)

            # skipping the next vertex leads to less sliver triangles
            ear = next_.next
            stop = next_.next

            continue

        ear = next_

        # if we looped through the whole remaining polygon and can't
        # find any more ears
        if ear is stop:
            # try filtering points and slicing again
            if not pass_:
                _earcut_linked(
                    _filter_points(ear), triangles, dim, min_x, min_y, inv_size, 1
                )
            # if this didn't work, try curing all small self-intersections locally
            elif pass_ == 1:
                ear = _cure_local_intersections(_filter_points(ear), triangles, dim)
                _earcut_linked(ear, triangles, dim, min_x, min_y, inv_size, 2)
            # as a last resort, try splitting the remaining polygon into two
            elif pass_ == 2:
                _split_earcut(ear, triangles, dim, min_x, min_y, inv_size)

            break


# check whether a polygon node forms a valid ear with adjacent nodes
def _is_ear(ear):
    a = ear.prev
    b = ear
    c = ear.next

    if _area(a, b, c) >= 0:
        return False  # reflex, can't be an ear

    # now make sure we don't have other points inside the potential ear
    p = ear.next.next

    while p is not ear.prev:
        if (
            _point_in_triangle(a.x, a.y, b.x, b.y, c.x, c.y, p.x, p.y)
            and _area(p.prev, p, p.next) >= 0
        ):
            return False
        p = p.next

    return True


def _is_ear_hashed(ear, min_x, min_y, inv_size):
    a = ear.prev
    b = ear
    c = ear.next

    if _area(a, b, c) >= 0:
        return False  # reflex, can't be an ear

    # triangle bbox
    min_t_x = min(a.x, b.x, c.x)
    min_t_y = min(a.y, b.y, c.y)
    max_t_x = max(a.x, b.x, c.x)
    max_t_y = max(a.y, b.y, c.y)

    # z-order range for the current triangle bbox
    min_z = _z_order(min_t_x, min_t_y, min_x, min_y, inv_size)
    max_z = _z_order(max_t_x, max_t_y, min_x, min_y, inv_size)

    p = ear.prev_z
    n = ear.next_z

    # look for points inside the triangle in both directions
    while p and p.z >= min_z and n and n.z <= max_z:
        if (
            p is not ear.prev
            and p is not ear.next
            and _point_in_triangle(a.x, a.y, b.x, b.y, c.x, c.y, p.x, p.y)
            and _area(p.prev, p, p.next) >= 0
        ):
            return False
        p = p.prev_z

        if (
            n is not ear.prev
            and n is not ear.next
            and _point_in_triangle(a.x, a.y, b.x, b.y, c.x, c.y, n.x, n.y)
            and _area(n.prev, n, n.next) >= 0
        ):
            return False
        n = n.next_z

    # look for remaining points in decreasing z-order
    while p and p.z >= min_z:
        if (
            p is not ear.prev
            and p is not ear.next
            and _point_in_triangle(a.x, a.y, b.x, b.y, c.x, c.y, p.x, p.y)
            and _area(p.prev, p, p.next) >= 0
        ):
            return False
        p = p.prev_z

    # look for remaining points in increasing z-order
    while n and n.z <= max_z:
        if (
            n is not ear.prev
            and n is not ear.next
            and _point_in_triangle(a.x, a.y, b.x, b.y, c.x, c.y, n.x, n.y)
            and _area(n.prev, n, n.next) >= 0
        ):
            return False
        n = n.next_z

    return True


# go through all polygon nodes and cure small local self-intersections
def _cure_local_intersections(start, triangles, dim):
    p = start
    while True:
        a = p.prev
        b = p.next.next

        if (
            not _equals(a, b)
            and _intersects(a, p, p.next, b)
            and _locally_inside(a, b)
            and _locally_inside(b, a)
        ):
            triangles.append(a.i // dim)
            triangles.append(p.i // dim)
            triangles.append(b.i // dim)

            # remove two nodes involved
            _remove_node(p)
            _remove_node(p.next)

            p = start = b
        p = p.next
        if p is start:
            break

    return _filter_points(p)


# try splitting polygon into two and triangulate them independently
def _split_earcut(start, triangles, dim, min_x, min_y, inv_size):
    # look for a valid diagonal that divides the polygon into two
    a = start
    while True:
        b = a.next.next
        while b is not a.prev:
            if a.i != b.i and _is_valid_diagonal(a, b):
                # split the polygon in two by the diagonal
                c = _split_polygon(a, b)

                # filter colinear points around the cuts
                a = _filter_points(a, a.next)
                c = _filter_points(c, c.next)

                # run earcut on each half
                _earcut_linked(a, triangles, dim, min_x, min_y, inv_size)
                _earcut_linked(c, triangles, dim, min_x, min_y, inv_size)
                return
            b = b.next
        a = a.next
        if a is start:
            break


# interlink polygon nodes in z-order
def _index_curve(start, min_x, min_y, inv_size):
    p = start
    while True:
        if p.z is None:
            p.z = _z_order(p.x, p.y, min_x, min_y, inv_size)
        p.prev_z = p.prev
        p.next_z = p.next
        p = p.next
        if p is start:
            break

    p.prev_z.next_z = None
    p.prev_z = None

    _sort_linked(p)


# Simon Tatham's linked list merge sort algorithm
# http://www.chiark.greenend.org.uk/~sgtatham/algorithms/listsort.html
def _sort_linked(list_):
    in_size = 1

    while True:
        p = list_
        list_ = None
        tail = None
        num_merges = 0

        while p:
            num_merges += 1
            q = p
            p_size = 0
            for _ in range(in_size):
                p_size += 1
                q = q.next_z
                if not q:
                    break
            q_size = in_size

            while p_size > 0 or (q_size > 0 and q):
                if p_size != 0 and (q_size == 0 or not q or p.z <= q.z):
                    e = p
                    p = p.next_z
                    p_size -= 1
                else:
                    e = q
                    q = q.next_z
                    q_size -= 1

                if tail:
                    tail.next_z = e
                else:
                    list_ = e

                e.prev_z = tail
                tail = e

            p = q

        tail.next_z = None
        in_size *= 2

        if num_merges <= 1:
            break

    return list_


# z-order of a point given coords and inverse of the longer side of data bbox
def _z_order(x, y, min_x, min_y, inv_size):
    # coords are transformed into non-negative 15-bit integer range;
    # int() truncation + explicit masks reproduce JS |0 / int32 semantics
    x = int(32767 * (x - min_x) * inv_size)
    y = int(32767 * (y - min_y) * inv_size)

    x = (x | (x << 8)) & 0x00FF00FF
    x = (x | (x << 4)) & 0x0F0F0F0F
    x = (x | (x << 2)) & 0x33333333
    x = (x | (x << 1)) & 0x55555555

    y = (y | (y << 8)) & 0x00FF00FF
    y = (y | (y << 4)) & 0x0F0F0F0F
    y = (y | (y << 2)) & 0x33333333
    y = (y | (y << 1)) & 0x55555555

    return x | (y << 1)


# check if a point lies within a convex triangle
def _point_in_triangle(ax, ay, bx, by, cx, cy, px, py):
    return (
        (cx - px) * (ay - py) - (ax - px) * (cy - py) >= 0
        and (ax - px) * (by - py) - (bx - px) * (ay - py) >= 0
        and (bx - px) * (cy - py) - (cx - px) * (by - py) >= 0
    )


# check if a diagonal between two polygon nodes is valid
# (lies in polygon interior)
def _is_valid_diagonal(a, b):
    return (
        a.next.i != b.i
        and a.prev.i != b.i
        and not _intersects_polygon(a, b)  # doesn't intersect other edges
        and (
            _locally_inside(a, b)
            and _locally_inside(b, a)
            and _middle_inside(a, b)  # locally visible
            and (_area(a.prev, a, b.prev) or _area(a, b.prev, b))
            # does not create opposite-facing sectors
            or _equals(a, b)
            and _area(a.prev, a, a.next) > 0
            and _area(b.prev, b, b.next) > 0  # special zero-length case
        )
    )


# signed area of a triangle
def _area(p, q, r):
    return (q.y - p.y) * (r.x - q.x) - (q.x - p.x) * (r.y - q.y)


# check if two points are equal
def _equals(p1, p2):
    return p1.x == p2.x and p1.y == p2.y


# check if two segments intersect
def _intersects(p1, q1, p2, q2):
    o1 = _sign(_area(p1, q1, p2))
    o2 = _sign(_area(p1, q1, q2))
    o3 = _sign(_area(p2, q2, p1))
    o4 = _sign(_area(p2, q2, q1))

    if o1 != o2 and o3 != o4:
        return True  # general case

    if o1 == 0 and _on_segment(p1, p2, q1):
        return True  # p1, q1 and p2 are collinear and p2 lies on p1q1
    if o2 == 0 and _on_segment(p1, q2, q1):
        return True  # p1, q1 and q2 are collinear and q2 lies on p1q1
    if o3 == 0 and _on_segment(p2, p1, q2):
        return True  # p2, q2 and p1 are collinear and p1 lies on p2q2
    if o4 == 0 and _on_segment(p2, q1, q2):
        return True  # p2, q2 and q1 are collinear and q1 lies on p2q2

    return False


# for collinear points p, q, r, check if point q lies on segment pr
def _on_segment(p, q, r):
    return (
        q.x <= max(p.x, r.x)
        and q.x >= min(p.x, r.x)
        and q.y <= max(p.y, r.y)
        and q.y >= min(p.y, r.y)
    )


def _sign(num):
    return 1 if num > 0 else -1 if num < 0 else 0


# check if a polygon diagonal intersects any polygon segments
def _intersects_polygon(a, b):
    p = a
    while True:
        if (
            p.i != a.i
            and p.next.i != a.i
            and p.i != b.i
            and p.next.i != b.i
            and _intersects(p, p.next, a, b)
        ):
            return True
        p = p.next
        if p is a:
            break

    return False


# check if a polygon diagonal is locally inside the polygon
def _locally_inside(a, b):
    if _area(a.prev, a, a.next) < 0:
        return _area(a, b, a.next) >= 0 and _area(a, a.prev, b) >= 0
    return _area(a, b, a.prev) < 0 or _area(a, a.next, b) < 0


# check if the middle point of a polygon diagonal is inside the polygon
def _middle_inside(a, b):
    p = a
    inside = False
    px = (a.x + b.x) / 2
    py = (a.y + b.y) / 2
    while True:
        if (
            ((p.y > py) != (p.next.y > py))
            and p.next.y != p.y
            and (px < (p.next.x - p.x) * (py - p.y) / (p.next.y - p.y) + p.x)
        ):
            inside = not inside
        p = p.next
        if p is a:
            break

    return inside


# link two polygon vertices with a bridge; if the vertices belong to the
# same ring, it splits the polygon into two
def _split_polygon(a, b):
    a2 = _Node(a.i, a.x, a.y)
    b2 = _Node(b.i, b.x, b.y)
    an = a.next
    bp = b.prev

    a.next = b
    b.prev = a

    a2.next = an
    an.prev = a2

    b2.next = a2
    a2.prev = b2

    bp.next = b2
    b2.prev = bp

    return b2


# create a node and optionally link it with the previous one
# (in a circular doubly linked list)
def _insert_node(i, x, y, last):
    p = _Node(i, x, y)

    if not last:
        p.prev = p
        p.next = p
    else:
        p.next = last.next
        p.prev = last
        last.next.prev = p
        last.next = p
    return p


def _remove_node(p):
    p.next.prev = p.prev
    p.prev.next = p.next

    if p.prev_z:
        p.prev_z.next_z = p.next_z
    if p.next_z:
        p.next_z.prev_z = p.prev_z


def _signed_area(data, start, end, dim):
    total = 0
    j = end - dim
    for i in range(start, end, dim):
        total += (data[j] - data[i]) * (data[i + 1] + data[j + 1])
        j = i
    return total
