# RoomCast

RoomCast is the AV setup we built for Dec Conf (15–17 December 2026). The venue opened the partitions between three rooms, but each room kept its own projector and PA, so one presenter's slides and voice had to reach all three.

![Signal flow](docs/signal.svg)

Everything runs through a Dell laptop in the front room. The presenter's HDMI comes in through a USB capture card and the wireless mic through a USB audio adapter. OBS puts the slides on the front projector and streams them over the LAN, through MediaMTX, to a browser in each of the other two rooms. Sound takes its own route. The Dell plays the mic and laptop audio out of its headphone jack into the front PA, and SonoBus sends the same mix to the PAs in the middle and back rooms. OBS records the picture and sound on the Dell.

Each room is about 11 m long. At 343 m/s, sound from the front PA takes around 32 ms to reach the middle room and 64 ms to reach the back. If a room's own PA plays within that window, people hear one voice instead of an echo. We set the SonoBus jitter buffer to 25 ms in the middle room and 50 ms in the back.

The code is written for that venue, so to use it anywhere else you'll need to change the IP addresses, device names and audio outputs. Setup is in [RoomCast/README.md](RoomCast/README.md).

## How it went

To keep latency down we brought our own network, a Linksys MX4200 mesh with three nodes. That's where the 192.168.10.x addresses come from. Every computer was cabled to a node, and the nodes linked to each other wirelessly. The venue has a router in each room, and those might have worked too, but we didn't have time to try them.

We recorded seven sessions, about 14 h 37 min in all. The [timing check](docs/timing-check.md) has the network, audio and video readings from the last day.

## Repository layout

| Path | Contents |
|---|---|
| [RoomCast/front](RoomCast/front/) | Everything that runs on the Dell: desktop panel, web controller, receiver page, title slides, direct mic route, voice effects and OBS helpers |
| [RoomCast/obs](RoomCast/obs/) | OBS profile and scene collection |
| [RoomCast/linux](RoomCast/linux/) | Launcher, desktop entry and systemd user services |
| [RoomCast/tests](RoomCast/tests/) | Tests that run against simulated hardware |
| [docs](docs/) | Signal diagram and the 17 December timing check |
