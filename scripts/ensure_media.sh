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
  # Never let a transient package-mirror stall occupy the production runner.
  timeout 180s sudo apt-get "${opts[@]}" -o Acquire::http::Timeout=20 -o Acquire::https::Timeout=20 update -qq
  timeout 180s sudo apt-get "${opts[@]}" -o Acquire::http::Timeout=20 -o Acquire::https::Timeout=20 install -y --no-install-recommends "${packages[@]}"
fi
video_ok
fonts_ok
