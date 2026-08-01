# flubber

Some best-guess methods for smoothly interpolating between 2-D shapes — a pure-Python port of [veltman/flubber](https://github.com/veltman/flubber).

![Flubber in action](https://user-images.githubusercontent.com/2120446/27014160-e0ce7c04-4ea7-11e7-8da4-5dde839290eb.gif)

### Why?

Let's say you want to animate between two SVG paths or canvas shapes in a visualization. If you plug their coordinates or their path strings into a naive interpolator, it might work if the shapes *correspond* to each other really well — for example, turning a triangle into a different triangle. But once your shapes don't really correspond, you'll get unpredictable results with weird inversions and sudden jumps.

The goal of this library is to provide a best-guess interpolation for any two arbitrary shapes (or collections of shapes) that results in a reasonably smooth animation, without overthinking it.

### Installation

```sh
pip install flubber
```

The package is pure Python with **zero runtime dependencies** — the geometry and SVG machinery it needs (earcut triangulation, TopoJSON merging, SVG path parsing and arc-length measurement, the required d3 helpers) is ported directly into the package.

### How to use

Flubber expects a shape input to be either an SVG path string or a list of `[x, y]` points (a "ring"):

```python
"M100,100 L200,100 L150,200Z"          # a triangle as a path string
[[100, 100], [200, 100], [150, 200]]   # a triangle as a ring
```

It doesn't matter whether your ring has a closing point identical to the first point. Mixing and matching input types is OK.

Flubber methods return **interpolators**: callables you invoke with a value from 0 to 1, where 0 is the beginning of the animation and 1 is the end.

```python
import flubber

triangle = "M1,0 L2,2 L0,2 Z"
pentagon = [[0, 0], [2, 0], [2, 1], [1, 2], [0, 1]]

interpolator = flubber.interpolate(triangle, pentagon)

interpolator(0)     # "M1,0 L2,2 L0,2 Z" (the original string, verbatim)
interpolator(0.5)   # a path string halfway between the two shapes
interpolator(1)     # path string for the pentagon
```

Animating with matplotlib, for example:

```python
import flubber
import matplotlib.pyplot as plt
from matplotlib.animation import FuncAnimation
from matplotlib.patches import Polygon

star = "M50,10 L61,40 L95,40 L67,60 L78,90 L50,72 L22,90 L33,60 L5,40 L39,40Z"
interpolator = flubber.interpolate(star, [[20, 20], [80, 20], [80, 80], [20, 80]], string=False)

fig, ax = plt.subplots()
ax.set_xlim(0, 100); ax.set_ylim(100, 0); ax.set_aspect("equal")
patch = ax.add_patch(Polygon(interpolator(0), closed=True))

anim = FuncAnimation(fig, lambda f: patch.set_xy(interpolator(f / 60)), frames=61, interval=16)
plt.show()
```

### Using with ManimCE

The optional `flubber.manim` module integrates with [Manim Community Edition](https://www.manim.community/), providing `FlubberTransform` — a drop-in alternative to Manim's `Transform` that morphs shape outlines with flubber instead of Manim's point alignment:

```sh
pip install flubber[manim]
```

(Installing Manim itself may need system packages — on Debian/Ubuntu, `apt install libpango1.0-dev pkg-config python3-dev ffmpeg` — see the [Manim installation docs](https://docs.manim.community/en/stable/installation.html).)

```python
from manim import Scene, Circle, Star
from flubber.manim import FlubberTransform

class Morph(Scene):
    def construct(self):
        circle = Circle(radius=1.5)
        self.add(circle)
        self.play(FlubberTransform(circle, Star(outer_radius=1.5)))
```

`FlubberTransform(mobject, target, max_segment_length=None, match_center=False, tile=None, replace_mobject_with_target_in_scene=False, **animation_kwargs)` handles any combination of subpath counts automatically: one-to-one shapes use `interpolate`, one-to-many uses `separate`, many-to-one uses `combine`, and unequal many-to-many pads the smaller side and uses `interpolate_all`. `VGroup`s work — the whole family's subpaths are morphed.

Helpers `vmobject_to_rings(vmob, max_segment_length=None)`, `rings_to_vmobject(rings, z=0.0, template=None)`, and `apply_rings(vmob, rings, z=0.0)` convert between VMobject subpaths and flubber rings if you want to drive the core flubber API yourself (e.g. with a `ValueTracker` and an updater).

Notes:

* Here `max_segment_length` is in **Manim scene units**, not SVG pixels; when omitted it defaults to 1/50 of the shapes' combined bounding box, which roughly matches the density flubber's default of `10` gives a typical SVG.
* Like `Transform`, the morph ends at the target's **absolute position** — position the target first (e.g. `target.move_to(source)`) if the shape shouldn't travel, or pass `match_center=True` to morph in place (the target's shape is recentered onto the source).
* During the morph the mobject renders as a single flat-styled outline (fill/stroke are interpolated between the two shapes' styles); when the animation finishes it becomes an exact copy of the target, restoring per-submobject styles. `lag_ratio` has no effect.
* Open subpaths (lines, arcs, unclosed curves) morph as open paths — no phantom closing edge is drawn. Pairs where at least one side is open use endpoint-aligned arc-length resampling instead of flubber's closed-ring alignment; a closed partner is cut at the best-matching point and rendered as a loop. Holes still render as separate filled shapes while morphing (flubber has no hole support).
* One↔many morphs tile the single shape into pieces (flubber's `separate`/`combine`) only when it is closed and has visible fill — on a stroke-only shape the pieces' internal seams would show as stray lines, so the pieces instead morph to/from coincident copies of the full outline. Pass `tile=True`/`tile=False` to force either strategy.
* Don't feed raw SVG path strings (y-down pixel coordinates) into the same morph as scene-space mobjects — convert them with Manim's `SVGMobject` first.

Try the demo scenes (pre-rendered videos are on the
**[manim example page](https://pjfo.github.io/flubber/manim.html)**):

```sh
manim -pql demos/manim_flubber_demo.py FlubberDemo
manim -pql demos/manim_flubber_demo.py FlubberVsTransform
```

### Demo

**[Live demo page](https://pjfo.github.io/flubber/)** — every animation frame
on it is precomputed by the Python package (regenerated and deployed from
`master` by GitHub Actions, which also runs the test suite). The site also
hosts the **[manim example page](https://pjfo.github.io/flubber/manim.html)**
with the pre-rendered `FlubberTransform` videos and their source.

To build it locally instead:

```sh
python demos/generate_demo.py
open demos/index.html      # or just double-click it
```

### API

All functions take shapes as path strings or rings interchangeably. If a path string includes holes or multiple shapes, everything but the first outer shape is ignored.

Common keyword options:

* `string` — whether interpolators return SVG path strings (`True`, default) or rings (lists of `[x, y]` points).
* `max_segment_length` — before interpolating, long segments are subdivided so none exceeds this length; the lower the number, the smoother the animation, at the expense of performance. Pass `None`, `False`, or `math.inf` for no smoothing. (default: `10`)

#### flubber.interpolate(from_shape, to_shape, max_segment_length=10, string=True)

Returns an interpolator between two shapes:

```python
interpolator = flubber.interpolate(triangle, octagon)

interpolator(0)    # an SVG triangle path string
interpolator(0.5)  # something halfway between the triangle and the octagon
interpolator(1)    # an SVG octagon path string
```

When an input was given as a path string, the interpolator returns that exact original string at `t ≈ 0` / `t ≈ 1` (within `1e-4`), so animations start and end pixel-perfect.

#### flubber.separate(from_shape, to_shapes, max_segment_length=10, string=True, single=False)

Interpolate from one shape to a list of shapes: the source is triangulated and split into `len(to_shapes)` pieces, each matched with a target. Returns a list of interpolators (one per target), or — with `single=True` — one interpolator producing a joined path string (or a list of rings when `string=False`).

```python
interpolators = flubber.separate(square, [triangle1, triangle2, triangle3])
frame = " ".join(fn(0.5) for fn in interpolators)
```

#### flubber.combine(from_shapes, to_shape, max_segment_length=10, string=True, single=False)

The reverse of `separate()`: interpolate from a list of shapes down to one.

#### flubber.interpolate_all(from_shapes, to_shapes, max_segment_length=10, string=True, single=False)

Pairwise interpolation between two equal-length lists of shapes. Returns a list of interpolators, or one combined interpolator with `single=True`.

#### flubber.to_circle(from_shape, x, y, radius, ...) / flubber.from_circle(x, y, radius, to_shape, ...)

Like `interpolate()`, but for the specific case of transforming a shape to/from a circle centered at `(x, y)` with the given radius. Accepts `max_segment_length` and `string` keywords.

#### flubber.to_rect(from_shape, x, y, width, height, ...) / flubber.from_rect(x, y, width, height, to_shape, ...)

Interpolate a shape to/from a rectangle with top-left corner `(x, y)`. Accepts `max_segment_length` and `string` keywords.

#### flubber.to_path_string(ring)

Join a ring into an SVG path string: `to_path_string([[1, 1], [2, 1], [1.5, 2]])` → `"M1,1L2,1L1.5,2Z"`.

#### flubber.split_path_string(path_string)

Split a path string with multiple subpaths into a list of single-subpath strings: `split_path_string("M1,1 L2,1 M3,3 L4,3")` → `["M1 1L2 1", "M3 3L4 3"]`.

### Differences from the JavaScript original

This port aims for output parity with flubber.js 0.4.2 — the test suite checks path strings byte-for-byte against golden outputs generated by the original library under Node (curve-sampled paths may differ from a specific JS engine in the last floating-point digit).

* Names are pythonic: `interpolateAll` → `interpolate_all`, `toCircle` → `to_circle`, `maxSegmentLength` → `max_segment_length`, etc. Options are keyword arguments instead of an options object.
* Invalid inputs raise `TypeError` (as in JS); asking `separate()` for more pieces than available raises `ValueError` (JS used `RangeError`).
* Number formatting inside path strings follows JavaScript's `Number::toString` (e.g. `100`, not `100.0`), so output strings are drop-in compatible with the JS library's.
* Curved paths are always measured with the ported svg-path-properties code; there is no browser-DOM measurement branch.

### What could be better?

* If two shapes have the same number of points, the point-matching heuristic (least squared distance between vertices under rotation) could be smarter.
* `separate()`/`combine()` piece matching uses centroid distance with a brute-force permutation for up to 8 pieces, and gives up beyond that.
* Holes in shapes aren't supported.

### Credits

This is a port of [flubber](https://github.com/veltman/flubber) by [Noah Veltman](https://github.com/veltman); the interpolation algorithms and API design are his. The port also includes Python translations of the required subsets of these libraries (vendored as private modules):

* [earcut](https://github.com/mapbox/earcut) (ISC) — polygon triangulation
* [topojson-client](https://github.com/topojson/topojson-client) (ISC) — arc-based topology merging
* [svgpath](https://github.com/fontello/svgpath) (MIT) — SVG path parsing and normalization
* [svg-path-properties](https://github.com/rveciana/svg-path-properties) (MIT) — arc-length measurement of curves
* [d3-polygon](https://github.com/d3/d3-polygon) (BSD-3-Clause) — polygon area/centroid/length

### License

MIT — see [LICENSE](LICENSE).
