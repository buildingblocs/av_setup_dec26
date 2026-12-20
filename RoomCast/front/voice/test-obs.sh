#!/bin/sh
# Build and run the mock mic in an ephemeral directory. Always use the
# matching staged binary and a private X display with no physical devices.
set -eu
cd "$(dirname "$0")"
dir="$(flatpak info --show-location com.obsproject.Studio)/files"
work="${ROOMCAST_TEST_DIR:?Run python3 -m voice.test}"
gcc -std=gnu11 -O2 -Wall -Wextra -Werror -isystem "$dir/include/obs" -isystem "$dir/include" \
    -o "$work/test-obs" test-obs.c -L"$dir/lib" -lobs -lm -Wl,--allow-shlib-undefined
cp roomcast-voice.so test-mic.json "$work/"
exec xvfb-run -a -s '-screen 0 640x480x24 -nolisten tcp' env -u WAYLAND_DISPLAY \
    flatpak run --sandbox --socket=x11 --filesystem="$work" --cwd="$work" \
    --env=ROOMCAST_TEST_DIR="$work" --env=LIBGL_ALWAYS_SOFTWARE=1 --env=LP_NUM_THREADS=1 \
    --command=sh com.obsproject.Studio -c '
ulimit -c 0
exec ./test-obs "$ROOMCAST_TEST_DIR/roomcast-voice.so" test-mic.json'
