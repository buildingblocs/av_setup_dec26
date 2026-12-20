# RoomCast setup

These steps follow the event's Ubuntu/KDE machine. Rehearse in a separate user account: the launcher rewrites the RoomCast OBS scene, changes sound routing and starts a LAN broadcast. Keep the mic switch off and PA inputs low.

## Build

You need GNU Make, GCC, Python 3 with NumPy, Flite with the CMU US RMS voice, OBS Studio Flatpak with libobs headers, and PipeWire's JACK library. The event used OBS 33.0.3. From the repository root, set `JACK_LIB_DIR` to the directory holding `libjack.so` and `libjack.so.0`:

```sh
make build JACK_LIB_DIR=/path/to/pipewire/jack
```

That builds the two OBS plugins (voice presets and black-frame detector), the direct mic processor and the voice preview library inside the checkout, and starts no services. The live mic filter in OBS and the direct mic processor share [the same voice code](front/voice/).

The event slides are [full](front/dec-conf.jpg) and [half](front/halfslide.jpg). To rebrand, also replace `front/standby-av.mp4`. The relay loops this 2-second clip whenever OBS isn't streaming, so the receiver browsers stay connected and switch to the live picture when OBS starts.

## Install

| Folder | Event location |
|---|---|
| [front](front/) | `~/.local/share/roomcast/` |
| [obs](obs/) | With OBS closed, merge `basic/` and the generated `plugins/` into `~/.var/app/com.obsproject.Studio/config/obs-studio/`. Back up existing profiles first. |
| [linux](linux/) | `bin/` to `~/.local/bin/`, `applications/` to `~/.local/share/applications/`, `systemd/` to `~/.config/systemd/user/` |

## Before the first launch

- Replace `@HOME@` with the operator's absolute home directory in the [OBS profile](obs/basic/profiles/RoomCast/basic.ini), [scene](obs/basic/scenes/RoomCast.json) and [desktop entry](linux/applications/local.roomcast.desktop). Check the recording destination and permissions.
- Under `~/.local/share/roomcast/`, supply MediaMTX (event version 1.22.1) as `bin/mediamtx`, SonoBus as `sonobus/bin/sonobus`, and PipeWire's JACK libraries in `sonobus/lib/`. The repository doesn't include them.
- Install PyQt6, GI with AT-SPI and GStreamer, Node.js, PipeWire, PulseAudio tools, ALSA tools, V4L2 tools and KDE display utilities. Keep OBS in English: the mute watcher reads its control labels.
- Replace `CARD_ID` in the copied files with your capture card's ID, or the whole `usb-MACROSILICON_Hagibis_CARD_ID` name for a different model. Check `/dev/v4l/by-id/`, `pactl list short sources` and `pactl list short sinks`. Match the display (`eDP-1`), [audio endpoints](front/aux.py), hardware encoder and [audio services](linux/systemd/) to your machine.
- The launcher expects wired `192.168.10.0/24`. Adjust the [room addresses](front/room_addresses.py) if needed. Run `systemctl --user daemon-reload`, then `systemctl --user enable roomcast-web.service`.

Ports: receiver page 8890, crew controller 8891, MediaMTX WebRTC setup 8889, media 8189, RTSP 8554, SonoBus group 10999 plus peer-to-peer audio. Keep them all on the crew LAN.

## Run a show

1. Turn the mic off and the PAs down, and wire every computer to the LAN. Plug the presenter's HDMI into the capture card, the capture card into a USB 3 port on the Dell, and the mic receiver into the USB audio adapter.
2. With OBS closed, run `~/.local/bin/roomcast panel`, then **Start server**, **Full slide** and **Launch OBS and go live**. The title slide covers only the picture: audio stays live.
3. Connect Middle and Back as described in [Receiver rooms](#receiver-rooms).
4. Start the [direct mic route](#direct-mic). Choose **Automatic** when the presenter is on, and start the OBS recording separately.

The crew controller at `http://192.168.10.19:8891/` gives any device on the LAN the same controls.

## Receiver rooms

Middle and Back each need a browser for the picture and SonoBus for the sound. Nothing from this repository runs on them.

1. Find the Dell's address. The RoomCast panel shows it in the receiver link (**Copy link** copies it), and so does the crew controller. `hostname -I` on the Dell also prints it. At the event it was `192.168.10.19`.
2. Open `http://<Dell address>:8890/screen/` in a browser and click **Full screen**. The page carries video only.
3. In SonoBus, click **Setup Audio** and choose the output that feeds the room's PA. On a Mac, also allow SonoBus Local Network access in System Settings.
4. Click **Connect…** and open the **Private Group** tab. Enter `<Dell address>:10999` as the connection server, `RoomCast-DecConf` as the group with no password, and the room's name as your name, then click **Connect to Group!**.
5. Mute your own input with the microphone button in the lower left corner. It turns red and crossed out.
6. On the **Front** user's strip, tap the receive jitter buffer, switch it from **Auto** to **Manual**, and drag it to 25 ms at Middle or 50 ms at Back.

## Direct mic

The [timing check](../docs/timing-check.md) shows why the Dell used a direct mic path, and [its README](front/direct/README.md) explains the routing. Start the route again every time OBS opens. The launcher and the route create `roomcast-obs` and `roomcast-direct` as temporary user services. First check that **front-connect.lua** is loaded in OBS, both source monitors are set to **Monitor and Output**, and the mic is unmuted in OBS with its physical switch off.

In the graphical session, check both helpers. Run a `systemd-run` command only for a helper that is inactive.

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

With both helpers active, check and start the route. If a check fails, keep the PA down and inspect the route. Never connect the isolated `roomcast_pause` monitor to a speaker.

```sh
cd "$app/direct" && python3 -B route.py check && ./start.sh
systemctl --user is-active roomcast-direct.service
python3 -B "$app/preflight.py"
```

Run the preflight with both receivers connected and a moving presenter picture. Look for **HDMI picture detected**, **USB mic → direct room mix**, and **video flowing** with **SonoBus linked** for each room. The controller's `/check` page shows the latest report; check its timestamp and rerun after any routing change. Confirm slide changes and the hardware mute in each room.

## Shutdown

Before closing OBS, lower the PA and run `systemctl --user stop roomcast-direct.service`, which restores standard OBS monitoring. Close OBS, then run `systemctl --user stop roomcast-web.service roomcast.service` to stop the controller and relay.

## Tests

Run these from the repository root in a disposable copy: the browser and control tests write temporary files and screenshots. They need `XDG_RUNTIME_DIR`, which a desktop session sets; over SSH or in CI, point it at a private temporary directory.

| Command | What runs | Extra requirements |
|---|---|---|
| `make check` | Startup, controls, room labels, USB reconnect, OBS Lua helper and voice levels | PyQt6, NumPy, GI, LuaJIT, Flite and Node.js |
| `make check-obs` | Synthetic mic and black frames on a private display | OBS Flatpak, Xvfb and `xauth` |
| `make check-browser` | Local fixture, layout, voice controls, titles and reconnect | Node.js 20+ with `playwright-core`, and Chrome at `/usr/bin/google-chrome` |

These targets use no venue endpoints. `tests/deployed.cjs` is separate: it takes a live controller URL as its argument.
