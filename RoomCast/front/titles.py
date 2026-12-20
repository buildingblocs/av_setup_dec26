"""Loopback server (port 18990) for the OBS title-slide overlay. OBS polls it even while no title is shown."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from settings import ROOT
from slides import standby_mode, visible
import json
import time


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_GET(self):
        if self.headers.get('Host') != '%s:%s' % self.server.server_address:
            return self.send_error(403)
        if self.path == '/':
            data = (ROOT/'titles.html').read_bytes()
            kind = 'text/html; charset=utf-8'
        elif self.path in ('/status', '/status?slides=2'):
            mode = standby_mode()
            if self.path == '/status?slides=2':
                self.server.last_ready = time.monotonic()
            state = dict(standby=visible(mode), half=mode == 'half',
                         titlesReady=time.monotonic() - getattr(self.server, 'last_ready', -10) < 2)
            data = json.dumps(state).encode()
            kind = 'application/json'
        elif self.path in ('/dec-conf.jpg', '/halfslide.jpg'):
            data = (ROOT / self.path[1:]).read_bytes()
            kind = 'image/jpeg'
        else:
            return self.send_error(404)
        self.send_response(200)
        self.send_header('Cache-Control', 'no-store')
        self.send_header('Content-Type', kind)
        self.send_header('Content-Length', str(len(data)))
        self.end_headers()
        self.wfile.write(data)


if __name__ == '__main__':
    ThreadingHTTPServer(('127.0.0.1', 18990), Handler).serve_forever()
