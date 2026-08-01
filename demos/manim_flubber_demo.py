"""Demo scenes for the flubber ManimCE integration.

Render with:

    manim -pql demos/manim_flubber_demo.py FlubberDemo
    manim -pql demos/manim_flubber_demo.py FlubberVsTransform
    manim -pql demos/manim_flubber_demo.py StarInStar

Requires `pip install flubber[manim]`.
"""

from manim import (
    BLUE,
    DOWN,
    GREEN,
    LEFT,
    ORANGE,
    PI,
    PURPLE,
    RED,
    RIGHT,
    TAU,
    TEAL,
    UP,
    YELLOW,
    Circle,
    RegularPolygon,
    Scene,
    Square,
    Star,
    Transform,
    Triangle,
    VGroup,
)

from flubber.manim import FlubberTransform


class FlubberDemo(Scene):
    """One-to-one, one-to-many, and unequal many-to-many morphs."""

    def construct(self):
        # 1 -> 1: circle to star
        shape = Circle(radius=1.5, color=YELLOW, fill_opacity=0.8)
        self.add(shape)
        self.wait(0.3)
        star = Star(n=5, outer_radius=1.5, color=RED, fill_opacity=0.8)
        self.play(FlubberTransform(shape, star), run_time=1.5)
        self.wait(0.3)

        # 1 -> N: star separates into three circles
        circles = VGroup(
            *[
                Circle(radius=0.6, color=c, fill_opacity=0.8).shift(
                    x * RIGHT
                )
                for x, c in [(-3, BLUE), (0, GREEN), (3, PURPLE)]
            ]
        )
        self.play(FlubberTransform(shape, circles), run_time=1.5)
        self.wait(0.3)

        # N -> M (3 -> 2, padded): circles combine into two polygons
        polygons = VGroup(
            RegularPolygon(n=6, color=ORANGE, fill_opacity=0.8)
            .scale(1.2)
            .shift(2 * LEFT),
            Triangle(color=TEAL, fill_opacity=0.8).scale(1.2).shift(2 * RIGHT),
        )
        self.play(FlubberTransform(shape, polygons), run_time=1.5)
        self.wait(0.3)

        # N -> 1: everything combines back into a square
        square = Square(side_length=2.5, color=YELLOW, fill_opacity=0.8)
        self.play(FlubberTransform(shape, square), run_time=1.5)
        self.wait(0.5)


class FlubberVsTransform(Scene):
    """Side by side: Manim's Transform (left) vs FlubberTransform (right)."""

    def construct(self):
        source_l = Star(n=7, outer_radius=1.2, color=BLUE, fill_opacity=0.8)
        source_r = source_l.copy()
        source_l.shift(3 * LEFT + DOWN)
        source_r.shift(3 * RIGHT + DOWN)
        target_l = Circle(radius=1.2, color=GREEN, fill_opacity=0.8).shift(
            3 * LEFT + UP
        )
        target_r = target_l.copy().shift(6 * RIGHT)

        self.add(source_l, source_r)
        self.wait(0.3)
        self.play(
            Transform(source_l, target_l),
            FlubberTransform(source_r, target_r),
            run_time=2,
        )
        self.wait(0.5)


class StarInStar(Scene):
    """A small star nested in a large one grows to fill it.

    The inner star is rotated by 36 degrees (PI/5) so its points aim at the
    troughs of the outer star, and sized so its tips exactly touch them.
    Left: Manim's Transform. Right: FlubberTransform.
    """

    OUTER_RADIUS = 1.7
    TROUGH_RADIUS = 0.75  # the outer star's inner radius

    def make_stars(self, center):
        outer = Star(
            n=5,
            outer_radius=self.OUTER_RADIUS,
            inner_radius=self.TROUGH_RADIUS,
            start_angle=TAU / 4,
            color=TEAL,
            fill_opacity=0.85,
        ).shift(center)
        inner = Star(
            n=5,
            # tips reach exactly to the outer star's troughs, proportions kept
            outer_radius=self.TROUGH_RADIUS,
            inner_radius=self.TROUGH_RADIUS**2 / self.OUTER_RADIUS,
            start_angle=TAU / 4 + PI / 5,  # points aim at the outer troughs
            color=YELLOW,
            fill_opacity=0.85,
        ).shift(center)
        # faint outline of the target so the silhouette stays visible
        ghost = outer.copy().set_fill(opacity=0).set_stroke(TEAL, width=2, opacity=0.4)
        return inner, outer, ghost

    def construct(self):
        inner_l, outer_l, ghost_l = self.make_stars(3 * LEFT)
        inner_r, outer_r, ghost_r = self.make_stars(3 * RIGHT)

        self.add(ghost_l, ghost_r, inner_l, inner_r)
        self.wait(0.4)
        self.play(
            Transform(inner_l, outer_l),
            FlubberTransform(inner_r, outer_r),
            run_time=2.5,
        )
        self.wait(0.6)
