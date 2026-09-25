"""Create local, audited temporal revisions from native source measurements.

Original provider responses, appearance mappings, opening image instructions and
frozen generation specifications are never changed. The production controller must
be drained before staging these local reviewed-plan artifacts.
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

import requests

from .client import sha256, write_json
from .source_marker_audit import VERSION as MEASUREMENT_VERSION

VERSION = "native-source-temporal-plan-revision-v1"
SUPPORTED = {"expanding_red_answer_ring", "gradually_darkening_answer_border"}


def read(path):
    return json.loads(path.read_text())


def text_sha(value):
    return hashlib.sha256(value.encode()).hexdigest()


def timeline(measurement):
    onset = measurement["first_visible_s"]
    growth = measurement["last_growth_s"]
    duration = measurement["full_duration_s"]
    final_t = measurement["actual_last_timestamp_s"]
    fps = measurement["native_stream"]["fps"]
    common = (
        f"Source-native clock: {fps:g} frames/s, full video duration {duration:.6f}s. "
        f"The actual final frame is at {final_t:.6f}s; retain its display interval through "
        f"{duration:.6f}s. All task objects and the camera stay fixed for the whole clip. "
        "Preserve the exact initial marks and object occlusions from the source opening. "
    )
    visible = [f for f in measurement["frames"] if f["t"] >= onset]
    indexes = sorted(
        {0, len(visible) // 4, len(visible) // 2, 3 * len(visible) // 4, len(visible) - 1}
    )
    if measurement["kind"] == "expanding_red_answer_ring":
        curve = "; ".join(
            f"t={visible[i]['t']:.6f}s: radius={visible[i]['radius_px']:.2f}px" for i in indexes
        )
        detail = (
            f"The new red answer ring first produces detectable source-visible changes at "
            f"{onset:.6f}s (native frame {measurement['first_visible_frame']}). "
            f"It expands concentrically and continuously through {growth:.6f}s "
            f"(last measured radial growth, frame {measurement['last_growth_frame']}), "
            f"then retains the source ending geometry through {duration:.6f}s. "
            "Do not replace this growth with an abrupt full-sized ring. Only reveal the "
            "parts visible in the source; the target object never grows or moves. "
            f"Measured source-native ring center x,y={measurement['center_native_px']}; "
            f"final bounding box x,y,width,height={measurement['final_bbox_native_px']}. "
            f"Measured visible-ring radius guide: {curve}. "
        )
    elif measurement["kind"] == "gradually_darkening_answer_border":
        curve = "; ".join(
            f"t={visible[i]['t']:.6f}s: relative border darkening="
            f"{visible[i]['relative_border_darkening']:.3f}"
            for i in indexes
        )
        detail = (
            f"The fixed answer border first produces detectable darkening at {onset:.6f}s "
            f"(native frame {measurement['first_visible_frame']}). Its contrast gradually "
            f"and monotonically increases through {growth:.6f}s, retaining its fixed "
            "location along the target silhouette. Do not replace this gradual darkening "
            "with an abrupt black outline at a later threshold. The object does not move, "
            "inflate or change its base color. "
            f"The final border bounding box x,y,width,height is "
            f"{measurement['final_bbox_native_px']} in source-native pixels. "
            f"Measured darkening guide, where 1 is the actual final-frame contrast: {curve}. "
        )
    else:
        raise ValueError("Unsupported measured transition; do not guess a motion class")
    return (
        common
        + detail
        + (
            "These are visible-pixel measurements at recorded tolerances, not hidden renderer "
            "start times. Follow the full abstract video for the intervening native frames."
        )
    )


def revise(plan, measurement):
    if measurement.get("status") != "measured" or measurement.get("kind") not in SUPPORTED:
        raise ValueError("A vetted applicable measurement is required")
    if measurement.get("version") != MEASUREMENT_VERSION:
        raise ValueError("Measurement version is not current")
    revised = copy.deepcopy(plan)
    revised["events"] = timeline(measurement)
    revised["video_instruction"] = (
        "Generate the natural video using the provided natural opening frame and the "
        "complete abstract source as the exact geometry and timing guide. "
        f"Natural setting: {plan['scene']} "
        f"Object-by-object mapping: {plan['object_mapping']} "
        f"Opening inventory and arrangement: {plan['opening']} "
        f"Camera: {plan['camera']} "
        + revised["events"]
        + f" Exact required ending and selected target: {plan['final_state']} "
        "Keep every task object's count, silhouette, projected dimensions, center and "
        "depth ordering identical to the source throughout. Preserve the photographic "
        "materials and real background details of the natural opening frame. No hands, "
        "extra objects, camera motion, re-layout or additional answer marks."
    )
    assert all(revised[k] == v for k, v in plan.items() if k not in {"events", "video_instruction"})
    return revised


def run(root, production_url, deferred):
    assets = root / "preflight/source-plan-audit-assets"
    items = {(s["family"], s["sample"]): s for s in read(root / "manifest.json")["samples"]}
    plans = {}
    for raw in sorted((assets / "plans").glob("*/*/attempt-*/raw.txt")):
        response = read(raw.parent / "response.json")
        if response.get("status") == "completed":
            if response.get("output_sha256") != sha256(raw):
                raise ValueError(f"Copied provider output hash mismatch: {raw}")
            plans[(raw.parts[-4], raw.parts[-3])] = raw
    rows = []
    for (family, sample), raw in sorted(plans.items()):
        key = f"{family}/{sample}"
        row = {"family": family, "sample": sample, "status": "skipped"}
        rows.append(row)
        if key in deferred:
            row["reason"] = "Explicitly deferred pending root supersession marker"
            continue
        if (root / "generation-specs" / (key + ".json")).exists():
            row["reason"] = "Local source already has a frozen generation specification"
            continue
        response = requests.get(
            production_url.rstrip("/") + f"/generation-specs/{key}.json", timeout=30
        )
        if response.status_code == 200:
            row["reason"] = "Production source already has a frozen generation specification"
            continue
        if response.status_code != 404:
            response.raise_for_status()
            raise ValueError("Cannot establish whether generation inputs are frozen")
        measurement_path = (
            root / "preflight/source-marker-measurements" / family / (sample + ".json")
        )
        supplement_path = root / "inputs" / key / "recovered-geometry.json"
        if supplement_path.exists():
            supplement = read(supplement_path)
            if supplement.get("static_annotation_measurement", {}).get("status") == "measured":
                measurement_path = root / supplement["measurement_artifact"]
                if sha256(measurement_path) != supplement["measurement_sha256"]:
                    raise ValueError("Pinned measurement artifact hash mismatch")
        measurement = read(measurement_path)
        if measurement.get("status") != "measured":
            row["reason"] = measurement["reason"]
            continue
        if measurement["source_sha256"] != items[(family, sample)]["source_sha256"]:
            raise ValueError("Measurement belongs to another source")
        old = read(raw)
        updated = revise(old, measurement)
        relative = raw.relative_to(assets).parent
        dest = root / relative / "reviewed-plan.json"
        provenance = dest.with_name("reviewed-plan-provenance.json")
        if dest.exists():
            if read(dest) != updated:
                raise ValueError(
                    f"Existing reviewed plan differs: {dest}; explicit revision needed"
                )
        else:
            write_json(dest, updated)
        record = {
            "version": VERSION,
            "family": family,
            "sample": sample,
            "source_sha256": measurement["source_sha256"],
            "provider_raw_path": str(raw.relative_to(root)),
            "provider_raw_sha256": sha256(raw),
            "revised_plan_path": str(dest.relative_to(root)),
            "revised_plan_sha256": sha256(dest),
            "measurement_path": str(measurement_path.relative_to(root)),
            "measurement_sha256": sha256(measurement_path),
            "image_instruction_sha256": text_sha(old["image_instruction"]),
            "preserved_fields": [k for k in old if k not in {"events", "video_instruction"}],
            "changed_fields": ["events", "video_instruction"],
            "generation_spec_absent_http_status": 404,
            "freeze_check_utc": datetime.now(timezone.utc).isoformat(),
            "staging_requirement": "Controller drained; verify raw/source hashes and no new freeze",
        }
        if not provenance.exists():
            write_json(provenance, record)
        row.update(
            status="revised",
            plan=str(dest.relative_to(root)),
            revised_plan_sha256=sha256(dest),
            measurement_kind=measurement["kind"],
        )
    write_json(
        root / "preflight/source-plan-revision-summary.json",
        {
            "version": VERSION,
            "completed_plans_examined": len(rows),
            "revised": sum(x["status"] == "revised" for x in rows),
            "samples": rows,
        },
    )
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path("outputs/natural-omni-500x5-v1"))
    parser.add_argument("--production-url", default="http://127.0.0.1:8783")
    parser.add_argument("--defer", nargs="*", default=["G-131/00003"])
    args = parser.parse_args()
    for row in run(args.root, args.production_url, set(args.defer)):
        print(json.dumps(row), flush=True)


if __name__ == "__main__":
    main()
