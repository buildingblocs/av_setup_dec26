#!/bin/sh
set -eu
cd "$(dirname "$0")"
dir="$(flatpak info --show-location com.obsproject.Studio)/files"
gcc -std=gnu11 -O2 -fPIC -shared -Wall -I"$dir/include/obs" -I"$dir/include" -o roomcast-detector.so detector.c -L"$dir/lib" -lobs -Wl,-z,defs
