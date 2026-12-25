"""Mosaic Library catalog. Paths point to originals. Membership never moves files."""
from contextlib import contextmanager
from pathlib import Path
import os
import sqlite3
import uuid
from threading import RLock

from organize import Change, arrange, move_node

SCHEMA = """
CREATE TABLE nodes(
 id TEXT PRIMARY KEY, parent TEXT REFERENCES nodes(id), kind TEXT NOT NULL,
 name TEXT NOT NULL COLLATE NOCASE, CHECK(kind IN ('project','folder','dataset'))
);
CREATE UNIQUE INDEX sibling_name ON nodes(coalesce(parent,''),name);
CREATE TABLE images(
 id TEXT PRIMARY KEY, path TEXT NOT NULL, path_key TEXT NOT NULL UNIQUE,
 kind TEXT NOT NULL, title TEXT NOT NULL, bytes INTEGER NOT NULL, stamp INTEGER NOT NULL,
 tags TEXT NOT NULL DEFAULT '', notes TEXT NOT NULL DEFAULT '',
 added TEXT DEFAULT CURRENT_TIMESTAMP, thumb BLOB, details TEXT NOT NULL DEFAULT ''
);
CREATE TABLE membership(
 dataset TEXT REFERENCES nodes(id), image TEXT REFERENCES images(id),
 PRIMARY KEY (dataset,image)
);
CREATE INDEX member_image ON membership(image);
PRAGMA user_version=1;
"""
KINDS = {'.tif': 'OME-TIFF', '.tiff': 'OME-TIFF', '.zip': 'ZIP', '.html': 'Mosaic HTML', '.htm': 'Mosaic HTML'}
NODES = ('project', 'folder', 'dataset')


def uid():
    return str(uuid.uuid4())


def label(value):
    if not isinstance(value, str) or not value.strip() or len(value) > 160:
        raise ValueError('Enter a name of 1–160 characters.')
    return value.strip()


def source(value):
    p = Path(value.strip().strip('"')).expanduser()
    if not value.strip() or not p.is_absolute():
        raise ValueError('Choose a file or paste its full path.')
    if p.is_dir():
        p = p / 'exhibit.json'
    p = p.resolve(strict=True)
    kind = 'Exhibit' if p.name.lower() == 'exhibit.json' else KINDS.get(p.suffix.lower())
    if not kind or not p.is_file():
        raise ValueError('Choose an OME-TIFF, Mosaic HTML, story ZIP or exhibit.json.')
    s = p.stat()
    return str(p), os.path.normcase(str(p)), kind, s.st_size, s.st_mtime_ns


def status(row):
    try:
        s = Path(row['path']).stat()
    except OSError:
        return 'Missing'
    return 'Available' if (s.st_size, s.st_mtime_ns) == (row['bytes'], row['stamp']) else 'Changed'


def get(db, table, key):
    row = db.execute(f'SELECT * FROM {table} WHERE id=?', (key,)).fetchone()
    if row is None:
        raise ValueError('Record unavailable. Refresh the library.')
    return row


def dataset(db, key):
    if get(db, 'nodes', key)['kind'] != 'dataset':
        raise ValueError('Choose a dataset.')


def add_node(db, kind, parent, name):
    if kind not in NODES or (kind == 'project') != (parent is None):
        raise ValueError('Create a project first.')
    if parent is not None and get(db, 'nodes', parent)['kind'] == 'dataset':
        raise ValueError('Datasets contain images only.')
    key = uid()
    db.execute('INSERT INTO nodes VALUES (?,?,?,?)', (key, parent, kind, label(name)))
    return key


def add_image(db, value, target=None):
    path, key, kind, size, stamp = source(value)
    row = db.execute('SELECT id FROM images WHERE path_key=?', (key,)).fetchone()
    image = row[0] if row else uid()
    if not row:
        f = Path(path)
        title = f.parent.name if kind == 'Exhibit' else f.stem.removesuffix('.ome')
        db.execute('INSERT INTO images(id,path,path_key,kind,title,bytes,stamp) VALUES (?,?,?,?,?,?,?)',
                   (image, path, key, kind, title[:160] or 'Untitled', size, stamp))
    if target:
        dataset(db, target)
        db.execute('INSERT OR IGNORE INTO membership VALUES (?,?)', (target, image))
    return image


class Catalog:
    def __init__(self, path):
        self._mutex = RLock()
        self._history = []
        self.path = Path(path)
        self.path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        with self.connection() as db:
            version = db.execute('PRAGMA user_version').fetchone()[0]
            if not version:
                db.executescript('BEGIN;'+SCHEMA+'COMMIT;')
            elif version != 1:
                raise ValueError('A newer Mosaic Library is needed for this catalog.')
            # A read-only replica is kept apart from all personal IDs and memberships.
            db.execute('''CREATE TABLE IF NOT EXISTS shared_library(
                id INTEGER PRIMARY KEY CHECK(id=1), owner TEXT NOT NULL,
                config TEXT NOT NULL, manifest TEXT NOT NULL)''')
            db.execute('INSERT OR IGNORE INTO shared_library VALUES (1, ?, ?, ?)',
                       (str(uuid.uuid4()), '{}', 'null'))

            db.execute('CREATE TABLE IF NOT EXISTS personal_views(scope TEXT PRIMARY KEY, version TEXT, data BLOB)')
            db.execute('CREATE TABLE IF NOT EXISTS viewer_identity(id INTEGER PRIMARY KEY, name TEXT)')
            db.execute('''CREATE TABLE IF NOT EXISTS pending_settings(
                image TEXT PRIMARY KEY, source TEXT, fileid TEXT, stamp INTEGER,
                offset INTEGER, prior BLOB, patch BLOB)''')
            db.execute('''CREATE TABLE IF NOT EXISTS render_history(
                id INTEGER PRIMARY KEY, image TEXT NOT NULL, source TEXT NOT NULL,
                backup TEXT NOT NULL, original TEXT NOT NULL, modified TEXT NOT NULL, saved TEXT NOT NULL)''')
            db.execute('''CREATE TABLE IF NOT EXISTS retired_assets(
                library TEXT, digest TEXT, ext TEXT, PRIMARY KEY(library,digest,ext))''')

    def clear_shared(self):
        with self.connection() as db:
            db.execute("UPDATE shared_library SET config='{}', manifest='null'")

    @contextmanager
    def connection(self):
        # A catalog relocation must wait for every active writer, including previews.
        with self._mutex:
            db = sqlite3.connect(self.path, timeout=5)
            db.row_factory = sqlite3.Row
            db.execute('PRAGMA foreign_keys=ON')
            try:
                with db:
                    yield db
            finally:
                db.close()

    def state(self):
        with self._mutex, self.connection() as db:
            last = self._history[-1] if self._history else None
            undo = dict(token=last.token, label=last.label) if last else None
            db.execute('BEGIN')
            nodes = [dict(r) for r in db.execute('SELECT * FROM nodes ORDER BY name')]
            images = [dict(r, datasets=[]) for r in db.execute(
                'SELECT id,title,path,kind,bytes,stamp,added,tags,notes,details,thumb IS NOT NULL AS preview '
                'FROM images ORDER BY added DESC,rowid DESC')]
            lookup = {r['id']: r for r in images}
            for r in db.execute('''SELECT m.image,m.dataset FROM membership AS m
                                   JOIN nodes AS n ON n.id=m.dataset ORDER BY n.name,n.id'''):
                lookup[r['image']]['datasets'].append(r['dataset'])
        for r in images:
            r['status'] = status(r)
            del r['stamp']
        return dict(nodes=nodes, images=images, undo=undo)

    def image(self, key):
        with self.connection() as db:
            return get(db, 'images', key)

    def update(self, op, args):
        # Record an inverse only after the whole batch has committed.
        with self._mutex:
            with self.connection() as db:
                db.execute('BEGIN IMMEDIATE')
                if op == 'undo':
                    if not self._history or self._history[-1].token != args.get('token'):
                        raise ValueError('Undo history changed. Refresh the catalog.')
                    self._history[-1].reverse(db)
                else:
                    result, change = self._apply(db, op, args)
            if op == 'undo':
                self._history.pop()
                return True
            if change:
                self._history.append(change)
                del self._history[:-20]
            return result

    def _apply(self, db, op, args):
        key = args.get('id')
        if op == 'arrange':
            change = arrange(db, args['mode'], args['images'], args.get('source'), args.get('dataset'))
            return change.label if change else 'Already linked to this dataset', change
        if op == 'moveNode':
            change = move_node(db, key, args['parent'], args['destination'])
            return change.label, change
        if op in ('link', 'unlink'):
            mode = 'copy' if op == 'link' else 'remove'
            return key, arrange(db, mode, [key], args['dataset'], args['dataset'])
        if op == 'create':
            return add_node(db, args['kind'], args.get('parent'), args['name']), None
        if op == 'add':
            paths = args['paths']
            if not isinstance(paths, list) or not 1 <= len(paths) <= 200:
                raise ValueError('Choose 1–200 files at a time.')
            return [add_image(db, path, args.get('dataset')) for path in paths], None
        if op in ('rename', 'removeNode'):
            record = get(db, 'nodes', key)
            if op == 'rename':
                db.execute('UPDATE nodes SET name=? WHERE id=?', (label(args['name']), key))
            else:
                if db.execute('SELECT 1 FROM nodes WHERE parent=?', (key,)).fetchone() or db.execute(
                        'SELECT 1 FROM membership WHERE dataset=?', (key,)).fetchone():
                    raise ValueError('Only empty containers can be removed.')
                db.execute('DELETE FROM nodes WHERE id=?', (key,))
                return key, Change('Removed '+record['name'], deleted_node=tuple(record))
            return key, None
        row = get(db, 'images', key)
        if op == 'edit':
            tags, notes = args['tags'], args['notes']
            if len(tags) > 600 or len(notes) > 5000:
                raise ValueError('Tags or notes too long.')
            db.execute('UPDATE images SET title=?,tags=?,notes=? WHERE id=?',
                       (label(args['title']), tags.strip(), notes.strip(), key))
        elif op == 'relink':
            path, path_key, kind, size, stamp = source(args['path'])
            if row['kind'] != kind:
                raise ValueError('Relink to a source of the same type.')
            db.execute("UPDATE images SET path=?,path_key=?,bytes=?,stamp=?,thumb=NULL,details='' WHERE id=?",
                       (path, path_key, size, stamp, key))
        elif op == 'forget':
            if db.execute('SELECT 1 FROM membership WHERE image=?', (key,)).fetchone():
                raise ValueError('Remove all dataset links before forgetting an image.')
            db.execute('DELETE FROM images WHERE id=?', (key,))
            return key, Change('Forgot '+row['title'], forgotten=tuple(row))
        else:
            raise ValueError('Unknown catalog action.')
        return key, None
