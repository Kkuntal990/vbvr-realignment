#!/usr/bin/env python3
"""Build the affordance-set review page: eight clips, honestly graded."""

import base64
import html
import pathlib
import subprocess
import tempfile

ROOT = pathlib.Path(
    "/private/tmp/claude-501/-Users-kuntalkokate-svcl-projects-think-gen/"
    "38118df3-1ecc-4453-bf97-e0e7c655ba0b/scratchpad/fin/affordance-final"
)
OUT = pathlib.Path(
    "/private/tmp/claude-501/-Users-kuntalkokate-svcl-projects-think-gen/"
    "38118df3-1ecc-4453-bf97-e0e7c655ba0b/scratchpad/affordance.html"
)

# family, variant, title, grade, why the physics is real, what the render is like
CLIPS = [
    (
        "O-15",
        "carrom_board",
        "Carrom board",
        "good",
        "The rebound <em>is</em> the game. A polished ply bed inside a hardwood frame, and a "
        "striker that is flicked, runs straight and comes off the rail.",
        "Works. Honey ply, darker frame, baulk lines, clean rebound geometry.",
    ),
    (
        "O-15",
        "drained_lido",
        "Drained lido",
        "good",
        "A ball loose in a drained pool genuinely rebounds off all four walls and cannot "
        "leave. Load-bearing architecture, poured for its own reasons.",
        "Third material. A chequer tile, then a decorative delft tile, now "
        "measured-neutral painted concrete &mdash; which many drained lidos "
        "actually are.",
    ),
    (
        "O-15",
        "baking_tray",
        "Marble in a sheet pan",
        "good",
        "A pan is pressed from one piece, so its walls are rigid, vertical and continuous "
        "and its floor is hard and flat. The most ordinary enclosure here.",
        "Works, and deliberately plain: no game, no venue, no furniture.",
    ),
    (
        "O-15",
        "pcb_shield_can",
        "Reflow bead in an EMI fence",
        "fair",
        "A shield fence is a closed rectangle of brass soldered to the board, and an "
        "entrapped solder bead is a documented assembly defect.",
        "Board now runs off-frame with silkscreen outside the fence; the first attempt was a "
        "flat green plane floating on black.",
    ),
    (
        "O-24",
        "roof_tiles",
        "Clay roof tiles on edge",
        "fair",
        "Builders stand tiles on edge along a batten while stripping a roof, and a knocked "
        "one takes the row with it.",
        "Physically right, visually generic &mdash; terracotta blocks, not yet tiles.",
    ),
    (
        "O-24",
        "vinyl_records",
        "Sleeved LPs in a crate",
        "fair",
        "A crate of records topples as a chain when the front one is pulled. The record "
        "inside makes the card sleeve rigid.",
        "Dark card with a printed spine. The first attempt was pale grey slabs, because tint "
        "multiplies a near-white paper map.",
    ),
    (
        "O-24",
        "photo_frames",
        "Row of picture frames",
        "weak",
        "Standing frames on a shelf are a real domino chain, and the one staging here whose "
        "faces are reflective.",
        "Physically right, but it renders as wooden dominoes. Needs a rim and glass.",
    ),
    (
        "O-24",
        "chocolate_bars",
        "Wrapped chocolate bars",
        "weak",
        "Bars stood on edge on a counter. Foil is specular and creased &mdash; a different "
        "surface register from every other O-24 body.",
        "Physically right, but it renders as tan blocks. Needs foil and segmentation.",
    ),
]

GRADE_LABEL = {"good": "works", "fair": "usable", "weak": "generic"}


def shrink(src, dst, width=940, crf=24):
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


def main():
    cards = []
    with tempfile.TemporaryDirectory() as tmp:
        work = pathlib.Path(tmp)
        used = 0.0
        for family, variant, title, grade, physics, render in CLIPS:
            hits = sorted((ROOT / family).glob(f"*/variants/{variant}/ground_truth.mp4"))
            media = '<div class="missing">not rendered</div>'
            if hits:
                small = shrink(hits[0], work / f"{variant}.mp4")
                if small and used + small.stat().st_size / 1e6 < 11.0:
                    used += small.stat().st_size / 1e6
                    data = base64.b64encode(small.read_bytes()).decode()
                    media = (
                        '<video controls muted loop playsinline preload="metadata" '
                        f'src="data:video/mp4;base64,{data}"></video>'
                    )
            cards.append(
                f'<figure class="clip {grade}">{media}<figcaption>'
                f'<p class="eyebrow">{html.escape(family)} <span class="grade">'
                f"{GRADE_LABEL[grade]}</span></p>"
                f"<h3>{html.escape(title)}</h3>"
                f'<p class="physics"><strong>Why the physics is real.</strong> {physics}</p>'
                f'<p class="render">{render}</p></figcaption></figure>'
            )
        print(f"inlined {used:.1f} MB")
    OUT.write_text(TEMPLATE.replace("{{CARDS}}", "\n".join(cards)))
    print(f"wrote {OUT} ({OUT.stat().st_size / 1e6:.2f} MB)")


TEMPLATE = """<title>Scenes The Physics Could Happen In</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?\
family=Instrument+Serif:ital@0;1&family=IBM+Plex+Sans:wght@400;500;600&\
family=IBM+Plex+Mono:wght@400;500&display=swap">
<style>
  :root {
    --ground:#f5f6f4; --card:#fff; --ink:#1a2119; --muted:#5d6b5c; --line:#d8ded6;
    --accent:#3f7d4e; --accent-soft:#e6f0e6; --warm:#b4732a; --bad:#a64240;
    --shadow:0 1px 2px #1a21190d,0 10px 30px #1a21190a;
  }
  @media (prefers-color-scheme: dark) {
    :root:not([data-theme="light"]) {
      --ground:#111611; --card:#19211a; --ink:#e8eee7; --muted:#93a292; --line:#2b352b;
      --accent:#7fc98d; --accent-soft:#182a1b; --warm:#dda264; --bad:#e08280;
      --shadow:0 1px 2px #0006,0 12px 34px #0004;
    }
  }
  :root[data-theme="dark"] {
    --ground:#111611; --card:#19211a; --ink:#e8eee7; --muted:#93a292; --line:#2b352b;
    --accent:#7fc98d; --accent-soft:#182a1b; --warm:#dda264; --bad:#e08280;
    --shadow:0 1px 2px #0006,0 12px 34px #0004;
  }
  *{box-sizing:border-box}
  body{margin:0;background:var(--ground);color:var(--ink);
    font:400 16px/1.6 "IBM Plex Sans",system-ui,sans-serif;-webkit-font-smoothing:antialiased}
  .wrap{max-width:1120px;margin:0 auto;padding:64px 24px 96px}
  header.top{border-bottom:2px solid var(--ink);padding-bottom:26px;margin-bottom:40px}
  .kicker{font:500 12px/1 "IBM Plex Mono",monospace;letter-spacing:.16em;
    text-transform:uppercase;color:var(--accent);margin:0 0 18px}
  h1{font:400 clamp(38px,6vw,66px)/1.03 "Instrument Serif",Georgia,serif;
    margin:0 0 16px;text-wrap:balance;letter-spacing:-.01em}
  .lede{font-size:19px;color:var(--muted);max-width:64ch;margin:0}
  h2{font:400 clamp(25px,3.2vw,34px)/1.12 "Instrument Serif",Georgia,serif;margin:0 0 8px}
  h3{font:600 17px/1.3 "IBM Plex Sans",sans-serif;margin:0 0 8px}
  section{margin:0 0 56px}
  .finding{background:var(--accent-soft);border-left:3px solid var(--accent);
    border-radius:0 10px 10px 0;padding:22px 26px;margin:0 0 34px}
  .finding p{margin:0;max-width:66ch} .finding p+p{margin-top:12px}
  .grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(330px,1fr));gap:24px}
  figure{margin:0}
  .clip{background:var(--card);border:1px solid var(--line);border-left-width:3px;
    border-radius:0 14px 14px 0;overflow:hidden;box-shadow:var(--shadow);
    display:flex;flex-direction:column}
  .clip.good{border-left-color:var(--accent)}
  .clip.fair{border-left-color:var(--warm)}
  .clip.weak{border-left-color:var(--bad)}
  .clip video{width:100%;display:block;background:#0b0f0b}
  .clip figcaption{padding:18px 20px 22px}
  .eyebrow{font:500 11px/1 "IBM Plex Mono",monospace;letter-spacing:.12em;
    text-transform:uppercase;color:var(--accent);margin:0 0 10px;
    display:flex;justify-content:space-between;gap:10px}
  .grade{color:var(--muted)}
  .physics{color:var(--ink);font-size:15px;margin:0 0 10px}
  .physics strong{color:var(--accent)}
  .render{color:var(--muted);font-size:14px;margin:0}
  ul.notes{padding-left:20px;color:var(--muted);max-width:70ch}
  ul.notes li{margin-bottom:10px} ul.notes strong{color:var(--ink)}
  code{font:400 .92em "IBM Plex Mono",monospace}
  .tablewrap{overflow-x:auto;margin:18px 0 0}
  table{border-collapse:collapse;width:100%;min-width:480px;font-size:15px}
  th,td{text-align:left;padding:10px 14px;border-bottom:1px solid var(--line)}
  thead th{font:500 11px/1.3 "IBM Plex Mono",monospace;letter-spacing:.1em;
    text-transform:uppercase;color:var(--muted);border-bottom:1px solid var(--ink)}
  .num{font:500 15px "IBM Plex Mono",monospace;font-variant-numeric:tabular-nums;
    text-align:right}
  footer{border-top:1px solid var(--line);margin-top:56px;padding-top:22px;
    color:var(--muted);font-size:14px}
</style>
<div class="wrap">
  <header class="top">
    <p class="kicker">VBVR-Natural &middot; physical affordances</p>
    <h1>Scenes the physics could happen in</h1>
    <p class="lede">A staging is not free to be any real scene that looks right. It has to be
    a scene in which the family's dynamics could actually occur &mdash; and until now nothing
    in this pipeline checked that.</p>
  </header>

  <section>
    <div class="finding">
      <p><strong>The counter-example that started this.</strong> <code>lego_arena</code>
      staged O-15's elastically rebounding ball on a LEGO baseplate. A studded plate permits
      neither straight-line travel nor specular rebound &mdash; the studs deflect a rolling
      ball at every pitch and absorb the bounce. The render was clean and the scene
      contradicted the trajectory drawn on it.</p>
      <p>It passed <em>every</em> gate in the repo, because all of them ask whether the
      <em>answer</em> survived, not whether the world could produce it. Each family now
      declares what its dynamics need and each variant declares what its domain offers, with
      a test that refuses any mismatch &mdash; verified by putting <code>lego_arena</code>
      back, which fails three tests.</p>
    </div>
    <h2>Eight new domains</h2>
    <p style="color:var(--muted);max-width:68ch">Four O-15 enclosures that host a rebounding
    object natively &mdash; where the walls exist for their own reasons &mdash; and four
    O-24 objects people genuinely stand in rows and topple. Graded on what the render
    actually shows, not on whether the idea was sound.</p>
  </section>

  <section>
    <div class="grid">
{{CARDS}}
    </div>
  </section>

  <section>
    <h2>What the renders taught, beyond the physics</h2>
    <ul class="notes">
      <li><strong>Physically valid is not the same as identifiable.</strong> Three of the
      four O-24 additions render as thin standing boxes &mdash; which is what a domino is.
      A domain needs its identifying feature or it is a re-skin whatever it is called:
      <code>circuit_cards</code> only stopped reading as green dominoes once it got gold
      edge fingers and black packages. Frames need a rim and glass; bars need foil and
      segments. That is a second requirement, and the affordance gate says nothing about
      it.</li>
      <li><strong>The hazard auditor only ever asked about red.</strong> It could not catch
      an albedo too dark to tint, so a material CLAUDE.md documents by name got used first
      in two new variants. It now measures value, spread and dark fraction, and flags eight
      unusable materials where it previously flagged three.</li>
      <li><strong>Fixing one of two call sites is not a fix.</strong> The pool tile lives in
      a table <em>and</em> in the staging branch. Correcting only the table produced a
      byte-identical re-render.</li>
    </ul>
    <div class="tablewrap">
      <table>
        <caption style="text-align:left;color:var(--muted);font-size:14px;padding-bottom:10px">
        Measured on each material's colour map. <code>tint</code> multiplies, so a dark map
        cannot be lifted.</caption>
        <thead><tr><th>material</th><th class="num">mean V</th><th class="num">% below V=60</th>
          <th>verdict</th></tr></thead>
        <tbody>
          <tr><td><code>Rubber004</code></td><td class="num">50</td><td class="num">96.5</td>
              <td>dark hazard</td></tr>
          <tr><td><code>Wood067</code></td><td class="num">55</td><td class="num">59.1</td>
              <td>dark hazard &mdash; used twice by mistake</td></tr>
          <tr><td><code>Tiles074</code></td><td class="num">86</td><td class="num">49.0</td>
              <td>chequer tile &mdash; the lido failure</td></tr>
          <tr><td><code>Wood048</code></td><td class="num">176</td><td class="num">0.0</td>
              <td>the replacement</td></tr>
          <tr><td><code>Tiles101</code></td><td class="num">223</td><td class="num">0.0</td>
              <td>the replacement</td></tr>
        </tbody>
      </table>
    </div>
  </section>

  <footer>
    Nine variants were retired with a written reason rather than deleted, so each withdrawal
    stays reviewable: among them <code>pinball_playfield</code> (a real playfield is inclined
    and the ball accelerates down it), <code>robot_vacuum</code> (wall behaviour is firmware,
    not an elastic collision) and <code>circuit_board</code> (a PCB trace carries a signal,
    not a vehicle). Clips compressed to 940px to fit an embedded page.
  </footer>
</div>
"""

if __name__ == "__main__":
    main()
