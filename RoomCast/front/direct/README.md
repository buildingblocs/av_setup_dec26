# Direct mic route

OBS's audio monitoring delayed the mic by about 168 ms on its way to the front PA, and the presenter heard it as an echo. On 17 December we started sending the mic around OBS monitoring instead. OBS still records it as before. The operator at the front confirmed clear speech right after the switch at 14:02:56. To start the route, follow [RoomCast/README.md](../../README.md#direct-mic).

## How it's wired

PipeWire taps the mic from OBS's USB input and feeds it to RoomCastDirect, a small JACK program that trims the level, compresses speech, applies whichever voice effect is selected and limits peaks. It follows the OBS mute button and fader (up to unity), so the operator still controls the mic from OBS. It goes quiet if OBS stops getting audio from the mic, or if the route script stops checking in. Laptop (HDMI) audio still goes through OBS as normal.

The combined mix feeds both the front PA and SonoBus. The Dell's headphone jack sits at 35%, with an 82% trim on RoomCast_AUX. OBS's own, delayed mic monitor is parked on `roomcast_pause`, a sink with nothing connected to it. Keep it that way, and don't turn on a second mic monitor on the Dell or in a receiver browser.

With the route running, the mic and the PA feed line up within one 256-sample block (5.3 ms at 48 kHz). The Dell's audio drivers add about 57 ms on top of that, and the PA and the air add more; see the [timing check](../../../docs/timing-check.md). Switching over didn't interrupt the recording.

## Running it

The service belongs to the OBS session it was started in and won't come back by itself after OBS restarts. Start it once the USB mic, HDMI audio, both OBS monitors, the mute watcher and SonoBus are all up. Keep the mic switch off and the PA low while it patches, and leave the mic unmuted in OBS.

To go back to plain OBS monitoring, stop it. The PA feed switches over straight away, and recording and streaming carry on.

```sh
systemctl --user stop roomcast-direct.service
```

When it stops, it disconnects its own ports, hands the monitor back to OBS and runs a cleanup hook. If it crashed instead, look at the audio graph with `pw-link -l`. Run `python3 -B route.py restore` only if the processor is gone but its connections are still there. Don't carry `live` or `monitor.json` over to another session, because the IDs in them only mean something in the session that wrote them.

## Self-test

`(source ./environment && ./direct test)` runs the processor on generated audio in memory and prints a single PASS line. It never connects to JACK, but it still loads the PipeWire JACK library from the RoomCast SonoBus folder, which `environment` points to. The processor is built from the same [voice code](../voice/) as the OBS filter.
