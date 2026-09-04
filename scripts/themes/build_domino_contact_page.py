#!/usr/bin/env python3
"""Before/after page for the domino contact fix."""

import base64
import html
import pathlib
import subprocess
import tempfile

SCR = pathlib.Path(
    "/private/tmp/claude-501/-Users-kuntalkokate-svcl-projects-think-gen/"
    "38118df3-1ecc-4453-bf97-e0e7c655ba0b/scratchpad"
)
AFTER = SCR / "tw/domino-tween"
OUT = SCR / "dominoes.html"

# variant, title, before-clip root (None when there is no matching earlier render)
CLIPS = [
    ("wooden_dominoes", "Wooden dominoes", None),
    ("roof_tiles", "Clay roof tiles on edge", SCR / "fin/affordance-final"),
    ("vinyl_records", "Sleeved LPs in a crate", SCR / "fin/affordance-final"),
    ("chocolate_bars", "Wrapped chocolate bars", SCR / "fin/affordance-final"),
    ("photo_frames", "Row of picture frames", SCR / "fin/affordance-final"),
    ("lego_bricks", "LEGO brick run", SCR / "v2/lego-aquarium-factory-v2"),
]

# (sample, worst overlap at REST before the first fix, worst overlap over ALL 96 FRAMES
# before the second). The rest column is what the first fix removed; the animation column
# is what a viewer was actually seeing, and it is nearly four times larger.
MEASURED = [
    ("00", 4.61, 30.05),
    ("01", 10.99, 39.29),
    ("02", 8.41, 35.71),
    ("03", 6.23, 32.57),
    ("04", 5.73, 36.85),
]


def shrink(src, dst, width=900, crf=25):
    subprocess.run(
        [
            "ffmpeg",
            "-hide_banner",
            "-loglevel",
            "error",
            "-y",
            "-i",
            str(src),
            "-vf",
            f"scale={width}:-2",
            "-c:v",
            "libx264",
            "-crf",
            str(crf),
            "-preset",
            "veryfast",
            "-an",
            str(dst),
        ],
        check=False,
    )
    return dst if dst.is_file() else None


def embed(path, budget):
    if path is None or not path.is_file():
        return '<div class="missing">no matching earlier render</div>'
    mb = path.stat().st_size / 1e6
    if budget["used"] + mb > budget["cap"]:
        return '<div class="missing">omitted, page budget</div>'
    budget["used"] += mb
    return (
        '<video controls muted loop playsinline preload="metadata" '
        f'src="data:video/mp4;base64,{base64.b64encode(path.read_bytes()).decode()}"></video>'
    )


def main():
    budget = {"used": 0.0, "cap": 10.5}
    rows = []
    with tempfile.TemporaryDirectory() as tmp:
        work = pathlib.Path(tmp)
        for variant, title, before_root in CLIPS:
            after = sorted((AFTER / "O-24").glob(f"*/variants/{variant}/ground_truth.mp4"))
            before = (
                sorted((before_root / "O-24").glob(f"*/variants/{variant}/ground_truth.mp4"))
                if before_root
                else []
            )
            after_small = shrink(after[0], work / f"{variant}_a.mp4") if after else None
            before_small = shrink(before[0], work / f"{variant}_b.mp4") if before else None
            rows.append(
                f'<div class="pair"><h3>{html.escape(title)}'
                f'<code>{html.escape(variant)}</code></h3><div class="two">'
                f"<figure>{embed(before_small, budget)}"
                "<figcaption>before &mdash; solids sharing space</figcaption></figure>"
                f"<figure>{embed(after_small, budget)}"
                "<figcaption>after &mdash; resting on contact</figcaption></figure>"
                "</div></div>"
            )
        print(f"inlined {budget['used']:.1f} MB")
    table = "\n".join(
        f'<tr><th scope="row">sample {s}</th><td class="num down">{rest:.2f}%</td>'
        f'<td class="num down">{anim:.2f}%</td><td class="num up">0.00%</td></tr>'
        for s, rest, anim in MEASURED
    )
    OUT.write_text(TEMPLATE.replace("{{PAIRS}}", "\n".join(rows)).replace("{{ROWS}}", table))
    print(f"wrote {OUT} ({OUT.stat().st_size / 1e6:.2f} MB)")


TEMPLATE = """<title>Dominoes That Land On Each Other</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?\
family=Instrument+Serif:ital@0;1&family=IBM+Plex+Sans:wght@400;500;600&\
family=IBM+Plex+Mono:wght@400;500&display=swap">
<style>
  :root{--ground:#f7f5f2;--card:#fff;--ink:#211d18;--muted:#6b6259;--line:#e0d9d0;
    --accent:#8a5a2b;--accent-soft:#f2e9df;--up:#3f7d4e;--down:#a64240;
    --shadow:0 1px 2px #211d180d,0 10px 30px #211d180a}
  @media (prefers-color-scheme: dark){:root:not([data-theme="light"]){
    --ground:#16130f;--card:#1f1b16;--ink:#efe9e2;--muted:#a3988c;--line:#332c25;
    --accent:#d69f62;--accent-soft:#2a2118;--up:#7fc98d;--down:#e08280;
    --shadow:0 1px 2px #0006,0 12px 34px #0004}}
  :root[data-theme="dark"]{--ground:#16130f;--card:#1f1b16;--ink:#efe9e2;--muted:#a3988c;
    --line:#332c25;--accent:#d69f62;--accent-soft:#2a2118;--up:#7fc98d;--down:#e08280;
    --shadow:0 1px 2px #0006,0 12px 34px #0004}
  *{box-sizing:border-box}
  body{margin:0;background:var(--ground);color:var(--ink);
    font:400 16px/1.6 "IBM Plex Sans",system-ui,sans-serif;-webkit-font-smoothing:antialiased}
  .wrap{max-width:1100px;margin:0 auto;padding:64px 24px 96px}
  header.top{border-bottom:2px solid var(--ink);padding-bottom:26px;margin-bottom:40px}
  .kicker{font:500 12px/1 "IBM Plex Mono",monospace;letter-spacing:.16em;
    text-transform:uppercase;color:var(--accent);margin:0 0 18px}
  h1{font:400 clamp(38px,6vw,64px)/1.03 "Instrument Serif",Georgia,serif;margin:0 0 16px;
    text-wrap:balance;letter-spacing:-.01em}
  .lede{font-size:19px;color:var(--muted);max-width:62ch;margin:0}
  h2{font:400 clamp(25px,3.2vw,34px)/1.12 "Instrument Serif",Georgia,serif;margin:0 0 10px}
  h3{font:600 17px/1.3 "IBM Plex Sans",sans-serif;margin:0 0 12px;
    display:flex;justify-content:space-between;align-items:baseline;gap:12px}
  h3 code{font:400 13px "IBM Plex Mono",monospace;color:var(--muted)}
  section{margin:0 0 54px}
  .finding{background:var(--accent-soft);border-left:3px solid var(--accent);
    border-radius:0 10px 10px 0;padding:22px 26px;margin:0 0 30px}
  .finding p{margin:0;max-width:66ch}.finding p+p{margin-top:12px}
  .pair{margin:0 0 30px}
  .two{display:grid;grid-template-columns:repeat(auto-fit,minmax(330px,1fr));gap:16px}
  figure{margin:0}
  .two video{width:100%;display:block;border-radius:10px;background:#100d0a}
  .two figcaption{font:500 12px/1.4 "IBM Plex Mono",monospace;color:var(--muted);
    padding-top:8px}
  .two figure:first-child figcaption{color:var(--down)}
  .two figure:last-child figcaption{color:var(--up)}
  .missing{display:grid;place-items:center;min-height:170px;color:var(--muted);
    background:var(--accent-soft);border-radius:10px;font-size:14px}
  .tablewrap{overflow-x:auto;margin:18px 0 0}
  table{border-collapse:collapse;width:100%;min-width:400px;font-size:15px}
  th,td{text-align:left;padding:10px 14px;border-bottom:1px solid var(--line)}
  thead th{font:500 11px/1.3 "IBM Plex Mono",monospace;letter-spacing:.1em;
    text-transform:uppercase;color:var(--muted);border-bottom:1px solid var(--ink)}
  .num{font:500 15px "IBM Plex Mono",monospace;font-variant-numeric:tabular-nums;
    text-align:right}
  .up{color:var(--up)}.down{color:var(--down)}
  ul.notes{padding-left:20px;color:var(--muted);max-width:68ch}
  ul.notes li{margin-bottom:10px}ul.notes strong{color:var(--ink)}
  code{font:400 .92em "IBM Plex Mono",monospace}
  footer{border-top:1px solid var(--line);margin-top:52px;padding-top:22px;
    color:var(--muted);font-size:14px}
</style>
<div class="wrap">
  <header class="top">
    <p class="kicker">VBVR-Natural &middot; O-24 contact geometry</p>
    <h1>Dominoes that land on each other</h1>
    <p class="lede">A fallen domino was merging into the one it landed on. Solid bodies
    cannot share space, and every O-24 sample in the bench was doing it.</p>
  </header>

  <section>
    <div class="finding">
      <p><strong>The rest pose was the wrong frame to fix.</strong> The solver placed each
      faller's top-front corner on its neighbour's back face &mdash; a correct derivation
      that is not always the binding contact, because as the front domino rotates toward
      flat its bottom-back corner <em>lifts off the ground</em> and drives into the face
      behind it. Fixing that took the resting pose to 0.00% on every sample. The renders
      still merged.</p>
      <p><strong>The merging was in the tween.</strong> Each domino eased to its own rest
      angle on its own schedule, and rest[i] had been solved against domino i+1's
      <em>final</em> angle. Mid-fall, i+1 is still upright, and an upright neighbour's back
      face sits further back &mdash; exactly where i is already leaning. Measured across all
      96 frames, the worst frame overlapped by up to 39% of a body while the rest pose read
      zero: <strong>nearly four times the defect the first fix removed, and invisible to
      it.</strong></p>
      <p><strong>The fix resolves contact at every frame.</strong> Each domino falls freely
      until it touches its neighbour <em>at that neighbour's current pose</em>, then follows
      it down as the constraint relaxes. Both the free fall and the clearance grow
      monotonically, so the angle never springs back.</p>
    </div>
    <div class="tablewrap">
      <table>
        <caption style="text-align:left;color:var(--muted);font-size:14px;padding-bottom:10px">
        Shared area between consecutive bodies, as a fraction of one domino, on all five real
        O-24 bench samples. The rest pose was fixed first; the animation is where the
        merging actually was.</caption>
        <thead><tr><th>bench sample</th><th class="num">at rest</th>
          <th class="num">worst frame</th><th class="num">after</th></tr></thead>
        <tbody>
{{ROWS}}
        </tbody>
      </table>
    </div>
  </section>

  <section>
    <h2>The same chains, re-rendered</h2>
{{PAIRS}}
  </section>

  <section>
    <h2>Notes</h2>
    <ul class="notes">
      <li><strong>The answer is untouched.</strong> O-24's label is <em>which</em> dominoes
      fall, not their rest angles, and no domino past the stop index moves. The fix changes
      staging only.</li>
      <li><strong>The test now measures the animation.</strong> Seven chain shapes checked
      at every frame for shared area, for any domino rotating backwards, and for the clamp
      still binding at the end &mdash; and the overlap routine is itself checked against six
      known-answer polygon pairs first, because an overlap test that cannot measure overlap
      proves nothing. Disabling the per-frame clamp fails 6 cases.</li>
      <li><strong>A rest-pose test passed a broken render.</strong> That is the whole lesson
      here: the first fix was real, measured, and verified on the frame it was aimed at,
      and it did not fix what anyone could see. Checking the end state of an animation says
      nothing about the animation.</li>
      <li><strong>Why nothing caught it.</strong> Every existing O-24 check verifies the
      answer in metadata space. None of them looks at whether the bodies occupy disjoint
      volumes, so a chain could be self-intersecting and still report a perfect score.</li>
    </ul>
  </section>

  <footer>
    Clips compressed to 900px to fit an embedded page. One render node reported "out of GPU
    and shared host memory" on a 24&nbsp;GB card for a scene that renders fine elsewhere and
    was excluded as contended, not as undersized.
  </footer>
</div>
"""

if __name__ == "__main__":
    main()
