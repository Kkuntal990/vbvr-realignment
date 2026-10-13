"""G-3 plate videos checked against their composites: every piece's place, the final order.

At every still moment (the start, each pause between two moves, the end) the six pieces must
stand where the composite has them and be there (differ from the bare table); every piece that
has been moved must have left bare table behind; the line at the end must be the abstract's
order (grouped by kind, small to large, found from the video itself, not from the composite);
and nothing piece-sized may appear anywhere else.

    PYTHONPATH=src .venv/bin/python scripts/omni_photoreal/restage/g3_check.py G-3/00000 NAME.mp4
    PYTHONPATH=src .venv/bin/python scripts/omni_photoreal/restage/g3_check.py --calibrate 00000
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import g3_plates  # noqa: E402

from think_gen.omni_photoreal import restage  # noqa: E402

DE_LIMIT = 24.0  # CIE76 distance between video and composite inside a piece (mean colour)
BARE_LIMIT = 14.0  # the same between video and the bare table where a moved piece was
FROM_TABLE = 0.5  # a piece must differ from the bare table by this share of the composite's own
MIN_FROM_TABLE = 6.0
CHANGED = 14.0  # CIE76 distance (smoothed) that counts as changed
PALE = 8.0  # the same when looking for a pale glaze on a pale table (the line)
STRAY_AREA = 1500  # px of a changed blob after opening that is "piece-sized"
STRAY_PX = 6000  # and the most changed px that may remain away from the pieces
SIZE_TOLERANCE = 0.25  # share by which a found piece may differ in width from the expected


def lab(pixels: np.ndarray) -> np.ndarray:
    """Mean colour of BGR pixels as CIE Lab."""
    pixel = np.uint8([[pixels.reshape(-1, 3).mean(axis=0)]])
    out = cv2.cvtColor(pixel, cv2.COLOR_BGR2LAB)[0, 0].astype(float)
    return np.array([out[0] * 100 / 255, out[1] - 128, out[2] - 128])


def distance(a: np.ndarray, b: np.ndarray) -> float:
    """CIE76 distance between the mean colours of two patches."""
    return float(np.linalg.norm(lab(a) - lab(b)))


def shift(table: np.ndarray, mine: np.ndarray, theirs: np.ndarray) -> np.ndarray:
    """The smooth colour shift of this frame of the video from the composite (and the table).

    Omni may light the whole table a little differently. The shift is measured where the
    composite itself shows bare table, smoothed, and is added to the composite or the table
    before they are compared with the video.
    """
    bare = (np.abs(theirs.astype(np.int16) - table).sum(axis=2) < 12).astype(np.float32)
    quarter = (restage.SIZE[0] // 4, restage.SIZE[1] // 4)
    weight = cv2.resize(bare, quarter, interpolation=cv2.INTER_AREA) + 1e-3
    apart = cv2.resize(mine.astype(np.float32) - table, quarter, interpolation=cv2.INTER_AREA)
    tone = cv2.GaussianBlur(apart * weight[..., None], (0, 0), 14)
    tone /= cv2.GaussianBlur(weight, (0, 0), 14)[..., None]
    return cv2.resize(tone, restage.SIZE, interpolation=cv2.INTER_LINEAR)


def shifted(image: np.ndarray, tone: np.ndarray) -> np.ndarray:
    """An image with a colour shift added."""
    return np.clip(image.astype(np.float32) + tone, 0, 255).astype(np.uint8)


def delta_e(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """Per-pixel CIE76 distance between two BGR images, smoothed a little."""
    lab_a = cv2.cvtColor(a.astype(np.float32) / 255, cv2.COLOR_BGR2LAB)
    lab_b = cv2.cvtColor(b.astype(np.float32) / 255, cv2.COLOR_BGR2LAB)
    return cv2.GaussianBlur(np.linalg.norm(lab_a - lab_b, axis=2), (0, 0), 2.0)


def window(centre: list[float], half: float) -> tuple[slice, slice]:
    """Rows and columns of a square patch around ``centre``, inside the picture."""
    x, y = int(round(centre[0])), int(round(centre[1]))
    h = int(round(half))
    return (slice(max(y - h, 0), min(y + h, restage.SIZE[1])),
            slice(max(x - h, 0), min(x + h, restage.SIZE[0])))  # fmt: skip


def line_pieces(mine: np.ndarray, table: np.ndarray, band: int) -> list[dict]:
    """The glazed pieces standing in the line band of a frame, left to right."""
    y0, y1 = g3_plates.LINE_Y - band, g3_plates.LINE_Y + band
    apart = delta_e(mine, table)[y0:y1]
    apart[:, : g3_plates.BOX[0] - 20] = 0  # the room around the table is not a piece
    apart[:, g3_plates.BOX[2] + 20 :] = 0
    mask = cv2.morphologyEx((apart > PALE).astype(np.uint8), cv2.MORPH_CLOSE,
                            np.ones((15, 15), np.uint8))  # fmt: skip
    outline, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    cv2.drawContours(mask, outline, -1, 1, -1)  # a pale glaze on a pale table: fill the holes
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((9, 9), np.uint8))
    count, labels, stats, _ = cv2.connectedComponentsWithStats(mask, 8)
    found = []
    for k in range(1, count):
        x, y, w, h, area = (int(v) for v in stats[k])
        if area < STRAY_AREA:
            continue
        found.append({"x": x, "w": w, "h": h, "area": area, "cx": x + w / 2,
                      "cy": y0 + y + h / 2})  # fmt: skip
    return sorted(found, key=lambda f: f["x"])


def check(item: str, video: Path, out: Path) -> dict:
    """Compare ``video`` with the composite of ``item`` at every still moment."""
    folder = restage.item_dir(item)
    report = json.loads((folder / "design" / "composite.json").read_text())
    mine = restage.read_frames(video)
    theirs = restage.read_frames(folder / "design" / "composite.mp4")
    table = cv2.imread(str(folder / "design" / "table.png"))
    count = min(len(mine), len(theirs))
    pieces = report["pieces"]
    stills = []
    for still in report["stills"]:
        k = min(still["frame"], count - 1)
        tone = shift(table, mine[k], theirs[k])
        bare = shifted(table, tone)
        record: dict = {"frame": k, "moved": still["moved"], "pieces": [], "old_places": []}
        for piece in pieces:
            where = window(report["centres"][k][piece["id"]], piece["width"] * 0.3)
            gap = distance(mine[k][where], theirs[k][where])
            own = distance(theirs[k][where], table[where])
            off = distance(mine[k][where], bare[where])
            record["pieces"].append(
                {"id": piece["id"], "from_composite": round(gap, 1), "from_table": round(off, 1),
                 "ok": bool(gap <= DE_LIMIT and off >= max(FROM_TABLE * own, MIN_FROM_TABLE))}
            )  # fmt: skip
        for piece_id in still["moved"]:
            piece = pieces[piece_id]
            where = window(piece["start"], piece["width"] * 0.45)
            off = distance(mine[k][where], bare[where])
            record["old_places"].append({"id": piece_id, "from_table": round(off, 1),
                                         "ok": bool(off <= BARE_LIMIT)})  # fmt: skip
        # nothing piece-sized away from the pieces: where the video differs from the composite
        apart = (delta_e(mine[k], shifted(theirs[k], tone)) > CHANGED).astype(np.uint8)
        for piece in pieces:
            cx, cy = report["centres"][k][piece["id"]]
            cv2.circle(apart, (int(cx), int(cy)), int(piece["width"] * 0.75), 0, -1)
        apart = cv2.morphologyEx(apart, cv2.MORPH_OPEN, np.ones((9, 9), np.uint8))
        blobs, _, stats, _ = cv2.connectedComponentsWithStats(apart, 8)
        areas = [int(stats[j, cv2.CC_STAT_AREA]) for j in range(1, blobs)]
        record["stray_blobs"] = int(sum(a >= STRAY_AREA for a in areas))
        record["stray_px"] = int(sum(areas))
        record["ok"] = bool(
            all(p["ok"] for p in record["pieces"])
            and all(p["ok"] for p in record["old_places"])
            and record["stray_blobs"] == 0 and record["stray_px"] < STRAY_PX
        )  # fmt: skip
        stills.append(record)
    # the order, read from the last frame of the video itself
    last = count - 1
    tone = shift(table, mine[last], theirs[last])
    found = line_pieces(mine[last], shifted(table, tone), 100)
    expected = {last: shifted(theirs[last], tone)}  # the composite in this video's tone
    expect = sorted(pieces, key=lambda p: report["centres"][-1][p["id"]][0])
    order_ok = len(found) == len(expect) == 6
    if order_ok:
        for got, want in zip(found, expect):
            wanted = want["width"]
            size_ok = abs(got["w"] - wanted) <= SIZE_TOLERANCE * wanted + 18
            half = want["width"] * 0.3
            colour_ok = distance(mine[last][window([got["cx"], got["cy"]], half)],
                                 expected[last][window(report["centres"][-1][want["id"]], half)]
                                 ) <= DE_LIMIT  # fmt: skip
            order_ok &= bool(size_ok and colour_ok)
        sizes = [f["w"] for f in found]
        order_ok &= bool(sizes[0] < sizes[1] < sizes[2] and sizes[3] < sizes[4] < sizes[5])
        kinds = [p["kind"] for p in expect]
        order_ok &= kinds[0] == kinds[1] == kinds[2] != kinds[3] == kinds[4] == kinds[5]
    result = {
        "item": item, "video": video.name, "frames": count, "frames_wanted": len(theirs),
        "stills": stills, "stills_ok": [bool(s["ok"]) for s in stills],
        "order_found": [{"x": f["x"], "w": f["w"]} for f in found],
        "order_expected_widths": [p["width"] for p in expect], "order_ok": bool(order_ok),
        "stray_px_max": max(s["stray_px"] for s in stills),
        "stray_blobs_max": max(s["stray_blobs"] for s in stills),
    }  # fmt: skip
    result["order_kept"] = bool(all(result["stills_ok"]) and order_ok and count >= len(theirs) - 2)
    out.write_text(json.dumps(result, indent=1))
    return result


def calibrate(sample: str) -> None:
    """The check on the composite itself (must pass) and on a wrong-order video (must fail)."""
    item = f"G-3/{sample}"
    folder = restage.item_dir(item)
    calib = folder / "design" / "calib"
    calib.mkdir(exist_ok=True)
    right = calib / "composite_copy.mp4"
    restage.prepare.write_video(restage.read_frames(folder / "design" / "composite.mp4"), right,
                                restage.FPS)  # fmt: skip
    pieces = json.loads((folder / "design" / "composite.json").read_text())["pieces"]
    wrong_orders = {
        "wrong_swap": [pieces[1]["id"], pieces[0]["id"], *[p["id"] for p in pieces[2:]]],
        "wrong_groups": [p["id"] for p in pieces[3:]] + [p["id"] for p in pieces[:3]],
        "wrong_sizes": [pieces[2]["id"], pieces[1]["id"], pieces[0]["id"],
                        pieces[3]["id"], pieces[4]["id"], pieces[5]["id"]],
    }  # fmt: skip
    for name, order in wrong_orders.items():
        frames, _ = g3_plates.compose(sample, order)
        restage.prepare.write_video(frames, calib / f"{name}.mp4", restage.FPS)
    # the right line, but one more plate (a copy of the large one) lying on the table
    report = json.loads((folder / "design" / "composite.json").read_text())
    frames = restage.read_frames(folder / "design" / "composite.mp4")
    big = pieces[2]
    half = int(big["width"] * 0.6)
    cx, cy = (int(v) for v in report["centres"][-1][big["id"]])
    patch = frames[-1][cy - half : cy + half, cx - half : cx + half].copy()
    for k in range(report["cuts"][0], len(frames)):
        frames[k] = frames[k].copy()
        frames[k][100 : 100 + 2 * half, 1000 : 1000 + 2 * half] = patch
    restage.prepare.write_video(frames, calib / "wrong_extra.mp4", restage.FPS)
    for path in [right, *(calib / f"{n}.mp4" for n in [*wrong_orders, "wrong_extra"])]:
        r = check(item, path, path.with_suffix(".check.json"))
        print(item, path.name, "order_kept", r["order_kept"], "order_ok", r["order_ok"],
              "stills", "".join("Y" if v else "n" for v in r["stills_ok"]))  # fmt: skip


def main() -> None:
    """Command-line entry point."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("item", nargs="?", help="F/S, for example G-3/00000")
    parser.add_argument("videos", nargs="*", help="names in draws/")
    parser.add_argument("--calibrate", metavar="SAMPLE", help="check composite and wrong videos")
    args = parser.parse_args()
    if args.calibrate:
        calibrate(args.calibrate)
        return
    for name in args.videos:
        folder = restage.item_dir(args.item) / "draws"
        r = check(args.item, folder / name, folder / f"{name[:-4]}.check.json")
        print(args.item, name, "order_kept", r["order_kept"], "order_ok", r["order_ok"],
              "stills", "".join("Y" if v else "n" for v in r["stills_ok"]),
              "stray_px", r["stray_px_max"], "blobs", r["stray_blobs_max"])  # fmt: skip


if __name__ == "__main__":
    main()
