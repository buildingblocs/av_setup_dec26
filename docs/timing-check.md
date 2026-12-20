# RoomCast timing check

All times are Singapore time on 17 December 2026. The network sample ran from 14:07:21 to 14:09:21, and the other checks used shorter windows inside that period. The checks only read data: they added no overlays or test sounds, and restarted or rerouted nothing. See also the [project README](../README.md) and the [direct mic route](../RoomCast/front/direct/README.md).

## Network

| Measurement | Middle · .50 | Back · .135 |
|---|---:|---:|
| LAN replies | 480/480 | 480/480 |
| Median round trip | 5.04 ms | 5.18 ms |
| 95th percentile | 13.22 ms | 14.77 ms |
| Peak round trip | 40.9 ms | 79.8 ms |
| Mean absolute change between adjacent round trips | 3.32 ms | 4.83 ms |
| Replies above 50 ms | 0 | 5 |
| WebRTC and SonoBus linked | 121/121 checks | 121/121 checks |
| Video RTP packets sent | 98,724 | 98,724 |
| Video frames discarded by the server | 0 | 0 |

The server sent video and received RTCP reports in every one-second interval, including Back's five spikes. The Dell counted no new Ethernet drops or errors. Round trips measure the network only; the server doesn't report receiver playback time or downstream audio packet loss.

## Audio

At 13:53 the Dell's USB mic and AUX software taps were 168 ms apart. At 14:02:56 the operator switched the live mic to the [direct route](../RoomCast/front/direct/README.md) while OBS kept recording. Everything below was measured after the switch.

- The USB mic, room mix and front AUX software taps aligned to the same block in all 70 matched speech samples, leaving out quiet and ambiguous windows. One 256-frame block at 48 kHz lasts 5.33 ms.
- Across 822 paired Dell driver samples, the USB input queue had a median of 5.67 ms and the built-in AUX output queue 51.46 ms. Their combined median was 57.08 ms and the 95th percentile 57.54 ms. A second measurement with the timing taps removed gave 57.10 ms. These are queue estimates and leave out the PA, mic hardware outside the driver, and acoustic travel.
- PipeWire showed no new errors for the mic, direct processor, room mix, AUX or SonoBus in any valid sample. The HDMI capture node already showed one error in the first sample and added none.
- Middle ran on gigabit Ethernet with iMAX901HD HDMI at 48 kHz. Its active output reported a 512-frame buffer, 576-frame safety offset and 96-frame device latency. SonoBus received traffic in all 79 one-second intervals.
- The separate local RTSP audio stream trailed the USB mic by a median 87.9 ms over 32 matched windows, including the local test reader and decoder. The PAs played the direct mix and SonoBus, not this stream, so it doesn't describe what listeners heard.

## Video and recording

Reading the stream back from MediaMTX on the Dell gave 1920 × 1080 at about 60 fps over 2,263 frames, and no gap between frames exceeded 41.5 ms. Middle reported its external 1080p HDMI display online. The test reader used no display or speaker.

The MP4 had continuous timestamps for both tracks. The 135 seconds spanning the network test held 8,100 video frames and 6,750 decodable 20 ms Opus packets. Peak audio measured −11.1 dBFS.

## Limits

Each room was 11 m long, which sound crosses in about 32 ms, so that is roughly how far a neighbouring PA could lag before listeners heard an echo. The SonoBus jitter buffer was set to 25 ms on Middle and 50 ms on Back. We didn't measure the room speakers or projected images directly, so this check can't show the real offset between PAs once network and device buffers are added to those settings. To confirm end-to-end delay, room-to-room offsets or lip sync, record the source and each room's output against one clock.
