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
    return [_sample_subpath(sp, msl) for sp in subpaths], _mean_z(subpaths)


def apply_rings(vmob, rings, z=0.0):
    """Replace *vmob*'s geometry with the given rings, drawn as polygons.

    Each ring becomes its own closed subpath. Any submobjects with points
    have their points cleared so only the root geometry renders.
    """
    for member in vmob.get_family():
        if member is not vmob and member.has_points():
            member.reset_points()
    vmob.reset_points()
    for ring in rings:
        pts = np.array(
            [[float(p[0]), float(p[1]), z] for p in ring], dtype=float
        )
        closed = np.vstack([pts, pts[:1]])
        vmob.start_new_path(closed[0])
        vmob.add_points_as_corners(closed[1:])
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

    ``max_segment_length`` (scene units) controls sampling density; by
    default it is 1/50 of the combined bounding box of both shapes.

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
        self.replace_mobject_with_target_in_scene = (
            replace_mobject_with_target_in_scene
        )
        super().__init__(mobject, **kwargs)

    def begin(self):
        from_subpaths = _family_subpaths(self.mobject)
        to_subpaths = _family_subpaths(self.target_mobject)
        if not from_subpaths or not to_subpaths:
            raise ValueError(
                "FlubberTransform needs both mobjects to have points"
            )
        msl = self.max_segment_length or _default_msl(
            from_subpaths + to_subpaths
        )
        self._z0 = _mean_z(from_subpaths)
        self._z1 = _mean_z(to_subpaths)
        from_rings = [_sample_subpath(sp, msl) for sp in from_subpaths]
        to_rings = [_sample_subpath(sp, msl) for sp in to_subpaths]
        self._interpolators = _make_interpolators(from_rings, to_rings, msl)
        self._style0 = _style_carrier(self.mobject)
        self._style1 = _style_carrier(self.target_mobject)
        super().begin()

    def interpolate_mobject(self, alpha):
        # Animation applies rate_func inside the default interpolate_mobject,
        # so an override receives raw alpha and must apply it itself.
        a = self.rate_func(alpha)
        a = 0.0 if a < 0.0 else 1.0 if a > 1.0 else float(a)
        rings = [fn(a) for fn in self._interpolators]
        z = (1.0 - a) * self._z0 + a * self._z1
        apply_rings(self.mobject, rings, z=z)
        self.mobject.interpolate_color(self._style0, self._style1, a)

    def finish(self):
        super().finish()
        # Flubber's t=1 output is a polygonal resampling of the target;
        # snap back the target's true geometry, structure, and styles.
        self.mobject.become(self.target_mobject.copy())

    def clean_up_from_scene(self, scene):
        super().clean_up_from_scene(scene)
        if self.replace_mobject_with_target_in_scene:
            scene.replace(self.mobject, self.target_mobject)

    def get_all_mobjects(self):
        return self.mobject, self.starting_mobject, self.target_mobject


def _family_subpaths(vmob):
    subpaths = []
    for member in vmob.family_members_with_points():
        if isinstance(member, VMobject):
            subpaths.extend(member.get_subpaths())
    return subpaths


def _default_msl(subpaths):
    points = np.vstack(subpaths)
    extent = max(np.ptp(points[:, 0]), np.ptp(points[:, 1]))
    return max(extent / _SEGMENTS_PER_EXTENT, 1e-3)


def _mean_z(subpaths):
    return float(np.mean(np.vstack(subpaths)[:, 2]))


def _sample_subpath(subpath, msl):
    """Sample a (4k, 3) cubic-Bézier subpath into a ring of [x, y] points."""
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
    if len(ring) > 1 and math.hypot(
        ring[-1][0] - ring[0][0], ring[-1][1] - ring[0][1]
    ) < 1e-6 * extent:
        ring.pop()
    return ring


def _make_interpolators(from_rings, to_rings, msl):
    """Pick the flubber call matching the subpath cardinality."""
    n_from, n_to = len(from_rings), len(to_rings)
    if n_from == 1 and n_to == 1:
        return [interpolate(from_rings[0], to_rings[0], msl, string=False)]
    if n_from == 1:
        return separate(from_rings[0], to_rings, msl, string=False)
    if n_to == 1:
        return combine(from_rings, to_rings[0], msl, string=False)
    count = max(n_from, n_to)
    return interpolate_all(
        _pad(from_rings, count), _pad(to_rings, count), msl, string=False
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
