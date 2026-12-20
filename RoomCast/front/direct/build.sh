#!/bin/bash
set -eu
cd "$(dirname "$0")"
source ./environment
voice="../voice"
if [[ -n "${JACK_LIB_DIR:-}" ]]; then export LD_LIBRARY_PATH="$JACK_LIB_DIR"; fi
cc -O3 -std=gnu11 -Wall -Wextra -Werror -I"$voice" direct.c "$voice/effects.c" -o direct.test -L"${JACK_LIB_DIR:-$base/sonobus/lib}" -ljack -lm
./direct.test test
mv direct.test direct
