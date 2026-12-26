"""Per-workstation preferences and local, no-overwrite story saves."""
from contextlib import closing
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import sqlite3
import tempfile
from urllib.parse import urlsplit
from zipfile import BadZipFile, ZipFile

from catalog import add_image, dataset, label, source
from folder_import import LIMIT, PAYLOAD, check_story

ZIP_LIMIT = 1_040_000_000


def download_hash(path, html):
    """New standalone exports differ in their random story ID and initial revision.
    Compare every other byte, including settings, viewer shell and image blocks.
    """
    result = sha256()
    with path.open('rb') as f:
        first = f.read(1024*1024)
        if html:
            pos = first.find(PAYLOAD)
            if pos>=0:
                pos += len(PAYLOAD)
                fields = re.compile(rb'(\{"mosaicSave":\{"version":1,"id":")[a-f0-9]{32}(","revision":")[a-f0-9]{32}"')
                match = fields.match(first,pos)
                if match:
                    first = first[:pos]+first[match.end():]
        result.update(first)
        while chunk := f.read(1024*1024):
            result.update(chunk)
    return result


def directory(value):
    path = Path(value.strip().strip('"')).expanduser()
    if not path.is_absolute():
        raise ValueError('Select a folder or enter an absolute folder path.')
    path.mkdir(mode=0o700, parents=True, exist_ok=True)
    with tempfile.TemporaryFile(dir=path):
        pass
    return path.resolve(strict=True)


def preferences(file):
    if not file.exists():
        return {}
    data = json.loads(file.read_text(encoding='utf8'))
    if not isinstance(data, dict) or not all(isinstance(v, str) and Path(v).is_absolute()
                                            for v in data.values()):
        raise ValueError(f'Invalid storage locations in {file}.')
    return data


def startup(base, override=None):
    if override:
        db = Path(override).expanduser().resolve()
        return db, db.with_name(db.name+'.settings.json')
    file = base/'settings.json'
    saved = preferences(file)
    db = Path(saved.get('catalog', base/'catalog.sqlite'))
    if 'catalog' in saved and not db.is_file():
        raise ValueError(f'Catalog unavailable at {db}. Reconnect the drive or use --catalog with a backup.')
    return db, file


def snapshot(cat, dest):
    if dest.exists():
        raise ValueError('This folder already contains a catalog. Choose an empty folder to avoid overwriting it.')
    with dest.open('xb'):
        pass
    try:
        with cat.connection() as db, closing(sqlite3.connect(dest)) as copy:
            db.backup(copy)
            if copy.execute('PRAGMA integrity_check').fetchone()[0] != 'ok':
                raise ValueError('Catalog copy failed its integrity check.')
    except BaseException:
        dest.unlink(missing_ok=True)
        raise


def check_archive(path):
    try:
        with ZipFile(path) as z:
            manifest = z.getinfo('exhibit.json')
            if manifest.file_size > 16_000_000 or len(z.infolist()) > 65002:
                raise ValueError('This story archive exceeds the Library limits.')
            data = json.loads(z.read(manifest))
            if not isinstance(data, dict) or not data.get('Images') or not data.get('Groups'):
                raise ValueError('Missing Minerva image or channel groups.')
    except (BadZipFile, KeyError) as e:
        raise ValueError('Invalid story ZIP. Choose a published Minerva exhibit.') from e


class Storage:
    def __init__(self, catalog, settings_file, fixed=False):
        self.catalog = catalog
        self.file = settings_file
        self.fixed = fixed
        saved = preferences(self.file)
        self.downloads = Path(saved.get('downloads', catalog.path.parent/'Stories'))
        self.dropbox = saved.get('dropbox', '')
        self.publish = bool(self.dropbox) and saved.get('publishFolder') == self.dropbox
        self.check_local(self.dropbox, catalog.path)

    def check_local(self, root, db):
        if root and any(p.resolve().is_relative_to(Path(root)) for p in (db, self.file)):
            raise ValueError('Keep the active catalog and settings outside the shared folder.')

    def check_downloads(self, path):
        if self.dropbox and not self.publish and path.resolve().is_relative_to(Path(self.dropbox)):
            raise ValueError('Dropbox is read-only in Mosaic. Choose a local Downloaded stories folder in Settings.')

    def connect(self, args):
        # A read-only share may have no write permissions, even for temporary files.
        with self.catalog._mutex:
            if args['previous'] != self.dropbox:
                raise ValueError('Shared folder changed. Reopen Dropbox.')
            name = args['path'].strip().strip('"')
            if name:
                root = Path(name).expanduser()
                if not root.is_absolute() or not root.name or not root.is_dir():
                    raise ValueError('Choose an existing, locally synced Dropbox subfolder.')
                root = root.resolve(strict=True)
                if not root.name:
                    raise ValueError('Choose a named subfolder.')
                self.check_local(str(root), self.catalog.path)
                with os.scandir(root):
                    pass
                name = str(root)
            publish = bool(name) and args.get('publish') is True
            if name!=self.dropbox or publish!=self.publish:
                self.catalog.clear_shared()
            self.persist(self.catalog.path, self.downloads, name, publish)
            self.dropbox, self.publish = name, publish
            return self.locations()

    def persist(self, db, downloads, root, publish):
        data = dict(catalog=str(db), downloads=str(downloads))
        if root:
            data['dropbox'] = root
            # Keep 0.4 settings readable and scope permission to this exact folder.
            if publish:
                data['publishFolder'] = root
        tmp = None
        try:
            with tempfile.NamedTemporaryFile(mode='w', dir=self.file.parent, encoding='utf8',
                                             delete=False) as out:
                tmp = Path(out.name)
                json.dump(data, out)
            os.replace(tmp, self.file)
        finally:
            if tmp:
                tmp.unlink(missing_ok=True)

    def locations(self):
        return dict(catalog=str(self.catalog.path), folder=str(self.catalog.path.parent),
                    downloads=str(self.downloads), fixed=self.fixed,
                    dropbox=self.dropbox, publish=self.publish)

    def configure(self, args):
        cat = self.catalog
        with cat._mutex:
            if args['catalog'] != str(cat.path):
                raise ValueError('Storage settings changed. Reopen Settings.')
            self.check_local(self.dropbox, Path(args['folder'].strip().strip('"')).expanduser()/cat.path.name)
            self.check_downloads(Path(args['downloads'].strip().strip('"')).expanduser())
            folder = directory(args['folder'])
            downloads = directory(args['downloads'])
            new = folder/cat.path.name
            moving = new != cat.path
            if moving and self.fixed:
                raise ValueError('This catalog was selected with --catalog. Change the launcher path instead.')
            if moving and not args.get('confirmCopy'):
                raise ValueError('Confirm that you want to copy the catalog to the new folder.')
            if moving:
                snapshot(cat, new)
            try:
                self.persist(new, downloads, self.dropbox, self.publish)
            except BaseException:
                if moving:
                    new.unlink(missing_ok=True)
                raise
            cat.path = new
            self.downloads = downloads
            return self.locations()

    def receive(self, stream, length, info):
        """Only accept a local browser's completed export, never fetch a supplied URL here."""
        kind = info['format']
        limit = {'html': LIMIT, 'zip': ZIP_LIMIT}.get(kind)
        if not limit or not 0 < length <= limit:
            raise ValueError('Download is too large. Select a lower resolution or ZIP.')
        title = label(info['title'])
        slug = re.sub(r'[^\w-]+', '-', title).strip('-')[:65] or 'Story'
        url = None if info.get('kind') == 'ome' else urlsplit(info['source'])
        if url and (url.scheme != 'https' or not url.hostname or url.username or url.password or url.query or url.fragment):
            raise ValueError('Use a public HTTPS story address.')
        location = self.downloads
        if info['downloads'] != str(location):
            raise ValueError('The download location changed. Reopen the import dialog.')
        self.check_downloads(location)
        root = directory(str(location))
        digest = sha256()
        with tempfile.NamedTemporaryFile(dir=root, suffix='.part', delete=False) as out:
            temp = Path(out.name)
        try:
            with temp.open('wb') as out:
                remaining = length
                while remaining:
                    data = stream.read(min(remaining, 1024*1024))
                    if not data:
                        raise ValueError('Incomplete local transfer. Retry the download.')
                    if kind != 'html':
                        digest.update(data)
                    out.write(data)
                    remaining -= len(data)
            if kind == 'html':
                check_story(temp, length)
                digest = download_hash(temp, True)
            else:
                check_archive(temp)
            name = 'Mosaic-'+slug+'-'+digest.hexdigest()[:16]+'.'+kind
            return self.register(temp, root/name, info.get('dataset'), title, url.geturl() if url else None, digest.digest())
        finally:
            temp.unlink(missing_ok=True)

    def register(self, temp, dest, target, title, url, digest):
        cat = self.catalog
        created = False
        with cat._mutex:
            try:
                with cat.connection() as db:
                    db.execute('BEGIN IMMEDIATE')
                    if target:
                        dataset(db, target)
                    if dest.is_symlink():
                        raise ValueError('The destination is a symbolic link. Choose another title.')
                    if dest.exists():
                        check = download_hash(dest,dest.suffix=='.html')
                        if check.digest() != digest:
                            raise ValueError('An existing file has changed. Choose another title.')
                    else:
                        # Exclusive creation also works on volumes without hard links.
                        try:
                            os.link(temp, dest)
                            created = True
                        except OSError:
                            with dest.open('xb') as out, temp.open('rb') as file:
                                created = True
                                while chunk := file.read(1024*1024):
                                    out.write(chunk)
                    path = str(dest)
                    old = db.execute('SELECT id FROM images WHERE path_key=?', (source(path)[1],)).fetchone()
                    key = add_image(db, path, target)
                    if not old:
                        db.execute('UPDATE images SET title=?,notes=? WHERE id=?',
                                   (title, ('Minerva source\n'+url)[:5000] if url else 'Generated from OME-TIFF', key))
                    elif created:
                        db.execute('UPDATE images SET stamp=?,bytes=? WHERE id=?',
                                   (dest.stat().st_mtime_ns,dest.stat().st_size,key))
                return dict(id=key, path=path, reused=bool(old))
            except BaseException:
                if created:
                    dest.unlink(missing_ok=True)
                raise
