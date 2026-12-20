# Timing check, 17 December 2026

We took these readings on the last afternoon while the show was running, either side of moving the mic to the [direct route](../RoomCast/front/direct/README.md) at 14:02:56. We only watched, without test tones, restarts or routing changes. Times are Singapore time. The network readings cover two minutes, from 14:07:21 to 14:09:21.

## Network

Both receivers answered every ping and kept their video and SonoBus links the whole time. Back had five pings over 50 ms, and video and RTCP reports kept flowing every second through all five.

| | Middle (.50) | Back (.135) |
|---|---:|---:|
| Pings answered | 480/480 | 480/480 |
| Median round trip | 5.04 ms | 5.18 ms |
| 95th percentile | 13.22 ms | 14.77 ms |
| Worst | 40.9 ms | 79.8 ms |
| Pings over 50 ms | 0 | 5 |
| Jitter (average change between pings) | 3.32 ms | 4.83 ms |
| Video and SonoBus linked | 121/121 checks | 121/121 checks |
| Video packets sent | 98,724 | 98,724 |
| Video frames dropped by the relay | 0 | 0 |

The Dell's network port logged no new errors. Ping times only cover the network. They don't show how long each receiver took to put a frame on screen, or whether any SonoBus audio went missing on the way.

## Mic delay

At 13:53, before the switch, the mic reached the front PA output 168 ms after it came in, measured in software on the Dell. Once the direct route was live, the mic input, room mix and front PA feed landed in the same 256-frame block (5.33 ms at 48 kHz) in all 70 speech samples we compared. We skipped quiet or unclear stretches.

That's only the software. The Dell's drivers buffer audio too. Across 822 samples, the USB input held a median of 5.67 ms and the headphone output 51.46 ms, 57.08 ms together, with a 95th percentile of 57.54 ms. Measuring again with our timing taps removed gave 57.10 ms, so the taps weren't adding delay. The mic's own hardware, the PA and the distance to each listener come on top.

The middle room's Mac was on gigabit Ethernet. Its HDMI output (iMAX901HD at 48 kHz) reported 512 + 576 + 96 frames of latency, about 25 ms of its own, and SonoBus delivered audio there for all 79 seconds we sampled. PipeWire logged no new errors on the mic, the direct processor, the room mix, the headphone output or SonoBus. The capture card's audio input had one error from before we started and none after.

The relay also carries its own copy of the audio. Read back on the Dell, it trailed the mic by a median 87.9 ms over 32 windows, a figure that includes our test reader and decoder. Nobody listened to it, because the PAs got their sound from the direct mix and SonoBus.

## Video and recording

Over 2,263 frames read back on the Dell, the stream ran at 1920 × 1080 and about 60 fps, and no gap between frames was longer than 41.5 ms. The middle room's Mac saw its HDMI display at 1080p.

The 135 seconds of recording around the check hold all 8,100 video frames and 6,750 audio packets of 20 ms each, so neither track has a gap. Audio peaked at −11.1 dBFS.

## What this doesn't cover

We didn't measure anything in the rooms themselves. Sound crosses each 11 m room in about 32 ms, and SonoBus held the middle and back rooms back by 25 ms and 50 ms, but network and device buffering add to that, so we don't know the real offset between PAs. To find it, record the front mic and each room's PA against the same clock.
