#!/usr/bin/env python3
"""Render one unit on a cluster render pod (never on the laptop) and copy the result back.

Same arguments as render_any.py:
    python3 pod_render.py --design D --family F --sample S --cards C --inputs I --assets A \
        --out /abs/local/out --size 384 --samples 16 [--probe] [--device ...]

It packages the CURRENT working-tree scene code (scripts/pilot_real/*.py, the two
design_previews helpers, harness_tracks_a.py), the cards file and the family's recovered
inputs, runs Blender 4.3.2 on the least-busy `task=natfix-render` pod (GPU; at most two
renders per pod at once), and copies <out>/frames/*.png, render.json and render.log back
to the local --out directory. Exit code is Blender's.
"""
import io, os, subprocess, sys, tarfile, time, uuid
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
NS = ["kubectl", "-n", "svcl-self-improve"]


def arg(name, default=None):
    a = sys.argv[1:]
    return a[a.index(name) + 1] if name in a else default


def pods():
    out = subprocess.run(NS + ["get", "pods", "-l", "task=natfix-render", "--field-selector=status.phase=Running",
                               "-o", "jsonpath={.items[*].metadata.name}"], capture_output=True, text=True).stdout.split()
    ready = []
    for p in out:
        if subprocess.run(NS + ["exec", p, "--", "test", "-f", "/tmp/READY"], capture_output=True).returncode == 0:
            ready.append(p)
    return ready


def load(p):
    r = subprocess.run(NS + ["exec", p, "--", "sh", "-c", "ls /tmp/req 2>/dev/null | wc -l"], capture_output=True, text=True)
    return int(r.stdout.strip() or 99)


def package(family, cards, inputs):
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as t:
        for p in sorted((REPO / "scripts/pilot_real").glob("*.py")):
            t.add(p, arcname=f"src/{p.name}")
        for n in ("render_designs.py", "v2_assets.py"):
            t.add(REPO / "scripts/design_previews" / n, arcname=f"src/{n}")
        t.add(REPO / "scripts/selected_renders/harness_tracks_a.py", arcname="src/harness_tracks_a.py")
        t.add(cards, arcname="src/cards.json")
        fam_dir = Path(inputs) / family
        for p in sorted(fam_dir.glob("*/*")):
            if p.is_file():
                t.add(p, arcname=f"input/{family}/{p.parent.name}/{p.name}")
    return buf.getvalue()


def main():
    family, out = arg("--family"), Path(arg("--out")).resolve()
    cards = arg("--cards", str(REPO / "configs/pilot_real/cards.json"))
    inputs = arg("--inputs", str(REPO / "outputs/selected-renders-20260921/input"))
    rid = f"{family}-{arg('--sample')}-{uuid.uuid4().hex[:8]}"
    payload = package(family, cards, inputs)
    # pass-through args, with paths rewritten for the pod
    a = sys.argv[1:]
    drop = {"--cards", "--inputs", "--assets", "--out", "--device"}
    rest, i = [], 0
    while i < len(a):
        if a[i] in drop:
            i += 2
            continue
        rest.append(a[i]); i += 1
    base = f"/tmp/req/{rid}"
    cmd = (f"cd {base}/src && /tmp/blender/blender -b -t 6 --python-exit-code 1 --python render_any.py -- "
           + " ".join(rest)
           + f" --cards {base}/src/cards.json --inputs {base}/input --assets /tmp/assets --out {base}/out --device gpu"
           + f" > {base}/render.log 2>&1")
    # wait for a pod with a free slot (<= 2 concurrent renders per pod)
    while True:
        cand = sorted(((load(p), p) for p in pods()), key=lambda x: x[0])
        if cand and cand[0][0] < 2:
            pod = cand[0][1]
            break
        time.sleep(10)
    subprocess.run(NS + ["exec", "-i", pod, "--", "sh", "-c", f"mkdir -p {base} && tar -xz -C {base}"],
                   input=payload, check=True)
    rc = subprocess.run(NS + ["exec", pod, "--", "bash", "-c", cmd]).returncode
    out.mkdir(parents=True, exist_ok=True)
    tar = subprocess.run(NS + ["exec", pod, "--", "sh", "-c",
                               f"cp {base}/render.log {base}/out/ 2>/dev/null; tar -c -C {base}/out ."],
                         capture_output=True).stdout
    with tarfile.open(fileobj=io.BytesIO(tar)) as t:
        t.extractall(out, filter="data")
    subprocess.run(NS + ["exec", pod, "--", "rm", "-rf", base])
    if rc != 0:
        log = (out / "render.log")
        sys.stderr.write(log.read_text()[-4000:] if log.exists() else "render failed\n")
    print(f"POD_RENDER {pod} rc={rc} out={out}", flush=True)
    sys.exit(rc)


if __name__ == "__main__":
    main()
