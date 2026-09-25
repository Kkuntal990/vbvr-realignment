from __future__ import annotations

import importlib.util
from pathlib import Path

SCRIPT = Path(__file__).parents[1] / "scripts" / "natural_alt" / "ff_edit_frontier.py"
SPEC = importlib.util.spec_from_file_location("ff_edit_frontier", SCRIPT)
assert SPEC and SPEC.loader
frontier = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(frontier)


def test_o18_prompt_preserves_refraction_geometry_and_annotation() -> None:
    prompt = frontier.build_prompt("O-18")

    assert "same endpoints and angle" in prompt
    assert "theta-equals-55-degrees annotation" in prompt
    assert "Do not move, resize, add, remove, merge or rotate anything" in prompt


def test_o32_prompt_has_exact_object_count_and_layout() -> None:
    prompt = frontier.build_prompt("O-32")

    assert "eleven blue squares" in prompt
    assert "one glossy red ball" in prompt
    assert "J-shaped sequence" in prompt


def test_unknown_family_is_not_silently_generalized() -> None:
    try:
        frontier.build_prompt("O-999")
    except KeyError as exc:
        assert "add one to FAMILY_MAP" in str(exc)
    else:
        raise AssertionError("unknown families must require an explicit element map")


def test_openrouter_edit_uses_reference_image(monkeypatch, tmp_path: Path) -> None:
    frame = tmp_path / "frame.png"
    frame.write_bytes(b"not-a-real-png")
    captured = {}

    def fake_post(url, data, headers, timeout):
        captured.update({"url": url, "body": frontier.json.loads(data), "headers": headers})
        return {"data": [{"b64_json": frontier.base64.b64encode(b"result").decode()}]}

    monkeypatch.setattr(frontier, "_post", fake_post)
    image, provenance = frontier.edit_openrouter(
        "secret", "google/gemini-3-pro-image", frame, "preserve it", "2K", "1:1", 30
    )

    assert image == b"result"
    assert captured["url"] == frontier.OPENROUTER_IMAGES
    assert captured["body"]["resolution"] == "2K"
    assert captured["body"]["input_references"][0]["image_url"]["url"].startswith(
        "data:image/png;base64,"
    )
    assert provenance["backend"] == "openrouter"
