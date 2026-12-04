"""Complete video decoding and timestamped endpoint evidence."""

from __future__ import annotations

import json
import subprocess
from collections import deque
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw


def inspect_video(path: Path, directory: Path) -> dict:
    """Decode every frame; export actual endpoints rather than seeking past the last frame."""
    directory.mkdir(parents=True, exist_ok=True)
    probe = json.loads(
        subprocess.check_output(
            ["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(path)],
            timeout=60,
        )
    )
    stream = next(s for s in probe["streams"] if s["codec_type"] == "video")
    a, b = map(float, stream["avg_frame_rate"].split("/"))
    fps = a / b if b else 0
    if fps <= 0:
        raise ValueError("Video has no valid presentation frame rate")
    decode = subprocess.run(
        [
            "ffmpeg",
            "-v",
            "error",
            "-xerror",
            "-threads",
            "1",
            "-i",
            str(path),
            "-map",
            "0:v:0",
            "-f",
            "null",
            "-",
        ],
        capture_output=True,
        timeout=180,
    )
    if decode.returncode or decode.stderr:
        raise ValueError("Complete decode failed: " + decode.stderr.decode(errors="replace")[:500])
    capture = cv2.VideoCapture(str(path))
    terminal = deque(maxlen=max(3, int(np.ceil(0.5 * fps))))
    first, previous = None, None
    thumbnails, differences, sharpness, timestamps = [], [], [], []
    count = 0
    while True:
        ok, bgr = capture.read()
        if not ok:
            break
        rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
        terminal.append(rgb)
        small = cv2.resize(cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY), (256, 256))
        if previous is not None:
            differences.append(float(np.mean(np.abs(small.astype(float) - previous))))
        previous = small.astype(float)
        sharpness.append(float(cv2.Laplacian(small, cv2.CV_64F).var()))
        timestamp = capture.get(cv2.CAP_PROP_POS_MSEC) / 1000
        timestamps.append(float(timestamp))
        if first is None:
            first = rgb
        if count % max(1, round(fps / 2)) == 0:
            image = Image.fromarray(rgb)
            image.thumbnail((320, 200))
            thumbnails.append((count / fps, image))
        count += 1
    capture.release()
    expected = int(stream.get("nb_frames", count))
    if count < 3 or count != expected or first is None:
        raise ValueError(f"Frame count mismatch or insufficient frames: {count} vs {expected}")
    # OpenCV PTS support varies by backend; expose whether timing is observed or derived.
    measured_pts = bool(
        len(timestamps) > 1
        and timestamps[-1] > 0
        and all(y >= x for x, y in zip(timestamps, timestamps[1:]))
    )
    time_basis = "decoded_pts" if measured_pts else "frame_index/average_fps"
    if not measured_pts:
        timestamps = [i / fps for i in range(count)]
    last_time = timestamps[-1]
    Image.fromarray(first).save(directory / "first.png")
    picks = [0, len(terminal) // 2, len(terminal) - 1]
    terminal_times = []
    for i, pick in enumerate(picks):
        Image.fromarray(terminal[pick]).save(directory / f"terminal-{i}.png")
        terminal_times.append(timestamps[count - len(terminal) + pick])
    thumbnails.append((last_time, Image.fromarray(terminal[-1])))
    sheet = Image.new("RGB", (320 * 4, 226 * ((len(thumbnails) + 3) // 4)), "#eeeeee")
    draw = ImageDraw.Draw(sheet)
    for i, (time, image) in enumerate(thumbnails):
        image.thumbnail((320, 200))
        x, y = i % 4 * 320, i // 4 * 226
        sheet.paste(image, (x, y + 25))
        draw.text((x + 5, y + 5), f"{time:.3f}s", fill="black")
    sheet.save(directory / "contact-sheet.jpg", quality=90)
    return {
        "width": stream["width"],
        "height": stream["height"],
        "fps": fps,
        "frames": count,
        "duration": count / fps,
        "last_frame_time": last_time,
        "terminal_times": terminal_times,
        "timing_basis": time_basis,
        "decode": "all frames passed ffmpeg -xerror and OpenCV count agreement",
        "mean_adjacent_gray_difference": float(np.mean(differences)),
        "max_adjacent_gray_difference": float(max(differences)),
        "duplicate_transition_fraction": float(np.mean(np.array(differences) < 0.01)),
        "median_laplacian_variance": float(np.median(sharpness)),
        "technical_metric_policy": "Diagnostics only; no uncalibrated blur/motion thresholds",
        "codec": stream["codec_name"],
    }
