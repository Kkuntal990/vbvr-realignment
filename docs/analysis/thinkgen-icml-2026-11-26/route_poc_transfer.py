"""Prepare fresh renderer inputs for an end-to-end test of a frozen learned planner."""

import argparse
import json
from pathlib import Path

import numpy as np
import route_pair_learning as learning
import route_poc_inputs as inputs
import torch


def main(root):
    torch.set_num_threads(2)
    planner = learning.Planner()
    planner.load_state_dict(
        torch.load(root / "dense-seed1.pt", map_location="cpu", weights_only=True)
    )
    planner.eval()
    cases = []
    out = root / "transfer-video"
    for media, boards, length in learning.tied_route_transfer():
        if not 4 <= length <= 8:
            continue
        group = []
        for label, board in zip(("original", "edited"), boards):
            sy, sx = map(int, np.argwhere(board[1])[0])
            gy, gx = map(int, np.argwhere(board[2])[0])
            obstacles = [(int(x), int(y)) for y, x in np.argwhere(board[0])]
            p = dict(start=[sx, sy], end=[gx, gy], obstacles=obstacles)
            rec = inputs.g15.build(inputs.SourceClip("G-15", media, "", inputs.PROMPT, p))
            img = inputs.raster.render(rec, 0, inputs.SIZE)
            # The planner receives only the observation parsed from this image.
            obs = inputs.public_layout(img)
            state = learning.tensor_board(*obs)
            assert np.array_equal(state, board)
            predicted = learning.rollouts(planner, torch.tensor(state[None]))[0]
            name = media + "-" + label
            dest = out / name
            dest.mkdir(parents=True, exist_ok=True)
            img.save(dest / "plain.png")
            inputs.mark_route(img, predicted).save(dest / "learned.png")
            truth = inputs.grid.bfs_path(*obs, "LUDR")
            group.append(
                dict(
                    name=name,
                    start=p["start"],
                    end=p["end"],
                    obstacles=obstacles,
                    route=truth,
                    learned=predicted,
                    planner_solved=len(predicted) - 1 == length and predicted[-1] == (gx, gy),
                )
            )
        for i in (0, 1):
            group[i]["sibling"] = group[1 - i]["route"]
        cases.extend(group)
        if len(cases) == 4:
            break
    (out / "cases.json").write_text(
        json.dumps(dict(cases=cases, prompt=inputs.PROMPT), indent=2) + "\n"
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root", type=Path)
    main(p.parse_args().root)
