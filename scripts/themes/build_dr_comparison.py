"""Build a side-by-side page comparing Cycles renders against neural re-renders.

The Phase 1a question is not "does the pipeline run" -- it is "does a neural forward
render of our own scene look materially more photographic than the Cycles frame". That is
a judgement a person makes by looking, so the deliverable is a page that puts the two
clips next to each other on the same row, playing in sync, with nothing else changed.

Example:
    python scripts/themes/build_dr_comparison.py \
        --cycles-root /outputs/theme-smoke \
        --neural-root /outputs/theme-smoke/dr-probe/forward \
        --output /outputs/analysis/dr_comparison.html
"""

from __future__ import annotations

import argparse
import base64
import html
import logging
import shutil
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path

logger = logging.getLogger(__name__)

PREVIEW_WIDTH = 448
PREVIEW_CRF = 30


@dataclass
class ComparisonRow:
    """One clip shown in both renderings.

    Attributes:
        tag: Identifier encoding family, sample and variant.
        cycles_uri: Data URI for the Cycles clip, empty when absent.
        neural_uri: Data URI for the neural clip, empty when absent.
    """

    tag: str
    cycles_uri: str
    neural_uri: str


def encode_clip(path: Path, width: int = PREVIEW_WIDTH, crf: int = PREVIEW_CRF) -> str:
    """Re-encode a clip small and return it as an MP4 data URI.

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
    with tempfile.TemporaryDirectory(prefix="dr-preview-") as tmp:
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
                f"scale={width}:-2:flags=lanczos",
                "-c:v",
                "libx264",
                "-crf",
                str(crf),
                "-pix_fmt",
                "yuv420p",
                "-movflags",
                "+faststart",
                "-an",
                str(out),
            ],
            check=True,
        )
        payload = base64.b64encode(out.read_bytes()).decode()
    return f"data:video/mp4;base64,{payload}"


def find_neural_clips(root: Path) -> dict[str, Path]:
    """Locate neural output clips, keyed by the tag encoded in their filename.

    Args:
        root: Directory the forward renderer wrote into.

    Returns:
        Mapping from tag to clip path.
    """
    found: dict[str, Path] = {}
    for path in sorted(root.rglob("*.mp4")):
        # The probe names each input folder after its source clip, and the renderer keeps
        # that name; anything else is an environment-map suffix we strip to group rows.
        found.setdefault(path.stem.split("__")[0], path)
    return found


def cycles_path_for(tag: str, cycles_root: Path) -> Path:
    """Recover the source Cycles clip path from a probe tag.

    Args:
        tag: Tag of the form ``<run>_<family>_<sample>_<variant>``.
        cycles_root: Root holding the ``v7-video`` / ``v8-video`` trees.

    Returns:
        Path to the matching ``ground_truth.mp4``.
    """
    run, family, sample, variant = tag.split("_", 3)
    return cycles_root / run / family / sample / "variants" / variant / "ground_truth.mp4"


def render_page(rows: list[ComparisonRow]) -> str:
    """Render the comparison page.

    Args:
        rows: Rows to display.

    Returns:
        The page body as HTML.
    """
    cards = []
    for row in rows:

        def cell(label: str, uri: str) -> str:
            if not uri:
                return f'<div class="cell missing"><span class="label">{label}</span>absent</div>'
            return (
                f'<div class="cell"><span class="label">{label}</span>'
                f'<video src="{uri}" muted loop playsinline preload="metadata"></video></div>'
            )

        cards.append(
            '<section class="row">'
            f"<h2>{html.escape(row.tag)}</h2>"
            '<div class="pair">'
            f"{cell('Cycles', row.cycles_uri)}"
            f"{cell('Neural', row.neural_uri)}"
            "</div></section>"
        )
    body = "\n".join(cards)
    return f"""<title>Cycles vs Neural</title>
<style>
:root {{
  --bg:#f6f7f5; --surface:#fff; --ink:#1b1f1d; --muted:#5d6763; --line:#dce2de; --accent:#1c6b52;
}}
@media (prefers-color-scheme: dark) {{
  :root:not([data-theme="light"]) {{
    --bg:#121614; --surface:#1a1f1c; --ink:#e5eae7;
    --muted:#96a19b; --line:#2b322e; --accent:#55bc90;
  }}
}}
:root[data-theme="dark"] {{
  --bg:#121614; --surface:#1a1f1c; --ink:#e5eae7; --muted:#96a19b; --line:#2b322e; --accent:#55bc90;
}}
body {{
  background:var(--bg); color:var(--ink); margin:0; padding:2.5rem 1.25rem 4rem;
  font-family:"Avenir Next","Helvetica Neue",system-ui,sans-serif; line-height:1.5;
}}
main {{ max-width:1000px; margin:0 auto; }}
h1 {{ font-size:1.8rem; margin:0 0 .3rem; }}
.standfirst {{ color:var(--muted); margin:0 0 2rem; max-width:60ch; }}
.row {{ margin-bottom:2rem; }}
.row h2 {{ font-size:.8rem; font-weight:600; letter-spacing:.06em; text-transform:uppercase;
  color:var(--accent); margin:0 0 .5rem; }}
.pair {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(280px,1fr)); gap:.75rem; }}
.cell {{ background:var(--surface); border:1px solid var(--line); border-radius:8px;
  padding:.5rem; position:relative; }}
.cell.missing {{ color:var(--muted); font-size:.85rem; padding:2.5rem .5rem; text-align:center; }}
.label {{ display:block; font-size:.68rem; letter-spacing:.08em; text-transform:uppercase;
  color:var(--muted); margin-bottom:.35rem; }}
video {{ width:100%; display:block; border-radius:4px; background:#000; }}
</style>
<main>
<h1>Cycles vs Neural</h1>
<p class="standfirst">Same clip, same scene, same camera. Left is our Blender render; right is
the same footage passed through NVIDIA's inverse renderer and forward-rendered from the
resulting G-buffers. The only question this page answers is whether the right column reads as
photographic.</p>
{body}
</main>
<script>
const io = new IntersectionObserver(es => es.forEach(e => {{
  const v = e.target;
  if (e.isIntersecting) {{ v.play().catch(() => {{}}); }} else {{ v.pause(); }}
}}), {{threshold: 0.25}});
document.querySelectorAll('video').forEach(v => io.observe(v));
</script>
"""


def parse_args() -> argparse.Namespace:
    """Parse command line arguments.

    Returns:
        Parsed arguments.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cycles-root", type=Path, required=True)
    parser.add_argument("--neural-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    return parser.parse_args()


def main() -> None:
    """Build the comparison page."""
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    args = parse_args()
    neural = find_neural_clips(args.neural_root)
    logger.info("found %d neural clips", len(neural))
    rows: list[ComparisonRow] = []
    for tag, neural_path in neural.items():
        try:
            cycles_path = cycles_path_for(tag, args.cycles_root)
        except ValueError:
            logger.warning("cannot parse tag %s", tag)
            cycles_path = Path("/nonexistent")
        rows.append(
            ComparisonRow(
                tag=tag,
                cycles_uri=encode_clip(cycles_path),
                neural_uri=encode_clip(neural_path),
            )
        )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(render_page(rows))
    logger.info("wrote %s (%d rows)", args.output, len(rows))


if __name__ == "__main__":
    main()
