"""Reproduce one visually checked, SHA-specific circle measurement.

The generic detector's abstention is retained. This source's triangle touches the
ring, so a connected-contour hole test cannot validate the ring automatically.
An explicit native-frame visual check supplies only the final circle geometry;
the same full-video static-scene and radial-growth tests must still pass.
"""

from __future__ import annotations

import argparse
from pathlib import Path

from . import source_marker_audit as audit
from .client import sha256, write_json

SOURCE_SHA256 = "0e3687e3d86fc12bbd51c24e623108ddbab00690bc1d064fd91a95f2c0a1840a"


def run(root):
    item = next(
        s
        for s in audit.read(root / "manifest.json")["samples"]
        if (s["family"], s["sample"]) == ("G-131", "00004")
    )
    source = root / "source" / item["source_prefix"] / "ground_truth.mp4"
    if item["source_sha256"] != SOURCE_SHA256 or sha256(source) != SOURCE_SHA256:
        raise ValueError("This manually checked circle applies only to the exact pinned source")
    first, last, count = audit.native_endpoints(source)
    if count != item["stream"]["frames"]:
        raise ValueError("Incomplete native decode")
    generic = audit.measure(source, item)
    base = {k: v for k, v in generic.items() if k != "reason"}
    value = audit.measure_red(
        source,
        item,
        first,
        last,
        {"bbox": [708, 708, 122, 122], "center": [768.5, 768.5]},
        base,
    )
    if value["status"] != "measured":
        raise ValueError("Full-video checks failed; visual validation cannot override them")
    value["validation"] = {
        "method": "sha-specific-manual-circle-validation-v1",
        "scope": "G-131/00004 with the exact pinned source SHA only",
        "generic_detector_status": generic["status"],
        "generic_detector_reason": generic.get("reason"),
        "visual_evidence": ("preflight/source-plan-audit-assets/G-131/00004/native-transition.jpg"),
        "observation": (
            "The red triangle touches the final red circle at two corners. This breaks "
            "the generic isolated-hole contour test. Native frames show one circle "
            "expanding concentrically while all shapes remain fixed; it is not a "
            "stroke being drawn around the circumference."
        ),
        "independent_final_pixel_fit": {
            "center": [768.4834682082887, 768.5003845911178],
            "median_radius_px": 56.665798845990665,
            "radial_90_percent_interval_px": [53.00888486446807, 60.18342574640142],
            "angular_coverage_72_bins": 1.0,
        },
        "full_native_frame_checks": "Same unchanged red/static/radial checks as generic detector",
        "counts_or_target_inferred": False,
    }
    path = root / "preflight/source-marker-manual-measurements/G-131/00004.json"
    write_json(path, value)
    target = root / "inputs/G-131/00004/recovered-geometry.json"
    prior = audit.read(target) if target.exists() else {}
    if prior.get("source_sha256", SOURCE_SHA256) != SOURCE_SHA256:
        raise ValueError("Existing supplement belongs to another source")
    write_json(
        target,
        {
            **prior,
            "source_sha256": SOURCE_SHA256,
            "static_annotation_measurement": value,
            "measurement_artifact": str(path.relative_to(root)),
            "measurement_sha256": sha256(path),
        },
    )
    return value


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path("outputs/natural-omni-500x5-v1"))
    result = run(parser.parse_args().root)
    print({k: result[k] for k in ("status", "first_visible_s", "last_growth_s")})


if __name__ == "__main__":
    main()
