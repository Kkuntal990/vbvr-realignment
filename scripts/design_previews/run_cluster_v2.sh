#!/usr/bin/env bash
set -euo pipefail
ROOT=/outputs/design-previews-v2-20260917
MODE=${RENDER_MODE:-full}
ids=(D1 D2 D3 D4 C1 C2 C3 C4 P1 P2 P3 P4 R1 R2 R3 R4)
if [[ -n "${DESIGN_IDS:-}" ]]; then read -r -a ids <<< "$DESIGN_IDS"; fi
id=${DESIGN_ID:-${ids[${JOB_COMPLETION_INDEX:-0}]}}
out="$ROOT/videos/$id"
if [[ "$MODE" == probe ]]; then out="$ROOT/probes-cluster/$id"; fi
if [[ -s "$out/complete.json" ]]; then exit 0; fi
mkdir -p "$out" /tmp/blender /tmp/design-preview /tmp/design-assets /tmp/design-source
export DEBIAN_FRONTEND=noninteractive
apt-get update -qq
apt-get install -y -qq ffmpeg xz-utils libx11-6 libxi6 libxrender1 libxfixes3 libxxf86vm1 libgl1 libegl1 libsm6 libxkbcommon0 libwayland-client0 >/tmp/apt.log
tar -xJf /outputs/bench500-blender/tools/blender-4.3.2-linux-x64.tar.xz -C /tmp/blender --strip-components=1
if [[ -n "${ASSET_URL:-}" ]]; then
  python - "$ROOT/source/assets-node-ready.json" <<'PY'
import hashlib, json, os, pathlib, shutil, sys, urllib.request
info=json.load(open(sys.argv[1])); dest=pathlib.Path('/tmp/design-assets.tar.gz')
with urllib.request.urlopen(os.environ['ASSET_URL'],timeout=90) as src, dest.open('wb') as out:
    shutil.copyfileobj(src,out,1024*1024)
assert dest.stat().st_size==info['bytes']
assert hashlib.sha256(dest.read_bytes()).hexdigest()==info['sha256']
print('Asset package verified',dest.stat().st_size,flush=True)
PY
  tar -xzf /tmp/design-assets.tar.gz -C /tmp/design-assets
else
  test -s "$ROOT/source/assets-ready.json"
  tar -xzf "$ROOT/source/design-assets.tar.gz" -C /tmp/design-assets
fi
cp "$ROOT/source/"*.py /tmp/design-source/
cp "$ROOT/source/motion.json" /tmp/design-source/motion.json
nvidia-smi -L
args=()
if [[ "$MODE" == probe ]]; then args+=(--probe); fi
if ! /tmp/blender/blender -b -t 4 --python-exit-code 1 --python /tmp/design-source/render_v2.py -- \
  --id "$id" --motion /tmp/design-source/motion.json --out /tmp/design-preview \
  --assets /tmp/design-assets --size 1280 --samples 48 --device gpu "${args[@]}" \
  >/tmp/design-render.log 2>&1; then
  tail -65 /tmp/design-render.log
  cp /tmp/design-render.log "$out/render.log"
  exit 1
fi
cp /tmp/design-render.log "$out/render.log"
cp /tmp/design-preview/render.json /tmp/design-preview/detail.png "$out/"
cp /tmp/design-preview/frames/frame_0001.png "$out/first.png"
if [[ "$MODE" == full ]]; then
  if [[ "$id" == R* ]]; then fps=10; else fps=15; fi
  /usr/bin/ffmpeg -nostdin -hide_banner -loglevel error -y -framerate "$fps" -start_number 1 \
    -i /tmp/design-preview/frames/frame_%04d.png -c:v libx264 -crf 18 -preset medium \
    -pix_fmt yuv420p -movflags +faststart "$out/video.partial.mp4"
  mv "$out/video.partial.mp4" "$out/video.mp4"
fi
python - "$out" "$MODE" <<'PY'
import json, pathlib, shutil, sys
out=pathlib.Path(sys.argv[1]); meta=json.loads((out/'render.json').read_text())
frames=pathlib.Path('/tmp/design-preview/frames')
for label,frame in [('middle',round(meta['source_frames']*.45)),('last',meta['source_frames'])]:
    shutil.copy2(frames/f'frame_{frame:04d}.png',out/f'{label}.png')
(out/'complete.json').write_text(json.dumps({'status':'complete','mode':sys.argv[2],
    'frames':meta['source_frames'],'fps':meta['fps'],'rendered_in_namespace':'svcl-self-improve'}))
PY
echo "DESIGN_V2_COMPLETE $MODE $id"
