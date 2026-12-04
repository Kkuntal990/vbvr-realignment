"""Bring the review gallery in line with the Hub: every card shows the Hub's current video
and prompt. Read-only on the Hub; writes only the gallery working copy.

Cards whose video hash already matches HEAD keep their clip; the rest are downloaded at
HEAD, re-encoded to the gallery's 768 px clip and written to their existing c/<slot>.mp4.
Second stagings the Hub does not hold (G-3-06, G-8-S3, G-15-S3) are left alone.

    uv run python scripts/pilot_real/gallery_sync.py        # prints the files to publish
"""

import csv
import hashlib
import io
import json
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from huggingface_hub import HfApi, hf_hub_download

ROOT = Path(__file__).resolve().parents[2]
GALLERY = ROOT / "outputs/pilot-real-20260921/gallery"
REPO = "xvreason/vbvr-natural-2500"
TOKEN = (Path.home() / ".cache/huggingface/xvreason_token").read_text().strip()
EXTRA = {"G-3-06", "G-8-S3", "G-15-S3"}
TAG = '<script type="application/json" id="payload">'


def encode(src: str, dst: Path) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", src, "-vf", "scale=768:768:flags=lanczos",
                    "-c:v", "libx264", "-crf", "26", "-preset", "slow", "-pix_fmt", "yuv420p",
                    "-movflags", "+faststart", "-an", str(dst)], check=True)


def main() -> None:
    api = HfApi(token=TOKEN)
    head = api.dataset_info(REPO).sha
    text = Path(hf_hub_download(REPO, "metadata.csv", repo_type="dataset", revision=head, token=TOKEN)).read_text()
    rows = {(r["family"], r["sample"]): r for r in csv.DictReader(io.StringIO(text))}
    page = GALLERY / "index.html"
    html = page.read_text()
    a = html.index(TAG) + len(TAG)
    b = html.index("</script>", a)
    data = json.loads(html[a:b])
    jobs, files, skipped_assets = [], [], []
    for d in data["designs"]:
        if d["design"] in EXTRA:
            continue
        for s in d["samples"]:
            r = rows[(d["family"], s["sample"])]
            s["nat"] = r["prompt"]
            if r["video_sha256"].startswith(s["sha"]):
                continue
            if s["clip"].startswith("/"):
                skipped_assets.append(s["id"])  # asset-store slot: needs an asset upload
                continue
            local = hf_hub_download(REPO, r["video"], repo_type="dataset", revision=head, token=TOKEN)
            assert hashlib.sha256(Path(local).read_bytes()).hexdigest() == r["video_sha256"], r["video"]
            jobs.append((local, GALLERY / "c" / s["clip"]))
            files.append(f"c/{s['clip']}")
            s.update(sha=r["video_sha256"][:12], frames=int(float(r["frames"])), fps=float(r["fps"]),
                     status="on_hub", cam=r.get("domain_key", ""),
                     note=f"On the Hub: {r['video']} · updated on the Hub after this track's uploads (HEAD {head[:12]}).")
            d["selection"] = "on_hub"
    data["generated"] = "2026-09-25"
    page.write_text(html[:a] + json.dumps(data, ensure_ascii=False, separators=(",", ":")) + html[b:])
    with ThreadPoolExecutor(8) as ex:
        list(ex.map(lambda j: encode(*j), jobs))
    (GALLERY / "sync_files.json").write_text(json.dumps(sorted(files, key=lambda p: int(p[2:-4]))))
    print(f"HEAD {head[:12]} | clips re-encoded {len(jobs)} | asset slots needing upload {skipped_assets}")


if __name__ == "__main__":
    main()
