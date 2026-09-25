from __future__ import annotations

import importlib.util
import json
from pathlib import Path

from PIL import Image

SCRIPT = (
    Path(__file__).parents[1]
    / "scripts"
    / "natural_frontier"
    / "prepare_vace_control_smoke.py"
)
SPEC = importlib.util.spec_from_file_location("prepare_vace_control_smoke", SCRIPT)
assert SPEC and SPEC.loader
prepare = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(prepare)


def test_prepare_replaces_only_reference_and_keeps_control(tmp_path: Path) -> None:
    family = "O-18"
    variant = "optical_gel"
    source = tmp_path / "baseline" / family / "00" / "variants" / variant
    source.mkdir(parents=True)
    for name in prepare.COPY_AS_IS:
        (source / name).write_bytes(("source-" + name).encode())
    Image.new("RGB", (16, 16), "red").save(source / "reference.png")
    (source / "smoke_spec.json").write_text(
        json.dumps({"family": family, "variant_id": variant, "prompt": "physical motion"})
    )
    anchor = tmp_path / "new.png"
    Image.new("RGB", (16, 16), "blue").save(anchor)

    item = prepare.prepare_item(tmp_path / "baseline", tmp_path / "out", family, variant, anchor)
    destination = tmp_path / "out" / family / "00" / "variants" / variant

    assert (destination / "control_padded.mp4").read_bytes() == b"source-control_padded.mp4"
    assert (destination / "reference.png").read_bytes() == anchor.read_bytes()
    assert (destination / "previous_reference.png").read_bytes() == (
        source / "reference.png"
    ).read_bytes()
    assert item["conditioning_contract"]["motion_control"].startswith("control_padded.mp4")
