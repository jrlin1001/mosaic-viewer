"""Private loopback transport. Only the owner can write a file or stop the session."""
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import re
import secrets
import threading
from urllib.request import Request, build_opener, ProxyHandler

from .storage import require



def request(url, op, args):
    require(re.fullmatch(r'http://127\.0\.0\.1:[0-9]{1,5}/[A-Za-z0-9_-]{32}/', url),
            'Expected a private Mosaic Viewer session URL.')
    data = json.dumps(dict(op=op, args=args), allow_nan=False).encode()
    req = Request(url+'rpc', data=data, headers={'Content-Type':'application/json'})
    with build_opener(ProxyHandler({})).open(req, timeout=35) as r:
        body = json.load(r)
    if 'error' in body:
        raise ValueError(body['error'])
    return body['data']


class Session(ThreadingHTTPServer):
    def __init__(self, viewer):
        super().__init__(('127.0.0.1', 0), Handler)
        self.viewer = viewer
        self.host = '127.0.0.1:' + str(self.server_port)
        self.route = '/' + secrets.token_urlsafe(24) + '/'
        self.url = 'http://' + self.host + self.route
        self.condition = threading.Condition()
        self.task = self.reply = None
        self.closed = False
        threading.Thread(target=self.serve_forever, daemon=True).start()

    def exchange(self, apply=None):
        cond = self.condition
        with cond:
            self.task = dict(id=secrets.token_hex(12), apply=apply)
            self.reply = None
            cond.notify_all()
            try:
                cond.wait_for(lambda: self.reply or self.closed, 12)
                if not self.reply:
                    raise TimeoutError('Open the session URL in one browser tab and retry.')
                if 'error' in self.reply:
                    raise ValueError(self.reply['error'])
                return self.reply['data']
            finally:
                self.task = None

    def close(self):
        with self.condition:
            self.closed = True
            self.condition.notify_all()
        self.shutdown()
        self.server_close()


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass  # Never log a capability URL.

    def send(self, mime, data):
        self.send_response(200)
        self.send_header('Content-Type', mime)
        self.send_header('Cache-Control', 'no-store')
        self.send_header('Referrer-Policy', 'no-referrer')
        self.send_header('X-Frame-Options', 'DENY')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.end_headers()
        if data is not None:
            try:
                self.wfile.write(data)
            except ConnectionError:
                pass  # Browser closed during a long poll.

    def route(self):
        s = self.server
        if self.headers.get('Host') == s.host and self.path.startswith(s.route):
            return self.path[len(s.route):]

    def do_GET(self):
        route = self.route()
        if route == '':
            v = self.server.viewer
            self.send('text/html; charset=utf-8', None)
            try:
                v._story.render(self.wfile, v._ex)
            except (OSError, ValueError):
                self.close_connection = True
        else:
            self.send_error(404)

    def do_POST(self):
        route, s = self.route(), self.server
        if (route not in ('poll','reply','rpc') or self.headers.get_content_type() != 'application/json'
                or self.headers.get('Origin') not in (None, 'http://'+s.host)):
            self.send_error(403)
            return
        try:
            n = int(self.headers.get('Content-Length','0'))
            require(0 < n <= 16_000_000, 'Invalid payload size.')
            body = json.loads(self.rfile.read(n))
            if route == 'rpc':
                response = dict(data=s.viewer._call(body['op'], body['args']))
            else:
                cond = s.condition
                with cond:
                    if route == 'poll':
                        cond.wait_for(lambda: s.closed or (s.task and not s.task.get('sent')), 4)
                        response = {}
                        if s.task and not s.task.get('sent'):
                            s.task['sent'] = True
                            response = s.task.copy()
                    else:
                        if s.task and s.task['id'] == body['id']:
                            s.reply = body
                            cond.notify_all()
                        response = {}
        except (ValueError, TypeError, KeyError, OSError, IndexError) as err:
            response = dict(error=str(err))
        self.send('application/json', json.dumps(response, allow_nan=False).encode())
