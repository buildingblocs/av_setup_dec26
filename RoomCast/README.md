# RoomCast setup

This is how the Dell was set up, on Ubuntu with KDE. Try it in a spare user account first, because the launcher rewrites the OBS scene, changes the sound routing and starts broadcasting on the LAN. Keep the mic off and the PAs down while you do.

## Build

You'll need make, gcc, Python 3 with NumPy, Flite with the CMU US RMS voice, the OBS Studio Flatpak with libobs headers (we used OBS 33.0.3), and PipeWire's JACK library. From the repo root, point `JACK_LIB_DIR` at the folder with `libjack.so` and `libjack.so.0`:

```sh
make build JACK_LIB_DIR=/path/to/pipewire/jack
```

This builds everything in place and doesn't install or start anything. You get the two OBS plugins (voice effects and a black-frame detector), the direct mic processor, and the library the panel uses to preview voices. The OBS mic filter and the direct mic processor share the same [voice code](front/voice/).

The title slides are [full](front/dec-conf.jpg) and [half](front/halfslide.jpg). If you rebrand, replace `front/standby-av.mp4` too. It's a 2-second clip the relay loops while OBS isn't streaming, which keeps the receiver browsers connected until the live picture arrives.

## Install

| Folder | Copy to |
|---|---|
| [front](front/) | `~/.local/share/roomcast/` |
| [obs](obs/) | `~/.var/app/com.obsproject.Studio/config/obs-studio/`, merging `basic/` and the built `plugins/` with OBS closed. Back up your own profiles first. |
| [linux](linux/) | `bin/` to `~/.local/bin/`, `applications/` to `~/.local/share/applications/`, `systemd/` to `~/.config/systemd/user/` |

## Before the first launch

- Replace `@HOME@` with the full path of your home folder in the [OBS profile](obs/basic/profiles/RoomCast/basic.ini), [scene](obs/basic/scenes/RoomCast.json) and [desktop entry](linux/applications/local.roomcast.desktop). OBS saves recordings there, so make sure it can write to it.
- Download MediaMTX (we used 1.22.1) to `bin/mediamtx` and SonoBus to `sonobus/bin/sonobus` under `~/.local/share/roomcast/`, and copy PipeWire's JACK libraries into `sonobus/lib/`. None of these are in the repo.
- Install PyQt6, GI with AT-SPI and GStreamer, Node.js, PipeWire, and the PulseAudio, ALSA, V4L2 and KDE display tools. Leave OBS in English, because the mute watcher reads its button labels.
- Find your capture card in `/dev/v4l/by-id/` and put its ID in place of `CARD_ID` in the copied files. If it's a different model, replace the whole `usb-MACROSILICON_Hagibis_CARD_ID` name. `pactl list short sources` and `pactl list short sinks` list the audio device names. On a different laptop you'll also need to change the display name (`eDP-1`), the [audio devices](front/aux.py), the hardware encoder and the [audio services](linux/systemd/).
- The launcher expects a wired `192.168.10.0/24` network. That was our own MX4200 mesh, so on any other network change the subnet in [settings.py](front/settings.py), [webcontrol.py](front/webcontrol.py) and [links.py](front/links.py), and the receivers' addresses in [room_addresses.py](front/room_addresses.py). When that's set, run `systemctl --user daemon-reload` and `systemctl --user enable roomcast-web.service`.

Keep these ports on the crew LAN: 8890 for the receiver page, 8891 for the crew controller, 8889 and 8189 for WebRTC, 8554 for RTSP, and 10999 for SonoBus, which also opens its own peer-to-peer audio ports.

## Run a show

1. Turn the mic off and the PAs down, and cable every computer to the LAN. Plug the presenter's HDMI into the capture card, the capture card into a USB 3 port on the Dell, and the mic receiver into the USB audio adapter.
2. With OBS closed, run `~/.local/bin/roomcast panel` and click **Start server**, **Full slide** and **Launch OBS and go live**. The title slide only covers the picture; the mic stays live.
3. Set up the middle and back rooms (see [Receiver rooms](#receiver-rooms)).
4. Start the [direct mic route](#direct-mic). Once the presenter is up, switch the slide to **Automatic**. Recording is separate, so start it in OBS.

You can also run the show from a phone or another laptop on the LAN at `http://192.168.10.19:8891/`.

## Receiver rooms

The middle and back rooms only need a browser for the picture and SonoBus for the sound.

1. Get the Dell's address from the receiver link in the RoomCast panel (**Copy link**) or the crew controller, or run `hostname -I` on the Dell. At the event it was `192.168.10.19`.
2. Open `http://<Dell address>:8890/screen/` in a browser and click **Full screen**. The page is video only; the sound comes through SonoBus.
3. In SonoBus, click **Setup Audio** and pick the output that goes to the room's PA. On a Mac, also give SonoBus Local Network access in System Settings.
4. Click **Connect…**, open the **Private Group** tab, and enter `<Dell address>:10999` as the connection server, `RoomCast-DecConf` as the group (no password) and the room's name as your name. Then click **Connect to Group!**.
5. Mute your own mic with the microphone button in the bottom left corner. It turns red with a line through it.
6. On the **Front** user's strip, tap the receive jitter buffer, switch it from **Auto** to **Manual**, and drag it to 25 ms in the middle room or 50 ms in the back.

## Direct mic

OBS monitoring delayed the mic by about 168 ms on its way to the front PA, which caused echo near the presenter, so the mic goes around it. [How it's wired](front/direct/README.md) and the [timing check](../docs/timing-check.md) have the details. The route doesn't survive an OBS restart, so start it again each time OBS opens. The launcher runs OBS as a temporary user service called `roomcast-obs`, and the route runs as `roomcast-direct`.

Before you start it, check that **front-connect.lua** is loaded in OBS, both audio sources are set to **Monitor and Output**, and the mic is unmuted in OBS with its hardware switch still off. Then, from the desktop session, check that both helper services are running, and start whichever one isn't:

```sh
app="$HOME/.local/share/roomcast"
systemctl --user is-active roomcast-front-connect roomcast-monitor-mutes
systemd-run --user --collect --unit=roomcast-front-connect \
  -p PartOf=roomcast-obs.service -p After=roomcast-obs.service \
  --working-directory="$app" /usr/bin/python3 -Bu "$app/front_connect.py"
systemd-run --user --collect --unit=roomcast-monitor-mutes \
  -p PartOf=roomcast-obs.service -p After=roomcast-obs.service \
  -p Restart=on-failure -p RestartSec=2s --working-directory="$app" \
  /usr/bin/python3 -Bu "$app/direct/mutes.py"
```

Then check and start the route. If the check fails, leave the PA down and sort out the routing before trying again. Never connect the `roomcast_pause` monitor to a speaker.

```sh
cd "$app/direct" && python3 -B route.py check && ./start.sh
systemctl --user is-active roomcast-direct.service
python3 -B "$app/preflight.py"
```

Run the preflight once both receivers are connected and the presenter's screen shows something moving. You want **HDMI picture detected**, **USB mic → direct room mix**, and **video flowing** and **SonoBus linked** for each room. The controller's `/check` page shows the latest report. Run the preflight again after any routing change. Then walk the rooms, change a slide and flip the mic's mute switch, and check that each room follows.

## Shutdown

Before you close OBS, turn the PA down and stop the direct route with `systemctl --user stop roomcast-direct.service`, which hands the mic back to OBS monitoring. Then close OBS and stop the controller and relay with `systemctl --user stop roomcast-web.service roomcast.service`.

## Tests

Run the tests from the repo root, ideally in a throwaway copy, since they leave temporary files and screenshots behind. They need `XDG_RUNTIME_DIR` set. A desktop session sets it for you; over SSH or in CI, point it at a private temporary folder.

| Command | What it tests | Needs |
|---|---|---|
| `make check` | Startup, the controls, room labels, capture card replugging, the OBS Lua script and voice levels | PyQt6, NumPy, GI, LuaJIT, Flite and Node.js |
| `make check-obs` | The OBS plugins, with a fake mic and black frames on a hidden display | OBS Flatpak, Xvfb and `xauth` |
| `make check-browser` | The web pages against a local mock: layout, voice controls, titles and reconnecting | Node.js 20+ with `playwright-core`, and Chrome at `/usr/bin/google-chrome` |

None of these touch the venue network. `tests/deployed.cjs` is the exception: give it a live controller URL to test against.
