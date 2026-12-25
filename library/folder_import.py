"""Preview and import local Mosaic stories without executing input HTML."""
from collections import defaultdict
from hashlib import sha256
import json
import os
from pathlib import Path
import sqlite3
import stat
from threading import Event, Lock, Thread
from uuid import uuid4

from catalog import add_image, add_node, get, label, source

PAYLOAD = b'<script id="payload" type="application/json">'
END = b'</script>'
BLOCK = b'<script type="application/octet-stream" class="mosaic-block">'
INCOMPLETE = '.mosaic-incomplete'
LIMIT = 300_000_000  # Same as bridge.js
PROBLEMS = (OSError, ValueError, RuntimeError, sqlite3.Error)


def check_story(path, size):
    """Read only the export header and manifest, leaving pixel decoding to Mosaic."""
    if size > LIMIT:
        raise ValueError('Over the 300 MB Library limit. Open this story directly.')
    with path.open('rb') as stream:
        header = stream.read(512 * 1024)
        start = header.find(PAYLOAD)
        if start < 0:
            raise ValueError('No embedded Mosaic story found.')
        data = bytearray(header[start:])
        while END not in data and len(data) < 16_000_000:
            chunk = stream.read(256 * 1024)
            if not chunk:
                break
            data.extend(chunk)
        end = data.find(END)
        if end < 0 or end > 16_000_000:
            raise ValueError('Incomplete or oversized Mosaic manifest.')
        manifest = json.loads(data[len(PAYLOAD):end])
        if not isinstance(manifest, dict) or manifest.get('linked'):
            raise ValueError('Use a standalone HTML export or link the original exhibit.json.')
        exhibit, tiles, block = (manifest.get(k) for k in ('exhibit','tiles','blockSize'))
        if not (isinstance(exhibit, dict) and exhibit.get('Images') and
                isinstance(tiles, list) and tiles and type(block) is int and block > 0):
            raise ValueError('Missing image or tile information.')
        if not all(isinstance(t, list) and len(t) == 2 and isinstance(t[0], str)
                   and type(t[1]) is int and 0 < t[1] <= 32_000_000 for t in tiles):
            raise ValueError('Invalid tile information.')
        if BLOCK not in data[end:]+stream.read(4096):
            raise ValueError('Missing embedded image blocks.')
        stream.seek(max(0, size - 4096))
        if b'</html>' not in stream.read().lower():
            raise ValueError('Story appears truncated.')


def is_link(s):
    # Windows junctions also need to be excluded on Python versions before 3.12.
    mount = getattr(stat, 'IO_REPARSE_TAG_MOUNT_POINT', 0xA0000003)
    return stat.S_ISLNK(s.st_mode) or getattr(s, 'st_reparse_tag', 0) == mount


def children(root, errors, stop):
    """List ordinary HTML files without traversing symlinks or junctions."""
    pending = [root]
    while pending and not stop.is_set():
        folder = pending.pop()
        try:
            if (folder/INCOMPLETE).exists():
                if folder == root:
                    errors.append([str(folder), 'This publication is incomplete. Wait for the publisher and sync to finish.'])
                continue
            with os.scandir(folder) as entries:
                for item in sorted(entries, key=lambda e: (e.name.casefold(), e.name)):
                    if stop.is_set():
                        return
                    try:
                        info = item.stat(follow_symlinks=False)
                        if is_link(info) or item.name.startswith('.mosaic-building-') or item.name=='Mosaic.assets':
                            continue
                        if item.name == 'index.html' and (folder/'mosaic-library.json').is_file():
                            continue
                        if stat.S_ISDIR(info.st_mode):
                            pending.append(Path(item.path))
                        elif stat.S_ISREG(info.st_mode) and item.name.lower().endswith(('.html', '.htm')):
                            yield Path(item.path)
                    except OSError as exc:
                        errors.append([item.path, str(exc)])
        except OSError as exc:
            errors.append([str(folder), str(exc)])


def fingerprint(path, stop):
    digest = sha256()
    with path.open('rb') as stream:
        while chunk := stream.read(1024 * 1024):
            if stop.is_set():
                raise ValueError('Scan stopped.')
            digest.update(chunk)
    return digest.digest()


def ensure(db, parent, kind, name):
    name = label(name)
    existing = db.execute('SELECT id,kind FROM nodes WHERE parent IS ? AND name=?',
                          (parent, name)).fetchone()
    if existing:
        if existing['kind'] != kind:
            raise ValueError(f'“{name}” already exists as a {existing["kind"]}. Choose another destination.')
        return existing['id']
    return add_node(db, kind, parent, name)


def snapshot_metadata(root, candidates, errors):
    """Read bounded metadata from published folders. Manifest strings never become disk paths."""
    pending = {rel.parent for _, rel in candidates}
    folders = pending.union(*(p.parents for p in pending))
    records = {}
    for folder in sorted(folders, key=lambda p: len(p.parts)):
        path = root/folder/'mosaic-library.json'
        try:
            if not path.exists():
                continue
            info = path.lstat()
            if is_link(info) or not stat.S_ISREG(info.st_mode) or path.resolve(strict=True) != path:
                continue
            with path.open('rb') as stream:
                raw = stream.read(16_000_001)
            if len(raw) > 16_000_000:
                raise ValueError('Snapshot metadata is over 16 MB.')
            doc = json.loads(raw)
            if not isinstance(doc, dict) or doc.get('format') != 'mosaic-library/1':
                continue
            prefix = folder.as_posix()+'/' if folder.parts else ''
            for entry in doc['stories']:
                fields = (label(entry['title']), entry.get('tags',''), entry.get('notes',''))
                if not all(isinstance(v,str) for v in fields) or len(fields[1])>600 or len(fields[2])>5000:
                    raise ValueError('Invalid catalog metadata.')
                for value in fields:
                    value.encode('utf8')
                records[prefix+entry['file']] = fields
        except (OSError, ValueError, KeyError, TypeError, RecursionError) as exc:
            errors.append([str(path.relative_to(root)), 'Could not read snapshot metadata. '+str(exc)])
    return records


def store_story(db, parent, project, route, file, metadata=None):
    path, key = file[:2]
    # Detect changes between the preview and confirmation.
    if source(path) != file:
        raise ValueError('File changed after the scan. Scan again.')
    with db:
        db.execute('BEGIN IMMEDIATE')
        if db.execute('SELECT 1 FROM images WHERE path_key=?', (key,)).fetchone():
            return None
        if parent:
            if get(db, 'nodes', parent)['kind'] == 'dataset':
                raise ValueError('Choose a project or folder.')
            dest = parent
        else:
            dest = ensure(db, None, 'project', project)
        location = dest
        for name in route[:-1]:
            dest = ensure(db, dest, 'folder', name)
        target = ensure(db, dest, 'dataset', route[-1])
        image = add_image(db, path, target)
        if metadata:
            db.execute('UPDATE images SET title=?, tags=?, notes=? WHERE id=?', (*metadata, image))
        return location


class FolderImport:
    """Only one active scan or import per local launcher. No data in the catalog until confirmed."""
    def __init__(self, catalog):
        self.catalog = catalog
        self.lock = Lock()
        self.job = None

    def command(self, args):
        with self.lock:
            action, job = args['action'], self.job
            if action == 'scan':
                if job and job.phase in ('scanning', 'importing'):
                    raise ValueError('A folder job is already running.')
                job = Job(self.catalog, args)
                self.job = job
                job.start('scanning', job.scan)
            elif not job or args.get('token') != job.token:
                raise ValueError('This preview expired. Scan the folder again.')
            elif action == 'import':
                if job.phase != 'review' or not job.plan:
                    raise ValueError('Scan for new stories first.')
                job.start('importing', job.save)
            elif action == 'cancel' and job.phase == 'scanning':
                job.stop.set()
            elif action not in ('status', 'cancel'):
                raise ValueError('Unknown folder action.')
            return job.status()


class Job:
    def __init__(self, catalog, args):
        self.catalog = catalog
        self.token = str(uuid4())
        self.stop = Event()
        self.root = Path(args['path'].strip().strip('"')).expanduser()
        if not self.root.is_absolute():
            raise ValueError('Choose a folder or paste its full path.')
        self.parent = args.get('parent') or None
        self.compare = args.get('compare', True)
        self.plan, self.errors, self.skipped, self.imported = [], [], [], []
        self.routes = defaultdict(int)
        self.found = self.done = self.added = 0
        self.current = self.failure = ''
        self.location = None

    def start(self, phase, work):
        self.done, self.current = 0, ''
        self.phase = phase

        def run():
            try:
                work()
                self.phase = 'cancelled' if self.stop.is_set() else ('review' if phase == 'scanning' else 'complete')
            except Exception as exc:
                self.failure = str(exc)
                self.phase = 'failed'
        Thread(target=run, daemon=True).start()

    def status(self):
        phase = self.phase
        result = dict(token=self.token, phase=phase, current=self.current, found=self.found,
                      done=self.done, ready=len(self.plan), added=self.added,
                      skipped=len(self.skipped), errors=len(self.errors), failure=self.failure)
        if phase == 'review':
            result['files'] = [[rel, self.route_name(route)] for _,route,rel in self.plan]
        if phase in ('complete', 'review', 'failed'):
            result.update(datasets=list(self.routes.items()), duplicates=self.skipped[:],
                          issues=self.errors[:], imported=self.imported[:], location=self.location)
        return result

    def scan(self):
        root = self.root.resolve(strict=True)
        if not root.is_dir() or not root.name:
            raise ValueError('Choose a named folder containing Mosaic stories.')
        if 'Mosaic.assets' in root.parts:
            raise ValueError('Use Shared library to follow this folder automatically.')
        self.project = label(root.name)
        with self.catalog.connection() as db:
            if self.parent and get(db, 'nodes', self.parent)['kind'] == 'dataset':
                raise ValueError('Choose a project or folder.')
            known = {r['path_key']: r for r in db.execute(
                "SELECT path_key,path,bytes,stamp FROM images WHERE kind='Mosaic HTML'")}
        sizes = defaultdict(list)
        for row in known.values():
            sizes[row['bytes']].append((Path(row['path']), row['stamp']))
        paths = []
        for path in children(root, self.errors, self.stop):
            self.current = str(path.relative_to(root))
            paths.append(path)
            self.found += 1
        # A leaf is a dataset. Folders with both stories and children get a separate dataset.
        parents, candidates = set(), []
        hashes = defaultdict(dict)
        # Prefer the shallower, shorter name when multiple copies are present.
        for path in sorted(paths, key=lambda p: (len(p.parts), len(p.name), p)):
            if self.stop.is_set():
                return
            rel = path.relative_to(root)
            self.current = str(rel)
            try:
                file = source(str(path))
                full, key, _, size, stamp = file
                if str(path) != full or is_link(path.lstat()):
                    raise ValueError('Source path changed while scanning.')
                if key in known:
                    if (size, stamp) != (known[key]['bytes'], known[key]['stamp']):
                        raise ValueError('Catalog source has changed. Review it in Check files.')
                    parents.update(rel.parent.parents)
                    self.skipped.append([str(rel), 'Already in the catalog'])
                    continue
                check_story(path, size)
                if self.compare:
                    # Compare only equal-sized candidates. Cache hashes for this scan only.
                    if size not in sizes and size not in hashes:
                        # Save the first candidate for later. Unique file sizes need no full read.
                        sizes[size].append((path, stamp))
                    else:
                        for existing, saved in sizes.pop(size, []):
                            try:
                                info = existing.stat()
                                if (info.st_size, info.st_mtime_ns) == (size, saved):
                                    hashes[size].setdefault(fingerprint(existing, self.stop), str(existing))
                            except OSError:
                                continue  # Missing originals cannot establish a duplicate.
                        digest = fingerprint(path, self.stop)
                        if digest in hashes[size]:
                            self.skipped.append([str(rel), 'Identical to '+hashes[size][digest]])
                            continue
                        hashes[size][digest] = str(rel)
                parents.update(rel.parent.parents)
                candidates.append((file, rel))
            except PROBLEMS as exc:
                self.errors.append([str(rel), str(exc)])
            finally:
                self.done += 1
        self.metadata = snapshot_metadata(root, candidates, self.errors)
        for file, rel in candidates:
            route = list(rel.parent.parts)
            if self.parent:
                route.insert(0, self.project)
            if not route:
                route.append(self.project)
            elif rel.parent in parents:
                route.append('Direct stories')
            self.plan.append((file, route, str(rel)))
            self.routes[self.route_name(route)] += 1

    def route_name(self, route):
        return ' / '.join(([self.project] if not self.parent else [])+route)

    def save(self):
        with self.catalog.connection() as db:
            for file, route, rel in self.plan:
                self.current = rel
                try:
                    meta = self.metadata.get(Path(rel).as_posix())
                    location = store_story(db, self.parent, self.project, route, file, meta)
                    if location:
                        self.location = location
                        self.added += 1
                        self.imported.append([rel, self.route_name(route)])
                    else:
                        self.skipped.append([rel, 'Already in the catalog'])
                except PROBLEMS as exc:
                    self.errors.append([rel, str(exc)])
                self.done += 1
