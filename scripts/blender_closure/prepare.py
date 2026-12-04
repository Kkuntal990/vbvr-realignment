# ruff: noqa: E501 - Exact source-patch context must retain original line boundaries.
"""Build an isolated, auditable Blender repair bundle; never edit the frozen release."""

from __future__ import annotations

import difflib
import gzip
import hashlib
import json
import shutil
import tarfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RUN = ROOT / "outputs/blender-closure-20261026"


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def package(source: Path, destination: Path) -> str:
    """Create a deterministic source archive, excluding interpreter caches."""
    with destination.open("wb") as handle:
        with gzip.GzipFile(filename="", fileobj=handle, mode="wb", mtime=0) as compressed:
            with tarfile.open(fileobj=compressed, mode="w") as archive:
                for path in sorted(source.rglob("*")):
                    if not path.is_file() or "__pycache__" in path.parts:
                        continue
                    info = archive.gettarinfo(str(path), arcname=str(path.relative_to(source)))
                    info.mtime = 0
                    info.uid = info.gid = 0
                    info.uname = info.gname = ""
                    with path.open("rb") as data:
                        archive.addfile(info, data)
    return sha(destination)


def main() -> None:
    ledger = json.loads((RUN / "ledger.json").read_text())
    bundle = RUN / "source"
    bundle.mkdir(exist_ok=True)
    provenance = {}
    for directory, pattern in [("scripts/pilot_real", "*.py"), ("scripts/design_previews", "*.py")]:
        for source in (ROOT / directory).glob(pattern):
            dest = bundle / source.name
            if dest.exists() and source.name in provenance:
                raise ValueError(f"duplicate module {source.name}")
            shutil.copy2(source, dest)
            provenance[source.name] = {
                "source": str(source.relative_to(ROOT)),
                "sha256": sha(source),
            }
    shutil.copy2(
        ROOT / "scripts/selected_renders/harness_tracks_a.py", bundle / "harness_tracks_a.py"
    )
    shutil.copy2(Path(__file__).with_name("repairs.py"), bundle / "closure_repairs.py")
    cards = json.loads((ROOT / "configs/pilot_real/cards.json").read_text())
    cards["cards"]["G-240-S1"].update(
        review_scene="notebook_borders", environment="workshop_bench", fill=0.88
    )
    cards["cards"]["G-217-S1"].update(review_scene="closure_buttons", fill=0.86)
    cards["cards"]["O-65-S1"].update(fill=0.70, elevation=70)
    (bundle / "cards.json").write_text(json.dumps(cards, indent=2) + "\n")
    changes = []

    def patch(name: str, before: str, after: str) -> None:
        p = bundle / name
        text = p.read_text()
        if text.count(before) != 1:
            raise ValueError((name, "patch context count", text.count(before)))
        revised = text.replace(before, after)
        changes.extend(
            difflib.unified_diff(
                text.splitlines(True), revised.splitlines(True), fromfile=name, tofile=name
            )
        )
        p.write_text(revised)

    patch(
        "review_closeups.py",
        "    bounds, audit, hdri, power = builder(P, m, api)",
        "    import closure_repairs\n    builder = closure_repairs.wrap_builder(builder, P)\n    bounds, audit, hdri, power = builder(P, m, api)",
    )
    patch(
        "review_closeups.py",
        '        "route_closeup": route_scene,',
        '        "closure_buttons": __import__("closure_repairs").buttons,\n        "route_closeup": route_scene,',
    )
    patch(
        "review_closeups.py",
        "    b.studio(hdri, power)",
        '    __import__("closure_repairs").finish_camera(cam, P, audit)\n    b.studio(hdri, power)',
    )
    patch(
        "review_continued.py",
        '    incoming = [o for o in obs if o["incoming"]]',
        '    incoming = sorted((o for o in obs if o["incoming"]), key=lambda o: o["path"][-1][0])',
    )
    patch("review_continued.py", '"HEIGHT CLUSTERS"', '"HEIGHT ORDER"')
    patch(
        "review_billiards.py",
        "        root=b.root('Billiard ball '+item['id'])",
        "        __import__('closure_repairs').absorption_material(mat, i, motion)\n        root=b.root('Billiard ball '+item['id'])",
    )
    patch(
        "review_billiards.py",
        "mat=b.mat('Polished resin '+('red' if item['group']==0 else 'green'),item['rgb'],.17)",
        "mat=b.mat('Polished resin '+item['id'],item['rgb'],.17)",
    )
    patch(
        "render_any.py",
        '    red = b.mat("Marker red", (228, 32, 26), 0.45, emission=1.6 if style == "laser" else 0.0)',
        '    red = b.mat("Closure matte red" if P["family"] == "G-167" else "Marker red", (155, 4, 3) if P["family"] == "G-167" else (228, 32, 26), 0.85 if P["family"] == "G-167" else 0.45, emission=1.6 if style == "laser" else 0.0)',
    )
    patch(
        "render_any.py",
        '        built += K.destination(local, px(centre(o, P["frames"] - 1)),\n                               o.get("rgb", [220, 180, 140]),\n                               (o.get("animal") or f"{i + 1}").upper(), m)',
        '        if P["family"] != "O-65":\n            built += K.destination(local, px(centre(o, P["frames"] - 1)),\n                                   o.get("rgb", [220, 180, 140]),\n                                   (o.get("animal") or f"{i + 1}").upper(), m)\n    if P["family"] == "O-65":\n        built += __import__("closure_repairs").baseline(P, m, sys.modules[__name__])',
    )
    patch(
        "render_any.py",
        "    framing.update(calibration)",
        '    if P["family"] == "O-65":\n        framing.update(__import__("closure_repairs").fit_animation(cam, P, extras))\n    framing.update(calibration)',
    )
    patch(
        "render_any.py",
        "    args.out.mkdir(parents=True, exist_ok=True)",
        "    bpy.context.view_layer.update()\n    args.out.mkdir(parents=True, exist_ok=True)",
    )
    units = []
    for item in ledger["items"]:
        f, s = item["family"], item["sample"]
        if (f, s) in [("O-25", "00000"), ("G-240", "00003"), ("O-61", "00000")]:
            continue
        source = ROOT / "outputs/selected-renders-20260921/input" / f / s / "input.json"
        data = json.loads(source.read_text())
        frozen = json.loads((ROOT / item["path"] / "input.json").read_text())
        assert data["source_sha256"] == frozen["source_sha256"], (
            f,
            s,
            "reference identity changed",
        )
        if f == "G-222" and s == "00004":
            data["objects"][2]["center"][1] -= 50
            data["objects"][2]["bbox"][1] -= 50
            data["closure_layout_repair"] = {
                "object_id": data["objects"][2]["id"],
                "translation_source_pixels": [0, -50],
                "reason": "Separate unintended contact",
            }
        if f == "O-24" and s == "00002":
            import cv2

            source_video = next(
                (ROOT / "outputs/vbvr-domain-transfer").glob(
                    "abstract/*/O-24_*/00002/ground_truth.mp4"
                )
            )
            cap = cv2.VideoCapture(str(source_video))
            green = []
            while True:
                ok, frame = cap.read()
                if not ok:
                    break
                hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
                green.append(
                    int(((hsv[:, :, 0] > 35) & (hsv[:, :, 0] < 90) & (hsv[:, :, 1] > 100)).sum())
                )
            cap.release()
            onset = next(i for i, n in enumerate(green) if n > green[-1] * 0.6)
            assert onset > 0 and all(n > green[-1] * 0.6 for n in green[onset:])
            data["closure_highlight"] = {
                "start_frame_index": onset,
                "source_video_sha256": sha(source_video),
                "green_pixels": green,
            }
        if f == "G-240":
            from recover_circle import recover

            data = recover(data, ROOT / "outputs/vbvr-domain-transfer")
        dest = bundle / "input" / f / s / "input.json"
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(json.dumps(data, indent=2) + "\n")
        provenance[f"input/{f}/{s}"] = {
            "source": str(source.relative_to(ROOT)),
            "sha256": sha(source),
            "prepared_sha256": sha(dest),
        }
        units.append([f + "-S1", f, s])
    (RUN / "source-patches.diff").write_text("".join(changes))
    (RUN / "source-provenance.json").write_text(json.dumps(provenance, indent=2) + "\n")
    (RUN / "units.json").write_text(json.dumps(units, indent=2) + "\n")
    digest = package(bundle, RUN / "bundle.tar.gz")
    print(f"Prepared {len(units)} render candidates; archive {digest}; acceptance pending.")


if __name__ == "__main__":
    main()
