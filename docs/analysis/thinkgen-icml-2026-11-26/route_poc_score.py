"""Score RGB G-15 pilot videos and exercise the same reader on known good/bad sequences."""

import argparse
import json
from collections import deque
from pathlib import Path

import cv2
import numpy as np
from PIL import Image


def track(frame):
    hsv = cv2.cvtColor(frame, cv2.COLOR_RGB2HSV)
    mask = cv2.inRange(hsv, (12, 95, 110), (39, 255, 255))
    _, _, stats, centroids = cv2.connectedComponentsWithStats(mask)
    expected = np.pi * (frame.shape[1] * 34 / 1024) ** 2
    blobs = [i for i in range(1, len(stats)) if stats[i, cv2.CC_STAT_AREA] > 0.22 * expected]
    if len(blobs) != 1 or not 0.35 <= stats[blobs[0], cv2.CC_STAT_AREA] / expected <= 2.4:
        return None
    return centroids[blobs[0]] * (1024 / frame.shape[1] / 102) - 0.5


def grid_neighbors(cell):
    x, y = cell
    return [(x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)]


def goal_distances(case):
    goal = tuple(case["end"])
    blocked = set(map(tuple, case["obstacles"]))
    distances = {goal: 0}
    queue = deque([goal])
    while queue:
        cell = queue.popleft()
        for u, v in grid_neighbors(cell):
            neighbor = (u, v)
            if (
                0 <= u < 10
                and 0 <= v < 10
                and neighbor not in blocked
                and neighbor not in distances
            ):
                distances[neighbor] = distances[cell] + 1
                queue.append(neighbor)
    return distances


def another_optimum(case, distances):
    reference = list(map(tuple, case["route"]))
    alternate = [reference[0]]
    for next_cell in reference[1:]:
        options = [
            p
            for p in grid_neighbors(alternate[-1])
            if distances.get(p) == distances[alternate[-1]] - 1
        ]
        alternate.append(next((p for p in options if p != next_cell), options[0]))
    return alternate if alternate != reference else None


def score(frames, case, distances, center_tolerance=0.34):
    positions = [track(f) for f in frames]
    cells, recently_seen = [], []
    blocked = set(map(tuple, case["obstacles"]))
    for p in positions:
        if p is None:
            recently_seen.append(None)
            continue
        cell = tuple(map(int, np.rint(p)))
        seen = cell if np.max(np.abs(p - np.rint(p))) < center_tolerance else None
        recently_seen.append(seen)
        if seen is not None and (not cells or cells[-1] != cell):
            cells.append(cell)
    observed = all(p is not None for p in positions)
    rounded_positions = [tuple(map(int, np.rint(p))) for p in positions if p is not None]
    jump = any(
        a is not None and b is not None and np.linalg.norm(a - b) > 0.75
        for a, b in zip(positions, positions[1:])
    )
    neighbors = all(abs(a[0] - b[0]) + abs(a[1] - b[1]) == 1 for a, b in zip(cells, cells[1:]))
    end = bool(frames) and recently_seen[-1] == tuple(case["end"])
    route = list(map(tuple, case["route"]))
    success = (
        len(frames) == 49
        and observed
        and not jump
        and len(cells) == len(route)
        and all(0 <= x < 10 and 0 <= y < 10 for x, y in cells)
        and neighbors
        and not blocked.intersection(cells)
        and end
        and recently_seen[0] == route[0]
    )
    prefix = 0
    if cells[:1] == route[:1]:
        for a, b in zip(cells, cells[1:]):
            if b not in grid_neighbors(a) or b not in distances or distances[b] != distances[a] - 1:
                break
            prefix += 1
    return dict(
        strict=bool(success),
        endpoint=end,
        first_move=prefix > 0,
        sibling_first=cells[1:2] == list(map(tuple, case["sibling"]))[1:2],
        valid_prefix_moves=prefix,
        required_moves=len(route) - 1,
        trackable_frames=sum(p is not None for p in positions),
        frames=len(frames),
        jump=jump,
        hit_obstacle=bool(blocked.intersection(cells)),
        rounded_hit_obstacle=bool(blocked.intersection(rounded_positions)),
        rounded_off_grid=any(not (0 <= x < 10 and 0 <= y < 10) for x, y in rounded_positions),
        visits=cells,
    )


def measure_with_sensitivity(frames, case, distances):
    result = score(frames, case, distances)
    result["strict_by_center_tolerance"] = {
        str(t): score(frames, case, distances, t)["strict"] for t in (0.28, 0.40)
    }
    result["strict_by_center_tolerance"]["0.34"] = result["strict"]
    return result


def read_video(path):
    cap = cv2.VideoCapture(str(path))
    frames = []
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        frames.append(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
    cap.release()
    if len(frames) != 49:
        raise ValueError(f"{path} has {len(frames)} decoded frames")
    return frames


def control(path, case, route):
    base = np.array(Image.open(path).convert("RGB"))
    scale = base.shape[0] * 102 / 1024

    def xy(p):
        return tuple(np.rint((np.asarray(p) + 0.5) * scale).astype(int))

    # Restore the square under the starting disc, then animate the supplied route.
    cv2.circle(base, xy(case["start"]), 14, (0, 98, 252), -1)
    frames = []
    for i in range(49):
        t = np.clip((i - 3) / 42, 0, 1) * (len(route) - 1)
        k = min(int(t), len(route) - 2)
        p = (1 - (t - k)) * np.array(route[k]) + (t - k) * np.array(route[k + 1])
        frame = base.copy()
        cv2.circle(frame, xy(p), 12, (253, 199, 0), -1)
        frames.append(frame)
    return frames


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root", type=Path)
    opts = p.parse_args()
    cases = json.loads((opts.root / "cases.json").read_text())["cases"]
    rows, checks = [], []
    for c in cases:
        directory = opts.root / c["name"]
        distances = goal_distances(c)
        assert distances[tuple(c["start"])] == len(c["route"]) - 1
        real = control(directory / "plain.png", c, c["route"])
        wrong = control(directory / "plain.png", c, c["sibling"])
        fixtures = dict(
            valid=real,
            sibling=wrong,
            frozen=[real[0]] * 49,
            teleport=[real[0]] * 24 + [real[-1]] * 25,
        )
        alternate = another_optimum(c, distances)
        if alternate:
            fixtures["another_optimum"] = control(directory / "plain.png", c, alternate)
        for label, frames in fixtures.items():
            result = measure_with_sensitivity(frames, c, distances)
            assert result["strict"] == (label in {"valid", "another_optimum"}), (label, result)
            if label in ("teleport", "sibling"):
                assert result["endpoint"]
            checks.append(dict(case=c["name"], control=label, **result))
        for path in sorted(directory.glob("*.mp4")):
            if not path.with_suffix(".json").exists():
                continue
            frames = read_video(path)
            result = measure_with_sensitivity(frames, c, distances)
            purple = [
                int(
                    np.count_nonzero(
                        cv2.inRange(
                            cv2.cvtColor(f, cv2.COLOR_RGB2HSV), (125, 80, 90), (160, 255, 255)
                        )
                    )
                )
                for f in frames
            ]
            result.update(purple_first=purple[0], purple_median=float(np.median(purple)))
            # Absorbing-goal ablation: detect the visible goal for two consecutive frames.
            # A copy of any already-invalid prefix stays invalid.
            target = np.array(c["end"])
            at_goal = [
                loc is not None and np.max(np.abs(loc - target)) < 0.34
                for loc in map(track, frames)
            ]
            cutoff = next((i for i in range(1, len(frames)) if at_goal[i] and at_goal[i - 1]), None)
            stopped = (
                frames
                if cutoff is None
                else frames[: cutoff + 1] + [frames[cutoff]] * (48 - cutoff)
            )
            rows.append(
                dict(
                    case=c["name"],
                    arm=path.stem,
                    goal_stop_strict=score(stopped, c, distances)["strict"],
                    stop_frame=cutoff,
                    **result,
                )
            )
    totals = {}
    for arm in sorted({r["arm"] for r in rows}):
        selected = [r for r in rows if r["arm"] == arm]
        pairs = {}
        for row in selected:
            pairs.setdefault(row["case"].split("-")[0], []).append(row["strict"])
        totals[arm] = dict(
            n=len(selected),
            both_worlds=sum(len(p) == 2 and all(p) for p in pairs.values()),
            **{
                k: sum(r[k] for r in selected)
                for k in (
                    "strict",
                    "goal_stop_strict",
                    "endpoint",
                    "first_move",
                    "sibling_first",
                    "valid_prefix_moves",
                    "required_moves",
                )
            },
        )
    (opts.root / "scores.json").write_text(
        json.dumps(dict(controls=checks, cases=rows, totals=totals), indent=2) + "\n"
    )
    print(json.dumps(totals, indent=2))


if __name__ == "__main__":
    main()
