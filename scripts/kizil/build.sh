#!/usr/bin/env bash
# Run in an empty working directory with ./ffmpeg linked to an x264-enabled FFmpeg.
set -euo pipefail
src="$(cd "$(dirname "$0")" && pwd)"
if [[ ${1:-} != --mux ]]; then
  python "$src/materials.py"
  python "$src/sculpture.py"
  arch=-march=native
  if [[ $(uname -m) == aarch64 ]]; then arch=-mcpu=native; fi
  build=(g++ -std=gnu++17 -O3 -ffast-math "$arch" -Wno-narrowing "$src/walk.cpp")
  if [[ ${1:-} == --live ]]; then
    mkdir -p mesh
    "${build[@]}" -DPANORAMA -DLIVE -o live
    ./live 0 347
    python "$src/live.py"
    python "$src/score.py"
    ./ffmpeg -loglevel error -y -i score.wav -c:a aac -b:a 160k -movflags faststart music.m4a
    "${build[@]}" -DPANORAMA -DPREVIEW -o preview
    # Scene index 55 is cave 38 in sources.json.
    node "$src/camera.cjs" 55 24 | ./preview 55 55 | ./ffmpeg -loglevel error -y \
      -f rawvideo -pix_fmt rgba -s 1280x720 -r 24 -i - -i music.m4a \
      -af 'afade=t=out:st=81:d=3' -c:v libx264 -crf 17 -preset veryfast \
      -pix_fmt yuv420p -c:a aac -b:a 160k -shortest -movflags faststart cave38.mp4
    ./ffmpeg -loglevel error -y -ss 13 -i cave38.mp4 -frames:v 1 -q:v 2 poster.jpg
    exit 0
  fi
  "${build[@]}" -o walk
  "${build[@]}" -DPANORAMA -o cube
  python "$src/panorama.py"
  PYTHONPATH="$src" python -c 'import film; film.stills()'
  python "$src/ambience.py"
  ./ffmpeg -loglevel error -i ambience.wav -c:a aac -b:a 96k -y sound.m4a
  python "$src/film.py"
fi
./ffmpeg -loglevel error -y -f concat -safe 0 -i playlist.txt -i sound.m4a \
  -f ffmetadata -i chapters.txt -map 0:v -map 1:a -map_chapters 2 -c copy -movflags +faststart film.mp4
