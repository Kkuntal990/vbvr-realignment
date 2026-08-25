"""Render the prompt-edit review page: first frame, shipped prompt, rewritten prompt.

The page is the review instrument for Component 2. Its job is to let a reader decide, per
clip, whether a deleted field was *describing* the scene (safe - the frame carries it) or
*labelling* it (unsafe - the words bind a symbol to a shape, and deleting one breaks the
reference). That judgement needs the image and the two prompts side by side, with the
changed spans marked, so the reader is not diffing two paragraphs by eye.

Self-contained by necessity: the Artifact CSP blocks every external host, so images are
inlined as data URIs and there are no webfonts.

    python build_edit_artifact.py --examples outputs/analysis/edit_examples --out page.html
"""

from __future__ import annotations

import argparse
import base64
import difflib
import html
import json
import logging
import re
from pathlib import Path

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger(__name__)

WORD_RX = re.compile(r"(\s+)")


def parse_args() -> argparse.Namespace:
    """Parse command-line arguments."""
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--examples", type=Path, default=Path("outputs/analysis/edit_examples"))
    p.add_argument("--evidence", type=Path, default=Path("outputs/analysis/edit_evidence.json"))
    p.add_argument("--out", type=Path, required=True)
    return p.parse_args()


def diff_spans(before: str, after: str) -> tuple[str, str]:
    """Return (before_html, after_html) with changed word runs marked up.

    Args:
        before: the shipped prompt.
        after: the rewritten prompt.

    Returns:
        Escaped HTML for each side; removals wrapped in ``<del>``, insertions in ``<ins>``.
    """
    a = [t for t in WORD_RX.split(before) if t != ""]
    b = [t for t in WORD_RX.split(after) if t != ""]
    sm = difflib.SequenceMatcher(a=a, b=b, autojunk=False)
    lhs, rhs = [], []
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        av = html.escape("".join(a[i1:i2]))
        bv = html.escape("".join(b[j1:j2]))
        if tag == "equal":
            lhs.append(av)
            rhs.append(bv)
        elif tag == "delete":
            lhs.append(f"<del>{av}</del>")
        elif tag == "insert":
            rhs.append(f"<ins>{bv}</ins>")
        else:
            lhs.append(f"<del>{av}</del>")
            rhs.append(f"<ins>{bv}</ins>")
    return "".join(lhs), "".join(rhs)


def data_uri(path: Path) -> str:
    """Return a base64 ``data:`` URI for an image file."""
    return "data:image/png;base64," + base64.b64encode(path.read_bytes()).decode()


CSS = """
:root{
  --paper:#fbfaf8; --surface:#ffffff; --ink:#17191e; --ink-2:#3d424b; --muted:#71767f;
  --rule:#e3e2de; --rule-2:#f0efec;
  --cut:#a8322a; --cut-bg:#f7e9e7; --add:#2d5c4e; --add-bg:#e6efeb;
  --stamp:#8a6a1f; --stamp-bg:#f7f0dc;
  --shadow:0 1px 2px rgba(20,20,25,.05), 0 8px 24px -16px rgba(20,20,25,.18);
  --serif: Charter, "Bitstream Charter", "Sitka Text", Cambria, Georgia, serif;
  --sans: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", sans-serif;
  --mono: ui-monospace, SFMono-Regular, "SF Mono", Menlo, Consolas, monospace;
}
@media (prefers-color-scheme: dark){
  :root:not([data-theme="light"]){
    --paper:#121317; --surface:#191b20; --ink:#e7e6e2; --ink-2:#c2c2c0; --muted:#8b8f97;
    --rule:#2b2e35; --rule-2:#22252b;
    --cut:#e59087; --cut-bg:#33211f; --add:#88bda9; --add-bg:#1c2a26;
    --stamp:#d6b25f; --stamp-bg:#2b2618;
    --shadow:0 1px 2px rgba(0,0,0,.4), 0 8px 24px -16px rgba(0,0,0,.7);
  }
}
:root[data-theme="dark"]{
  --paper:#121317; --surface:#191b20; --ink:#e7e6e2; --ink-2:#c2c2c0; --muted:#8b8f97;
  --rule:#2b2e35; --rule-2:#22252b;
  --cut:#e59087; --cut-bg:#33211f; --add:#88bda9; --add-bg:#1c2a26;
  --stamp:#d6b25f; --stamp-bg:#2b2618;
  --shadow:0 1px 2px rgba(0,0,0,.4), 0 8px 24px -16px rgba(0,0,0,.7);
}
*{box-sizing:border-box}
body{
  margin:0; background:var(--paper); color:var(--ink);
  font-family:var(--serif); font-size:17px; line-height:1.55;
  -webkit-font-smoothing:antialiased;
}
.wrap{max-width:1140px; margin:0 auto; padding:56px 28px 120px}
.lede{max-width:62ch}
h1{font-family:var(--sans); font-size:clamp(28px,4.2vw,42px); line-height:1.08;
   letter-spacing:-.022em; font-weight:640; margin:0 0 18px; text-wrap:balance}
h2{font-family:var(--sans); font-size:15px; font-weight:660; letter-spacing:.01em; margin:0}
p{margin:0 0 15px; color:var(--ink-2)}
a{color:inherit}
.eyebrow{font-family:var(--sans); font-size:11.5px; font-weight:660; letter-spacing:.13em;
  text-transform:uppercase; color:var(--muted); margin:0 0 14px}
.rule{height:1px; background:var(--rule); margin:44px 0 0}

.stats{display:flex; flex-wrap:wrap; gap:0; margin:34px 0 0; border-top:1px solid var(--rule)}
.stat{padding:16px 26px 16px 0; margin-right:26px; border-right:1px solid var(--rule-2)}
.stat:last-child{border-right:0}
.stat b{display:block; font-family:var(--sans); font-size:26px; font-weight:640;
  letter-spacing:-.02em; font-variant-numeric:tabular-nums}
.stat span{font-family:var(--sans); font-size:11.5px; letter-spacing:.08em;
  text-transform:uppercase; color:var(--muted)}

.fam{margin:60px 0 0; border-top:2px solid var(--ink); padding-top:20px}
.fam-head{display:flex; flex-wrap:wrap; align-items:baseline; gap:12px; margin-bottom:6px}
.code{font-family:var(--mono); font-size:19px; font-weight:600; letter-spacing:-.01em}
.name{font-family:var(--mono); font-size:13.5px; color:var(--muted)}
.tag{font-family:var(--sans); font-size:11px; font-weight:640; letter-spacing:.08em;
  text-transform:uppercase; padding:3px 8px; border-radius:3px; background:var(--rule-2);
  color:var(--muted)}
.tag.cut{background:var(--cut-bg); color:var(--cut)}
.tag.warn{background:var(--stamp-bg); color:var(--stamp)}
.why{max-width:70ch; margin:10px 0 0; font-size:16px}
.ev{margin:16px 0 0; overflow-x:auto}
.ev table{border-collapse:collapse; font-family:var(--sans); font-size:12.5px;
  min-width:min(560px,100%)}
.ev th{text-align:left; font-weight:640; letter-spacing:.06em; text-transform:uppercase;
  font-size:10.5px; color:var(--muted); padding:0 18px 6px 0; white-space:nowrap}
.ev td{padding:3px 18px 3px 0; font-variant-numeric:tabular-nums; white-space:nowrap;
  border-top:1px solid var(--rule-2)}

.ex{display:grid; grid-template-columns:300px minmax(0,1fr); gap:26px; align-items:start;
  padding:24px 0; border-top:1px solid var(--rule-2)}
.ex:first-of-type{border-top:1px solid var(--rule)}
.shot{background:var(--surface); border:1px solid var(--rule); border-radius:5px;
  padding:9px; box-shadow:var(--shadow)}
.shot img{display:block; width:100%; height:auto; border-radius:2px}
.shot .cap{font-family:var(--mono); font-size:10.5px; color:var(--muted); margin-top:8px;
  overflow-wrap:anywhere}
.pair{display:flex; flex-direction:column; gap:14px; min-width:0}
.block{min-width:0}
.block h3{font-family:var(--sans); font-size:10.5px; font-weight:660; letter-spacing:.12em;
  text-transform:uppercase; color:var(--muted); margin:0 0 6px}
.prompt{font-family:var(--mono); font-size:12.8px; line-height:1.72; color:var(--ink-2);
  background:var(--surface); border:1px solid var(--rule); border-left:2px solid var(--rule);
  border-radius:4px; padding:12px 14px; overflow-wrap:anywhere}
.prompt.after{border-left-color:var(--add)}
.prompt.before{border-left-color:var(--cut)}
del{text-decoration:line-through; text-decoration-thickness:1.5px; color:var(--cut);
  background:var(--cut-bg); border-radius:2px; padding:0 1px}
ins{text-decoration:none; color:var(--add); background:var(--add-bg); border-radius:2px;
  padding:0 1px; box-shadow:inset 0 -1px 0 var(--add)}

.note{margin:52px 0 0; padding:18px 20px; background:var(--surface);
  border:1px solid var(--rule); border-left:2px solid var(--stamp); border-radius:4px;
  font-size:15.5px; max-width:78ch}
.note h2{margin-bottom:8px}
.note p:last-child{margin-bottom:0}
footer{margin-top:64px; padding-top:18px; border-top:1px solid var(--rule);
  font-family:var(--sans); font-size:12px; color:var(--muted)}
@media (max-width:820px){
  .ex{grid-template-columns:1fr}
  .shot{max-width:360px}
}
"""


def render(manifest: list[dict], evidence: dict, images: Path) -> str:
    """Compose the full HTML page."""
    by_fam: dict[str, list[dict]] = {}
    for row in manifest:
        by_fam.setdefault(row["family"], []).append(row)

    # Explicit ordering: the confirmed leaks lead, the marginal edits close. Sorting by row
    # count put them in alphabetical order, which buries the strongest evidence.
    summary = evidence.get("_summary", {})
    evidence = {k: v for k, v in evidence.items() if not k.startswith("_")}
    order = sorted(
        by_fam,
        key=lambda f: (
            evidence.get(f.split("_")[0], {}).get("order", 99),
            f.split("_")[0],
        ),
    )
    n_rows = sum(evidence.get(f.split("_")[0], {}).get("rows", 0) for f in order)

    out: list[str] = [
        "<title>VBVR prompt edits — first frame, shipped prompt, rewritten prompt</title>",
        f"<style>{CSS}</style>",
        '<div class="wrap">',
        '<p class="eyebrow">think-gen · Component 2 · training-prompt revision</p>',
        "<h1>What the rewrite actually changed</h1>",
        '<div class="lede">',
        "<p>Every family below was left untouched by <em>VBVR-Reorganized</em> — the "
        "human-verified pass — and carries at least one field a probe measured as "
        "recoverable from the first "
        "frame. The edit deletes that field, so the model has to look at the scene instead of "
        "reading the answer off the text.</p>",
        "<p>Judge each row on one question: is the struck text <em>describing</em> the picture, or "
        "<em>labelling</em> it? A description is safe to cut. A label — the thing that binds a "
        "word to a shape in the frame — is not, however legible the probe says it is.</p>",
        "</div>",
        '<div class="stats">',
        f'<div class="stat"><b>{len(order)}</b><span>families edited</span></div>',
        f'<div class="stat"><b>{n_rows:,}</b><span>training prompts rewritten</span></div>',
        f'<div class="stat"><b>{summary.get("deleaked", "—")}</b>'
        f"<span>de-leaked in both draws</span></div>",
        f'<div class="stat"><b>{len(manifest)}</b><span>examples shown</span></div>',
        "</div>",
        '<div class="note">',
        "<h2>How to read the acceptance rows</h2>",
        "<p>Each family carries a paired before/after test: the same clips, the same candidate "
        "frames, the same positions and seed, with only the prompt text swapped. "
        "<b>Blind</b> is the score with no image — it should <em>fall</em>, toward the 0.25 "
        "chance floor. <b>Sighted</b> is the score with the first frame — it should "
        "<em>hold</em>, because the edit is meant to remove a shortcut, not the task. Every "
        "number is the mean of two independent item draws.</p>",
        "<p>Four families show no de-leak. Their prompts were not leaking in these draws, so "
        "the edits are harmless housekeeping rather than fixes — said plainly here because the "
        "alternative is to quietly present eleven edits as eleven wins.</p>",
        "</div>",
    ]

    for fam in order:
        code = fam.split("_")[0]
        ev = evidence.get(code, {})
        name = fam.split("_data-gen")[0][len(code) + 1 :].replace("_", " ")
        tags = "".join(
            f'<span class="tag {t.get("kind", "")}">{html.escape(t["text"])}</span>'
            for t in ev.get("tags", [])
        )
        out += [
            '<section class="fam">',
            '<div class="fam-head">',
            f'<span class="code">{html.escape(code)}</span>',
            f'<span class="name">{html.escape(name)}</span>',
            tags,
            "</div>",
            f'<p class="why">{ev.get("why", "")}</p>',
        ]
        if ev.get("measurements"):
            head = "".join(f"<th>{html.escape(h)}</th>" for h in ev["measurements"]["columns"])
            body = "".join(
                "<tr>" + "".join(f"<td>{html.escape(str(c))}</td>" for c in r) + "</tr>"
                for r in ev["measurements"]["rows"]
            )
            out += [f'<div class="ev"><table><tr>{head}</tr>{body}</table></div>']

        for row in by_fam[fam][: ev.get("limit", 5)]:
            lhs, rhs = diff_spans(row["before"], row["after"])
            clip = Path(row["video"]).parent.name
            out += [
                '<div class="ex">',
                '<div class="shot">',
                f'<img src="{data_uri(images / row["image"])}" '
                f'alt="first frame of {html.escape(clip)}">',
                f'<div class="cap">{html.escape(clip)}</div>',
                "</div>",
                '<div class="pair">',
                '<div class="block"><h3>Shipped prompt</h3>'
                f'<div class="prompt before">{lhs}</div></div>',
                '<div class="block"><h3>Rewritten prompt</h3>'
                f'<div class="prompt after">{rhs}</div></div>',
                "</div>",
                "</div>",
            ]
        out.append("</section>")

    out += [
        '<div class="note">',
        "<h2>What this page is not</h2>",
        "<p>It is not a result. The edit is validated as a <em>rewrite</em> — no mechanical "
        "defects, byte-identical everywhere else — and the fields were cleared by a measured "
        "probe. Whether it teaches better reasoning is a separate question, answered by "
        "re-running the blind probe on these prompts and then by a paired training run on one "
        "pinned GPU type with an unchanged-prompt control.</p>",
        "</div>",
        "<footer>Frames are the first frame of each clip's ground truth, the only frame the "
        "model sees at inference. Struck text was removed; underlined text was substituted in."
        "</footer>",
        "</div>",
    ]
    return "\n".join(out)


def main() -> None:
    """Build the review page from the exported examples."""
    args = parse_args()
    manifest = json.loads((args.examples / "manifest.json").read_text())
    evidence = json.loads(args.evidence.read_text()) if args.evidence.is_file() else {}
    page = render(manifest, evidence, args.examples)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(page)
    logger.info("wrote %s (%.1f MB, %d examples)", args.out, len(page) / 1e6, len(manifest))


if __name__ == "__main__":
    main()
