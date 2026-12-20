# Direct mic route

We added this route on 17 December 2026 to fix echo near the presenter. The steps to start it are in [RoomCast/README.md](../../README.md#direct-mic).

After the switch at 14:02:56 Singapore time, the operator confirmed clear speech at Front. The Dell headphone jack stays at 35% and the RoomCast_AUX playback trim at 82%. Do not enable a second mic monitor on the Dell or in a receiver browser.

## Routing

OBS still records the USB mic and HDMI audio. For the room feed, the mic branches off the PipeWire tap on OBS's mono USB input into RoomCastDirect, which applies the matched input trim, speech compression, the current RoomCast voice preset and a peak limiter. The processor follows the OBS mic mute, the mic fader up to unity, and the hardware mic signal. HDMI playback stays on the original OBS route.

The shared stereo mix feeds the Front AUX and SonoBus. Only the delayed OBS mic playback goes to the isolated `roomcast_pause` sink, and that sink must stay disconnected from speakers.

Before the change, the Dell's mic-to-AUX software delay measured about 168 ms; afterwards input and monitor aligned within one processing block (256 frames at 48 kHz). Neither figure includes device latency, PA processing, remote buffers or acoustic travel. The MP4's audio timestamps stayed continuous across the change. On the event LAN, the latest preflight report was at `http://192.168.10.19:8891/check`.

## Session behaviour

The service follows the running OBS session and does not restart by itself when OBS relaunches. Before starting it, wait for the USB mic, HDMI audio, both OBS monitors, the mute watcher and SonoBus. Keep the physical mic switch off and the PA low while patching, and leave the USB mic channel unmuted in OBS.

To go back to standard OBS monitoring, stop the unit. The PA feed changes briefly, but OBS recording and streaming are unaffected.

```sh
systemctl --user stop roomcast-direct.service
```

On stop, the service disconnects its ports before moving the OBS return back, and a cleanup hook runs on exit. After an abnormal stop, inspect the graph with `pw-link -l`. Run `python3 -B route.py restore` only if the direct processor has exited and stale state remains. Never copy `live` or `monitor.json` into a future session: they hold runtime IDs.

## Self-test

`(source ./environment && ./direct test)` runs the processor on in-memory audio without opening a JACK client and prints one PASS line. The environment file points the loader at the PipeWire JACK library in the RoomCast SonoBus directory. The processor builds from the same [voice code](../voice/) as the OBS filter.
