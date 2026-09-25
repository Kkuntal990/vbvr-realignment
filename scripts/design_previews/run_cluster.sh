#!/usr/bin/env bash
set -euo pipefail
ROOT=/outputs/design-previews-20260916
ids=(A1 A2 A3 A4 A5 A6 A7 A8 A9 A10 B1 B2 B3 B4 B5 B6 B7 B8 B9 B10)
id="${ids[${JOB_COMPLETION_INDEX}]}"
out="${ROOT}/videos/${id}"
mkdir -p "$out" /tmp/blender /tmp/design-preview
if [ -s "$out/video.mp4" ] && [ -s "$out/complete.json" ]; then exit 0; fi
export DEBIAN_FRONTEND=noninteractive
apt-get update -qq
apt-get install -y -qq ffmpeg xz-utils libx11-6 libxi6 libxrender1 libxfixes3 libxxf86vm1 libgl1 libegl1 libsm6 libxkbcommon0 libwayland-client0 >/tmp/apt.log
tar -xJf /outputs/bench500-blender/tools/blender-4.3.2-linux-x64.tar.xz -C /tmp/blender --strip-components=1
nvidia-smi -L
mkdir -p /tmp/design-assets/pbr /tmp/design-assets/hdri
if [ -s "$ROOT/source/design-assets.tar.gz" ]; then
  tar -xzf "$ROOT/source/design-assets.tar.gz" -C /tmp/design-assets
else
for name in Wood062 Wood048 Concrete048 Concrete033 Asphalt033 Gravel022 Ground033 Rubber004 Marble012; do
  cp -R "/outputs/theme-real-v3-workspace/assets/theme-real-v3/pbr/$name" /tmp/design-assets/pbr/
done
for name in art_studio_2k.hdr farmland_overcast_2k.hdr; do
  cp "/outputs/theme-real-v3-workspace/assets/theme-real-v3/hdri/$name" /tmp/design-assets/hdri/
done
fi
if ! /tmp/blender/blender -b -t 4 --python-exit-code 1 --python "$ROOT/source/render_designs.py" -- \
  --id "$id" --motion "$ROOT/source/motion.json" --out /tmp/design-preview \
  --assets /tmp/design-assets --size 960 --samples 32 --device gpu \
  >/tmp/design-render.log 2>&1; then
  tail -80 /tmp/design-render.log
  cp /tmp/design-render.log "$out/render.log"
  exit 1
fi
cp /tmp/design-render.log "$out/render.log"
if [[ "$id" == A* ]]; then fps=10; else fps=15; fi
/usr/bin/ffmpeg -nostdin -hide_banner -loglevel error -y -framerate "$fps" -start_number 1 \
  -i /tmp/design-preview/frames/frame_%04d.png -c:v libx264 -crf 18 -preset medium \
  -pix_fmt yuv420p -movflags +faststart "$out/video.mp4"
cp /tmp/design-preview/render.json "$out/render.json"
cp /tmp/design-preview/frames/frame_0001.png "$out/first.png"
python - "$out" <<'PY'
import json, pathlib, shutil, sys
out=pathlib.Path(sys.argv[1]); meta=json.loads((out/'render.json').read_text()); frames=pathlib.Path('/tmp/design-preview/frames')
for label,frame in [('middle',round(meta['source_frames']*.45)),('last',meta['source_frames'])]:
    shutil.copy2(frames/f'frame_{frame:04d}.png',out/f'{label}.png')
(out/'complete.json').write_text(json.dumps({'status':'complete','frames':meta['source_frames'],'fps':meta['fps']}))
PY
echo "DESIGN_COMPLETE $id"
