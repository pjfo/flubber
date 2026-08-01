"""Tests for the ManimCE integration (flubber.manim).

Skipped entirely when manim is not installed. Nothing here renders video:
Animation objects are driven directly via begin()/interpolate(), which needs
no Scene, ffmpeg, or display.
"""

import math

import pytest

manim = pytest.importorskip("manim")

import numpy as np  # noqa: E402  (manim guarantees numpy)

from flubber.manim import (  # noqa: E402
    FlubberTransform,
    apply_rings,
    rings_to_vmobject,
    vmobject_to_rings,
)

from .helpers import in_delta  # noqa: E402


def bbox(vmob):
    points = vmob.get_all_points()
    return (
        points[:, 0].min(),
        points[:, 1].min(),
        points[:, 0].max(),
        points[:, 1].max(),
    )


def two_squares():
    vmob = manim.VMobject()
    for dx in (-2, 2):
        corners = [
            np.array([dx + x, y, 0.0])
            for x, y in [(-0.5, -0.5), (0.5, -0.5), (0.5, 0.5), (-0.5, 0.5)]
        ]
        vmob.start_new_path(corners[0])
        vmob.add_points_as_corners(np.array(corners[1:] + corners[:1]))
    return vmob


class TestVmobjectToRings:
    def test_square_is_one_closed_ring(self):
        rings, mean_z = vmobject_to_rings(manim.Square(side_length=2))
        assert len(rings) == 1
        assert mean_z == 0.0
        ring = rings[0]
        assert len(ring) >= 4
        # No duplicated closing point
        assert not in_delta(ring[-1], ring[0], 1e-9)
        for x, y in ring:
            assert -1 - 1e-6 <= x <= 1 + 1e-6
            assert -1 - 1e-6 <= y <= 1 + 1e-6

    def test_circle_points_lie_on_circle(self):
        rings, _ = vmobject_to_rings(manim.Circle(radius=1.5))
        assert len(rings) == 1
        for x, y in rings[0]:
            # Manim's circle is a cubic-Bézier approximation; its radial
            # error is far below this tolerance.
            assert abs(math.hypot(x, y) - 1.5) < 1e-2

    def test_density_scales_with_max_segment_length(self):
        circle = manim.Circle(radius=1)
        coarse, _ = vmobject_to_rings(circle, max_segment_length=0.1)
        fine, _ = vmobject_to_rings(circle, max_segment_length=0.05)
        assert len(fine[0]) > 1.5 * len(coarse[0])
        # Sampling step should actually bound the segment length
        ring = fine[0]
        for a, b in zip(ring, ring[1:]):
            assert math.hypot(b[0] - a[0], b[1] - a[1]) <= 0.05 + 1e-9

    def test_two_subpaths_give_two_rings(self):
        rings, _ = vmobject_to_rings(two_squares())
        assert len(rings) == 2

    def test_vgroup_family_is_flattened(self):
        group = manim.VGroup(
            manim.Square(side_length=1).shift(2 * manim.LEFT),
            manim.Circle(radius=0.5).shift(2 * manim.RIGHT),
        )
        rings, _ = vmobject_to_rings(group)
        assert len(rings) == 2

    def test_mean_z_preserved(self):
        square = manim.Square(side_length=2).shift(3 * manim.OUT)
        _, mean_z = vmobject_to_rings(square)
        assert in_delta(mean_z, 3.0, 1e-9)


class TestRingsToVmobject:
    def test_roundtrip(self):
        ring = [[0, 0], [2, 0], [2, 1], [0, 1]]
        vmob = rings_to_vmobject([ring])
        back, mean_z = vmobject_to_rings(vmob, max_segment_length=100)
        assert mean_z == 0.0
        assert len(back) == 1
        assert in_delta(back[0], ring)

    def test_multiple_rings_stay_separate_subpaths(self):
        rings = [
            [[0, 0], [1, 0], [1, 1]],
            [[3, 0], [4, 0], [4, 1]],
        ]
        vmob = rings_to_vmobject(rings)
        assert len(vmob.get_subpaths()) == 2

    def test_apply_rings_clears_submobjects(self):
        group = manim.VGroup(manim.Square(), manim.Circle())
        apply_rings(group, [[[0, 0], [1, 0], [1, 1]]])
        rings, _ = vmobject_to_rings(group)
        assert len(rings) == 1

    def test_z_coordinate(self):
        vmob = rings_to_vmobject([[[0, 0], [1, 0], [1, 1]]], z=2.5)
        assert in_delta(float(vmob.points[:, 2].mean()), 2.5, 1e-9)


class TestFlubberTransform:
    def make(self, source, target, **kwargs):
        kwargs.setdefault("rate_func", manim.linear)
        anim = FlubberTransform(source, target, **kwargs)
        anim.begin()
        return anim

    def test_rejects_non_vmobjects(self):
        with pytest.raises(TypeError):
            FlubberTransform(manim.Square(), manim.Point())

    def test_endpoints_and_midpoint(self):
        source = manim.Circle(radius=1)
        target = manim.Square(side_length=2).shift(4 * manim.RIGHT)
        anim = self.make(source, target)

        anim.interpolate(0)
        x0, y0, x1, y1 = bbox(source)
        assert in_delta([x0, y0, x1, y1], [-1, -1, 1, 1], 1e-2)

        anim.interpolate(0.5)
        points = source.get_all_points()
        assert np.isfinite(points).all()
        cx = (bbox(source)[0] + bbox(source)[2]) / 2
        assert 1 < cx < 3  # between the two shapes' centers

        anim.interpolate(1)
        anim.finish()
        x0, y0, x1, y1 = bbox(source)
        assert in_delta([x0, y0, x1, y1], [3, -1, 5, 1], 1e-6)

    def test_rate_func_is_applied(self):
        source = manim.Square(side_length=1).shift(2 * manim.LEFT)
        target = manim.Square(side_length=1).shift(2 * manim.RIGHT)
        anim = self.make(source, target, rate_func=lambda t: 0.0)
        anim.interpolate(0.75)
        cx = (bbox(source)[0] + bbox(source)[2]) / 2
        assert in_delta(cx, -2, 1e-6)

    def test_one_to_many_uses_separate(self):
        source = manim.Square(side_length=2)
        anim = self.make(source, two_squares())
        assert len(anim._interpolators) == 2
        anim.interpolate(0.5)
        assert np.isfinite(source.get_all_points()).all()

    def test_many_to_one_uses_combine(self):
        target = manim.Square(side_length=2)
        anim = self.make(two_squares(), target)
        assert len(anim._interpolators) == 2
        anim.interpolate(0.5)

    def test_unequal_many_to_many_pads(self):
        three = manim.VGroup(
            *[
                manim.Circle(radius=0.4).shift(x * manim.RIGHT)
                for x in (-2, 0, 2)
            ]
        )
        anim = self.make(two_squares(), three)
        assert len(anim._interpolators) == 3
        for alpha in (0, 0.25, 0.5, 0.75, 1):
            anim.interpolate(alpha)
            assert np.isfinite(anim.mobject.get_all_points()).all()

    def test_style_midpoint(self):
        source = manim.Square(fill_color=manim.PURE_RED, fill_opacity=1)
        target = manim.Square(fill_color=manim.PURE_BLUE, fill_opacity=1)
        anim = self.make(source, target)
        anim.interpolate(0.5)
        rgba = np.asarray(source.fill_rgbas)[0]
        assert in_delta(list(rgba), [0.5, 0.0, 0.5, 1.0], 1e-6)

    def test_finish_restores_true_target_geometry(self):
        source = manim.Square(side_length=2)
        target = manim.Circle(radius=1)
        anim = self.make(source, target)
        anim.interpolate(1)
        anim.finish()
        # become() should restore the target's exact curve count,
        # not flubber's dense polygonal resampling.
        assert source.get_num_curves() == target.get_num_curves()

    def test_full_alpha_sweep_is_finite(self):
        source = manim.Star(n=7, outer_radius=1.5)
        target = manim.Triangle()
        anim = self.make(source, target)
        for i in range(21):
            anim.interpolate(i / 20)
            assert np.isfinite(source.get_all_points()).all()
