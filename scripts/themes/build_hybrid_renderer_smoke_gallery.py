#!/usr/bin/env python3
"""Build a side-by-side review page for the exact-renderer/neural hybrid smoke."""

from __future__ import annotations

import argparse
import html
import json
from pathlib import Path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path("outputs/hybrid-renderer-smoke"))
    parser.add_argument(
        "--abstract-root", type=Path, default=Path("outputs/physical-transfer-smoke/input")
    )
    parser.add_argument("--output", type=Path)
    return parser.parse_args()


def rel(path: Path, page: Path) -> str:
    return (
        path.resolve().relative_to(page.parent.resolve()).as_posix()
        if path.resolve().is_relative_to(page.parent.resolve())
        else __import__("os").path.relpath(path.resolve(), page.parent.resolve())
    )


def video(label: str, path: Path, page: Path) -> str:
    if not path.exists():
        return f'<div class="clip missing"><h3>{html.escape(label)}</h3><p>Missing: {html.escape(str(path))}</p></div>'
    return f'<div class="clip"><h3>{html.escape(label)}</h3><video controls loop muted playsinline preload="metadata" src="{html.escape(rel(path, page))}"></video></div>'


def main() -> None:
    args = parse_args()
    page = args.output or (args.root / "index.html")
    page.parent.mkdir(parents=True, exist_ok=True)
    rows = []
    for family in ("O-15", "O-24"):
        family_root = args.root / family
        gate_path = family_root / "quality_gate.json"
        gate = json.loads(gate_path.read_text()) if gate_path.exists() else None
        candidates = sorted((family_root / "neural").glob("*.mp4"))
        badge = "PENDING"
        badge_class = "pending"
        selection = "not gated"
        checks = ""
        if gate:
            badge = "PASS" if gate["hard_gate_pass"] else "REJECTED"
            badge_class = "pass" if gate["hard_gate_pass"] else "fail"
            selection = gate["selection"]
            checks = "".join(
                f'<li class="{"ok" if item["pass"] else "bad"}">{html.escape(item["name"])}: '
                f"{html.escape(str(item['value']))} <small>({html.escape(item['threshold'])})</small></li>"
                for item in gate["checks"]
            )
        candidate = candidates[0] if candidates else family_root / "neural" / "pending.mp4"
        rows.append(
            f"""<section><header><div><h2>{family}</h2><p>Selection: <strong>{html.escape(selection)}</strong></p></div><span class="badge {badge_class}">{badge}</span></header>
            <div class="grid">
            {video("Original abstract VBVR", args.abstract_root / family / "abstract_ground_truth.mp4", page)}
            {video("Deterministic natural render (motion authority)", family_root / "render" / "deterministic_full.mp4", page)}
            {video("Neural forward render (candidate only)", candidate, page)}
            {video("Published selection (fail-closed)", family_root / "selected.mp4", page)}
            </div><details><summary>Quality-gate checks</summary><ul>{checks or "<li>Generation or gate is still pending.</li>"}</ul></details></section>"""
        )
    document = f"""<!doctype html><html><head><meta charset="utf-8"><title>Exact-state + neural-render smoke</title>
    <style>body{{font:15px system-ui;background:#101217;color:#e9edf5;margin:0;padding:28px}}main{{max-width:1500px;margin:auto}}h1{{margin-bottom:6px}}.lede{{color:#aeb8cb;max-width:900px}}section{{background:#181c24;border:1px solid #303745;border-radius:14px;padding:18px;margin:24px 0}}header{{display:flex;justify-content:space-between;align-items:center}}header h2{{margin:0}}header p{{margin:5px 0;color:#aeb8cb}}.grid{{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:16px}}.clip{{background:#0b0d12;padding:10px;border-radius:10px}}.clip h3{{font-size:14px;color:#c8d1e2;margin:0 0 8px}}video{{width:100%;max-height:440px;background:black}}.badge{{padding:7px 12px;border-radius:999px;font-weight:700}}.pass{{background:#174c33;color:#a8f0c5}}.fail{{background:#5a2429;color:#ffb9bf}}.pending{{background:#54461f;color:#ffe49a}}details{{margin-top:14px}}li{{margin:5px}}.ok{{color:#9ee6bc}}.bad{{color:#ff9ea6}}small{{color:#9ba6ba}}.missing{{color:#ff9ea6}}@media(max-width:900px){{.grid{{grid-template-columns:1fr}}}}</style></head><body><main>
    <h1>Deterministic state + neural forward rendering</h1><p class="lede">The deterministic renderer owns every pose and event. DiffusionRenderer sees exact per-frame material, normal and depth buffers and may alter appearance only. A rejected candidate automatically falls back to the deterministic natural clip.</p>{"".join(rows)}</main></body></html>"""
    page.write_text(document)
    print(page)


if __name__ == "__main__":
    main()
