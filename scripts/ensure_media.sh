#!/usr/bin/env bash
# GitHub Ubuntu runners. Avoid refreshing unrelated third-party package sources.
set -euo pipefail
video_ok() { ffmpeg -version >/dev/null && ffprobe -version >/dev/null; }
fonts_ok() {
  local dir=/usr/share/fonts/truetype/dejavu
  [[ -s "$dir/DejaVuSans.ttf" && -s "$dir/DejaVuSans-Bold.ttf" ]]
}
packages=()
video_ok || packages+=(ffmpeg)
fonts_ok || packages+=(fonts-dejavu-core)
if (( ${#packages[@]} )); then
  source_file=/etc/apt/sources.list.d/ubuntu.sources
  [[ -s "$source_file" ]] || source_file=/etc/apt/sources.list
  [[ -s "$source_file" ]]
  opts=(-o "Dir::Etc::sourcelist=$source_file" -o Dir::Etc::sourceparts=- -o Acquire::Retries=3)
  sudo apt-get "${opts[@]}" update -qq
  sudo apt-get "${opts[@]}" install -y --no-install-recommends "${packages[@]}"
fi
video_ok
fonts_ok
