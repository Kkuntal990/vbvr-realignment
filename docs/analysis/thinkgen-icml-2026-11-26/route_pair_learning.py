"""Small CPU screen of paired auxiliary supervision given a perfectly observed G-15 board."""

import argparse
import hashlib
import json
import runpy
from pathlib import Path

import numpy as np
import torch
import torch.nn.functional as F
from torch import nn

audit = runpy.run_path(str(Path(__file__).with_name("pair_feasibility.py")))
grid = audit["grid"]
DIRS = list(grid.DIRS.values())


def tensor_board(start, goal, obstacles):
    board = np.zeros((3, 10, 10), np.float32)
    for x, y in obstacles:
        board[0, y, x] = 1
    board[1, start[1], start[0]] = board[2, goal[1], goal[0]] = 1
    return board


def action(route):
    return DIRS.index((route[1][0] - route[0][0], route[1][1] - route[0][1]))


def samples(exclude):
    folder = audit["REPO"] / "outputs/vbvr-1m/inputs/vbvr_data_metadata.parquet.by-family"
    data = {"train": [], "test": []}
    keys = {"train": set(), "test": set()}
    for media, _, p in audit["rows"](folder, "G-15"):
        if media in exclude:
            continue
        start, goal = tuple(p["start"]), tuple(p["end"])
        old = set(map(tuple, p["obstacles"]))
        if grid.count_shortest(start, goal, old) != 1:
            continue
        r = grid.bfs_path(start, goal, old, "LUDR")
        pair = None
        for dest in r[1:-1]:
            for source in sorted(old):
                new = old - {source} | {dest}
                if grid.count_shortest(start, goal, new) != 1:
                    continue
                v = grid.bfs_path(start, goal, new, "LUDR")
                if len(v) == len(r):
                    pair = new, v
                    break
            if pair:
                break
        if pair:
            new, v = pair
            split = (
                "test" if int(hashlib.sha256(media.encode()).hexdigest(), 16) % 5 == 0 else "train"
            )
            data[split].append(
                (
                    media,
                    np.stack([tensor_board(start, goal, b) for b in (old, new)]),
                    [action(r), action(v)],
                    len(r) - 1,
                )
            )
            keys[split].update(audit["grid_key"](start, goal, b) for b in (old, new))
    assert keys["train"].isdisjoint(keys["test"])
    return data


class Planner(nn.Module):
    def __init__(self):
        super().__init__()
        channels = 24
        self.encoder = nn.Conv2d(3, channels, 3, padding=1)
        self.layers = nn.ModuleList(
            nn.Conv2d(channels, channels, 3, padding=d, dilation=d) for d in (1, 2, 3, 1)
        )
        self.readout = nn.Conv2d(channels, 4, 1)

    def policy_map(self, x):
        h = self.encoder(x).relu()
        for layer in self.layers:
            h = (h + layer(h)).relu()
        return self.readout(h)

    def forward(self, x):
        return (self.policy_map(x) * x[:, 1:2]).sum((2, 3))


def tied_route_transfer():
    """Fresh source layouts, both branches with multiple optima, no common optimal route."""
    folder = audit["REPO"] / "outputs/vbvr-1m/inputs/vbvr_data_metadata.parquet.by-family"
    rows = sorted(
        audit["rows"](folder, "G-15"),
        key=lambda r: hashlib.sha256(("transfer|" + r[0]).encode()).hexdigest(),
    )
    result, seen = [], set()
    for media, _, p in rows:
        start, goal = tuple(p["start"]), tuple(p["end"])
        old = set(map(tuple, p["obstacles"]))
        forward = audit["distances"](start, old)
        length, ways = forward[0][goal], forward[1][goal]
        if ways < 2:
            continue
        _, mandatory = audit["optimal_cells"](forward, audit["distances"](goal, old), goal)
        key = audit["grid_key"](start, goal, old)
        if key in seen:
            continue
        for new_cell in sorted(mandatory - {start, goal}):
            for old_cell in sorted(old):
                new = old - {old_cell} | {new_cell}
                dist, counts = audit["distances"](start, new)
                if dist.get(goal) != length or counts.get(goal, 0) < 2:
                    continue
                new_key = audit["grid_key"](start, goal, new)
                if new_key in seen or new_key == key:
                    continue
                result.append(
                    (media, np.stack([tensor_board(start, goal, b) for b in (old, new)]), length)
                )
                seen.update((key, new_key))
                break
            else:
                continue
            break
        if len(result) == 200:
            break
    assert len(result) == 200
    return result


def board_policy(board):
    """Training target at every reachable, non-goal cell. Tied optimal moves share mass."""
    gy, gx = np.argwhere(board[2])[0]
    blocks = {(x, y) for y, x in np.argwhere(board[0])}
    dist, _ = audit["distances"]((gx, gy), blocks)
    policy = np.zeros((4, 10, 10), np.float32)
    for (x, y), cost in dist.items():
        if cost == 0:
            continue
        best = [i for i, (dx, dy) in enumerate(DIRS) if dist.get((x + dx, y + dy)) == cost - 1]
        policy[best, y, x] = 1 / len(best)
    return policy


def demonstrated_starts(board):
    sy, sx = np.argwhere(board[1])[0]
    gy, gx = np.argwhere(board[2])[0]
    obstacles = {(x, y) for y, x in np.argwhere(board[0])}
    route = grid.bfs_path((sx, sy), (gx, gy), obstacles, "LUDR")
    mask = np.zeros((10, 10), dtype=bool)
    for x, y in route[:-1]:
        mask[y, x] = True
    return mask


@torch.no_grad()
def rollouts(model, boards):
    """Move the start marker after every predicted action. Stop on a loop or illegal move."""
    boards = boards.clone()
    histories = []
    for board in boards:
        y, x = torch.nonzero(board[1])[0].tolist()
        histories.append([(x, y)])
    active = set(range(len(boards)))
    for _ in range(100):
        if not active:
            break
        indices = sorted(active)
        actions = model(boards[indices]).argmax(1).tolist()
        for i, a in zip(indices, actions):
            x, y = histories[i][-1]
            dx, dy = DIRS[a]
            u, v = x + dx, y + dy
            if not (0 <= u < 10 and 0 <= v < 10) or (u, v) in histories[i] or boards[i, 0, v, u]:
                active.remove(i)
                continue
            histories[i].append((u, v))
            boards[i, 1, y, x] = 0
            boards[i, 1, v, u] = 1
            if boards[i, 2, v, u]:
                active.remove(i)
    return histories


def train(data, seed, arm, pilot_boards, transfer, checkpoint=None):
    def tensors(split):
        return (
            torch.tensor(np.stack([x[1] for x in data[split]])),
            torch.tensor([x[2] for x in data[split]]),
        )

    x, y = tensors("train")
    tx, ty = tensors("test")
    torch.manual_seed(seed)
    model = Planner()
    gen = torch.Generator().manual_seed(seed + 100)
    opt = torch.optim.AdamW(model.parameters(), lr=0.002)
    move_start = arm in ("random_start", "random_hard", "demonstrated_hard")
    if arm == "dense" or move_start:
        dense_targets = torch.tensor(
            np.stack([board_policy(b) for b in x.flatten(0, 1).numpy()])
        ).reshape(len(x), 2, 4, 10, 10)
    if arm == "demonstrated_hard":
        on_route = torch.tensor(
            np.stack([demonstrated_starts(b) for b in x.flatten(0, 1).numpy()])
        ).reshape(len(x), 2, 10, 10)
    tie_order = torch.tensor([DIRS.index(grid.DIRS[d]) for d in "LUDR"])
    sampler = torch.Generator().manual_seed(seed + 200)
    for _ in range(350):
        idx = torch.randint(len(x), (32,), generator=gen)
        batch = x[idx].flatten(0, 1)
        if move_start:
            targets = dense_targets[idx].flatten(0, 1)
            legal = (
                on_route[idx].flatten(0, 1) if arm == "demonstrated_hard" else targets.sum(1) > 0
            )
            legal = legal.float().flatten(1)
            locations = torch.multinomial(legal, 1, generator=sampler)
            batch[:, 1] = F.one_hot(locations[:, 0], 100).reshape(-1, 10, 10)
        maps = model.policy_map(batch)
        z = (maps * batch[:, 1:2]).sum((2, 3)).reshape(-1, 2, 4)
        target = y[idx]
        loss = F.cross_entropy(z.flatten(0, 1), target.flatten())
        if move_start:
            policy = (targets * batch[:, 1:2]).sum((2, 3))
            if arm == "random_start":
                loss = -(policy * z.flatten(0, 1).log_softmax(1)).sum(1).mean()
            else:
                labels = tie_order[policy[:, tie_order].argmax(1)]
                loss = F.cross_entropy(z.flatten(0, 1), labels)
        elif arm == "dense":
            targets = dense_targets[idx].flatten(0, 1)
            loss = loss - (targets * maps.log_softmax(1)).sum() / targets.sum()
        elif arm != "individual":
            probs = z.softmax(-1)
            true = F.one_hot(target, 4).float()
            # Rotating a minibatch preserves every branch and every correct label.
            shift = int(arm == "unrelated")
            diff = probs[:, 0] - probs[:, 1].roll(shift, 0)
            ref = true[:, 0] - true[:, 1].roll(shift, 0)
            loss = loss + (diff - ref).square().sum(1).mean()
        opt.zero_grad()
        loss.backward()
        opt.step()
    with torch.no_grad():
        pred = model(tx.flatten(0, 1)).argmax(1).reshape(-1, 2)
    ok = pred == ty
    both = ok.all(1)
    changed = ty[:, 0] != ty[:, 1]
    worlds = tx.flatten(0, 1)
    routes = rollouts(model, worlds)
    optimum = np.repeat([r[3] for r in data["test"]], 2)
    complete = np.array(
        [
            len(route) - 1 == n and bool(board[2, route[-1][1], route[-1][0]])
            for route, n, board in zip(routes, optimum, worlds)
        ]
    ).reshape(-1, 2)
    transfer_stats = {}
    if transfer:
        other_boards = torch.tensor(np.stack([r[1] for r in transfer])).flatten(0, 1)
        paths = rollouts(model, other_boards)
        lengths = np.repeat([r[2] for r in transfer], 2)
        valid = np.array(
            [
                len(p) - 1 == n and bool(b[2, p[-1][1], p[-1][0]])
                for p, b, n in zip(paths, other_boards, lengths)
            ]
        ).reshape(-1, 2)
        transfer_stats = dict(
            transfer_pair_correct=int(valid.all(1).sum()),
            transfer_pair_outcomes=valid.all(1).astype(int).tolist(),
        )
    if checkpoint is not None:
        torch.save(model.state_dict(), checkpoint)
    return dict(
        seed=seed,
        arm=arm,
        branch_correct=ok.sum().item(),
        pair_correct=both.sum().item(),
        changed_correct=both[changed].sum().item(),
        changed_total=changed.sum().item(),
        pair_outcomes=both.int().tolist(),
        full_pair_outcomes=complete.all(1).astype(int).tolist(),
        full_pair_correct=int(complete.all(1).sum()),
        full_branch_correct=int(complete.sum()),
        pilot_pixel_routes=rollouts(model, pilot_boards),
        **transfer_stats,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("--dense-only", action="store_true")
    parser.add_argument("--transfer", action="store_true")
    parser.add_argument("--random-start-only", action="store_true")
    parser.add_argument("--state-controls", action="store_true")
    args = parser.parse_args()
    root = args.root
    excluded = {
        c["name"].split("-")[0] for c in json.loads((root / "cases.json").read_text())["cases"]
    }
    data = samples(excluded | {"00000015"})
    transfer = tied_route_transfer() if args.transfer else []
    from PIL import Image

    public_layout = runpy.run_path(str(Path(__file__).with_name("route_poc_inputs.py")))[
        "public_layout"
    ]
    pilot_names = [c["name"] for c in json.loads((root / "cases.json").read_text())["cases"]]
    pilot_boards = torch.tensor(
        np.stack(
            [tensor_board(*public_layout(Image.open(root / n / "plain.png"))) for n in pilot_names]
        )
    )
    torch.set_num_threads(2)
    result = dict(
        train=len(data["train"]),
        test=len(data["test"]),
        test_ids=[x[0] for x in data["test"]],
        runs=[],
        pilot_names=pilot_names,
        transfer_ids=[r[0] for r in transfer],
    )
    for seed in (1, 2, 3):
        arms = ("dense",) if args.dense_only else ("individual", "paired", "unrelated")
        if args.random_start_only:
            arms = ("random_start",)
        if args.state_controls:
            arms = ("demonstrated_hard", "random_hard")
        for arm in arms:
            checkpoint = root / "dense-seed1.pt" if arm == "dense" and seed == 1 else None
            row = train(data, seed, arm, pilot_boards, transfer, checkpoint)
            result["runs"].append(row)
            print({k: v for k, v in row.items() if isinstance(v, (int, str))}, flush=True)
            target = "dense-learning.json" if args.dense_only else "pair-learning.json"
            if args.random_start_only:
                target = "random-start.json"
            if args.state_controls:
                target = "state-controls.json"
            if args.transfer:
                target = "transfer-" + target
            (root / target).write_text(json.dumps(result, indent=2) + "\n")
