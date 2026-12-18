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
