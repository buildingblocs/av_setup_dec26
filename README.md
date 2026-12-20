# RoomCast

RoomCast ran the AV for Dec Conf, 15–17 December 2026. The venue's partitions opened three rooms into one another, and each room kept its own projector and PA. Every seat had to see the presenter's slides and hear the mic.

![Signal flow](docs/signal.svg)

The presenter's laptop and the wireless mic went into the Front Linux laptop, a Dell. Laptop HDMI ran through a USB capture card into OBS, which drove the Front projector and streamed through MediaMTX (WebRTC) to a muted browser on the Middle Mac and the Back Windows PC. The mic and the laptop's HDMI sound left the Dell's headphone jack for the Front PA, and SonoBus carried the same mix to the Middle and Back PAs. OBS recorded the picture, mic and HDMI sound on the Dell.

Each room was 11 m long, which sound crosses in about 32 ms (at 343 m/s), so a neighbouring room's PA could lag by about that much before listeners heard it as an echo. We set the SonoBus jitter buffer to 25 ms on Middle and 50 ms on Back, inside the roughly 32 ms and 64 ms that sound from the Front takes to reach each room.

The code is set up for that venue, so expect to change addresses, device IDs and audio outputs before reusing it. [RoomCast/README.md](RoomCast/README.md) covers setup, and [docs/timing-check.md](docs/timing-check.md) has the measured timings.

## At the event

Each computer was wired to a mesh node, and the nodes linked wirelessly. In a two-minute check on 17 December, both receivers stayed connected and the server discarded no video frames. We didn't measure playback delay at the seats.

The seven recordings add up to about 14 h 37 min, counting the corrected morning take once.

## Repository layout

| Path | Contents |
|---|---|
| [RoomCast/front](RoomCast/front/) | Desktop panel, web controller, receiver page, title slides, direct mic route, voice presets and OBS helpers for the Dell |
| [RoomCast/obs](RoomCast/obs/) | OBS profile and scene collection |
| [RoomCast/linux](RoomCast/linux/) | Launcher, desktop entry and systemd user services |
| [RoomCast/tests](RoomCast/tests/) | Simulated controller, browser, audio and reconnection tests |
| [docs](docs/) | Signal diagram and the 17 December timing check |
