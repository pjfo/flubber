#!/usr/bin/env python3
"""Generate demos/manim.html — the manim example page for the Pages site.

Embeds the pre-rendered videos (flubber_demo.mp4, flubber_vs_transform.mp4,
committed to the repo; see the render commands on the page) and inlines the
full source of demos/manim_flubber_demo.py as the example code. Rendering
the videos requires manim; regenerating this page does not:

    python demos/generate_manim_page.py
"""

import html
import os

import flubber

HERE = os.path.dirname(os.path.abspath(__file__))

PAGE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8"/>
<title>flubber (Python port) — manim example</title>
<style>
  body {{ font-family: -apple-system, "Segoe UI", Roboto, sans-serif; margin: 0 auto;
         max-width: 980px; padding: 24px 10px 60px; color: #222; background: #fafafa; }}
  h1 {{ font-size: 22px; }} h2 {{ font-size: 17px; margin: 34px 0 4px; }}
  p.note {{ color: #666; font-size: 13px; }}
  a {{ color: #1a7fb8; }}
  video {{ width: 100%; height: auto; background: #000; border: 1px solid #ddd;
          border-radius: 6px; display: block; }}
  pre {{ background: #fff; border: 1px solid #ddd; border-radius: 6px;
        padding: 14px 16px; overflow-x: auto; font-size: 12.5px; line-height: 1.5; }}
  code {{ font-family: ui-monospace, "SF Mono", Menlo, Consolas, monospace; }}
  @media (prefers-color-scheme: dark) {{
    body {{ background: #16181d; color: #ddd; }}
    video, pre {{ background: #1e2128; border-color: #333; }}
    p.note {{ color: #999; }}
    a {{ color: #58aee0; }}
  }}
</style>
</head>
<body>
<h1>flubber × manim</h1>
<p class="note">The videos below were rendered with
<a href="https://www.manim.community/">Manim Community Edition</a> driving
shape morphs through the Python flubber package's
<code>flubber.manim.FlubberTransform</code> — a drop-in alternative to manim's
<code>Transform</code>. Also see the
<a href="./">interactive demo page</a>.</p>

<h2>FlubberTransform showcase</h2>
<p class="note">circle → star → three circles (separate) → two polygons
(unequal many-to-many) → square (combine)</p>
<video controls autoplay muted loop playsinline>
  <source src="flubber_demo.mp4" type="video/mp4"/>
  <source src="flubber_demo.webm" type="video/webm"/>
</video>

<h2>Manim's Transform (left) vs FlubberTransform (right)</h2>
<p class="note">Native <code>Transform</code> cross-fades control points and
can pinch or self-intersect; <code>FlubberTransform</code> keeps the outline a
clean, simple polygon throughout the morph.</p>
<video controls autoplay muted loop playsinline>
  <source src="flubber_vs_transform.mp4" type="video/mp4"/>
  <source src="flubber_vs_transform.webm" type="video/webm"/>
</video>

<h2>Nested stars: Transform (left) vs FlubberTransform (right)</h2>
<p class="note">A small five-pointed star — rotated 36° so its points aim at
the troughs of the star around it — grows into the outer star. The native
<code>Transform</code> spins and shears through the morph;
<code>FlubberTransform</code> just grows the outline into place.</p>
<video controls autoplay muted loop playsinline>
  <source src="star_in_star.mp4" type="video/mp4"/>
  <source src="star_in_star.webm" type="video/webm"/>
</video>

<h2>Render it yourself</h2>
<pre><code>pip install flubber[manim]
manim -qm demos/manim_flubber_demo.py FlubberDemo
manim -qm demos/manim_flubber_demo.py FlubberVsTransform
manim -qm demos/manim_flubber_demo.py StarInStar</code></pre>

<h2>The example code (demos/manim_flubber_demo.py)</h2>
<pre><code>{code}</code></pre>
</body>
</html>
"""


def main():
    with open(os.path.join(HERE, "manim_flubber_demo.py")) as f:
        code = html.escape(f.read())
    out = os.path.join(HERE, "manim.html")
    with open(out, "w") as f:
        f.write(PAGE.format(code=code, version=flubber.__version__))
    print("wrote %s (%.1f KB)" % (out, os.path.getsize(out) / 1024))


if __name__ == "__main__":
    main()
