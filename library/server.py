"""Offline browser launcher for one workstation. No third-party dependencies."""
import argparse
import base64
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import sqlite3
import sys
import tempfile
import webbrowser
from threading import Lock
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import unquote, urlsplit

from catalog import Catalog, status
from folder_import import FolderImport
from storage import Storage, startup
from sharing import Sharing
from live import Live
from batch import Rendering
from reset import reset, review

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT / 'tools'))
from mosaic import collect, encode
import partial
import profiles

STATIC = {'': ('index.html', 'text/html'), 'app.js': ('app.js', 'text/javascript'),
          'render.js': ('render.js', 'text/javascript'),
          'contrast.css': ('../tools/contrast.css', 'text/css'),
          'ome.js': ('ome.js', 'text/javascript'),
          'live.js': ('live.js', 'text/javascript'),
          'sharing.js': ('sharing.js', 'text/javascript'),
          'online.js': ('online.js', 'text/javascript'),
          'style.css': ('style.css', 'text/css'), 'crc.jpg': ('crc.jpg', 'image/jpeg'),
          'kidney.jpg': ('kidney.jpg', 'image/jpeg')}
TYPES = {'.jpg': 'image/jpeg', '.jpeg': 'image/jpeg', '.png': 'image/png', '.webp': 'image/webp'}


def browse(folder=False):
    if os.name == 'nt':
        from picker import choose, choose_folder
        return choose_folder() if folder else choose()
    try:
        from tkinter import Tk, filedialog
        win = Tk()
        win.withdraw()
        try:
            if folder:
                return filedialog.askdirectory(parent=win, mustexist=True, title='Import Mosaic stories') or ''
            return list(filedialog.askopenfilenames(parent=win, title='Link to Mosaic Library'))
        finally:
            win.destroy()
    except Exception as exc:
        raise ValueError('Native picker unavailable. Paste full paths below.') from exc


def viewer(row, server, engine=False):
    """Only use our trusted viewer. User stories supply data, never executable HTML."""
    template = (ROOT / 'index.html').read_text(encoding='utf8')
    start = template.index('>', template.index('<script id="payload"')) + 1
    end = template.index('</script>', start)
    boot = {}
    if not engine:
        p = Path(row['path'])
    if not engine and row['kind'] == 'Exhibit':
        if p.stat().st_size > 16_000_000:
            raise ValueError('Exhibit manifest is too large.')
        d = json.loads(p.read_text(encoding='utf-8-sig'))
        tiles = collect(d, p.parent)
        d['MosaicExtensions'] = {k: f.suffix[1:] for k, (_, f) in tiles.items()}
        server.tiles[row['id']] = {name for name, _ in tiles.values()}
        boot = {'exhibit': d, 'linked': True}
    # The export shell is captured during the original script, before the bridge is parsed.
    template = template[:start] + encode(boot) + template[end:]
    hook = 'try{\n const opening=minervaOpening(boot.exhibit,location.hash);'
    if hook not in template:
        raise ValueError('Use the bundled Mosaic Viewer 2.5.0.')
    template = template.replace(hook, 'if(boot.exhibit)'+hook)
    if engine:
        engine_js = (HERE/'engine.js').read_text(encoding='utf8')
        return template.replace('</body></html>', '<script>'+engine_js+'</script></body></html>')
    info = dict(rendering=not server.live.collaborator and not row['id'].startswith('shared-'),
                kind=row['kind'], name=p.name, size=row['bytes'], stamp=str(row['stamp']),hasPreview=bool(row['thumb'] and (row['id'].startswith('shared-') or row['details'])))
    bridge = (HERE / 'bridge.js').read_text(encoding='utf8').replace('/*RECORD*/', encode(info))
    # Only the same-origin master preview route allows embedding.
    template = template.replace("default-src 'none';", "default-src 'none'; frame-src 'self';", 1)
    return template.replace('</body></html>', '<script>'+bridge+'</script></body></html>')


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass  # Do not log session URLs or local paths.

    def headers_for(self, kind, length, code=200, attachment=None):
        self.send_response(code)
        self.send_header('Content-Type', kind)
        self.send_header('Content-Length', str(length))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Content-Type-Options', 'nosniff')
        internal = self.path == self.server.prefix+'engine' or self.path.endswith('/preview-frame')
        self.send_header('X-Frame-Options', 'SAMEORIGIN' if internal else 'DENY')
        self.send_header('Referrer-Policy', 'no-referrer')
        self.send_header('Cross-Origin-Resource-Policy', 'same-origin')
        if attachment:
            self.send_header('Content-Disposition', f'attachment; filename="{attachment}"')
        self.end_headers()

    def reply(self, data, kind='application/json', code=200):
        if kind == 'application/json':
            data = encode(data)
        if isinstance(data, str):
            data = data.encode('utf8')
            kind += '; charset=utf-8'
        self.headers_for(kind, len(data), code)
        self.wfile.write(data)

    def send_path(self, path, kind, attachment=None):
        with path.open('rb') as f:
            self.headers_for(kind, os.fstat(f.fileno()).st_size, attachment=attachment)
            shutil.copyfileobj(f, self.wfile, length=256*1024)

    def dispatch(self):
        server = self.server
        cat = server.catalog
        path = unquote(urlsplit(self.path).path)
        if self.headers.get('Host') != server.host or not path.startswith(server.prefix):
            return self.reply('Not found', 'text/plain', 404)
        route = path[len(server.prefix):]
        if self.command == 'POST':
            if self.headers.get('Origin') != 'http://'+server.host:
                return self.reply('Request blocked', 'text/plain', 403)
            length = int(self.headers.get('Content-Length', '0'))
            if route == 'save-story' and self.headers.get_content_type() == 'application/octet-stream':
                info = json.loads(unquote(self.headers.get('X-Mosaic-Story', '')))
                with server.transfer:
                    return self.reply(server.storage.receive(self.rfile, length, info))
            if self.headers.get_content_type() != 'application/json':
                return self.reply('Request blocked', 'text/plain', 403)
            if not 0 < length <= (12_000_000 if route in ('render','profiles') else 512000):
                raise ValueError('Request too large.')
            args = json.loads(self.rfile.read(length))
            if route == 'profiles':
                return self.reply(profiles.command(server,args))
            if route == 'render':
                return self.reply(server.rendering.command(args))
            if route == 'live':
                return self.reply(server.live.command(args))
            if route == 'reset':
                return self.reply(reset(server, args))
            if route == 'sharing':
                if server.live.collaborator and (args.get('publish') or args['action'] not in ('connect','discover')):
                    raise ValueError('Publishing is disabled in the collaborator edition.')
                return self.reply(server.sharing.command(args))
            if route == 'settings':
                if server.live.collaborator:
                    raise ValueError('Collaborator storage stays local.')
                if not server.sharing.lock.acquire(False):
                    raise ValueError('Finish the batch or publication before changing storage.')
                try:
                    return self.reply(server.storage.configure(args))
                finally:
                    server.sharing.lock.release()
            if route == 'browse':
                return self.reply(browse(args.get('folder', False)))
            if route == 'folder':
                return self.reply(server.folders.command(args))
            if route == 'examples':
                result = []
                for path, title, thumb in [('exhibit.json', 'CRC01 · Colorectal carcinoma', 'crc.jpg'),
                                           ('tutorial/XT344.html', 'XT344 · Kidney xenograft', 'kidney.jpg')]:
                    key, = cat.update('add', dict(paths=[str(ROOT / path)], dataset=args.get('dataset')))
                    with cat.connection() as db:
                        db.execute('UPDATE images SET thumb=?,title=? WHERE id=? AND thumb IS NULL',
                                   ((HERE / thumb).read_bytes(), title, key))
                    result.append(key)
                return self.reply(result)
            if route == 'preview':
                data = base64.b64decode(args['data'], validate=True)
                if not data.startswith(b'\xff\xd8') or len(data)>200000:
                    raise ValueError('Invalid preview.')
                with cat.connection() as db:
                    db.execute('UPDATE images SET thumb=?,details=? WHERE id=? AND stamp=?',
                               (data, args['details'][:2400], args['id'], args['stamp']))
                return self.reply(True)
            return self.reply(cat.update(route, args))
        if route in STATIC:
            file, kind = STATIC[route]
            return self.send_path(HERE/file, kind)
        if route == 'settings':
            return self.reply(dict(server.storage.locations(),collaborator=server.live.collaborator))
        if route == 'reset':
            return self.reply(review(server.storage))
        if route == 'engine':
            return self.reply(viewer(None, server, engine=True), 'text/html')
        if route == 'live':
            return self.reply(server.live.info())
        if route == 'shared-view':
            return self.reply(server.live.view())
        if route == 'state':
            return self.reply(cat.state())
        if route == 'backup':
            with tempfile.TemporaryDirectory() as folder:
                dest = Path(folder)/'catalog.sqlite'
                backup = sqlite3.connect(dest)
                try:
                    with cat.connection() as db:
                        db.backup(backup)
                finally:
                    backup.close()
                return self.send_path(dest, 'application/octet-stream', 'Mosaic-catalog.sqlite')
        match = re.fullmatch(r'view/([a-z0-9-]+)/(.*)', route)
        if match:
            key, item = match.groups()
            row = server.live.image(key) if key.startswith('shared-') else cat.image(key)
            if item == 'thumbnail' and row['thumb']:
                return self.reply(row['thumb'], 'image/jpeg')
            if status(row) != 'Available':
                raise ValueError('Source unavailable or changed. Refresh Library and relink the file.')
            if not item or (item=='preview-frame' and row['kind']=='Mosaic HTML' and not key.startswith('shared-')):
                return self.reply(viewer(row, server), 'text/html')
            source = Path(row['path'])
            if item == 'source' and row['kind'] != 'Exhibit':
                return self.send_path(source, 'application/octet-stream')
            if row['kind'] == 'Exhibit' and item in server.tiles.get(key, ()):
                tile = (source.parent/item).resolve()
                if tile.is_relative_to(source.parent) and tile.suffix.lower() in TYPES:
                    return self.send_path(tile, TYPES[tile.suffix.lower()])
        return self.reply('Not found', 'text/plain', 404)

    def do_GET(self):
        try:
            self.dispatch()
        except (BrokenPipeError, ConnectionResetError):
            pass
        except sqlite3.IntegrityError:
            self.reply('A record with this name or path already exists.', 'text/plain', 409)
        except (ValueError, OSError, KeyError, TypeError, AttributeError, sqlite3.Error) as exc:
            self.reply(str(exc), 'text/plain', 400)

    do_POST = do_GET


class LibraryServer(ThreadingHTTPServer):
    def serve_forever(self, poll_interval=0.5):
        self.live.start()
        try:
            super().serve_forever(poll_interval)
        finally:
            self.live.stop.set()

    def server_close(self):
        if hasattr(self,'live'):
            self.live.stop.set()
        super().server_close()


def make_server(database, settings_file=None, fixed=False, collaborator=False):
    catalog = Catalog(Path(database).resolve())
    storage = Storage(catalog, settings_file or catalog.path.parent/'settings.json', fixed)
    if collaborator:
        storage.publish = False
    server = LibraryServer(('127.0.0.1', 0), Handler)
    server.catalog = catalog
    server.storage = storage
    server.transfer = Lock()
    server.sharing = Sharing(storage)
    server.live = Live(server.sharing,collaborator)
    server.folders = FolderImport(catalog)
    server.rendering = Rendering(server)
    partial.recover(server.rendering)
    server.tiles = {}
    server.host = '127.0.0.1:'+str(server.server_port)
    server.prefix = '/'+secrets.token_urlsafe(24)+'/'
    return server


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    base = Path(os.environ['LOCALAPPDATA'])/'MosaicLibrary' if os.name == 'nt' else Path.home()/'.mosaic-library'
    parser.add_argument('--catalog', type=Path)
    parser.add_argument('--no-browser', action='store_true')
    parser.add_argument('--collaborator', action='store_true', help='Use a separate local catalog with publishing disabled.')
    args = parser.parse_args()
    if args.collaborator:
        args.catalog = base.with_name('MosaicCollaborator' if os.name=='nt' else '.mosaic-collaborator')/'catalog.sqlite'
    database, settings_file = startup(base, args.catalog)
    with make_server(database, settings_file, fixed=bool(args.catalog), collaborator=args.collaborator) as app:
        url = 'http://'+app.host+app.prefix
        print('Mosaic Library 1.1.0   |   Catalog:', database, flush=True)
        print('Open in a browser on this computer:', url, flush=True)
        print('Keep this window open. Press Ctrl+C to stop.', flush=True)
        if not args.no_browser:
            webbrowser.open(url)
        try:
            app.serve_forever()
        except KeyboardInterrupt:
            pass
