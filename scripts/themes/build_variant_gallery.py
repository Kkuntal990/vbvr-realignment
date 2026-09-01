#!/usr/bin/env python3
"""Build a review page pairing each VBVR prompt with its abstract and natural stagings.

The page is the review instrument for Component 3: for every source sample it puts the
prompt, the abstract original and all natural variants side by side, so answer
preservation and realism can be judged together rather than one at a time.

Usage::

    python scripts/themes/build_variant_gallery.py \
        --renders outputs/theme-smoke/v6 \
        --abstract outputs/theme-smoke/review-v2 \
        --output gallery.html
"""

from __future__ import annotations

import argparse
import base64
import html
import io
import json
import logging
import shutil
import subprocess
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from PIL import Image

logger = logging.getLogger(__name__)

FAMILY_TITLES = {
    "G-12": "Collect-then-goal navigation",
    "O-15": "Elastic bouncing",
    "O-17": "Subtractive colour mixing",
    "O-18": "Refraction through a medium",
    "O-39": "Maze solving",
    "G-167": "Longest polygon side",
    "G-218": "Largest angle in a triangle",
    "O-65": "Sorting by size",
    "O-24": "Domino chain gap analysis",
    "G-168": "Rectangle closest to square",
}

# Words in the source prompt that name the ABSTRACT rendering rather than the task.
#
# These are the referents a natural staging necessarily breaks: the prompt was written to
# describe the abstract video, so it calls the goal "a red end point", the medium "glass"
# and the walls "dark walls with white pathways".  Restaging the pixels does not restage
# the sentence, and putting the two side by side is the fastest way to see how much of
# each prompt is about the diagram instead of the reasoning.
ABSTRACT_REFERENTS = {
    "G-12": [
        "10x10 grid",
        "green start point",
        "red end point",
        "diamond reward items",
        "triangle reward items",
        "circular agent",
        "adjacent cells",
        "its cell",
    ],
    "O-15": ["A ball", "direction arrow", "boundary walls"],
    "O-17": [
        "colored balls",
        "circular balls",
        "Two colored balls",
        "overlap region",
        "subtractive color mixing",
    ],
    "O-18": ["enters glass from air", "The glass refractive index", "inside the glass"],
    "O-39": [
        "grid maze",
        "dark walls",
        "white pathways",
        "green circular marker",
        "red flag",
        "green start",
        "red flag end",
    ],
    "G-167": ["the polygon", "polygon edges", "drawing a small circle"],
    "G-218": ["triangle", "a red circle"],
    "O-65": ["Animal faces", "on the canvas", "the bottom baseline"],
    "O-24": ["dominos", "domino", "the chain"],
}

# The single fact per family that a reader should be able to check against the images.
FAMILY_INVARIANTS = {
    "G-12": "Same 10x10 lattice, same reward cells, same goal cell, same collection order.",
    "O-15": "Same launch point and angle, same wall geometry, same bounce count, same stop point.",
    "O-17": "Same two source colours, same mixed result, same merge midpoint.",
    "O-18": "Same interface plane, same incident angle, same refracted angle from Snell's law.",
    "O-39": "Same maze grid, same start and goal, same solution path.",
    "G-167": "Same polygon vertices, same longest edge, marker on that edge's midpoint.",
    "G-218": "Same triangle vertices, same three angles, marker on the obtuse vertex.",
    "O-65": "Same animals, same sizes, same left-to-right order on the baseline.",
    "O-24": "Same domino spacing, same break gap, same set of dominoes left standing.",
    "G-168": "Same rectangles, same aspect ratios, marker on the one nearest 1:1.",
}


@dataclass
class Variant:
    """One natural staging of one source sample."""

    variant_id: str
    label: str
    poster: str
    clip: str
    manifest: dict[str, Any] = field(default_factory=dict)


@dataclass
class Example:
    """One source sample with its abstract original and every natural staging."""

    family: str
    sample: str
    prompt: str
    generator: str
    abstract_poster: str
    abstract_clip: str
    variants: list[Variant] = field(default_factory=list)
    checks: list[tuple[str, bool]] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "family": self.family,
            "sample": self.sample,
            "generator": self.generator,
            "variants": [v.variant_id for v in self.variants],
            "checks": dict(self.checks),
        }


def encode(path: Path, width: int, quality: int) -> str:
    """Resize an image and return it as a JPEG data URI.

    Args:
        path: Source image.
        width: Target width in pixels.
        quality: JPEG quality.

    Returns:
        A ``data:image/jpeg;base64,...`` string, or an empty string if the file is absent.
    """
    if not path.is_file():
        logger.warning("missing image: %s", path)
        return ""
    image = Image.open(path).convert("RGB")
    if image.width > width:
        height = round(image.height * width / image.width)
        image = image.resize((width, height), Image.LANCZOS)
    buffer = io.BytesIO()
    image.save(buffer, format="JPEG", quality=quality, optimize=True, progressive=True)
    return "data:image/jpeg;base64," + base64.b64encode(buffer.getvalue()).decode()


def encode_clip(path: Path, width: int, crf: int) -> str:
    """Re-encode a clip small and return it as an MP4 data URI.

    The masters are CRF 12 at 1024 square and run ~3.7 MB each; a hundred of those is far
    past what a single self-contained page can carry.  This makes a preview whose only job
    is to show the motion.

    Args:
        path: Source MP4.
        width: Target width in pixels.
        crf: x264 quality (higher is smaller).

    Returns:
        A ``data:video/mp4;base64,...`` string, or an empty string if the file is absent.
    """
    if not path.is_file():
        logger.warning("missing clip: %s", path)
        return ""
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise FileNotFoundError("ffmpeg was not found")
    with tempfile.TemporaryDirectory(prefix="vbvr-preview-") as tmp:
        out = Path(tmp) / "preview.mp4"
        subprocess.run(
            [
                ffmpeg,
                "-hide_banner",
                "-loglevel",
                "error",
                "-y",
                "-i",
                str(path),
                "-vf",
                f"scale={width}:{width}:flags=lanczos",
                "-c:v",
                "libx264",
                "-preset",
                "veryslow",
                "-crf",
                str(crf),
                "-pix_fmt",
                "yuv420p",
                "-an",
                "-movflags",
                "+faststart",
                str(out),
            ],
            check=True,
        )
        return "data:video/mp4;base64," + base64.b64encode(out.read_bytes()).decode()


def verification_checks(manifest: dict[str, Any]) -> list[tuple[str, bool]]:
    """Pull the family's pass/fail invariants out of a render manifest.

    Only boolean fields are reported: they are the ones that carry a verdict, and a
    verdict is what a reviewer can act on.

    Args:
        manifest: Parsed render_manifest.json.

    Returns:
        (name, passed) pairs.
    """
    verification = manifest.get("verification", {})
    return [(key, bool(value)) for key, value in verification.items() if isinstance(value, bool)]


def collect(
    renders: Path,
    abstract_root: Path,
    *,
    tile_width: int,
    quality: int,
    clip_width: int,
    clip_crf: int,
    families: set[str] | None = None,
) -> list[Example]:
    """Assemble every example found under the render root.

    Args:
        renders: Root of the natural renders.
        abstract_root: Root of the abstract originals.
        tile_width: Encoded poster width in pixels.
        quality: JPEG quality.
        clip_width: Preview-clip width in pixels.
        clip_crf: Preview-clip x264 quality.
        families: Restrict to these family ids, or None for every family found.

    Returns:
        Examples ordered by family then sample.
    """
    examples: list[Example] = []
    for family_dir in sorted(p for p in renders.iterdir() if p.is_dir()):
        family = family_dir.name
        if families and family not in families:
            continue
        for sample_dir in sorted(p for p in family_dir.iterdir() if p.is_dir()):
            variant_root = sample_dir / "variants"
            if not variant_root.is_dir():
                continue
            source = abstract_root / family / sample_dir.name / "abstract"
            prompt_path = source / "prompt.txt"
            metadata_path = source / "metadata.json"
            if not prompt_path.is_file():
                logger.warning("no prompt for %s/%s", family, sample_dir.name)
                continue
            metadata = json.loads(metadata_path.read_text()) if metadata_path.is_file() else {}
            example = Example(
                family=family,
                sample=sample_dir.name,
                prompt=prompt_path.read_text().strip(),
                generator=str(metadata.get("generator", "")),
                abstract_poster=encode(source / "first_frame.png", tile_width, quality),
                abstract_clip=encode_clip(source / "ground_truth.mp4", clip_width, clip_crf),
            )
            for variant_dir in sorted(p for p in variant_root.iterdir() if p.is_dir()):
                manifest_path = variant_dir / "render_manifest.json"
                manifest = json.loads(manifest_path.read_text()) if manifest_path.is_file() else {}
                poster = variant_dir / "first_frame.png"
                if not poster.is_file():
                    poster = variant_dir / "probe_first.png"
                if not poster.is_file():
                    logger.warning("no frames for %s", variant_dir)
                    continue
                example.variants.append(
                    Variant(
                        variant_id=variant_dir.name,
                        label=str(manifest.get("variant_label", variant_dir.name)),
                        poster=encode(poster, tile_width, quality),
                        clip=encode_clip(variant_dir / "ground_truth.mp4", clip_width, clip_crf),
                        manifest=manifest,
                    )
                )
            if example.variants:
                example.checks = verification_checks(example.variants[0].manifest)
                examples.append(example)
    return examples


STYLE = """
:root {
  --ground: #ecebe8;
  --panel: #ffffff;
  --panel-2: #f4f3f0;
  --ink: #16181b;
  --ink-2: #5d6066;
  --ink-3: #8b8e94;
  --rule: #d6d5d1;
  --accent: #0f6b5c;
  --accent-soft: rgba(15, 107, 92, 0.12);
  --warn: #9a5b12;
  --warn-soft: rgba(154, 91, 18, 0.16);
  --shadow: 0 1px 2px rgba(16, 18, 21, 0.07), 0 6px 18px rgba(16, 18, 21, 0.05);
  --display: ui-serif, "Iowan Old Style", "Palatino Linotype", Palatino, Georgia, serif;
  --body: ui-sans-serif, -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
  --mono: ui-monospace, SFMono-Regular, "SF Mono", Menlo, Consolas, monospace;
}
@media (prefers-color-scheme: dark) {
  :root:not([data-theme="light"]) {
    --ground: #131417;
    --panel: #1b1d21;
    --panel-2: #212429;
    --ink: #e9e7e3;
    --ink-2: #a5a8ad;
    --ink-3: #74777d;
    --rule: #2c3036;
    --accent: #5cc0aa;
    --accent-soft: rgba(92, 192, 170, 0.14);
    --warn: #d69a4e;
    --warn-soft: rgba(214, 154, 78, 0.20);
    --shadow: 0 1px 2px rgba(0, 0, 0, 0.5), 0 8px 24px rgba(0, 0, 0, 0.35);
  }
}
:root[data-theme="dark"] {
  --ground: #131417;
  --panel: #1b1d21;
  --panel-2: #212429;
  --ink: #e9e7e3;
  --ink-2: #a5a8ad;
  --ink-3: #74777d;
  --rule: #2c3036;
  --accent: #5cc0aa;
  --accent-soft: rgba(92, 192, 170, 0.14);
  --warn: #d69a4e;
  --shadow: 0 1px 2px rgba(0, 0, 0, 0.5), 0 8px 24px rgba(0, 0, 0, 0.35);
}

* { box-sizing: border-box; }
body {
  margin: 0;
  background: var(--ground);
  color: var(--ink);
  font-family: var(--body);
  font-size: 15px;
  line-height: 1.55;
  -webkit-font-smoothing: antialiased;
}
.wrap { max-width: 1240px; margin: 0 auto; padding: 0 24px 96px; }

header.masthead { padding: 56px 0 30px; border-bottom: 1px solid var(--rule); }
.eyebrow {
  font-family: var(--mono); font-size: 11px; letter-spacing: 0.14em;
  text-transform: uppercase; color: var(--accent); margin: 0 0 14px;
}
h1 {
  font-family: var(--display); font-weight: 600; font-size: clamp(30px, 4.6vw, 46px);
  line-height: 1.1; letter-spacing: -0.015em; margin: 0 0 14px; text-wrap: balance;
}
.standfirst { margin: 0; max-width: 66ch; color: var(--ink-2); font-size: 16.5px; }

.tally { display: flex; flex-wrap: wrap; gap: 30px; margin-top: 28px; }
.tally div { display: flex; flex-direction: column; gap: 2px; }
.tally b {
  font-family: var(--mono); font-size: 23px; font-weight: 600;
  font-variant-numeric: tabular-nums; letter-spacing: -0.01em;
}
.tally span {
  font-family: var(--mono); font-size: 10.5px; letter-spacing: 0.1em;
  text-transform: uppercase; color: var(--ink-3);
}

section.method {
  margin-top: 40px; padding: 26px 0 4px; border-bottom: 1px solid var(--rule);
}
section.method h2 {
  font-family: var(--display); font-size: 21px; font-weight: 600;
  margin: 0 0 20px; letter-spacing: -0.01em;
}
.steps {
  display: grid; gap: 20px 30px;
  grid-template-columns: repeat(auto-fit, minmax(268px, 1fr));
}
.steps .step h3 {
  font-family: var(--mono); font-size: 10.5px; font-weight: 600; letter-spacing: 0.12em;
  text-transform: uppercase; color: var(--accent); margin: 0 0 6px;
}
.steps .step p { margin: 0; font-size: 13.8px; color: var(--ink-2); }

section.family { margin-top: 56px; }
.family-head { display: flex; flex-wrap: wrap; align-items: baseline; gap: 12px; }
.family-id {
  font-family: var(--mono); font-size: 12px; font-weight: 600; letter-spacing: 0.06em;
  color: var(--ground); background: var(--accent);
  padding: 3px 8px; border-radius: 4px;
}
.family-head h2 {
  font-family: var(--display); font-size: 25px; font-weight: 600;
  margin: 0; letter-spacing: -0.01em;
}
.invariant {
  margin: 12px 0 0; padding: 11px 14px; border-left: 2px solid var(--accent);
  background: var(--accent-soft); border-radius: 0 5px 5px 0;
  font-size: 13.5px; color: var(--ink-2); max-width: 78ch;
}
.invariant b { color: var(--ink); font-weight: 600; }

article.plate {
  margin-top: 26px; background: var(--panel); border: 1px solid var(--rule);
  border-radius: 9px; box-shadow: var(--shadow); overflow: hidden;
}
.plate-head {
  display: flex; flex-wrap: wrap; gap: 14px 22px; align-items: flex-start;
  padding: 18px 20px; border-bottom: 1px solid var(--rule); background: var(--panel-2);
}
.plate-no {
  font-family: var(--mono); font-size: 11px; letter-spacing: 0.1em;
  color: var(--ink-3); white-space: nowrap; padding-top: 2px;
}
.prompt { flex: 1 1 460px; min-width: 0; }
.prompt p { margin: 0; font-size: 14.5px; color: var(--ink); max-width: 84ch; }
.prompt mark {
  background: var(--warn-soft); color: inherit; padding: 0 2px;
  border-radius: 2px; box-decoration-break: clone;
}
.prompt .gen {
  display: block; margin-top: 8px; font-family: var(--mono);
  font-size: 11px; color: var(--ink-3);
}
.checks { display: flex; flex-direction: column; gap: 4px; flex: 0 0 auto; }
.check {
  font-family: var(--mono); font-size: 11px; display: flex; gap: 7px;
  align-items: center; color: var(--ink-2); white-space: nowrap;
}
.check i { font-style: normal; font-weight: 700; color: var(--accent); }
.check.bad i { color: var(--warn); }

.strip {
  display: grid; gap: 1px; background: var(--rule);
  grid-template-columns: repeat(auto-fit, minmax(178px, 1fr));
}
figure.tile { margin: 0; background: var(--panel); padding: 12px 12px 11px; }
figure.tile video.frame {
  display: block; width: 100%; height: auto; aspect-ratio: 1 / 1; border-radius: 4px;
  background: var(--panel-2); cursor: zoom-in; object-fit: cover;
}
figure.tile figcaption {
  margin-top: 9px; font-family: var(--mono); font-size: 10.5px;
  letter-spacing: 0.06em; text-transform: uppercase; color: var(--ink-3);
  display: flex; justify-content: space-between; gap: 8px;
}
figure.tile.source figcaption { color: var(--accent); }
figure.tile figcaption b { font-weight: 600; color: var(--ink-2); }
figure.tile.source figcaption b { color: var(--accent); }

dialog.viewer {
  border: none; padding: 0; background: transparent; max-width: 96vw; max-height: 94vh;
  color: var(--ink);
}
dialog.viewer::backdrop { background: rgba(8, 9, 11, 0.86); }
.viewer-inner {
  background: var(--panel); border: 1px solid var(--rule); border-radius: 10px;
  padding: 16px; box-shadow: var(--shadow);
}
.viewer-clip {
  display: block; max-width: min(88vw, 820px); max-height: 76vh;
  width: auto; height: auto; border-radius: 5px; background: var(--panel-2);
}
.viewer-title {
  font-family: var(--mono); font-size: 12px; letter-spacing: 0.06em;
  color: var(--ink-2); margin: 0 0 12px; display: flex;
  justify-content: space-between; gap: 16px; align-items: baseline;
}
.viewer-title button {
  font: inherit; background: none; border: 1px solid var(--rule); color: var(--ink-2);
  border-radius: 5px; padding: 3px 10px; cursor: pointer;
}
.viewer-title button:hover { border-color: var(--accent); color: var(--accent); }
:focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; }
@media (max-width: 620px) {
  .viewer-clip { max-width: 90vw; }
}
"""

SCRIPT = """
// Respect a stated preference for less motion: the tiles still hold their clips and
// still open in the viewer on click, they just do not start moving on their own.
const reduced = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
const io = new IntersectionObserver((entries) => {
  entries.forEach((entry) => {
    const el = entry.target;
    if (entry.isIntersecting) {
      if (!el.src && el.dataset.src) el.src = el.dataset.src;
      if (!reduced) el.play().catch(() => {});
    } else {
      el.pause();
      // Detaching the source frees the decoder; the poster keeps the tile readable.
      if (el.src) el.removeAttribute('src'), el.load();
    }
  });
}, {rootMargin: '150px 0px'});
if (!reduced) document.querySelectorAll('video.frame').forEach((v) => io.observe(v));

const viewer = document.getElementById('viewer');
const vClip = document.getElementById('v-clip');
const vTitle = document.getElementById('v-title');
document.querySelectorAll('figure.tile').forEach((fig) => {
  fig.querySelector('video').addEventListener('click', () => {
    const source = fig.querySelector('video');
    vClip.poster = source.poster;
    vClip.src = source.dataset.src;
    vTitle.textContent = fig.dataset.title;
    viewer.showModal();
    vClip.play().catch(() => {});
  });
});
function closeViewer() {
  vClip.pause(); vClip.removeAttribute('src'); vClip.load(); viewer.close();
}
document.getElementById('v-close').addEventListener('click', closeViewer);
viewer.addEventListener('click', (event) => { if (event.target === viewer) closeViewer(); });
viewer.addEventListener('cancel', () => { vClip.pause(); });
"""


def tile(label: str, sub: str, poster: str, clip: str, title: str, source: bool) -> str:
    """Render one clip tile.

    The clip is held in ``data-src`` rather than ``src``: a hundred simultaneously decoding
    videos will stall a browser, so an observer attaches the source only while the tile is
    on screen and detaches it again on the way out.  The poster frame is what shows until
    then, so the grid is readable immediately.

    Args:
        label: Caption text.
        sub: Right-aligned caption detail.
        poster: First-frame data URI.
        clip: Preview-clip data URI.
        title: Lightbox title.
        source: True for the abstract original.

    Returns:
        HTML for the tile.
    """
    classes = "tile source" if source else "tile"
    return (
        f'<figure class="{classes}" data-title="{html.escape(title)}">'
        f'<video class="frame" poster="{poster}" data-src="{clip}" '
        f'muted loop playsinline preload="none" '
        f'aria-label="{html.escape(title)}"></video>'
        f"<figcaption><b>{html.escape(label)}</b><span>{html.escape(sub)}</span></figcaption>"
        f"</figure>"
    )


METHOD_STEPS: list[tuple[str, str]] = [
    (
        "Source",
        "Twenty VBVR bench items — four samples from each of five families — taken with "
        "their stored latent state: the generator parameters, the seed, and the prompt. "
        "Nothing is read out of the abstract video's pixels.",
    ),
    (
        "Answer preservation",
        "Each staging is reconstructed analytically from those parameters, never "
        "re-simulated: the bounce polyline is reflected off the wall geometry from the "
        "launch point and angle, the collection route is walked from the reward order, the "
        "maze walls are read off the grid array, the refracted ray comes from Snell's law, "
        "and the mixed colour is the recorded RGB. Because the geometry is derived rather "
        "than measured, the twin cannot drift from its original.",
    ),
    (
        "Scene construction",
        "The play area is fixed by the task, so every scene is built strictly outward from "
        "it — kerbs, verges, barriers, tank walls, rails and bench props sit beyond the "
        "reachable set and never occupy a cell, a wall, or the beam path. Holding the "
        "original camera means that margin is narrow, so realism has to come from the "
        "surface materials, the markings and the objects rather than from surrounding "
        "scenery.",
    ),
    (
        "Lighting",
        "Captured HDRI environments (Poly Haven, CC0) chosen per staging — a billiard hall, "
        "a construction yard, a ward, an art studio, farmland, docklands. Environment light "
        "changes what light exists in the scene, which measures far larger than changing how "
        "it is traced. Area lights supply contact shadows and are hidden from camera rays.",
    ),
    (
        "Materials",
        "Scanned PBR sets (ambientCG, CC0) with colour, roughness and normal maps. Scale is "
        "specified as tile size in world units and divided by each surface's own span, so "
        "one entry lands at the same physical grain on a 10-unit table and a 44-unit floor.",
    ),
    (
        "Camera",
        "Identical to the abstract original: straight-down orthographic at the same "
        "per-family ortho scale. Viewpoint is held fixed on purpose — a tilted twin would "
        "differ from its original in projection as well as domain, and the pair would stop "
        "being an instrument. Each manifest records the camera matrix and the ortho scale, "
        "and key answer points are projected into render pixels so an evaluator can map "
        "between abstract and natural coordinates exactly.",
    ),
    (
        "Motion",
        "The per-frame animation is baked to keyframes so Cycles has transforms to sample, "
        "then rendered with a 180° shutter. Only objects that actually move are baked.",
    ),
    (
        "Render",
        "Blender 4.3.2, Cycles, CPU, 1024², 32 samples — the measured knee where more "
        "samples stop buying anything. Run as a ten-shard indexed Kubernetes job.",
    ),
    (
        "Verification",
        "Every render is checked three ways: the family's exactness invariants from the "
        "manifest, a mean-luminance band that catches blown or black frames, and a "
        "first-versus-final pixel delta that catches a scene that never animated. For the "
        "colour-mixing family the rendered mixed region is sampled at the pixel its world "
        "point projects to and compared against the answer RGB.",
    ),
]


def mark_abstract_referents(prompt: str, family: str) -> tuple[str, int]:
    """Escape a prompt and highlight the phrases that describe the abstract rendering.

    Args:
        prompt: Raw prompt text.
        family: VBVR family id.

    Returns:
        (HTML, number of distinct referents found).
    """
    escaped = html.escape(prompt)
    found = 0
    for phrase in sorted(ABSTRACT_REFERENTS.get(family, []), key=len, reverse=True):
        target = html.escape(phrase)
        if target in escaped and f"<mark>{target}</mark>" not in escaped:
            escaped = escaped.replace(target, f"<mark>{target}</mark>", 1)
            found += 1
    return escaped, found


def method_section() -> str:
    """Render the production-method panel.

    Returns:
        HTML for the method section.
    """
    items = "".join(
        f"<div class='step'><h3>{html.escape(name)}</h3><p>{html.escape(body)}</p></div>"
        for name, body in METHOD_STEPS
    )
    return (
        "<section class='method'><h2>How these were produced</h2>"
        f"<div class='steps'>{items}</div></section>"
    )


def render_page(examples: list[Example], title: str) -> str:
    """Build the full HTML page.

    Args:
        examples: Examples to show.
        title: Page title.

    Returns:
        The page source.
    """
    families = sorted({example.family for example in examples})
    variant_total = sum(len(example.variants) for example in examples)
    parts: list[str] = [
        f"<title>{html.escape(title)}</title>",
        f"<style>{STYLE}</style>",
        '<div class="wrap">',
        '<header class="masthead">',
        '<p class="eyebrow">VBVR-Natural &middot; Component 3</p>',
        f"<h1>{len(examples)} benchmark items, restaged five ways</h1>",
        '<p class="standfirst">Every row below is one VBVR bench item. The first tile is the '
        "abstract original; the rest are natural stagings built from the same stored latent "
        "state, so the trajectory, the geometry and the answer are reconstructed rather than "
        "re-simulated. Only the domain changes.</p>",
        '<div class="tally">',
        f"<div><b>{len(examples)}</b><span>Bench items</span></div>",
        f"<div><b>{len(families)}</b><span>Families</span></div>",
        f"<div><b>{variant_total}</b><span>Natural renders</span></div>",
        "<div><b>1024&sup2;</b><span>Cycles, 32 spp</span></div>",
        "</div></header>",
        method_section(),
    ]

    for family in families:
        group = [example for example in examples if example.family == family]
        parts.append('<section class="family">')
        parts.append(
            '<div class="family-head">'
            f'<span class="family-id">{html.escape(family)}</span>'
            f"<h2>{html.escape(FAMILY_TITLES.get(family, family))}</h2></div>"
        )
        if family in FAMILY_INVARIANTS:
            parts.append(
                f'<p class="invariant"><b>Held constant across all five stagings:</b> '
                f"{html.escape(FAMILY_INVARIANTS[family])}</p>"
            )
        for index, example in enumerate(group, 1):
            checks = "".join(
                f'<span class="check{"" if passed else " bad"}">'
                f"<i>{'PASS' if passed else 'FAIL'}</i>{html.escape(name)}</span>"
                for name, passed in example.checks
            )
            marked, referents = mark_abstract_referents(example.prompt, example.family)
            note = (
                f"{referents} phrase{'s' if referents != 1 else ''} describe the abstract "
                "rendering, not the task"
                if referents
                else "no abstract-rendering references"
            )
            parts.append('<article class="plate">')
            parts.append(
                '<div class="plate-head">'
                f'<div class="plate-no">{html.escape(family)} &middot; '
                f"item {index:02d} &middot; sample {html.escape(example.sample)}</div>"
                f'<div class="prompt"><p>{marked}</p>'
                f'<span class="gen">{html.escape(example.generator)} &middot; '
                f"{html.escape(note)}</span></div>"
                f'<div class="checks">{checks}</div>'
                "</div>"
            )
            parts.append('<div class="strip">')
            parts.append(
                tile(
                    "Abstract",
                    "original",
                    example.abstract_poster,
                    example.abstract_clip,
                    f"{family} sample {example.sample} — abstract original",
                    True,
                )
            )
            for variant in example.variants:
                parts.append(
                    tile(
                        variant.label,
                        "natural",
                        variant.poster,
                        variant.clip,
                        f"{family} sample {example.sample} — {variant.label}",
                        False,
                    )
                )
            parts.append("</div></article>")
        parts.append("</section>")

    parts.append("</div>")
    parts.append(
        '<dialog class="viewer" id="viewer"><div class="viewer-inner">'
        '<p class="viewer-title"><span id="v-title"></span>'
        '<button id="v-close" type="button">Close</button></p>'
        '<video id="v-clip" class="viewer-clip" controls muted loop playsinline></video>'
        "</div></dialog>"
    )
    parts.append(f"<script>{SCRIPT}</script>")
    return "\n".join(parts)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--renders", type=Path, required=True)
    parser.add_argument("--abstract", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--tile-width", type=int, default=380)
    parser.add_argument("--quality", type=int, default=68)
    parser.add_argument("--clip-width", type=int, default=420)
    parser.add_argument("--clip-crf", type=int, default=31)
    parser.add_argument("--title", default="VBVR-Natural Variant Set")
    parser.add_argument("--summary", type=Path, default=None)
    parser.add_argument(
        "--families",
        default="",
        help="Comma-separated family ids; empty means every family under --renders.",
    )
    return parser.parse_args()


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    args = parse_args()
    examples = collect(
        args.renders,
        args.abstract,
        tile_width=args.tile_width,
        quality=args.quality,
        clip_width=args.clip_width,
        clip_crf=args.clip_crf,
        families={f.strip() for f in args.families.split(",") if f.strip()} or None,
    )
    args.output.write_text(render_page(examples, args.title))
    size_mb = args.output.stat().st_size / 1e6
    logger.info(
        "wrote %s: %d examples, %d renders, %.2f MB",
        args.output,
        len(examples),
        sum(len(example.variants) for example in examples),
        size_mb,
    )
    if args.summary:
        args.summary.write_text(
            json.dumps([example.to_dict() for example in examples], indent=2) + "\n"
        )
    if size_mb > 15.0:
        logger.warning("page is %.1f MB; the artifact ceiling is 16 MB", size_mb)


if __name__ == "__main__":
    main()
