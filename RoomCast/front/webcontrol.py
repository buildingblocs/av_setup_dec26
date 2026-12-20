"""Crew controller on port 8891 for the venue LAN. Importing this module starts nothing."""
import http.client
import ipaddress
import json
import os
import re
import socket
import subprocess
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import control
import links
import slides
from room_addresses import ROOMS, PHONE
import sonobus_sender as sono
import voice
from settings import ROOT, RUN, network, read_status

PORT = 8891
VENUE = ipaddress.ip_network('192.168.10.0/24')
FILES = {
    '/': ('remote.html', 'text/html; charset=utf-8'),
    '/remote.js': ('remote.js', 'text/javascript; charset=utf-8'),
    '/remote.css': ('remote.css', 'text/css; charset=utf-8'),
    '/full.jpg': ('dec-conf.jpg', 'image/jpeg'),
    '/half.jpg': ('halfslide.jpg', 'image/jpeg'),
}


class Conflict(Exception):
    """A valid request that should not be applied in this state."""


def require(ok, why='The controls changed. Review the current settings and try again.'):
    if not ok:
        raise Conflict(why)


def overlay_ready():
    conn = http.client.HTTPConnection('127.0.0.1', 18990, timeout=.35)
    try:
        conn.request('GET', '/status')
        return json.loads(conn.getresponse().read()).get('titlesReady') is True
    except (OSError, ValueError, http.client.HTTPException):
        return False
    finally:
        conn.close()


def obs_info():
    # Inspect OBS output handles without exposing any paths or media.
    result = subprocess.run(['pgrep', '-u', str(os.getuid()), '-x', 'obs'],
                            capture_output=True, text=True, timeout=1)
    if result.returncode == 1:
        return False, False
    result.check_returncode()
    for pid in result.stdout.split():
        try:
            for fd in (Path('/proc') / pid / 'fd').iterdir():
                try:
                    if not os.readlink(fd).lower().endswith(('.mp4', '.mkv', '.mov', '.flv', '.ts')):
                        continue
                    flags = (fd.parent.parent / 'fdinfo' / fd.name).read_text()
                    if int(re.search(r'^flags:\s+(\d+)', flags, re.M)[1], 8) & os.O_ACCMODE:
                        return True, True
                except (OSError, TypeError):
                    continue
        except OSError:
            continue
    return True, False


def get_links(ip):
    video = links.video_links(ip)
    audio = links.sono_links(ip)
    peers = (video or set()) | set(audio or {})
    peers.discard(PHONE)
    rooms = []
    for peer in sorted(peers, key=ipaddress.ip_address):
        name = ROOMS.get(peer, 'Receiver')
        rooms.append(dict(name=name, ip=peer,
                          video=peer in video if video is not None else None,
                          audio=peer in audio if audio is not None else None))
    return rooms, video is not None


class Controller:
    def __init__(self, ip):
        self.ip = ip
        self.lock = threading.Lock()
        self.expires = 0

    def state(self, fresh=False):
        s = read_status()
        online = s.get('ip') == self.ip and s.get('lan') == str(VENUE)
        if fresh or time.monotonic() >= self.expires:
            self.obs, self.rec = obs_info()
            self.ready = self.obs and online and overlay_ready()
            self.rooms, self.known = get_links(self.ip) if online else ([], False)
            self.expires = time.monotonic() + 1.25
        current = voice.exchange() if self.obs else None
        linked = sono.READY.is_file()
        mode = slides.standby_mode()
        state = s['state'] if online or s['state'] == 'Stopped' else 'Waiting'
        setup = []
        if not self.obs and state in ('Standby', 'Stopped'):
            setup.append('launch')
            setup.append('start' if state == 'Stopped' else 'stop')
            if not linked:
                setup.append('soundcheck')
        return dict(state=state, obs=self.obs, recording=self.rec, online=online,
                    titles=self.ready and online, slide=mode, showing=slides.visible(mode),
                    rooms=self.rooms, known=self.known,
                    receiver=f"http://{self.ip}:8890/screen/" if online else '',
                    linked=linked, receiving=sono.receiving(), setup=setup, names=voice.NAMES,
                    voice=current._asdict() if current else None)

    def execute(self, request):
        if type(request) is not dict or set(request) != {'action', 'value', 'before'}:
            raise ValueError
        action, value, before = (request[k] for k in ('action', 'value', 'before'))
        if action == 'slide':
            if value not in slides.MODES or before not in slides.MODES:
                raise ValueError
            s = self.state(True)
            require(s['online'] and s['obs'], 'Open RoomCast in OBS first.')
            require(s['titles'] or value in ('off', 'auto'), 'The title overlay is not ready.')
            require(before == s['slide'])
            if before != value:
                slides.standby(value, expected=before)
        elif action == 'voice':
            for pair in (value, before):
                if (type(pair) is not list or len(pair) != 2 or any(type(x) is not int for x in pair)
                        or not 0 <= pair[0] < len(voice.NAMES) or not 1 <= pair[1] <= 100):
                    raise ValueError
            current = voice.exchange()
            require(current and [current.mode, current.strength] == before)
            require(value[0] < current.effect_count and (current.receiving or value[0] == 0),
                    'The USB mic filter is unavailable.')
            if value != before:
                applied = voice.exchange(tuple(value))
                require(applied and [applied.mode, applied.strength] == value,
                        'The filter did not accept that voice.')
        elif action == 'setup':
            if value not in ('start', 'stop', 'launch', 'soundcheck'):
                raise ValueError
            s = self.state(True)
            require(before == s['state'] and value in s['setup'],
                    'This action is unavailable in the current session.')
            require(network()[1] == self.ip)
            require(not control.obs_running() and read_status()['state'] == s['state'])
            if value in ('start', 'stop'):
                control.service(value)
            elif value == 'launch':
                control.launch_obs()
            else:
                control.audio_standby()
        else:
            raise ValueError
        self.expires = 0 if action != 'voice' else self.expires
        return self.state()


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def setup(self):
        self.request.settimeout(3)
        super().setup()

    def reply(self, status, data, kind='application/json'):
        if kind == 'application/json':
            data = json.dumps(data, separators=(',', ':')).encode()
        extra = {}
        if kind == 'audio/wav':
            extra['Accept-Ranges'] = 'bytes'
            match = re.fullmatch(r'bytes=([0-9]{1,9})-([0-9]{0,9})', self.headers.get('Range', ''))
            if match:
                size = len(data)
                start = int(match[1])
                end = min(int(match[2]), size - 1) if match[2] else size - 1
                if start > end:
                    extra['Content-Range'] = f'bytes */{size}'
                    status, data = 416, b''
                else:
                    extra['Content-Range'] = f'bytes {start}-{end}/{size}'
                    status, data = 206, data[start:end+1]
        self.send_response(status)
        for key, value in extra.items():
            self.send_header(key, value)
        self.send_header('Cache-Control', 'no-store')
        self.send_header('Content-Type', kind)
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('X-Frame-Options', 'DENY')
        self.send_header('Referrer-Policy', 'no-referrer')
        self.send_header('Cross-Origin-Resource-Policy', 'same-origin')
        self.send_header('Content-Security-Policy', "default-src 'self'; frame-ancestors 'none'; "
                         "object-src 'none'; base-uri 'none'; form-action 'none'")
        self.send_header('Content-Length', str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def dispatch(self):
        host = '%s:%d' % self.server.server_address
        post = self.command == 'POST'
        if (self.headers.get_all('Host') != [host] or self.headers.get('Sec-Fetch-Site') == 'cross-site'
                or (post and (self.headers.get_all('Origin') != ['http://' + host]
                              or self.headers.get('X-RoomCast') != '1'
                              or self.headers.get_content_type() != 'application/json'))):
            return self.reply(403, {'error': 'Use the controller link on the venue LAN.'})
        if not post and self.path == '/check':
            report = RUN / 'preflight.txt'
            try:
                if time.time()-report.stat().st_mtime < 7200:
                    return self.reply(200, report.read_bytes(), 'text/plain; charset=utf-8')
            except FileNotFoundError:
                pass
            return self.reply(200, b'No recent RoomCast check.', 'text/plain; charset=utf-8')
        if not post and self.path in FILES:
            name, kind = FILES[self.path]
            return self.reply(200, (ROOT / name).read_bytes(), kind)
        if self.path != ('/command' if post else '/state'):
            return self.reply(404, {'error': 'Unknown page.'})
        if post:
            length = self.headers.get('Content-Length', '')
            if ('Transfer-Encoding' in self.headers or not re.fullmatch('[0-9]{1,3}', length)
                    or len(self.headers.get_all('Content-Length')) != 1 or not 0 < int(length) <= 512):
                return self.reply(400, {'error': 'Invalid request size.'})
            data = self.rfile.read(int(length))
            if len(data) != int(length):
                return
            request = json.loads(data)
        controller = self.server.controller
        if not controller.lock.acquire(timeout=.8):
            return self.reply(503, {'error': 'Another command is running.'})
        try:
            result = controller.execute(request) if post else controller.state()
        finally:
            controller.lock.release()
        self.reply(200, result)

    def do_GET(self):
        try:
            self.dispatch()
        except (BrokenPipeError, ConnectionResetError, socket.timeout):
            pass
        except (ValueError, RecursionError):
            self.reply(400, {'error': 'Invalid control request.'})
        except Conflict as e:
            self.reply(409, {'error': str(e)})
        except Exception as e:
            print('Control unavailable:', type(e).__name__, flush=True)
            self.reply(503, {'error': 'Check RoomCast on the Dell.'})

    do_POST = do_GET


class Server(ThreadingHTTPServer):
    def __init__(self, address, lan, controller):
        self.lan = lan
        self.controller = controller
        self.slots = threading.BoundedSemaphore(16)
        super().__init__(address, Handler)

    def verify_request(self, request, address):
        return ipaddress.ip_address(address[0]) in self.lan and self.slots.acquire(blocking=False)

    def process_request_thread(self, request, address):
        try:
            super().process_request_thread(request, address)
        finally:
            self.slots.release()


def run():
    while True:
        link = network()
        if not link or link[2] != str(VENUE) or ipaddress.ip_address(link[1]) not in VENUE:
            time.sleep(3)
            continue
        ip = link[1]
        with Server((ip, PORT), VENUE, Controller(ip)) as server:
            print(f'RoomCast controller http://{ip}:{PORT}/', flush=True)
            server.timeout = 1
            next_check = time.monotonic() + 2
            while True:
                server.handle_request()
                if time.monotonic() >= next_check:
                    if link != network():
                        break
                    next_check = time.monotonic() + 2


if __name__ == '__main__':
    run()
