"""ManimCE integration for flubber.

Provides :class:`FlubberTransform`, a drop-in alternative to Manim's
``Transform`` that morphs between two ``VMobject`` outlines using flubber's
shape interpolation, plus helpers for converting between ``VMobject``
subpaths and flubber rings.

Requires Manim Community Edition; install with ``pip install flubber[manim]``.

Coordinate notes: everything here works in Manim scene units — no y-flip is
performed, because shapes are extracted from and written back to VMobjects in
the same coordinate space. Raw SVG path strings (y-down pixel coordinates)
passed to core flubber functions live in a different space; convert them to a
VMobject first (e.g. with Manim's ``SVGMobject``) before morphing them here.
"""

import copy
import math

try:
    import numpy as np
    from manim import VMobject
    from manim.animation.animation import Animation
except ImportError as exc:  # pragma: no cover - exercised only without manim
    raise ImportError(
        "flubber.manim requires Manim Community Edition. "
        "Install it with: pip install flubber[manim]"
    ) from exc

from ._interpolate import interpolate
from ._multiple import combine, interpolate_all, separate

__all__ = [
    "FlubberTransform",
    "vmobject_to_rings",
    "rings_to_vmobject",
    "apply_rings",
]

# Points per ring when a shape's own extent is used to pick a sampling step;
# matches the density flubber's JS default (10px) gives a typical SVG shape.
_SEGMENTS_PER_EXTENT = 50


def vmobject_to_rings(vmob, max_segment_length=None):
    """Sample every subpath in *vmob*'s family into flubber rings.

    Returns ``(rings, mean_z)`` where ``rings`` is a list of rings (one per
    subpath, each a list of ``[x, y]`` points in scene units) and ``mean_z``
    is the average z-coordinate of the sampled anchors, so callers can
    restore the third dimension after interpolating.

    ``max_segment_length`` is in scene units; when omitted it defaults to
    1/50 of the shape's larger bounding-box dimension. Open subpaths are
    returned as-is — flubber treats every ring as implicitly closed.
    """
    subpaths = _family_subpaths(vmob)
    if not subpaths:
        raise ValueError("VMobject has no points to convert into rings")
    msl = max_segment_length or _default_msl(subpaths)
    return [_sample_subpath(sp, msl)[0] for sp in subpaths], _mean_z(subpaths)


def apply_rings(vmob, rings, z=0.0, closed=None):
    """Replace *vmob*'s geometry with the given rings, drawn as polygons.

    Each ring becomes its own subpath. ``closed`` is an optional list of
    booleans (one per ring); rings marked False are drawn without the
    closing segment back to their first point (for shapes sampled from
    open paths, e.g. lines and arcs). Default: all rings closed.

    Coincident consecutive points (which flubber's point-padding can
    produce, and which make stroke joins spike) are dropped before drawing.
    Any submobjects with points have their points cleared so only the root
    geometry renders.
    """
    for member in vmob.get_family():
        if member is not vmob and member.has_points():
            member.reset_points()
    vmob.reset_points()
    all_pts = [p for ring in rings for p in ring]
    extent = max(
        max(p[0] for p in all_pts) - min(p[0] for p in all_pts),
        max(p[1] for p in all_pts) - min(p[1] for p in all_pts),
        1e-6,
    )
    eps = 1e-7 * extent
    for i, ring in enumerate(rings):
        pts = np.array(
            [[float(p[0]), float(p[1]), z] for p in ring], dtype=float
        )
        # drop coincident consecutive points
        if len(pts) > 1:
            keep = np.ones(len(pts), dtype=bool)
            keep[1:] = (
                np.linalg.norm(np.diff(pts[:, :2], axis=0), axis=1) > eps
            )
            pts = pts[keep]
        if closed is None or closed[i]:
            if (
                len(pts) > 1
                and np.linalg.norm(pts[-1, :2] - pts[0, :2]) <= eps
            ):
                pts = pts[:-1]
            pts = np.vstack([pts, pts[:1]])
        vmob.start_new_path(pts[0])
        if len(pts) > 1:
            vmob.add_points_as_corners(pts[1:])
    return vmob


def rings_to_vmobject(rings, z=0.0, template=None):
    """Build a VMobject (``template.copy()`` if given) from flubber rings."""
    vmob = template.copy() if template is not None else VMobject()
    return apply_rings(vmob, rings, z=z)


class FlubberTransform(Animation):
    """Morph ``mobject`` into ``target_mobject`` using flubber.

    Handles any combination of subpath counts: one-to-one shapes use
    ``interpolate``, one-to-many uses ``separate``, many-to-one uses
    ``combine``, and many-to-many uses ``interpolate_all`` (padding the
    smaller side by cycling copies of its rings when the counts differ).

    ``separate``/``combine`` partition the single shape into tiles, whose
    internal seams are visible on stroked shapes. By default tiling is
    used only when the single shape is closed and has visible fill;
    otherwise the pieces morph to/from coincident copies of the full
    outline, so no seams are drawn. Pass ``tile=True``/``tile=False`` to
    force either strategy.

    ``max_segment_length`` (scene units) controls sampling density; by
    default it is 1/50 of the combined bounding box of both shapes.

    Like manim's ``Transform``, the morph ends at the target's absolute
    position — position the target (e.g. ``target.move_to(source)``) if the
    shape shouldn't travel, or pass ``match_center=True`` to morph in place
    (the target's shape is recentered onto the source's center).

    Open subpaths (lines, arcs, ...) are rendered without a closing
    segment while morphing; the closing edge is drawn only when both the
    corresponding source and target subpaths are closed.

    Limitations: the morph renders as a single flat-styled outline —
    per-submobject styles blend into one until the animation finishes, when
    the mobject becomes an exact copy of the target. ``lag_ratio`` has no
    effect because the whole geometry is rewritten each frame.
    """

    def __init__(
        self,
        mobject,
        target_mobject,
        max_segment_length=None,
        match_center=False,
        tile=None,
        replace_mobject_with_target_in_scene=False,
        **kwargs,
    ):
        if not isinstance(mobject, VMobject) or not isinstance(
            target_mobject, VMobject
        ):
            raise TypeError(
                "FlubberTransform requires VMobjects (shapes with an "
                "outline); got %s -> %s"
                % (type(mobject).__name__, type(target_mobject).__name__)
            )
        self.target_mobject = target_mobject
        self.max_segment_length = max_segment_length
        self.match_center = match_center
        self.tile = tile
        self.replace_mobject_with_target_in_scene = (
            replace_mobject_with_target_in_scene
        )
        super().__init__(mobject, **kwargs)

    def begin(self):
        self._effective_target = (
            self.target_mobject.copy().move_to(self.mobject)
            if self.match_center
            else self.target_mobject
        )
        from_subpaths = _family_subpaths(self.mobject)
        to_subpaths = _family_subpaths(self._effective_target)
        if not from_subpaths or not to_subpaths:
            raise ValueError(
                "FlubberTransform needs both mobjects to have points"
            )
        msl = self.max_segment_length or _default_msl(
            from_subpaths + to_subpaths
        )
        self._z0 = _mean_z(from_subpaths)
        self._z1 = _mean_z(to_subpaths)
        from_sampled = [_sample_subpath(sp, msl) for sp in from_subpaths]
        to_sampled = [_sample_subpath(sp, msl) for sp in to_subpaths]
        from_rings = [ring for ring, _ in from_sampled]
        to_rings = [ring for ring, _ in to_sampled]
        from_closed = [c for _, c in from_sampled]
        to_closed = [c for _, c in to_sampled]
        tile = self.tile
        if tile is None:
            # Piece tiling only reads as a shape splitting/merging when the
            # single side is a closed region with visible fill; a stroke-only
            # (or open) single shape would just show the seams as a wireframe.
            if len(from_rings) == 1 and len(to_rings) > 1:
                tile = from_closed[0] and _has_visible_fill(self.mobject)
            elif len(to_rings) == 1 and len(from_rings) > 1:
                tile = to_closed[0] and _has_visible_fill(
                    self._effective_target
                )
            else:
                tile = True
        self._interpolators, self._closed = _make_interpolators(
            from_rings, from_closed, to_rings, to_closed, msl, tile=tile
        )
        self._style0 = _style_carrier(self.mobject)
        self._style1 = _style_carrier(self._effective_target)
        super().begin()

    def interpolate_mobject(self, alpha):
        # Animation applies rate_func inside the default interpolate_mobject,
        # so an override receives raw alpha and must apply it itself.
        a = self.rate_func(alpha)
        a = 0.0 if a < 0.0 else 1.0 if a > 1.0 else float(a)
        rings = [fn(a) for fn in self._interpolators]
        z = (1.0 - a) * self._z0 + a * self._z1
        apply_rings(self.mobject, rings, z=z, closed=self._closed)
        self.mobject.interpolate_color(self._style0, self._style1, a)

    def finish(self):
        super().finish()
        # Flubber's t=1 output is a polygonal resampling of the target;
        # snap back the target's true geometry, structure, and styles.
        self.mobject.become(self._effective_target.copy())

    def clean_up_from_scene(self, scene):
        super().clean_up_from_scene(scene)
        if self.replace_mobject_with_target_in_scene:
            scene.replace(self.mobject, self._effective_target)

    def get_all_mobjects(self):
        return self.mobject, self.starting_mobject, self.target_mobject


def _family_subpaths(vmob):
    subpaths = []
    for member in vmob.family_members_with_points():
        if isinstance(member, VMobject):
            subpaths.extend(member.get_subpaths())
    return subpaths


def _has_visible_fill(vmob):
    return any(
        member.get_fill_opacity() > 0
        for member in vmob.family_members_with_points()
        if isinstance(member, VMobject)
    )


def _default_msl(subpaths):
    points = np.vstack(subpaths)
    extent = max(np.ptp(points[:, 0]), np.ptp(points[:, 1]))
    return max(extent / _SEGMENTS_PER_EXTENT, 1e-3)


def _mean_z(subpaths):
    return float(np.mean(np.vstack(subpaths)[:, 2]))


def _sample_subpath(subpath, msl):
    """Sample a (4k, 3) cubic-Bézier subpath into a ring of [x, y] points.

    Returns ``(ring, closed)`` where ``closed`` says whether the subpath
    ends where it started (its own closing duplicate is dropped from the
    ring either way — flubber treats rings as implicitly closed).
    """
    ring = [[float(subpath[0][0]), float(subpath[0][1])]]
    for i in range(len(subpath) // 4):
        p0, p1, p2, p3 = subpath[4 * i : 4 * i + 4]
        # Control-polygon length bounds arc length from above (and equals the
        # chord length for corner-style curves), so density never undershoots.
        length = (
            np.linalg.norm(p1 - p0)
            + np.linalg.norm(p2 - p1)
            + np.linalg.norm(p3 - p2)
        )
        n = max(1, math.ceil(length / msl))
        for j in range(1, n + 1):
            t = j / n
            s = 1.0 - t
            b = (
                s * s * s * p0
                + 3.0 * s * s * t * p1
                + 3.0 * s * t * t * p2
                + t * t * t * p3
            )
            ring.append([float(b[0]), float(b[1])])
    # Drop the closing duplicate ourselves: flubber's own dedup epsilon
    # (1e-9 absolute) is too tight for scene-unit coordinates.
    pts = np.array(ring)
    extent = max(np.ptp(pts[:, 0]), np.ptp(pts[:, 1]), 1e-6)
    closed = bool(
        len(ring) > 1
        and math.hypot(ring[-1][0] - ring[0][0], ring[-1][1] - ring[0][1])
        < 1e-6 * extent
    )
    if closed:
        ring.pop()
    return ring, closed


def _make_interpolators(
    from_rings, from_closed, to_rings, to_closed, msl, tile=True
):
    """Build per-piece interpolators and their rendered-closed flags.

    Closed-to-closed pairs use flubber. Pairs with an open end use
    endpoint-aligned resampling instead: flubber's ring pipeline bisects
    and cyclically rotates rings, which would draw points along an open
    path's phantom closing chord and move its gap.

    With ``tile`` true, one-to-many/many-to-one use flubber's
    ``separate``/``combine``, which partition the single shape into pieces
    (closed triangulation output; the counterpart subpath's own flag
    decides whether each piece renders closed). With ``tile`` false those
    cases fall through to padding: the single ring is cycled so every
    counterpart morphs to/from the full outline, and the copies coincide
    at the single-shape end — no internal piece seams are ever drawn.
    """
    n_from, n_to = len(from_rings), len(to_rings)
    if n_from == 1 and n_to == 1:
        fn, closed = _pair_interpolator(
            from_rings[0], from_closed[0], to_rings[0], to_closed[0], msl
        )
        return [fn], [closed]
    if n_from == 1 and tile:
        fns = separate(from_rings[0], to_rings, msl, string=False)
        return fns, list(to_closed)
    if n_to == 1 and tile:
        fns = combine(from_rings, to_rings[0], msl, string=False)
        return fns, list(from_closed)
    count = max(n_from, n_to)
    fns = []
    flags = []
    for f_ring, f_closed, t_ring, t_closed in zip(
        _pad(from_rings, count),
        _pad(from_closed, count),
        _pad(to_rings, count),
        _pad(to_closed, count),
    ):
        fn, closed = _pair_interpolator(f_ring, f_closed, t_ring, t_closed, msl)
        fns.append(fn)
        flags.append(closed)
    return fns, flags


def _pair_interpolator(from_ring, from_closed, to_ring, to_closed, msl):
    if from_closed and to_closed:
        return interpolate(from_ring, to_ring, msl, string=False), True
    return _interpolate_open(from_ring, from_closed, to_ring, to_closed), False


def _interpolate_open(from_ring, from_closed, to_ring, to_closed):
    """Interpolator for pairs where at least one subpath is open.

    Both paths are resampled to a common point count by arc length and
    paired index-wise, choosing the traversal direction (and, for a closed
    partner, the cut position) that minimizes total travel. A closed
    partner becomes a loop polyline with coincident endpoints, so it still
    renders closed while being drawn as an open path.
    """
    n = max(len(from_ring), len(to_ring), 2) + 1
    if from_closed and not to_closed:
        b = _resample_polyline([p[:] for p in to_ring], n)
        a = _best_loop_cut(from_ring, b, n)
    elif to_closed and not from_closed:
        a = _resample_polyline([p[:] for p in from_ring], n)
        b = _best_loop_cut(to_ring, a, n)
    else:  # both open
        a = _resample_polyline([p[:] for p in from_ring], n)
        b = _resample_polyline([p[:] for p in to_ring], n)
        reversed_b = b[::-1]
        if _sum_sq(a, reversed_b) < _sum_sq(a, b):
            b = reversed_b

    def interpolator(t):
        return [
            [pa[0] + t * (pb[0] - pa[0]), pa[1] + t * (pb[1] - pa[1])]
            for pa, pb in zip(a, b)
        ]

    return interpolator


def _best_loop_cut(ring, other, n):
    """Cut a closed ring into an n-point loop polyline aligned with *other*.

    Tries both traversal directions, cutting each at the vertex nearest to
    the open partner's start, and keeps the lower-travel candidate.
    """
    best = None
    best_score = math.inf
    for candidate_ring in (ring, ring[::-1]):
        start = other[0]
        k = min(
            range(len(candidate_ring)),
            key=lambda i: (candidate_ring[i][0] - start[0]) ** 2
            + (candidate_ring[i][1] - start[1]) ** 2,
        )
        loop = candidate_ring[k:] + candidate_ring[:k]
        loop = loop + [loop[0]]  # coincident endpoints: renders closed
        resampled = _resample_polyline(loop, n)
        score = _sum_sq(resampled, other)
        if score < best_score:
            best_score = score
            best = resampled
    return best


def _resample_polyline(points, n):
    """Resample a polyline to n points, uniformly spaced by arc length."""
    pts = np.asarray(points, dtype=float)[:, :2]
    seg = np.linalg.norm(np.diff(pts, axis=0), axis=1)
    cum = np.concatenate([[0.0], np.cumsum(seg)])
    total = cum[-1]
    if total == 0:
        return [[float(pts[0][0]), float(pts[0][1])] for _ in range(n)]
    targets = np.linspace(0.0, total, n)
    xs = np.interp(targets, cum, pts[:, 0])
    ys = np.interp(targets, cum, pts[:, 1])
    return [[float(x), float(y)] for x, y in zip(xs, ys)]


def _sum_sq(a, b):
    return sum(
        (pa[0] - pb[0]) ** 2 + (pa[1] - pb[1]) ** 2 for pa, pb in zip(a, b)
    )


def _pad(rings, count):
    # Flubber mutates rings in place, so padded repeats must be deep copies.
    out = list(rings)
    i = 0
    while len(out) < count:
        out.append(copy.deepcopy(rings[i % len(rings)]))
        i += 1
    return out


def _style_carrier(mobject):
    """A single-style VMobject snapshot safe for ``interpolate_color``.

    Rgba arrays are truncated to one row so the two carriers always have
    matching shapes regardless of per-point gradients on either side.
    """
    members = mobject.family_members_with_points()
    carrier = VMobject()
    carrier.match_style(members[0] if members else mobject)
    for attr in ("fill_rgbas", "stroke_rgbas", "background_stroke_rgbas"):
        rgbas = np.asarray(getattr(carrier, attr, None))
        if rgbas is None or rgbas.size == 0:
            rgbas = np.zeros((1, 4))
        setattr(carrier, attr, np.array(rgbas[:1], dtype=float))
    return carrier
