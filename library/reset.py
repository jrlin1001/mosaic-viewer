"""Backup-first resets for the local catalog and workstation preferences."""
from contextlib import contextmanager
from datetime import datetime
from hashlib import sha256
import json
from pathlib import Path
import sqlite3
import tempfile
from uuid import uuid4

from catalog import Catalog
from storage import snapshot


def review(storage):
    cat = storage.catalog
    with cat._mutex:
        stat = cat.path.stat()  # Never silently create a replacement for a missing catalog.
        with cat.connection() as db:
            images, nodes = db.execute('SELECT (SELECT count(*) FROM images), '
                                       '(SELECT count(*) FROM nodes)').fetchone()
        info = dict(storage.locations(), images=images, nodes=nodes,
                    backups=str(storage.file.parent/'Backups'),
                    defaultFolder=str(storage.file.parent))
        revision = json.dumps([info, stat.st_mtime_ns, stat.st_size], sort_keys=True)
        return dict(info, token=sha256(revision.encode()).hexdigest())


def backup(storage):
    parent = storage.file.parent/'Backups'
    if parent.resolve() != storage.file.parent.resolve()/'Backups':
        raise ValueError('The Backups folder points elsewhere. Choose a local settings folder.')
    storage.check_local(storage.dropbox, parent)
    parent.mkdir(mode=0o700, exist_ok=True)
    stamp = datetime.now().strftime('%Y-%m-%d_%H-%M-%S')
    folder = Path(tempfile.mkdtemp(prefix=stamp+'_', dir=parent))
    snapshot(storage.catalog, folder/'catalog.sqlite')
    settings = storage.file.read_bytes() if storage.file.exists() else b'{}'
    (folder/'settings.json').write_bytes(settings)
    (folder/'RESTORE.txt').write_text(
        'Mosaic Library backup\n\n'
        'Stop all Library launchers before restoring. Preserve your current catalog and settings.\n'
        'Copy catalog.sqlite to the original catalog path and settings.json to the settings path.\n'
        'Restart with the same launcher options. Keep the linked image and story files separately.\n\n'
        f'Original catalog\n{storage.catalog.path}\n\nSettings\n{storage.file}\n',
        encoding='utf8')
    return folder


def apply(storage, mode):
    cat = storage.catalog
    default = storage.file.parent
    target = cat.path
    clear = mode in ('catalog', 'factory')
    preferences = mode in ('settings', 'factory')
    # A relocation leaves an older snapshot behind. Never overwrite or reactivate it.
    moving = preferences and not storage.fixed and cat.path.parent != default
    if moving:
        target = default/'catalog.sqlite'
        if target.exists() or target.is_symlink():
            target = default/f'catalog-{uuid4().hex}.sqlite'
        storage.check_local(storage.dropbox, target)
        if clear:
            with target.open('xb'):
                pass
        else:
            snapshot(cat, target)
    downloads = default/'Stories'
    changed_settings = False
    try:
        if moving and clear:
            Catalog(target)
        if clear and not moving:
            # One SQLite transaction. A failed preference write rolls back every delete.
            with cat.connection() as db:
                db.execute('BEGIN IMMEDIATE')
                db.execute('DELETE FROM membership')
                db.execute('DELETE FROM images')
                db.execute('DELETE FROM nodes')
                db.execute('DELETE FROM personal_views')
                db.execute('DELETE FROM viewer_identity')
                db.execute('DELETE FROM pending_settings')
                db.execute('DELETE FROM render_history')
                db.execute('DELETE FROM retired_assets')
                db.execute("UPDATE shared_library SET config='{}', manifest='null'")
                if preferences:
                    storage.persist(target, downloads, '', False)
                    changed_settings = True
        elif preferences:
            storage.persist(target, downloads, '', False)
    except BaseException:
        # SQLite can still reject a commit after the settings file was replaced.
        if changed_settings:
            storage.persist(cat.path, storage.downloads, storage.dropbox, storage.publish)
        if moving:
            target.unlink(missing_ok=True)
        raise
    if preferences:
        cat.path = target
        storage.downloads = downloads
        storage.dropbox = ''
        storage.publish = False
    if clear:
        cat._history.clear()


@contextmanager
def exclusive(lock):
    if not lock.acquire(blocking=False):
        raise ValueError('A transfer or publication is active. Wait for it to finish before resetting.')
    try:
        yield
    finally:
        lock.release()


def reset(server, args):
    mode = args.get('mode')
    if mode not in ('catalog', 'settings', 'factory') or args.get('confirmation') != 'RESET':
        raise ValueError('Choose a reset option and type RESET to confirm.')
    storage = server.storage
    with exclusive(server.transfer), exclusive(server.sharing.lock), server.folders.lock, server.catalog._mutex:
        job = server.folders.job
        if job and job.phase in ('scanning', 'importing'):
            raise ValueError('Finish the folder scan or import before resetting.')
        if args.get('token') != review(storage)['token']:
            raise ValueError('The catalog or settings changed. Reopen Reset Library and review the counts.')
        try:
            folder = backup(storage)
        except (OSError, sqlite3.Error, ValueError) as exc:
            raise ValueError(f'Backup failed. Nothing was reset. {exc}') from exc
        try:
            apply(storage, mode)
        except (OSError, sqlite3.Error, ValueError) as exc:
            raise ValueError(f'Reset failed. Backup saved in {folder}. {exc}') from exc
        if mode == 'settings':
            server.catalog.clear_shared()
        if hasattr(server,'rendering'):
            server.rendering.source = server.rendering.plan = None
            server.rendering.state = dict(running=False)
        server.folders.job = None
        if mode != 'settings':
            server.tiles.clear()
        return dict(backup=str(folder), catalog=str(server.catalog.path))
