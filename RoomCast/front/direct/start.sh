#!/bin/bash
set -eu
cd "$(dirname "$0")"
w=$(pwd)
python3 -Bu route.py check
systemd-run --user --collect --unit=roomcast-direct --working-directory="$w" \
 --property=BindsTo=roomcast-obs.service --property=After=roomcast-obs.service \
 --property="ExecStopPost=/usr/bin/python3 -Bu $w/route.py restore" \
 --property=KillMode=mixed --property=TimeoutStopSec=5s /usr/bin/python3 -Bu "$w/route.py" start
