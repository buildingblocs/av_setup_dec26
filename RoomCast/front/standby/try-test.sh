#!/bin/bash
# Exercise this checkout's detector with synthetic frames and a private marker.
set -euo pipefail
cd "$(dirname "$0")"
dir="$(flatpak info --show-location com.obsproject.Studio)/files"
tmp="$(mktemp -d)"
trap 'rm -rf -- "$tmp"' EXIT
mkdir -p "$tmp/app/com.obsproject.Studio"
gcc -std=gnu11 -O2 -I"$dir/include/obs" -I"$dir/include" \
  -o "$tmp/test" test.c -L"$dir/lib" -lobs -Wl,--allow-shlib-undefined
xvfb-run -a -s '-screen 0 640x480x24 -nolisten tcp' env -u WAYLAND_DISPLAY \
  flatpak run --sandbox --socket=x11 --filesystem="$tmp" --cwd="$tmp" \
  --env=LIBGL_ALWAYS_SOFTWARE=1 --env=LP_NUM_THREADS=1 \
  --command=sh com.obsproject.Studio -c '
    ulimit -c 0
    export XDG_RUNTIME_DIR="$PWD"
    exec ./test
  '
