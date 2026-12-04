"""Static, file-browser-compatible review page for the VBVR-only Omni experiment."""

import html
import json
from pathlib import Path

CSS = """
*{box-sizing:border-box}body{margin:0;background:#0c111b;color:#edf2fc;font:16px/1.55
-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif}main{max-width:1560px;margin:auto;
padding:24px 32px 70px}h1{font-size:28px;margin:0 0 8px;letter-spacing:-.5px}h2{font-size:24px;
margin:26px 0 3px}h3{font-size:18px;margin:0 0 12px}p{margin:8px 0 16px}.muted{color:#abb9d0}
.status{padding:14px 18px;background:#302716;border:1px solid #735b2d;border-radius:8px;
color:#ffdfa1;margin:18px 0}.stats{display:flex;gap:25px;flex-wrap:wrap;font-size:16px}
.stats b{color:#88b8ff;font-size:23px;margin-right:6px}nav{display:flex;gap:10px;flex-wrap:wrap;
margin:23px 0}button{font:inherit;cursor:pointer;color:#cbd7ed;border:1px solid #36445e;
border-radius:7px;padding:10px 15px;background:#172134}button[aria-pressed=true]{background:#244b83;
border-color:#7aabef;color:white}button:focus-visible,a:focus-visible,summary:focus-visible{
outline:3px solid #b5d2ff;outline-offset:3px}.inputs,.routes{display:grid;
grid-template-columns:repeat(2,minmax(0,1fr));gap:20px;margin:20px 0}.card{background:#131d2e;
border:1px solid #2d3a51;border-radius:10px;padding:18px}video,.photo{width:100%;
aspect-ratio:16/9;object-fit:contain;background:#070a10;border-radius:5px;display:block}
.caption{font-size:14px;color:#b6c4dc;margin:9px 0 0}.tag{font-size:14px;color:#8fbaff}
details{border-top:1px solid #35425a;padding:12px 0;margin-top:8px}summary{cursor:pointer;
font-weight:600}pre{white-space:pre-wrap;overflow-wrap:anywhere;font:14px/1.6 ui-monospace,
SFMono-Regular,Consolas,monospace;background:#0b1423;border-radius:6px;padding:16px;color:#d6e2f8}
table{width:100%;border-collapse:collapse;font-size:15px}th,td{padding:11px 12px;
text-align:left;vertical-align:top;border-bottom:1px solid #334158}th{color:#93b7e8}
.table-wrap{overflow:auto}ol,ul{padding-left:24px}li{margin:7px 0}a{color:#9fc7ff}
.empty{border:1px dashed #52617b;padding:17px;color:#b7c5da;border-radius:7px;margin:12px 0}
.routes.single{grid-template-columns:1fr}.routes.single .variants{display:grid;
grid-template-columns:repeat(2,minmax(0,1fr));gap:22px}
.verdict{padding:10px 13px;border-left:3px solid #e89a8f;background:#302329;
margin:12px 0}.verdict.candidate_for_review{border-color:#80cbb0;background:#18352f}
.review-note{font-size:15px}.review-actions{display:flex;gap:12px;flex-wrap:wrap}
.featured{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:20px;margin:20px 0}
.overview{margin:24px 0}.overview h2{margin-top:0}
.trial{margin-top:15px;padding-top:12px;border-top:1px solid #36445a}footer{margin-top:30px;
font-size:14px;color:#a8b7ce}[hidden]{display:none!important}@media(max-width:800px){
main{padding:18px 15px 45px}.inputs,.routes{grid-template-columns:1fr}h1{font-size:24px}
.routes.single .variants{grid-template-columns:1fr}
.featured{grid-template-columns:1fr}
nav button{flex:1 1 42%;padding:9px}th,td{padding:8px;font-size:14px}}
"""

JS = """
function showFamily(family){
  const button=document.querySelector(`nav button[data-target="${family}"]`);
  if(!button)return;
  document.querySelectorAll('video').forEach(video=>video.pause());
  document.querySelectorAll('nav button').forEach(item=>item.setAttribute('aria-pressed',
    String(item===button)));
  document.querySelectorAll('[data-family]').forEach(panel=>{
    panel.hidden=panel.dataset.family!==family;
  });
}
document.querySelectorAll('nav button').forEach(button=>button.addEventListener('click',()=>{
  showFamily(button.dataset.target);
  history.replaceState(null,'','#'+button.dataset.target);
}));
function followHash(){
  const family=decodeURIComponent(location.hash.slice(1));
  if(/^[GO]-[0-9]+$/.test(family))showFamily(family);
}
window.addEventListener('hashchange',followHash);followHash();
document.querySelectorAll('video').forEach(video=>video.addEventListener('play',()=>{
  document.querySelectorAll('video').forEach(other=>{if(other!==video)other.pause();});
}));
document.querySelectorAll('[data-step]').forEach(button=>button.addEventListener('click',()=>{
  const video=button.closest('.trial').querySelector('video');video.pause();
  video.currentTime=Math.max(0,Math.min(video.duration||0,video.currentTime+Number(button.dataset.step)/24));
}));
"""


def esc(value) -> str:
    return html.escape(str(value), quote=True)


def bullets(items: list, ordered: bool = False) -> str:
    tag = "ol" if ordered else "ul"
    return f"<{tag}>" + "".join(f"<li>{esc(item)}</li>" for item in items) + f"</{tag}>"


def review_card(review: dict, path: str) -> str:
    label = {"rejected": "Rejected", "candidate_for_review": "Candidate for review",
             "unreviewed": "Not reviewed"}.get(review["status"], review["status"])
    title = review.get("title", label)
    checks = " · ".join(
        f"{name}: " + ("pass" if review.get(key) is True else
                       "fail" if review.get(key) is False else "not validated")
        for name, key in [("Task", "task_pass"), ("Physics", "physics_pass")])
    evidence = " · ".join(f'<a href="{esc(path)}/{esc(item)}" target="_blank">'
                          f'{esc(item.replace(".jpg", "").replace("-", " "))}</a>'
                          for item in review.get("evidence", []))
    return (f'<div class="verdict {esc(review["status"])}"><b>{esc(label)}</b><br>'
            f'{esc(title)}</div><p class="caption">{esc(checks)}</p>'
            '<div class="review-note">' + bullets(review.get("observations", [])) + '</div>'
            f'<details><summary>Review evidence</summary><p>{evidence}</p>'
            f'<p>{esc(review.get("review_method", ""))}</p>'
            f'<a href="{esc(path)}/review.json">Full review record</a></details>')


def overview_card(out: Path) -> str:
    review_path = out / "review-summary.json"
    if not review_path.exists():
        return ""
    review = json.loads(review_path.read_text())
    featured = ""
    for item in review["featured"]:
        path = item["path"]
        family = path.split("/")[0]
        featured += (f'<article class="card"><span class="tag">{esc(item["label"])}</span>'
                     f'<h3>{esc(family)} · {esc(path.split("/")[1])}</h3>'
                     f'<video controls muted playsinline preload="metadata" '
                     f'poster="{family}/natural-first.png" src="{esc(path)}/omni.mp4"></video>'
                     f'<p class="caption">{esc(item["note"])}</p>'
                     f'<a href="#{family}">Compare this family and its prompts</a></article>')
    rows = "".join(f'<tr><td><a href="#{esc(r["family"])}">{esc(r["family"])}</a></td>'
                   f'<td>{esc(r["result"])}</td><td>{esc(r["finding"])}</td>'
                   f'<td>{esc(r["next_step"])}</td></tr>' for r in review["families"])
    return (f'<section class="overview"><h2>{esc(review["headline"])}</h2>'
            f'<p>{esc(review["takeaway"])}</p><div class="featured">{featured}</div>'
            '<details><summary>What worked, what failed, and the next prompt changes</summary>'
            f'<p>{esc(review["method"])}</p><div class="table-wrap"><table><thead><tr>'
            '<th>Family</th><th>Visual task result</th><th>Finding</th><th>Next experiment</th>'
            f'</tr></thead><tbody>{rows}</tbody></table></div>'
            f'<p class="caption">{esc(review["next_round_note"])}</p>'
            f'<p class="caption">{esc(review["review_scope"])}</p></details></section>')


def build_page(manifest: dict, summary: dict, out: Path) -> None:
    first_frame_primary = manifest["routes"] == ["i2v"]
    heading = ("VBVR → Natural · First-frame generation" if first_frame_primary
               else "VBVR → Natural · Five-family experiment")
    subtitle = ("Photograph + planned action · abstract video used only for planning"
                if first_frame_primary
                else "Abstract motion · explicit object mapping · two generation routes")
    source_caption = ("Planning evidence; not attached to the primary video request."
                      if first_frame_primary else "Motion and task authority. No Blender input.")
    environment_path = out / "environment.json"
    environment = json.loads(environment_path.read_text()) if environment_path.exists() else {}
    message = environment.get("reason", "Prepared inputs and prompts. No video generation yet.")
    if environment.get("status") == "blocked":
        message += " No new Omni videos have been generated. Browser control is also unavailable."
    nav = "".join(
        f'<button type="button" data-target="{esc(s["family"])}" '
        f'aria-pressed="{str(i == 0).lower()}">{esc(s["family"])} · {esc(s["title"])}</button>'
        for i, s in enumerate(manifest["scenes"]))
    panels = []
    for index, scene in enumerate(manifest["scenes"]):
        family = scene["family"]
        rows = "".join(f'<tr><td>{esc(m["id"])}</td><td>{esc(m["abstract"])}</td>'
                       f'<td>{esc(m["natural"])}</td></tr>' for m in scene["mapping"])
        image_request = json.loads((out / family / "image-request.json").read_text())
        source_task = (out / family / "source-task.txt").read_text()
        provenance = json.loads((out / family / "input-provenance.json").read_text())
        route_cards = []
        for route, title, roles in [
            ("i2v", "Primary · Photographic first frame only",
             "Omni receives one photograph and the prompt below. No video or other frames."),
            ("i2v-ref-vbvr", "A · Photo + abstract reference",
             "Photograph: first frame. Full abstract sequence: short video reference."),
            ("edit-vbvr", "B · Edit the abstract video",
             "Abstract video: edit source. Photograph: appearance reference."),
        ]:
            if route not in manifest["routes"]:
                continue
            variants = []
            for detail in manifest["details"]:
                prompt = (out / family / f"{route}-{detail}.txt").read_text()
                matching = [t for t in summary["trials"] if t["family"] == family
                            and t["route"] == route and t["detail"] == detail]
                clips = []
                for trial in matching:
                    movie = out / trial["path"] / "omni.mp4"
                    status = trial["status"].replace("_", " ")
                    if movie.exists() and trial["status"] == "returned":
                        review_path = movie.parent / "review.json"
                        review = json.loads(review_path.read_text()) if review_path.exists() else {
                            "status": "unreviewed", "task_pass": None, "physics_pass": None,
                            "photographic_pass": None}
                        clips.append(f'<div class="trial"><b>Draw {trial["draw"]}</b>'
                                     f'<video controls muted playsinline preload="metadata" '
                                     f'src="{esc(trial["path"])}/omni.mp4"></video>'
                                     '<div class="review-actions"><button data-step="-1" '
                                     'aria-label="Previous video frame">−1 frame</button>'
                                     '<button data-step="1" aria-label="Next video frame">'
                                     '+1 frame</button>'
                                     f'<a href="{esc(trial["path"])}/omni.mp4" download>'
                                     'Download video</a></div>'
                                     + review_card(review, trial["path"]) + '</div>')
                    else:
                        clips.append(f'<div class="empty">Draw {trial["draw"]}: {esc(status)}'
                                     '</div>')
                label = {"task": "Task-only baseline", "planned": "Planned prompt",
                         "concise": "Concise events", "causal": "Expanded causal events"}[detail]
                variants.append(f'<div class="variant"><h3>{label}</h3><details><summary>'
                                'Prompt body · '
                                f'{len(prompt.split())} words</summary><pre>{esc(prompt)}</pre>'
                                f'<a href="{family}/{route}-{detail}.txt" download>'
                                'Download prompt</a></details>' + "".join(clips) + '</div>')
            route_cards.append(f'<article class="card"><h3>{title}</h3><p class="muted">'
                               f'{roles}</p><div class="variants">' + "".join(variants)
                               + '</div></article>')
        plan_block = ""
        if "plan" in scene:
            plan = scene["plan"]
            plan_block = ('<article class="card"><h3>Plan before generation</h3>'
                          f'<p><b>Task:</b> {esc(plan["task"])}</p>'
                          f'<p><b>Mechanism:</b> {esc(plan["mechanism"])}</p>'
                          f'<p><b>End state:</b> {esc(plan["final_state"])}</p>'
                          '<details><summary>Inventory, timing and planning record</summary>'
                          f'<pre>{esc(json.dumps(plan, indent=2))}</pre>'
                          f'<a href="{family}/plan.json">Download complete plan</a>'
                          '</details></article>')
        panel = f"""
<section id="{esc(family)}" data-family="{esc(family)}" {'hidden' if index else ''}>
<h2>{esc(family)} · {esc(scene['title'])}</h2>
<p class="muted">{esc(scene['theme'])} · sample 00000 · {scene['duration_s']} s target</p>
<div class="inputs">
<article class="card"><h3>Original abstract VBVR video</h3>
<video controls muted playsinline preload="metadata" poster="{family}/abstract-first.png"
src="{family}/source.mp4"></video>
<p class="caption">{source_caption}</p>
<details><summary>Original task</summary><p>{esc(source_task)}</p></details></article>
<article class="card"><h3>Photographic first frame</h3>
<a href="{family}/natural-first.png" target="_blank"><img class="photo"
src="{family}/natural-first.png" alt="Photographic initial state: {esc(scene['title'])}"></a>
<p class="caption">Generated directly from the abstract first frame with built-in image_gen.</p>
<details><summary>Image prompt and input review</summary><pre>{esc(image_request['prompt'])}</pre>
<p>{esc(scene['plate_review']['note'])}</p></details></article></div>
{plan_block}
<div class="routes {'single' if len(route_cards) == 1 else ''}">{''.join(route_cards)}</div>
<article class="card"><h3>Planning record: object correspondence</h3>
<p class="caption">This table is planning evidence;
it is not included in first-frame-only prompts.</p>
<div class="table-wrap"><table>
<thead><tr><th>Identity</th><th>Abstract object</th><th>Natural counterpart</th></tr></thead>
<tbody>{rows}</tbody></table></div><p class="caption">{esc(scene['annotations'])}</p>
<details open><summary>Required action</summary>{bullets(scene['events'], True)}</details>
<details><summary>Physical mechanism and adaptations</summary><p>{esc(scene['causal'])}</p>
{bullets(scene['adaptations'])}</details>
<details><summary>Acceptance checks</summary>{bullets(scene['acceptance'])}</details></article>
<details><summary>Media timing and provenance</summary><p>The entire abstract sequence is used.
Prepared video references are optional; they are absent from first-frame-only requests.
The short reference compresses time; it is not a speed target.</p><pre>{esc(json.dumps({
    'original_seconds': provenance['source_info']['duration_s'],
    'edit_seconds': provenance['edit_info']['duration_s'],
    'reference_seconds': provenance['reference_info']['duration_s'],
    'source_to_edit_time_factor': provenance['source_to_edit_time_factor'],
    'edit_to_reference_time_factor': provenance['edit_to_reference_time_factor'],
    'source_sha256': provenance['sha256']['abstract'],
    'photograph_sha256': provenance['sha256']['photograph'],
}, indent=2))}</pre><a href="{family}/input-provenance.json">Full input provenance</a></details>
</section>"""
        panels.append(panel)
    document = f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{esc(heading)}</title><style>{CSS}</style></head><body><main>
<header><h1>{esc(heading)}</h1><p class="muted">{esc(subtitle)}</p>
<div class="stats"><span><b>{len(manifest['scenes'])}</b>families</span>
<span><b>{len(manifest['scenes'])}</b>photographic inputs</span>
<span><b>{summary['planned']}</b>planned draws</span>
<span><b>{summary['submitted']}</b>submitted</span>
<span><b>{summary['returned']}</b>videos returned</span>
<span><b>{summary.get('api_requests', summary['submitted'])}</b>API attempts</span></div></header>
<div class="status" role="status">{esc(message)}</div>
{overview_card(out)}
<nav aria-label="Choose task family">{nav}</nav>{''.join(panels)}
<footer>Model: {esc(manifest['model'])}. {manifest['draws_per_cell']} draws per prompt variant.
Both variants use the same photograph. Input photographs are not video results.
Task, physics and photographic quality require separate review; no VIPE-parity claim is made.
<p><a href="manifest.json">Experiment specification</a> ·
<a href="campaign-summary.json">Complete trial ledger</a></p></footer></main>
<script>{JS}</script></body></html>"""
    (out / "index.html").write_text(document)
