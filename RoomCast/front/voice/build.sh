#!/bin/sh
set -eu
cd "$(dirname "$0")"
dir="$(flatpak info --show-location com.obsproject.Studio)/files"
gcc -std=gnu11 -O3 -fPIC -shared -Wall -Wextra -Werror -Wl,-z,defs \
    -isystem "$dir/include/obs" -isystem "$dir/include" \
    -o roomcast-voice.so filter.c effects.c -L"$dir/lib" -lobs -lm
gcc -std=gnu11 -O3 -fPIC -shared -Wall -Wextra -Werror -Wl,-z,defs \
    -o preview.so effects.c -lm
