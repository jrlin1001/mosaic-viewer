"""Read the manifest only. Use the same fixed UTF-8 prefix as the packager."""
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location('_mosaic_portable', ROOT/'tools/portable.py')
portable = importlib.util.module_from_spec(spec)
spec.loader.exec_module(portable)
TAG = b'<script id="payload" type="application/json">'
END = b'</script>'
BLOCK = b'<script type="application/octet-stream" class="mosaic-block">'
URL = re.compile(rb'data:image/(?:png|jpeg|webp);base64,')
CHUNK = 256 * 1024


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def stamp(f):
    s = os.fstat(f.fileno())
    return s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns


class Story:
    def __init__(self, path):
        self.path = Path(path).resolve(strict=True)
        with self.path.open('rb') as f:
            self.stamp = stamp(f)
            buf = bytearray(f.read(524288))
            pos = buf.find(TAG)
            require(pos >= 0, 'Expected a standalone Mosaic HTML story.')
            self.start = pos + len(TAG)
            while (end := buf.find(END, self.start)) < 0:
                chunk = f.read(CHUNK)
                require(chunk and len(buf)-self.start < 16_000_000, 'Invalid or oversized manifest.')
                buf.extend(chunk)
            self.end = end
            self.doc = json.loads(buf[self.start:end])
            d = self.doc
            require(not d.get('linked') and d.get('tiles') and len(d['exhibit']['Images']) == 1
                    and type(d.get('blockSize')) is int and d['blockSize'] > 0,
                    'Use a standalone, single-image HTML export with embedded tiles.')
            self.info = d.get('mosaicSave')
            if self.info:
                portable.check_info(self.info)
                boundary = self.start + self.info['room']
                require(buf[boundary:boundary+len(portable.BOUNDARY)] == portable.BOUNDARY,
                        'Invalid settings boundary.')
                self.old = bytes(buf[self.start:boundary]).rstrip(b' ')
                require(json.loads(self.old + b'}') == dict(mosaicSave=self.info, exhibit=d['exhibit']),
                        'Invalid settings prefix.')

    def render(self, stream, exhibit):
        # Never execute a supplied HTML shell in the local service. Reuse the
        # repository's viewer and emit only validated image data and inert JSON.
        shell = (ROOT/'index.html').read_bytes()
        start = shell.index(TAG) + len(TAG)
        end = shell.index(END, start)
        with self.path.open('rb') as f:
            require(stamp(f) == self.stamp, 'File changed. Reopen the story.')
            f.seek(self.end)
            stream.write(shell[:start])
            stream.write(portable.encode_json(dict(self.doc, exhibit=exhibit)))
            step = self.doc['blockSize']
            for _, size in self.doc['tiles']:
                require(type(size) is int and size > 0, 'Invalid tile size.')
                for offset in range(0, size, step):
                    framing = END + BLOCK
                    require(f.read(len(framing)) == framing, 'Missing tile block.')
                    pos = f.tell()
                    header = URL.match(f.read(32))
                    require(header, 'Unsupported tile encoding.')
                    f.seek(pos + header.end())
                    stream.write(framing + header.group())
                    n = min(step, size - offset)
                    left = 4*((n+2)//3)
                    while left:
                        part = f.read(min(left, CHUNK))
                        require(re.fullmatch(rb'[A-Za-z0-9+/]+=*', part), 'Invalid tile data.')
                        stream.write(part)
                        left -= len(part)
            require(f.read(len(END)) == END, 'Truncated story.')
        # A separate script parsed after the viewer has captured its offline shell.
        stream.write(shell[end:].replace(b'</body></html>',
                                         b'<script>' + Path(__file__).with_name('bridge.js').read_bytes() + b'</script></body></html>'))

    def save(self, exhibit, destination=None):
        require(self.info, 'Upgrade this HTML in Viewer before saving settings.')
        require(self.doc['exhibit']['Images'] == exhibit['Images']
                and self.doc['exhibit'].get('Channels') == exhibit.get('Channels'),
                'The image changed. Open a new session.')
        info = dict(self.info, revision=uuid4().hex)
        if destination is not None:
            info['id'] = uuid4().hex
        patch = portable.prefix(exhibit, info)
        length = max(len(self.old), len(patch))
        require(length <= info['room'], 'Settings area full. No tiles or settings were changed.')
        target = self.path if destination is None else Path(destination)
        if destination is not None:
            with self.path.open('rb') as src:
                require(stamp(src) == self.stamp, 'File changed. Reopen the story.')
                out = target.open('xb')
                try:
                    with out:
                        out.write(src.read(self.start))
                        require(src.read(length) == self.old.ljust(length), 'Story changed before copy.')
                        out.write(patch.ljust(length))
                        shutil.copyfileobj(src, out, 1024*1024)
                        out.flush()
                        os.fsync(out.fileno())
                        require(stamp(src) == self.stamp and stamp(out)[2] == self.stamp[2],
                                'File changed during copy.')
                except BaseException:
                    target.unlink(missing_ok=True)
                    raise
            return dict(bytes_written=self.stamp[2], size=self.stamp[2], revision=info['revision'])
        with target.open('r+b') as f:
            if os.name == 'nt':
                import msvcrt
                msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
            require(stamp(f) == self.stamp, 'Story changed. Reopen before saving.')
            f.seek(self.start)
            prior = self.old.ljust(length)
            require(f.read(length) == prior, 'Another editor updated the master.')
            def write(data):
                f.seek(self.start)
                require(f.write(data) == length, 'Short settings write.')
                f.flush()
                os.fsync(f.fileno())
                f.seek(self.start)
                require(f.read(length) == data, 'Settings verification failed.')
            try:
                write(patch.ljust(length))
            except Exception:
                write(prior)
                raise
        self.__init__(target)
        return dict(bytes_written=length, size=target.stat().st_size, revision=info['revision'])
