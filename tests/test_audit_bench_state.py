"""Tests for the VBVR-Bench latent-state audit, on synthetic fixtures."""

from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

import cv2
import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts" / "natural_alt"))

from audit_bench_state import (  # noqa: E402
    ROUTE_LOCAL,
    ROUTE_NONE,
    ROUTE_PIXEL,
    ROUTE_PROMPT,
    ROUTE_REGEN,
    SCHEMA,
    PixelState,
    PromptState,
    ReviewFamilyState,
    TrainFamilyState,
    analyse_frame_colours,
    analyse_pixel_state,
    analyse_prompt_slots,
    audit_bench_state,
    decide_route,
    load_train_prompts,
    main,
    scan_review_state,
    split_task_dir,
    summarise_bench_csv,
    summarise_bench_index,
)

IN_DOMAIN = "In-Domain_50"
FAM_DIR = "G-18_grid_shortest_path_data-generator"
FAM2_DIR = "O-15_ball_bounces_given_time_data-generator"


def _blob_frame(
    blobs: list[tuple[tuple[int, int, int], tuple[int, int]]], size: int = 96
) -> np.ndarray:
    """Return a white frame with 16x16 saturated squares at the given BGR/positions."""
    img = np.full((size, size, 3), 255, np.uint8)
    for bgr, (x, y) in blobs:
        img[y : y + 16, x : x + 16] = bgr
    return img


def _write_item(item: Path, prompt: str, blobs_first: list, blobs_final: list) -> None:
    """Create one bench item directory with the four published files."""
    item.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(item / "first_frame.png"), _blob_frame(blobs_first))
    cv2.imwrite(str(item / "final_frame.png"), _blob_frame(blobs_final))
    (item / "ground_truth.mp4").write_bytes(b"fake-mp4-" + item.name.encode() + prompt.encode()[:8])
    (item / "prompt.txt").write_text(prompt, encoding="utf-8")


BLUE = (255, 0, 0)
GREEN = (0, 200, 0)
RED = (0, 0, 255)


@pytest.fixture()
def bench_root(tmp_path: Path) -> Path:
    """A two-family fake bench tree: one varying-prompt family, one constant-prompt family."""
    root = tmp_path / "vbvr-bench"
    for idx in range(3):
        _write_item(
            root / IN_DOMAIN / FAM_DIR / f"0000{idx}",
            f"A 10x10 grid, green start at ({idx}, {idx}), red end square.",
            [(BLUE, (10, 10)), (GREEN, (40, 40))],
            [(BLUE, (10, 10)), (GREEN, (60, 60))],
        )
    for idx in range(2):
        _write_item(
            root / IN_DOMAIN / FAM2_DIR / f"0000{idx}",
            "A ball bounces around the box. Show where it ends up.",
            [(RED, (20, 20)), (BLUE, (60, 10))],
            [(RED, (50, 50)), (BLUE, (60, 10))],
        )
    index = [
        {
            "id": 0,
            "first_image": "data:image/png;base64,AAAA",
            "prompt": "A 10x10 grid",
            "first_frame_path": f"{IN_DOMAIN}/{FAM_DIR}/00000/first_frame.png",
            "final_frame_path": f"{IN_DOMAIN}/{FAM_DIR}/00000/final_frame.png",
            "prompt_path": f"{IN_DOMAIN}/{FAM_DIR}/00000/prompt.txt",
            "ground_truth_video_path": f"{IN_DOMAIN}/{FAM_DIR}/00000/ground_truth.mp4",
        }
    ]
    (root / "VBVR-Bench.json").write_text(json.dumps(index), encoding="utf-8")
    with (root / "bench_metadata.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["video", "prompt"])
        w.writerow([f"{IN_DOMAIN}/{FAM_DIR}/00000/ground_truth.mp4", "A 10x10 grid.\nSecond line."])
    return root


@pytest.fixture()
def train_root(tmp_path: Path, bench_root: Path) -> Path:
    """A fake training corpus: G-18 has no state, O-15 carries metadata.json per clip."""
    root = tmp_path / "vbvr"
    plain = root / FAM_DIR / "grid_shortest_path_task"
    for idx in range(4):
        clip = plain / f"grid_shortest_path_0000000{idx}"
        clip.mkdir(parents=True)
        (clip / "ground_truth.mp4").write_bytes(b"train-only-" + str(idx).encode())
    # One O-15 training clip is byte-identical to bench item 00000, and carries state.
    stateful = root / FAM2_DIR / "ball_bounces_given_time_task"
    bench_clip = (bench_root / IN_DOMAIN / FAM2_DIR / "00000" / "ground_truth.mp4").read_bytes()
    for idx in range(3):
        clip = stateful / f"ball_bounces_given_time_0000000{idx}"
        clip.mkdir(parents=True)
        (clip / "ground_truth.mp4").write_bytes(
            bench_clip if idx == 0 else b"other-" + str(idx).encode()
        )
        (clip / "metadata.json").write_text(
            json.dumps(
                {
                    "task_id": f"ball_bounces_given_time_0000000{idx}",
                    "generator": "ball_bounces_given_time",
                    "parameters": {"num_bounces": 6, "objects": [{"symbol": "ball"}]},
                    "param_hash": "0d87a5a9b47ec6c1",
                    "generation": {
                        "seed": 42,
                        "git": {"repo": "https://example.invalid/O-15", "commit": "abc"},
                    },
                }
            ),
            encoding="utf-8",
        )
    csv_dir = root / "Wan2.2-TI2V-5B"
    csv_dir.mkdir(parents=True)
    with (csv_dir / "metadata.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["video", "prompt"])
        for idx in range(4):
            w.writerow(
                [
                    f"{FAM_DIR}/grid_shortest_path_task/grid_shortest_path_0000000{idx}/ground_truth.mp4",
                    f"A 10x10 grid, green start at ({idx}, {idx}), red end square.",
                ]
            )
        # An embedded newline: parsing with `cut` would split this row in two.
        w.writerow(
            [
                f"{FAM2_DIR}/ball_bounces_given_time_task/ball_bounces_given_time_00000000/ground_truth.mp4",
                "A ball bounces around the box.\nShow where it ends up.",
            ]
        )
    return root


@pytest.fixture()
def review_root(tmp_path: Path) -> Path:
    """A fake regenerated-state tree using the real (moved) layout."""
    root = tmp_path / "theme-smoke"
    p = root / "v6-video" / "O-18" / "00" / "variants" / "acrylic_block" / "metadata.json"
    p.parent.mkdir(parents=True)
    p.write_text(
        json.dumps(
            {
                "generator": "glass_refraction",
                "parameters": {"n_air": 1.0, "n_glass": 1.5, "theta_incident_degrees": 30},
                "param_hash": "deadbeef",
                "generation": {"seed": 7, "git": {"repo": "https://example.invalid/O-18"}},
            }
        ),
        encoding="utf-8",
    )
    return root


class TestColourClusters:
    def test_counts_known_blobs(self) -> None:
        img = _blob_frame([(BLUE, (10, 10)), (GREEN, (40, 40)), (RED, (70, 70))])
        res = analyse_frame_colours(img)
        assert res.n_clusters == 3
        assert len(res.hue_bins) == 3
        areas = sorted(c["area_px"] for c in res.clusters)
        assert areas == [256, 256, 256]

    def test_two_blobs_same_colour_are_separate_clusters(self) -> None:
        res = analyse_frame_colours(_blob_frame([(BLUE, (5, 5)), (BLUE, (60, 60))]))
        assert res.n_clusters == 2
        assert len(res.hue_bins) == 1

    def test_centroid_matches_blob_position(self) -> None:
        res = analyse_frame_colours(_blob_frame([(GREEN, (32, 48))]))
        cx, cy = res.clusters[0]["centroid"]
        assert cx == pytest.approx(39.5, abs=1.0)
        assert cy == pytest.approx(55.5, abs=1.0)

    def test_unsaturated_frame_has_no_clusters(self) -> None:
        img = np.full((64, 64, 3), 240, np.uint8)
        res = analyse_frame_colours(img)
        assert res.n_clusters == 0
        assert res.saturated_frac == 0.0

    def test_empty_image_reports_error(self) -> None:
        res = analyse_frame_colours(np.zeros((0, 0, 3), np.uint8))
        assert res.error == "empty image"

    def test_to_dict_is_json_serialisable(self) -> None:
        res = analyse_frame_colours(_blob_frame([(RED, (10, 10))]))
        json.dumps(res.to_dict())


class TestPixelBlockers:
    def test_greyscale_family_is_no_saturated_colour(self, tmp_path: Path) -> None:
        item = tmp_path / "00000"
        _write_item(item, "p", [], [])
        st = analyse_pixel_state([item])
        assert st.blocker == "no_saturated_colour"
        assert st.first_frame_separable is False

    def test_palette_change_keeps_first_frame_separable(self, tmp_path: Path) -> None:
        item = tmp_path / "00000"
        # Colour-addition style: the answer IS a hue change, so the Jaccard falls to 0 while
        # the first frame is perfectly separable.
        _write_item(
            item, "p", [(BLUE, (10, 10)), (GREEN, (50, 50))], [(RED, (10, 10)), (RED, (50, 50))]
        )
        st = analyse_pixel_state([item])
        assert st.first_frame_separable is True
        assert st.separable is False
        assert st.blocker == "palette_changes"

    def test_stable_palette_has_no_blocker(self, tmp_path: Path) -> None:
        item = tmp_path / "00000"
        _write_item(
            item, "p", [(BLUE, (10, 10)), (GREEN, (50, 50))], [(BLUE, (20, 20)), (GREEN, (60, 60))]
        )
        st = analyse_pixel_state([item])
        assert st.separable is True
        assert st.blocker is None

    def test_none_verdict_names_the_blocker(self, tmp_path: Path) -> None:
        t = TrainFamilyState(present=False)
        r = ReviewFamilyState(present=False)
        pr = PromptState(0, 0, 0, 0, 0.0, 0)
        px = PixelState(1, blocker="no_saturated_colour")
        route, evidence = decide_route({}, t, r, pr, px)
        assert route == ROUTE_NONE
        assert "no_saturated_colour" in evidence[0]


class TestPromptSlots:
    def test_detects_varying_coordinate_slots(self) -> None:
        prompts = [f"Move the agent from ( {i} , {i} ) to the red square." for i in range(4)]
        st = analyse_prompt_slots(prompts, prompts)
        assert st.n_slots >= 1
        assert st.carries_instance_params
        assert st.dominant_template_frac == 1.0

    def test_constant_prompt_has_no_slots(self) -> None:
        prompts = ["A ball bounces around the box."] * 5
        st = analyse_prompt_slots(prompts, prompts)
        assert st.n_slots == 0
        assert not st.carries_instance_params
        assert st.n_train_distinct == 1

    def test_colour_slot_is_classified_as_colour(self) -> None:
        prompts = [f"Fill the {c} square." for c in ("red", "green", "blue", "purple")]
        st = analyse_prompt_slots(prompts, prompts)
        assert [s["kind"] for s in st.slots] == ["colour"]
        assert st.has_colour_words

    def test_falls_back_to_bench_prompts_when_train_is_empty(self) -> None:
        bench = [f"Grid size {n}." for n in (3, 4, 5)]
        st = analyse_prompt_slots(bench, [])
        assert st.n_train_prompts == 0
        assert st.n_slots == 1
        assert st.slots[0]["kind"] == "numeric"


class TestBenchIndexAndCsv:
    def test_index_keys_and_flags(self, bench_root: Path) -> None:
        rep = summarise_bench_index(bench_root / "VBVR-Bench.json")
        assert rep["present"] and rep["n_records"] == 1
        assert "prompt" in rep["keys"] and "first_image" in rep["keys"]
        assert rep["carries_seed"] is False
        assert rep["carries_param_hash"] is False
        first_image = next(r for r in rep["key_report"] if r["key"] == "first_image")
        assert first_image["is_data_uri"]

    def test_carries_parameters_is_derived_not_hardcoded(self, tmp_path: Path) -> None:
        p = tmp_path / "idx.json"
        p.write_text(json.dumps([{"id": 0, "parameters": {"n": 1}, "seed": 42}]), encoding="utf-8")
        rep = summarise_bench_index(p)
        assert rep["carries_parameters"] is True
        assert rep["carries_seed"] is True

    def test_missing_index_is_reported_not_raised(self, tmp_path: Path) -> None:
        rep = summarise_bench_index(tmp_path / "nope.json")
        assert rep["present"] is False

    def test_csv_reader_keeps_embedded_newline_in_one_row(self, bench_root: Path) -> None:
        rep = summarise_bench_csv(bench_root / "bench_metadata.csv")
        assert rep["n_rows"] == 1
        assert rep["fieldnames"] == ["video", "prompt"]
        assert rep["rows_with_embedded_newline"] == 1
        assert rep["carries_seed"] is False


class TestTrainCorpus:
    def test_prompts_group_by_family_across_newlines(self, train_root: Path) -> None:
        groups = load_train_prompts(train_root)
        assert set(groups) == {"G-18", "O-15"}
        assert len(groups["G-18"]) == 4
        assert "\n" in groups["O-15"][0]

    def test_missing_csv_returns_empty(self, tmp_path: Path) -> None:
        assert load_train_prompts(tmp_path) == {}


class TestReviewScan:
    def test_finds_family_at_any_depth(self, review_root: Path) -> None:
        state = scan_review_state([review_root])
        assert set(state) == {"O-18"}
        entry = state["O-18"]
        assert entry.n_metadata_files == 1
        assert entry.parameter_keys == ["n_air", "n_glass", "theta_incident_degrees"]
        assert entry.has_seed and entry.has_param_hash

    def test_missing_root_is_skipped(self, tmp_path: Path) -> None:
        assert scan_review_state([tmp_path / "absent"]) == {}


class TestDecideRoute:
    def _empty(self) -> tuple[TrainFamilyState, ReviewFamilyState, PromptState, PixelState]:
        return (
            TrainFamilyState(present=False),
            ReviewFamilyState(present=False),
            PromptState(0, 0, 0, 0, 0.0, 0),
            PixelState(0),
        )

    def test_none_when_nothing_clears(self) -> None:
        t, r, p, x = self._empty()
        route, evidence = decide_route({}, t, r, p, x)
        assert route == ROUTE_NONE
        assert evidence

    def test_local_beats_regenerable(self) -> None:
        t, r, p, x = self._empty()
        t = TrainFamilyState(
            present=True, n_clips_scanned=10, n_with_metadata=10, bench_clip_matches=3
        )
        route, _ = decide_route({}, t, r, p, x)
        assert route == ROUTE_LOCAL

    def test_regenerable_beats_prompt(self) -> None:
        t, r, p, x = self._empty()
        r = ReviewFamilyState(present=True, parameter_keys=["n_air"])
        p = PromptState(
            1, 1, 1, 1, 1.0, 1, slots=[{"kind": "numeric"}], carries_instance_params=True
        )
        route, _ = decide_route({}, t, r, p, x)
        assert route == ROUTE_REGEN

    def test_prompt_beats_pixel(self) -> None:
        t, r, p, x = self._empty()
        p = PromptState(
            1, 1, 1, 1, 1.0, 1, slots=[{"kind": "colour"}], carries_instance_params=True
        )
        x = PixelState(2, separable=True)
        route, _ = decide_route({}, t, r, p, x)
        assert route == ROUTE_PROMPT

    def test_pixel_is_last_resort(self) -> None:
        t, r, p, x = self._empty()
        x = PixelState(2, median_clusters_first=3, separable=True)
        route, _ = decide_route({}, t, r, p, x)
        assert route == ROUTE_PIXEL

    def test_state_file_in_item_dir_is_local(self) -> None:
        t, r, p, x = self._empty()
        route, evidence = decide_route({"metadata.json": 5}, t, r, p, x)
        assert route == ROUTE_LOCAL
        assert "metadata.json" in evidence[0]


class TestAuditEndToEnd:
    def test_report_shape_and_verdicts(
        self, bench_root: Path, train_root: Path, review_root: Path
    ) -> None:
        rep = audit_bench_state(bench_root, train_root, [review_root], sample_items=2)
        assert rep["schema"] == SCHEMA
        corpus = rep["corpus"]
        assert corpus["bench"]["n_families"] == 2
        assert corpus["bench"]["n_items"] == 5
        assert corpus["bench"]["n_items_with_state_file"] == 0
        assert corpus["bench_index"]["carries_param_hash"] is False
        assert corpus["train"]["families_with_metadata"] == ["O-15"]
        assert corpus["train"]["train_state_exceeds_bench"] is True
        fams = {f["family_id"]: f for f in rep["families"]}
        # O-15's bench clip is byte-identical to a stateful training clip -> local_metadata.
        assert fams["O-15"]["state_route"] == ROUTE_LOCAL
        assert fams["O-15"]["train"]["bench_clip_matches"] == 1
        # G-18 has no state anywhere but a coordinate-carrying prompt.
        assert fams["G-18"]["state_route"] == ROUTE_PROMPT
        assert fams["G-18"]["prompt"]["carries_instance_params"] is True
        assert sum(corpus["items_by_route"].values()) == 5
        assert (
            corpus["pixel"]["n_families_first_frame_separable"]
            >= corpus["pixel"]["n_families_strict_separable"]
        )
        json.dumps(rep)

    def test_generator_name_is_parsed_from_task_dir(self) -> None:
        assert split_task_dir(FAM_DIR) == ("G-18", "grid_shortest_path")
        assert split_task_dir("weird_dir") == ("weird_dir", "weird_dir")

    def test_pixel_route_when_prompt_is_constant_and_no_state(
        self, bench_root: Path, review_root: Path
    ) -> None:
        rep = audit_bench_state(bench_root, None, [review_root], sample_items=2, hash_match=False)
        fams = {f["family_id"]: f for f in rep["families"]}
        assert fams["O-15"]["state_route"] == ROUTE_PIXEL
        assert fams["O-15"]["pixel"]["separable"] is True

    def test_hash_match_can_be_disabled(self, bench_root: Path, train_root: Path) -> None:
        rep = audit_bench_state(bench_root, train_root, [], sample_items=1, hash_match=False)
        fams = {f["family_id"]: f for f in rep["families"]}
        assert fams["O-15"]["train"]["bench_clip_match_checked"] is False
        assert fams["O-15"]["state_route"] == ROUTE_REGEN

    def test_cli_writes_report(self, bench_root: Path, train_root: Path, tmp_path: Path) -> None:
        out = tmp_path / "report.json"
        rc = main(
            [
                "--bench-root",
                str(bench_root),
                "--train-root",
                str(train_root),
                "--review-root",
                str(tmp_path / "absent"),
                "--sample-items",
                "1",
                "--out",
                str(out),
            ]
        )
        assert rc == 0
        data = json.loads(out.read_text())
        assert data["schema"] == SCHEMA
        assert data["params"]["sample_items"] == 1

    def test_cli_returns_2_on_missing_bench_root(self, tmp_path: Path) -> None:
        assert (
            main(["--bench-root", str(tmp_path / "absent"), "--out", str(tmp_path / "o.json")]) == 2
        )
