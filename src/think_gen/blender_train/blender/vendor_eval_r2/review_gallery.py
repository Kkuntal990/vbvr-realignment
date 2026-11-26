"""Expose checksum-verified revised clips for owner feedback, without claiming visual acceptance."""

from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import argparse
import hashlib
import json
import shutil
import subprocess
from PIL import Image

from review_release import validate

ROOT = Path(__file__).resolve().parents[2]
RUN = ROOT / "outputs/owner-review-20260922"
SITE = ROOT / "apps/family-review"


def copy_if_changed(src, dst):
    dst.parent.mkdir(parents=True, exist_ok=True)
    if (
        not dst.exists()
        or src.stat().st_size != dst.stat().st_size
        or hashlib.sha256(src.read_bytes()).digest() != hashlib.sha256(dst.read_bytes()).digest()
    ):
        shutil.copy2(src, dst)


def browser_reference(native, destination, source):
    """Publish browser-compatible H.264 without changing native frame geometry/timing."""
    source_sha = hashlib.sha256(native.read_bytes()).hexdigest()
    destination.mkdir(parents=True, exist_ok=True)
    target = destination / ('abstract-' + source_sha[:12] + '-h264.mp4')
    if not target.exists():
        temporary = target.with_name(target.stem + '.encoding.mp4')
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', str(native), '-map', '0:v:0',
                        '-c:v', 'libx264', '-preset', 'fast', '-crf', '18', '-threads', '1',
                        '-pix_fmt', 'yuv420p', '-movflags', '+faststart', '-an', str(temporary)], check=True)
        temporary.replace(target)
    meta = json.loads(subprocess.check_output(['ffprobe', '-v', 'error', '-select_streams', 'v:0',
        '-show_entries', 'stream=codec_name,pix_fmt,width,height,nb_frames,r_frame_rate',
        '-of', 'json', str(target)]))['streams'][0]
    assert meta['codec_name'] == 'h264' and meta['pix_fmt'] == 'yuv420p', meta
    native_meta = json.loads(subprocess.check_output(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries', 'stream=width,height', '-of', 'json', str(native)]))['streams'][0]
    assert (meta['width'], meta['height']) == (native_meta['width'], native_meta['height']), meta
    assert int(meta['nb_frames']) == source['frames'], meta
    num, den = map(int, meta['r_frame_rate'].split('/'))
    assert abs(num / den - source['fps']) < 1e-6, meta
    return target, source_sha


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--families", nargs="+", help="Refresh only these families; retain other published entries")
    args = parser.parse_args()
    published_path = SITE / "data/revisions.json"
    published = {d["family"]: d for d in json.loads(published_path.read_text())["designs"]} if args.families else {}
    release = json.loads((RUN / "release.json").read_text())
    queue = [
        q
        for q in json.loads(
            (ROOT / "outputs/selected-renders-20260921/rerender-queue.json").read_text()
        )
        if q["id"] >= 6
    ]
    families = {f["id"]: f for f in json.loads((SITE / "data/families.json").read_text())}
    cards = json.loads((ROOT / "configs/pilot_real/cards.json").read_text())["cards"]
    holds_path = RUN / "holds.json"
    holds = json.loads(holds_path.read_text()) if holds_path.exists() else {}
    failures = []

    def unit(q, i):
        family = q["family"]
        sample = f"{i:05d}"
        P = json.loads(
            (
                ROOT / "outputs/selected-renders-20260921/input" / family / sample / "input.json"
            ).read_text()
        )
        dest = SITE / "public/rendered" / (family + "-S1") / sample
        native = ROOT / families[family]["source"]["video"]
        native = native.parent.parent / sample / native.name
        abstract, abstract_source_sha = browser_reference(native, dest, P)
        copy_if_changed(native.with_name("first_frame.png"), dest / "source.png")
        root = "/rendered/" + family + "-S1/" + sample
        entry = dict(id=sample, status="queued", sourcePrompt=P["source_prompt"],
                     sourceVideo=root + '/' + abstract.name, sourceFirst=root + '/source.png',
                     abstractSourceSha256=abstract_source_sha,
                     abstractEncoding='H.264; native frames, frame rate and resolution preserved')
        if family == "G-240":
            missing = sum(not o["has_border"] for o in P["objects"])
            entry["taskNote"] = (
                "All pieces already have black borders in this abstract sample. The correct result is to leave them unchanged."
                if not missing else
                f"Add black edging to {missing} unfinished {'piece' if missing == 1 else 'pieces'}; leave the existing borders unchanged."
            )
        if family in holds:
            return dict(entry, status="needs_revision", reviewStatus=holds[family]["reason"])
        base = release["overrides"].get(family + "/" + sample, release["family_roots"].get(family))
        folder = ROOT / base / (family + "-S1") / sample if base else None
        if not folder or not (folder / "complete.json").exists():
            return entry
        try:
            verification = validate((family, sample, folder))
        except Exception as e:
            failures.append(dict(family=family, sample=sample, error=str(e)))
            return dict(entry, status="needs_revision")
        report = json.loads((folder / "render.json").read_text())
        natural_prompt = report["natural_prompt"]
        if family == "O-37":
            natural_prompt = natural_prompt.replace("Ten recognizable", f"{len(P['lamps'])} recognizable", 1)
        dest = SITE / "public/rendered" / (family + "-S1") / sample
        copy_if_changed(folder / "video.mp4", dest / "video.mp4")
        frame = folder / "first.png"
        if not frame.exists():
            frame = folder / "frames/frame_0001.png"
        if frame.exists():
            poster = Image.open(frame).convert("RGB")
            poster.thumbnail((512, 512))
            poster.save(dest / "first.jpg", quality=84, optimize=True)
        else:
            subprocess.run(
                [
                    "ffmpeg",
                    "-v",
                    "error",
                    "-y",
                    "-i",
                    str(folder / "video.mp4"),
                    "-frames:v",
                    "1",
                    "-q:v",
                    "2",
                    str(dest / "first.jpg"),
                ],
                check=True,
            )
        (dest / "first.png").unlink(missing_ok=True)
        return dict(
            entry,
            status="rendered",
            video=root + "/video.mp4?v=" + verification["video_sha256"][:10],
            first=root + "/first.jpg?v=" + verification["video_sha256"][:10],
            naturalPrompt=natural_prompt,
            duration=P["frames"] / P["fps"],
            resolution="1024 × 1024",
            videoSha256=verification["video_sha256"],
            checks=verification["checks"],
            reviewStatus="Awaiting visual review",
        )

    designs = []
    with ThreadPoolExecutor(max_workers=5) as pool:
        for q in queue:
            family = q["family"]
            if args.families and family not in args.families:
                designs.append(published[family])
                continue
            samples = list(pool.map(lambda i: unit(q, i), range(5)))
            designs.append(
                dict(
                    id=family + "-S1",
                    family=family,
                    title=cards[family + "-S1"].get("title", families[family]["name"]),
                    goal=cards[family + "-S1"].get("review_goal"),
                    feedback=q["instruction"],
                    samples=samples,
                )
            )
    designs.sort(key=lambda d: (d["family"].split("-")[0], int(d["family"].split("-")[1])))
    ready = sum(s["status"] == "rendered" for d in designs for s in d["samples"])
    payload = dict(
        updatedAt=datetime.now(timezone.utc).isoformat(),
        expected=len(designs) * 5,
        ready=ready,
        families=len(designs),
        completeFamilies=sum(all(s["status"] == "rendered" for s in d["samples"]) for d in designs),
        designs=designs,
    )
    (SITE / "data/revisions.json").write_text(json.dumps(payload, indent=2) + "\n")
    (SITE / "public/revisions.json").write_text(json.dumps(payload) + "\n")
    (RUN / "gallery-checks.json").write_text(
        json.dumps(dict(ready=ready, expected=payload["expected"], failures=failures), indent=2)
        + "\n"
    )
    oldpath = SITE / "data/renders.json"
    old = json.loads(oldpath.read_text())
    latest = {d["id"]: d for d in designs}
    for d in old["designs"]:
        if d["id"] not in latest:
            continue
        revision = latest[d["id"]]
        d["title"] = revision["title"]
        for original, revised in zip(d["samples"], revision["samples"]):
            original.update(revised)
            if revised["status"] == "rendered":
                original["fidelity"] = "Owner-feedback revision. Visual review is in progress."
    oldpath.write_text(json.dumps(old, indent=2) + "\n")
    # Publish only media displayed by the two galleries. Original render outputs
    # remain archived outside public/. Use compact posters; video bytes stay intact.
    referenced = set()
    for catalog in (old, payload):
        for design in catalog["designs"]:
            for sample in design["samples"]:
                ready_sample = sample["status"] in ("rendered", "reviewed")
                first = sample.get("first") if ready_sample else None
                if first:
                    original = SITE / "public" / first.split("?", 1)[0].lstrip("/")
                    if original.exists():
                        poster = Image.open(original).convert("RGB")
                        destination = original.with_suffix(".jpg")
                        if original.suffix != '.jpg' or max(poster.size) > 512:
                            poster.thumbnail((512, 512))
                            poster.save(destination, quality=84, optimize=True)
                        suffix = "?" + first.split("?", 1)[1] if "?" in first else ""
                        sample["first"] = "/" + str(destination.relative_to(SITE / "public")) + suffix
                keys = ("video", "first", "sourceVideo", "sourceFirst") if ready_sample else ("sourceVideo", "sourceFirst")
                for key in keys:
                    if sample.get(key):
                        referenced.add(SITE / "public" / sample[key].split("?")[0].lstrip("/"))
    for asset in (SITE / "public/rendered").rglob("*"):
        if asset.is_file() and asset not in referenced:
            asset.unlink()
    oldpath.write_text(json.dumps(old, indent=2) + "\n")
    (SITE / "data/revisions.json").write_text(json.dumps(payload, indent=2) + "\n")
    (SITE / "public/revisions.json").write_text(json.dumps(payload) + "\n")
    print(
        json.dumps(
            dict(
                ready=ready,
                expected=payload["expected"],
                families_complete=payload["completeFamilies"],
                failures=failures,
            )
        )
    )


if __name__ == "__main__":
    main()
