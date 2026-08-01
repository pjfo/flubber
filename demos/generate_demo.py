#!/usr/bin/env python3
"""Generate demos/index.html — a self-contained visual test page for the
Python flubber port.

Every animation frame on the page is an SVG path string precomputed here by
the flubber package; the page itself contains only the embedded frame data
and a small vanilla-JS player that swaps `d` attributes. Open the result
directly in any browser (no server needed):

    python demos/generate_demo.py && open demos/index.html
"""

import json
import os
import re

import flubber

HERE = os.path.dirname(os.path.abspath(__file__))

# Shapes from the original flubber.js demos (960x500 canvas)
STAR = (
    "M480,50L423.8,182.6L280,194.8L389.2,289.4L356.4,430L480,355.4L480,355.4"
    "L603.6,430L570.8,289.4L680,194.8L536.2,182.6Z"
)
HEART = (
    "M480,437l-29-26.4c-103-93.4-171-155-171-230.6c0-61.6,48.4-110,110-110"
    "c34.8,0,68.2,16.2,90,41.8C501.8,86.2,535.2,70,570,70c61.6,0,110,48.4,110,110"
    "c0,75.6-68,137.2-171,230.8L480,437z"
)

FRAMES_PER_TRANSITION = 40

_NUMBER = re.compile(r"-?\d*\.?\d+(?:e[-+]?\d+)?", re.I)


def round_path(d, places=2):
    """Round coordinates in a path string for compact embedding (the
    library output itself is full precision; this only shrinks the page)."""

    def repl(m):
        text = ("%.*f" % (places, float(m.group(0)))).rstrip("0").rstrip(".")
        return text if text and text != "-0" else "0"

    return _NUMBER.sub(repl, d)


def ease(t):
    """easeInOutCubic — frames are pre-eased so playback is a linear sweep."""
    return 4 * t * t * t if t < 0.5 else 1 - (-2 * t + 2) ** 3 / 2


def sweep(interpolator, n=FRAMES_PER_TRANSITION):
    return [
        round_path(interpolator(ease(i / (n - 1)))) for i in range(n)
    ]


def ca_ring():
    with open(os.path.join(HERE, "..", "tests", "fixtures", "ca.geo.json")) as f:
        return json.load(f)["coordinates"][0]


def medley_segments():
    """One shape cycling: star -> circle -> heart -> rect -> California -> star."""
    circle = {"x": 480, "y": 250, "r": 200}
    rect = {"x": 200, "y": 100, "width": 560, "height": 300}
    shapes = [STAR, circle, HEART, rect, ca_ring(), STAR]

    segments = []
    for start, end in zip(shapes, shapes[1:]):
        msl = 5
        if isinstance(start, dict) and "r" in start:
            fn = flubber.from_circle(
                start["x"], start["y"], start["r"], end, max_segment_length=msl
            )
        elif isinstance(end, dict) and "r" in end:
            fn = flubber.to_circle(
                start, end["x"], end["y"], end["r"], max_segment_length=msl
            )
        elif isinstance(start, dict) and "width" in start:
            fn = flubber.from_rect(
                start["x"], start["y"], start["width"], start["height"], end,
                max_segment_length=msl,
            )
        elif isinstance(end, dict) and "width" in end:
            fn = flubber.to_rect(
                start, end["x"], end["y"], end["width"], end["height"],
                max_segment_length=msl,
            )
        else:
            fn = flubber.interpolate(start, end, max_segment_length=msl)
        segments.append(sweep(fn))
    return segments


def pieces_frames():
    """separate(): a square breaking apart into three triangles (single
    joined path string per frame; played forward and backward = combine)."""
    square = [[330, 100], [630, 100], [630, 400], [330, 400]]
    triangles = [
        [[80, 130], [230, 130], [155, 370]],
        [[405, 60], [555, 60], [480, 440]],
        [[730, 130], [880, 130], [805, 370]],
    ]
    fn = flubber.separate(square, triangles, max_segment_length=8, single=True)
    return sweep(fn, 50)


def all_tracks():
    """interpolate_all(): three side-by-side pairs morphing in parallel."""
    def diamond(cx, cy, r):
        return [[cx, cy - r], [cx + r, cy], [cx, cy + r], [cx - r, cy]]

    def box(cx, cy, r):
        return [[cx - r, cy - r], [cx + r, cy - r], [cx + r, cy + r], [cx - r, cy + r]]

    def blob(cx, cy):
        return (
            "M%d,%d a70,70 0 1,1 0,140 a90,50 0 1,1 0,-140 Z" % (cx, cy - 70)
        )

    froms = [box(180, 250, 110), diamond(480, 250, 130), blob(780, 250)]
    tos = [blob(180, 250), box(480, 250, 110), diamond(780, 250, 130)]
    fns = flubber.interpolate_all(froms, tos, max_segment_length=8)
    return [sweep(fn, 50) for fn in fns]


PAGE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8"/>
<title>flubber (Python port) — visual test</title>
<style>
  body {{ font-family: -apple-system, "Segoe UI", Roboto, sans-serif; margin: 0 auto;
         max-width: 980px; padding: 24px 10px 60px; color: #222; background: #fafafa; }}
  h1 {{ font-size: 22px; }} h2 {{ font-size: 17px; margin: 34px 0 4px; }}
  p.note {{ color: #666; font-size: 13px; }}
  svg {{ width: 100%; height: auto; background: #fff; border: 1px solid #ddd;
        border-radius: 6px; cursor: pointer; display: block; }}
  .hint {{ color: #999; font-size: 12px; margin-top: 2px; }}
  @media (prefers-color-scheme: dark) {{
    body {{ background: #16181d; color: #ddd; }}
    svg {{ background: #1e2128; border-color: #333; }}
    p.note {{ color: #999; }}
  }}
</style>
</head>
<body>
<h1>flubber — Python port visual test</h1>
<p class="note">Every frame below is an SVG path string precomputed by the
<b>Python</b> flubber package ({version}); this page only plays them back.
Regenerate with <code>python demos/generate_demo.py</code>. Click any canvas
to pause/resume. Also see: <a href="manim.html">the manim example</a>.</p>

<h2>interpolate / to_circle / to_rect — medley</h2>
<p class="note">star → circle → heart → rectangle → California → star</p>
<svg id="medley" viewBox="0 0 960 500"><path fill="#23abd8"/></svg>

<h2>separate / combine — one square, three triangles</h2>
<svg id="pieces" viewBox="0 0 960 500"><path fill="#e0525f"/></svg>

<h2>interpolate_all — three pairs in parallel</h2>
<svg id="all" viewBox="0 0 960 500"><path fill="#8b6fc9"/><path fill="#4daf7c"/><path fill="#e0a13d"/></svg>

<script type="application/json" id="frames">{frames_json}</script>
<script>
var DATA = JSON.parse(document.getElementById("frames").textContent);
var FPS = 30, HOLD = 12; // frames to hold at each end of a transition

function player(svgId, segments, pingpong) {{
  var svg = document.getElementById(svgId),
      paths = svg.querySelectorAll("path"),
      tracks = segments.tracks, // parallel mode: one segment list per path
      timeline = [];

  // Build a flat per-path timeline of frame indices with holds
  function flat(segs) {{
    var out = [];
    segs.forEach(function(frames) {{
      for (var h = 0; h < HOLD; h++) out.push(frames[0]);
      out.push.apply(out, frames);
      for (var h = 0; h < HOLD; h++) out.push(frames[frames.length - 1]);
    }});
    if (pingpong) {{
      for (var i = out.length - 1; i >= 0; i--) out.push(out[i]);
    }}
    return out;
  }}

  if (tracks) {{
    timeline = tracks.map(flat);
  }} else {{
    timeline = [flat(segments.segments || [segments.frames])];
  }}

  var n = timeline[0].length, frame = 0, playing = true, last = 0;
  svg.addEventListener("click", function() {{ playing = !playing; }});

  function tick(now) {{
    requestAnimationFrame(tick);
    if (!playing || now - last < 1000 / FPS) return;
    last = now;
    for (var p = 0; p < paths.length; p++) {{
      paths[p].setAttribute("d", timeline[Math.min(p, timeline.length - 1)][frame]);
    }}
    frame = (frame + 1) % n;
  }}
  requestAnimationFrame(tick);
}}

player("medley", {{segments: DATA.medley}}, false);
player("pieces", {{frames: DATA.pieces}}, true);
player("all", {{tracks: DATA.all.map(function(t) {{ return [t]; }})}}, true);
</script>
</body>
</html>
"""


def main():
    frames = {
        "medley": medley_segments(),
        "pieces": pieces_frames(),
        "all": all_tracks(),
    }
    html = PAGE.format(
        version="v" + flubber.__version__,
        frames_json=json.dumps(frames, separators=(",", ":")),
    )
    out = os.path.join(HERE, "index.html")
    with open(out, "w") as f:
        f.write(html)
    print("wrote %s (%.1f KB)" % (out, os.path.getsize(out) / 1024))


if __name__ == "__main__":
    main()
