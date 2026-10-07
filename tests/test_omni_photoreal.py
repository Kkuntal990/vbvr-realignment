"""Tests for the Omni photoreal pass (no network)."""

import base64
import hashlib
import math
from pathlib import Path

import numpy as np
import pytest

from think_gen.omni_photoreal import client, prepare, prompt


class TestPlanTiming:
    def test_normal_clip_gets_one_second_end_hold(self) -> None:
        start, end, timemap = prepare.plan_timing(99, 15.0)
        assert start == 0.0
        assert end == pytest.approx(1.0)
        assert len(timemap) == math.ceil((99 / 15 + 1.0) * 24 - 1e-9)

    def test_short_clip_is_padded_to_three_seconds(self) -> None:
        start, end, timemap = prepare.plan_timing(10, 10.0)
        assert start == pytest.approx(0.5)
        assert start + 1.0 + end == pytest.approx(3.0)
        assert len(timemap) == 72
        assert timemap[:12] == [0] * 12  # half a second of start hold

    def test_long_clip_gives_up_end_hold(self) -> None:
        start, end, timemap = prepare.plan_timing(95, 10.0)
        assert start == 0.0
        assert end == pytest.approx(0.5)
        assert len(timemap) / 24 <= 10.0 + 1e-9

    def test_over_ten_seconds_needs_segmenting(self) -> None:
        with pytest.raises(ValueError, match="segmenting"):
            prepare.plan_timing(110, 10.0)

    def test_over_ten_seconds_is_sped_up_when_allowed(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(prepare, "MAX_GUIDE_SPEED", 1.6)
        start, end, timemap = prepare.plan_timing(152, 10.0)  # 15.2 s, the longest bench clip
        assert (start, end) == (0.0, 0.0)
        assert len(timemap) == 10 * prepare.OUT_FPS
        assert timemap[0] == 0 and timemap[-1] >= 150
        assert timemap == sorted(timemap)
        with pytest.raises(ValueError, match="segmenting"):
            prepare.plan_timing(170, 10.0)

    @pytest.mark.parametrize("frames,fps", [(50, 10.0), (99, 15.0), (228, 30.0), (11, 12.0)])
    def test_timemap_is_monotone_and_spans_the_clip(self, frames: int, fps: float) -> None:
        _, _, timemap = prepare.plan_timing(frames, fps)
        assert timemap[0] == 0 and timemap[-1] == frames - 1
        assert all(b >= a for a, b in zip(timemap, timemap[1:]))
        if fps <= 24:  # upsampling never skips a native frame
            assert set(timemap) == set(range(frames))


class TestGuide:
    def test_band_mask_feathers_only_at_the_seams(self) -> None:
        alpha = prepare.band_mask()[..., 0]
        x, _, w, _ = prepare.content_box()
        assert alpha.shape == (prepare.OUT_H, prepare.OUT_W)
        assert alpha[:, :x].max() == 0 and alpha[:, x + w :].max() == 0
        assert alpha[:, x + w // 2].min() == 1
        assert 0 < alpha[0, x + prepare.FEATHER_PX // 2] < 1

    def test_build_guide_writes_a_16_9_24fps_video(self, tmp_path: Path) -> None:
        frames = []
        for i in range(20):
            frame = np.full((256, 256, 3), 40, np.uint8)
            frame[100:150, 10 * i : 10 * i + 40] = (0, 0, 255)
            frames.append(frame)
        source = tmp_path / "source.mp4"
        prepare.write_video(frames, source, fps=10)
        spec = prepare.build_guide(source, 10.0, tmp_path / "guide")
        decoded = prepare.read_frames(tmp_path / "guide" / "guide.mp4")
        assert decoded[0].shape == (720, 1280, 3)
        assert len(decoded) == len(spec.timemap) == 72  # 2 s clip + 1 s hold
        assert spec.band == "mirror"
        assert (tmp_path / "guide" / "guide.json").exists()


class TestPrompt:
    def test_template_with_a_clean_scene_passes_lint(self) -> None:
        text = prompt.build_prompt("Ivory dominoes stand in a row on a wooden game table")
        assert prompt.lint(text) == []
        assert text.count("table.") == 1

    @pytest.mark.parametrize(
        "scene,problem",
        [
            ("A ball of radius 56.66px on felt", "contains digits"),
            ("Animate the ball on the felt", "task word: 'animate'"),
            ("A close-up of a pool table", "camera word: 'close-up'"),
            ("A highly detailed workshop", "meta word: 'highly detailed'"),
        ],
    )
    def test_lint_catches_each_rule(self, scene: str, problem: str) -> None:
        assert problem in prompt.lint(prompt.build_prompt(scene))

    def test_role_names_are_not_digits(self) -> None:
        assert prompt.lint("Use Video1 and Image1 as given.") == []

    def test_heuristic_scene_skips_task_sentences(self) -> None:
        caption = "Push the first once. Ivory dominoes stand on a table."
        assert prompt.heuristic_scene(caption, "") == "Ivory dominoes stand on a table."


class TestClient:
    def test_sanitize_replaces_media_with_hashes(self) -> None:
        raw = b"not really a video"
        body = {"input": [{"type": "user_input", "content": [
            {"type": "video", "data": base64.b64encode(raw).decode()},
            {"type": "text", "text": "hi"},
        ]}]}  # fmt: skip
        clean = client.sanitize(body)
        part = clean["input"][0]["content"][0]
        assert "data" not in part
        assert part["sha256"] == hashlib.sha256(raw).hexdigest() and part["bytes"] == len(raw)
        assert clean["input"][0]["content"][1]["text"] == "hi"

    def test_video_request_declares_the_source_and_omits_aspect(self, tmp_path: Path) -> None:
        guide = tmp_path / "guide.mp4"
        guide.write_bytes(b"x")
        body = client.video_edit_request(guide, "Film Video1 for real.")
        parts = body["input"][0]["content"]
        assert parts[-1]["text"].startswith("[# Sources <VIDEO_0>@Video1]")
        assert body["generation_config"]["video_config"]["task"] == "edit"
        assert "aspect_ratio" not in body["response_format"]
        assert body["background"] is False

    def test_output_parts_ignore_echoed_inputs(self) -> None:
        response = {"steps": [
            {"type": "user_input", "content": [{"type": "video", "data": "aW4="}]},
            {"type": "model_output", "content": [{"type": "video", "data": "b3V0"}]},
        ]}  # fmt: skip
        parts = client.output_parts(response, "video")
        assert [p["data"] for p in parts] == ["b3V0"]

    def test_key_repr_never_shows_the_secret(self) -> None:
        assert "SECRET" not in repr(client.Key("key-01", "SECRET"))


class TestTrim:
    @staticmethod
    def clip(n: int, moving: range) -> list[np.ndarray]:
        frames, x = [], 20
        for i in range(n):
            if i in moving:
                x += 8
            frame = np.full((256, 256, 3), 60, np.uint8)
            frame[100:140, x : x + 30] = (0, 0, 255)
            frames.append(frame)
        return frames

    def test_native_motion_window_finds_the_moving_frames(self) -> None:
        assert prepare.native_motion_window(self.clip(40, range(10, 20))) == (10, 19)
        assert prepare.native_motion_window(self.clip(10, range(0))) is None

    def test_trimmed_guide_drops_the_still_tail(self, tmp_path: Path) -> None:
        source = tmp_path / "source.mp4"
        prepare.write_video(self.clip(60, range(10, 20)), source, fps=10)
        full = prepare.build_guide(source, 10.0, tmp_path / "full")
        trim = prepare.build_guide(source, 10.0, tmp_path / "trim", trim=True)
        assert (trim.native_start, trim.native_end) == (5, 21)  # 0.5 s head, round(2.5) = 2 tail
        assert trim.timemap[0] == 5 and max(trim.timemap) == 21
        assert trim.duration < full.duration
        assert trim.duration >= prepare.MIN_S

    def test_still_clause_is_optional_and_clean(self) -> None:
        text = prompt.build_prompt("Dominoes on a table", still=True)
        assert prompt.STILL_CLAUSE.strip() in text
        assert prompt.lint(text) == []


class TestTransferPrompt:
    DESIGN = {
        "setting": "A sunlit family game room with a rug, a bookshelf and a window",
        "objects": [
            {"rendered_as": "white blocks", "count_in_words": "eight", "role": "moves",
             "real_object": "ivory dominoes"},
            {"rendered_as": "flat white card", "count_in_words": "one", "role": "marker",
             "real_object": "paper score pad"},
            {"rendered_as": "wood slab", "count_in_words": "one", "role": "surface",
             "real_object": "oak game table"},
            {"rendered_as": "grey void", "count_in_words": "one", "role": "scenery",
             "real_object": "room"},
        ],
    }  # fmt: skip

    def test_transfer_points_each_moving_object_at_its_cutout(self) -> None:
        text = prompt.transfer_prompt(self.DESIGN, "transfer")
        assert "the white blocks with the ivory dominoes shown in Image2" in text
        assert "place shown in Image1" in text
        assert "exactly eight ivory dominoes" in text
        assert "grey void" not in text  # scenery is left to the place
        assert prompt.lint(text) == []

    def test_text_and_firstframe_modes(self) -> None:
        text = prompt.transfer_prompt(self.DESIGN, "text")
        assert "Image" not in text.replace("Video1", "") and "game room" in text
        first = prompt.transfer_prompt(self.DESIGN, "firstframe")
        assert first.startswith("Use Image1 as the starting frame") and "Replace" not in first
        assert prompt.lint(text) == [] and prompt.lint(first) == []

    def test_first_frame_request_declares_both_sources(self, tmp_path: Path) -> None:
        guide, image = tmp_path / "g.mp4", tmp_path / "f.png"
        guide.write_bytes(b"x")
        image.write_bytes(b"y")
        body = client.video_edit_request(guide, "p", first_frame=image)
        assert body["input"][0]["content"][-1]["text"].startswith(
            "[# Sources <VIDEO_0>@Video1 <FIRST_FRAME>@Image1]"
        )


def test_objects_absent_at_frame_zero_are_never_drawn_or_counted() -> None:
    from think_gen.omni_photoreal import design

    objects = [
        {"rendered_as": "figure", "count_in_words": "one", "role": "moves", "real_object": "hiker"},
        {"rendered_as": "yellow dots", "count_in_words": "zero", "role": "changes",
         "real_object": "piles of corn kernels"},
    ]  # fmt: skip
    assert "corn" not in design.swaps_text(objects)
    text = prompt.transfer_prompt({"setting": "A farm field", "objects": objects}, "transfer")
    assert "exactly one hiker." in text and "zero" not in text
    assert "yellow dots with the piles of corn kernels shown in Image3" in text


def test_additive_agent_keeps_objects_and_adds_its_clause() -> None:
    from think_gen.omni_photoreal import design

    plan = {
        "setting": "A craft table",
        "objects": [
            {"rendered_as": "red sphere", "count_in_words": "one", "role": "moves",
             "real_object": "red rubber ball"},
            {"rendered_as": "red star", "count_in_words": "one", "role": "marker",
             "real_object": "red star sticker"},
        ],
    }  # fmt: skip
    staged = design.with_agent(plan, "slide-hands")
    assert staged["objects"] == plan["objects"] and "extra" not in plan
    text = prompt.transfer_prompt(staged, "text")
    assert "exactly one red rubber ball and one red star sticker." in text  # markers counted
    assert "hands reach in" in text
    with pytest.raises(ValueError):
        design.with_agent(plan, "hands")  # no machine to replace


def test_composite_prompt_counts_and_agent_clause() -> None:
    from think_gen.omni_photoreal import design

    plan = {
        "setting": "A craft table",
        "objects": [
            {"rendered_as": "red sphere", "count_in_words": "one", "role": "moves",
             "real_object": "red rubber ball"},
            {"rendered_as": "red star", "count_in_words": "one", "role": "marker",
             "real_object": "red star sticker"},
        ],
    }  # fmt: skip
    text = prompt.transfer_prompt(design.with_agent(plan, "slide-hands"), "composite")
    assert "exactly one red rubber ball and one red star sticker." in text
    assert "Replace" not in text and "hands reach in" in text and not prompt.lint(text)


def test_i2v_prompt_pairs_items_with_their_marker_colour(tmp_path: Path) -> None:
    plan = {
        "viewpoint": "straight down from above",
        "setting": "A craft table",
        "objects": [
            {"rendered_as": "red sphere", "count_in_words": "one", "role": "moves",
             "real_object": "red rubber ball"},
            {"rendered_as": "green block", "count_in_words": "one", "role": "moves",
             "real_object": "green sketchbook"},
            {"rendered_as": "stars", "count_in_words": "one", "role": "marker",
             "real_object": "red star sticker"},
            {"rendered_as": "stars", "count_in_words": "one", "role": "marker",
             "real_object": "green star sticker"},
        ],
    }  # fmt: skip
    text = prompt.transfer_prompt(plan, "i2vend")
    assert "red rubber ball slides in a straight line" in text
    assert "stops centred on the green star sticker" in text
    assert text.endswith("the video ends exactly on it.") and not prompt.lint(text)
    first, last = tmp_path / "f.png", tmp_path / "l.png"
    first.write_bytes(b"a")
    last.write_bytes(b"b")
    body = client.video_generate_request(first, text, last=last, duration_s=4)
    assert body["input"][0]["content"][-1]["text"].startswith(
        "[# Sources <FIRST_FRAME>@Image1 <LAST_FRAME>@Image2]"
    )
    assert body["response_format"]["duration"] == "4s"
    assert body["generation_config"]["video_config"]["task"] == "image_to_video"


def test_detailed_arm_prompts_and_correction_turn() -> None:
    from think_gen.omni_photoreal import detailed

    detail = {
        "scene": "A wooden table seen from above.",
        "motion": "[0.1-2.9s] the orange ball slides to the orange star.",
        "objects": [
            {"name": "orange ball", "abstract_as": "orange circle", "blender_as": "peach sphere",
             "moves": True, "start": "lower right", "end": "on the orange star"},
        ],
    }  # fmt: skip
    gen = detailed.arm_prompt(detail, "gen+refvbvr")
    assert gen.endswith("Do not use Video1 as a source for editing.") and "[0.1-2.9s]" in gen
    edit = detailed.arm_prompt(detail, "edit-vbvr")
    assert "the orange circle is an orange ball" in edit and "peach" not in edit
    assert "computer rendering" not in edit  # trips Omni's input filter with a long scene
    body = client.continue_request("abc", "Move the ball left. Keep everything else the same.")
    assert body["previous_interaction_id"] == "abc" and "video_config" not in str(body)


def test_detailed_short_edit_prompts() -> None:
    from think_gen.omni_photoreal import detailed

    detail = {
        "scene": "A long scene paragraph that the short prompts must not repeat.",
        "motion": "[0.1-2.9s] the orange ball slides to the orange star.",
        "objects": [
            {"name": "orange ball", "abstract_as": "orange circle", "blender_as": "peach sphere",
             "moves": True, "start": "lower right", "end": "centred on the orange star",
             "path": "straight up and left", "timing": "0.1s to 2.9s"},
            {"name": "orange star", "abstract_as": "orange star", "blender_as": "orange star",
             "moves": False, "start": "upper left", "end": "upper left"},
        ],
    }  # fmt: skip
    short = detailed.short_prompt(detail, "edit-blender+short")
    assert "long scene paragraph" not in short and "Image1" not in short
    assert "stops centred on the orange star from 0.1s to 2.9s" in short
    assert short.endswith("No dialogue. No music. Keep everything else the same.")
    assert "Exactly one orange ball and one orange star; none of them appears twice" in short
    assert "re-texture of the existing shot" in short
    img = detailed.short_prompt(detail, "edit-blender+img")
    assert "scene in Image1" in img and "Image2" not in img
    objs = detailed.short_prompt(detail, "edit-vbvr+objs", 1)
    assert "the orange circle is an orange ball" in objs and "Image2 is the orange ball" in objs
    assert "literal initial frames" in objs and len(objs.split()) < 200


def test_real_object_rule_and_planned_prompt_checks() -> None:
    from think_gen.omni_photoreal import design, planned

    objects = [
        {"role": "moves", "real_object": "orange triangular block", "real_look": ""},
        {"role": "marker", "real_object": "printed spot", "real_look": "flat printed stars"},
        {"role": "moves", "real_object": "gift box", "real_look": "a cube-shaped wrapped box"},
        {"role": "moves", "real_object": "two red Lego bricks", "real_look": "shiny plastic"},
        {"role": "surface", "real_object": "square wooden table", "real_look": ""},
    ]
    bad = design.abstract_names({"objects": objects})
    assert bad == ["orange triangular block ()", "printed spot (flat printed stars)"]
    marker = {"role": "marker", "rendered_as": "pink star", "count_in_words": "one"}
    marker.update(where="upper left", real_object="pink coaster")
    marker["real_look"] = "a round cork coaster dyed pink"
    text = design.swaps_text([marker])
    assert text == (
        "the pink star (upper left) with one pink coaster (a round cork coaster dyed pink)"
    )
    assert planned.prompt_leaks("As in the diagram, the ball rolls.") == ["diagram"]
    assert planned.prompt_leaks("Every object keeps its size, shape and colour.") == []
    mover = {"role": "moves", "rendered_as": "red circle", "count_in_words": "one"}
    scenery = {"role": "scenery", "rendered_as": "grey box", "count_in_words": "one"}
    plan = {"objects": [dict(mover, real_object="apple"), dict(scenery, real_object="book")]}
    assert planned.mapping_text(plan) == "the red circle -> one apple"


def test_end_state_is_inserted_before_the_negatives() -> None:
    from think_gen.omni_photoreal import planned

    tail = "No scene cuts. Use this image as the starting frame."
    out = planned.with_end_state(f"[0-2s] A hand slides it. {tail}", "At the end, it rests.")
    assert out == f"[0-2s] A hand slides it. At the end, it rests. {tail}"
    assert planned.ARMS[0] == "detail:gen-plan" and len(set(planned.ARMS)) == 4
