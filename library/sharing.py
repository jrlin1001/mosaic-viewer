"""Local Dropbox desktop integration. Only an explicit publish writes to the share."""
from contextlib import contextmanager
from datetime import datetime
from hashlib import sha256
from html import escape
import json
import os
from pathlib import Path
import re
import shutil
import tempfile
import time
from threading import Event, Lock
from urllib.parse import quote
from uuid import uuid4

from catalog import get, status
from folder_import import INCOMPLETE, LIMIT, children, check_story, is_link


WINDOWS = os.name == 'nt'


def retry_locked(operation, *args, **kwargs):
    """Only retry Windows sharing / lock violations, never permissions or lack of space."""
    for delay in (0.15, 0.35, 0.75, 1.5, 3, None):
        try:
            return operation(*args, **kwargs)
        except OSError as exc:
            if getattr(exc, 'winerror', None) not in (32, 33):
                raise
            if delay is None:
                path = exc.filename or 'a publication file'
                raise ValueError(
                    f'Windows still has {path} open (WinError {exc.winerror}). '
                    'Close any previews, wait for Dropbox to finish syncing and try Publish copies again. '
                    'If needed, pause sync for the publication and resume it afterward.') from exc
            time.sleep(delay)


@contextmanager
def publication_folder(target, created):
    """On Windows a single open child can prevent renaming an entire Dropbox folder."""
    if not WINDOWS:
        stage = Path(tempfile.mkdtemp(prefix='.mosaic-building-', dir=target.parent))
        try:
            yield stage
            if target.exists() or target.is_symlink():
                raise ValueError('Destination already exists. Retry to create a new snapshot.')
            stage.rename(target)
        except BaseException:
            shutil.rmtree(stage, ignore_errors=True)
            raise
        return

    # Reserve a unique final directory before writing anything. Never merge with an
    # existing snapshot. A failed publication is quarantined from folder scans.
    target.mkdir(mode=0o700)
    marker = target/INCOMPLETE
    owned = False
    try:
        with retry_locked(marker.open, 'x') as f:
            owned = True
            f.write('Publication incomplete. Do not share this folder.\n')
        yield target
    except BaseException as exc:
        # Never delete another process's files. If cleanup is blocked, keep
        # the marker so the scanner can still skip the partial snapshot.
        try:
            for file in reversed(created):
                retry_locked(file.unlink, missing_ok=True)
            parents = {p for file in created for p in file.parents if target in p.parents}
            for folder in sorted(parents, key=lambda p: -len(p.parts)):
                folder.rmdir()
            if owned:
                marker.unlink(missing_ok=True)
            target.rmdir()
        except (OSError, ValueError):
            raise ValueError(f'{exc} An unfinished folder remains at {target}. '
                             'Do not share it. Retry to create a new snapshot.') from exc
        raise
    # A lock on the marker must not destroy a finished collection.
    try:
        retry_locked(marker.unlink)
    except (OSError, ValueError) as exc:
        raise ValueError(f'All files were written to {target}. Windows could not remove '
                         f'{INCOMPLETE}. After the lock clears, remove only that marker '
                         'to finish publication. No new copies are needed.') from exc


def new_file(path, created, mode='xb'):
    stream = retry_locked(path.open, mode, encoding='utf8' if mode == 'x' else None)
    created.append(path)
    return stream


def connected(storage):
    root = Path(storage.dropbox)
    if not storage.dropbox or not root.is_dir() or root.resolve(strict=True) != root:
        raise ValueError('Shared folder unavailable. Check Dropbox desktop sync or reconnect the folder.')
    return root


def discover(storage):
    """List paths only. Do not open or hash online-only stories on a timer."""
    if not storage.dropbox:
        return dict(path='')
    root = connected(storage)
    with storage.catalog.connection() as db:
        known = {r[0] for r in db.execute('SELECT path_key FROM images')}
    errors = []
    count = unlinked = 0
    for path in children(root, errors, Event()):
        count += 1
        if os.path.normcase(str(path)) not in known:
            unlinked += 1
    return dict(path=str(root), count=count, unlinked=unlinked, errors=len(errors))


def safe_name(name):
    # Prefixes on generated names also avoid Windows device names.
    return re.sub(r'[^\w -]', '_', name)[:50].strip() or 'Untitled'


def plan(catalog, key):
    """Freeze the selection for review. A dataset link corresponds to one published copy."""
    with catalog.connection() as db:
        db.execute('BEGIN')
        title = get(db, 'nodes', key)['name']
        nodes = {r['id']: r for r in db.execute('SELECT * FROM nodes')}
        entries, skipped = [], []
        folders = {}
        for row in db.execute('''SELECT i.id, title, kind, path, bytes, stamp, tags, notes, m.dataset
                                  FROM images i JOIN membership m ON m.image=i.id
                                  ORDER BY m.dataset, title, i.id'''):
            route = []
            at = row['dataset']
            while at and at != key:
                route.append(nodes[at])
                at = nodes[at]['parent']
            if not at:
                continue
            why = row['kind'] if row['kind'] != 'Mosaic HTML' else status(row)
            if why == 'Available' and row['bytes'] > LIMIT:
                why = 'Over the 300 MB Library limit'
            if why != 'Available':
                skipped.append([row['title'], why])
                continue
            parents, names = [], []
            for n in reversed(route):
                names.append(n['name'])
                if n['id'] not in folders:
                    folders[n['id']] = f"{len(folders)+1:02} - {safe_name(n['name'])}"
                parents.append(folders[n['id']])
            filename = f"{len(entries)+1:03} - {safe_name(row['title'])}.html"
            entries.append(dict(row, collection=' / '.join(names), file='/'.join([*parents, filename])))
    token = sha256(json.dumps([key,title,entries,skipped]).encode()).hexdigest()
    review = dict(title=title, token=token, skipped=skipped, size=sum(e['bytes'] for e in entries),
                  items=[[e['title'], e['collection']] for e in entries])
    return review, entries


def render_index(dest, data, created):
    """Static markup plus local filtering. No file:// JSON fetch or server required."""
    title = escape(data['title'])
    with new_file(dest, created, 'x') as f:
        f.write(f'''<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src 'self' file:; style-src 'unsafe-inline'; script-src 'unsafe-inline'; base-uri 'none'">
<title>{title} · Mosaic Library</title>
<style>
*{{box-sizing:border-box}}body{{font:16px/1.5 system-ui;background:#f5f6fa;color:#202238;margin:0}}
header{{background:#191a29;color:white;padding:32px 6%}}small{{color:#67e1d9;letter-spacing:2px}}
h1{{margin:8px 0 20px;overflow-wrap:anywhere}}input{{padding:12px;width:min(100%,480px);border:0;border-radius:8px;font:inherit}}
main{{margin:24px 6%}}section{{display:grid;gap:20px;grid-template-columns:repeat(auto-fill,minmax(min(280px,100%),1fr))}}
a{{background:white;border-radius:14px;overflow:hidden;box-shadow:0 2px 8px #14152812;color:inherit;text-decoration:none;overflow-wrap:anywhere}}
a:hover,a:focus{{outline:2px solid #735cd5}}img,div{{width:100%;aspect-ratio:1.6;object-fit:cover;display:block;background:#28253d}}
div{{display:grid;place-items:center;color:#b2a9fa}}b,span,em{{display:block;margin:12px 16px}}b{{font-size:19px}}
span{{color:#565972;white-space:pre-wrap}}em{{font-style:normal;color:#6046bf}}
</style><header><small>MOSAIC LIBRARY / READ ONLY</small><h1>{title}</h1>
<input type="search" aria-label="Search stories" placeholder="Search stories, datasets, tags or notes"></header>
<main><p role="status"></p><section>''')
        for e in data['stories']:
            f.write(f'<a href="{quote(e["file"])}" target="_blank" rel="noopener noreferrer">')
            if 'thumbnail' in e:
                f.write(f'<img loading="lazy" alt="" src="{quote(e["thumbnail"])}">')
            else:
                f.write('<div>Mosaic HTML</div>')
            for tag, field in [('b','title'), ('span','collection'), ('em','tags'), ('span','notes')]:
                if e.get(field):
                    f.write(f'<{tag}>{escape(e[field])}</{tag}>')
            f.write('<em>Open story ↗</em></a>')
        f.write('''</section></main><script>
const search=document.querySelector("input"), cards=[...document.links];
function filter(){
 const term=search.value.trim().toLowerCase();
 for(const card of cards)card.hidden=!card.textContent.toLowerCase().includes(term);
 document.querySelector("p").textContent=cards.filter(c=>!c.hidden).length+" of "+cards.length+" stories";
}
search.oninput=filter;filter();
</script></html>''')


class Sharing:
    def __init__(self, storage):
        self.storage = storage
        self.lock = Lock()

    def command(self, args):
        action = args['action']
        if action == 'discover':
            return discover(self.storage)
        if not self.lock.acquire(blocking=False):
            raise ValueError('A publication is in progress. Wait for it to finish.')
        try:
            if action == 'connect':
                return self.storage.connect(args)
            root = connected(self.storage)
            if str(root) != args['path'] or not self.storage.publish:
                raise ValueError('Publishing is disabled or the folder changed. Reopen Dropbox.')
            review, entries = plan(self.storage.catalog, args['id'])
            if action == 'review':
                return review
            if action != 'publish' or not entries or args.get('token') != review['token']:
                raise ValueError('The selection changed. Review the collection again.')
            return self.publish(root, review, entries, args)
        finally:
            self.lock.release()

    def publish(self, root, review, entries, args):
        stamp = datetime.now().strftime('%Y%m%d-%H%M%S')
        target = root/f"Mosaic - {safe_name(review['title'])} - {stamp}-{uuid4().hex[:8]}"
        data = dict(format='mosaic-library/1', title=review['title'], stories=[])
        created = []
        with publication_folder(target, created) as stage:
            for i, e in enumerate(entries):
                source = Path(e['path'])
                if source.resolve(strict=True) != source or is_link(source.lstat()) or not source.is_file():
                    raise ValueError('Source moved. Relink the original story.')
                try:
                    retry_locked(check_story, source, e['bytes'])
                except ValueError as exc:
                    raise ValueError(f"Cannot publish {e['title']}. {exc}") from exc
                dest = stage/e['file']
                dest.parent.mkdir(parents=True, exist_ok=True)
                with retry_locked(source.open, 'rb') as src, new_file(dest, created) as out:
                    shutil.copyfileobj(src, out, 1024*1024)
                if status(e) != 'Available' or dest.stat().st_size != e['bytes']:
                    raise ValueError('Source changed during publication. Review the collection again.')
                retry_locked(check_story, dest, e['bytes'])
                item = {k:e[k] for k in ('file', 'title', 'collection')}
                for k in ('tags','notes'):
                    if args.get(k) is True:
                        item[k] = e[k]
                row = self.storage.catalog.image(e['id'])
                if row['path'] != e['path'] or row['stamp'] != e['stamp']:
                    raise ValueError('Source changed. Review the collection again.')
                if row['thumb']:
                    item['thumbnail'] = f'previews/{i+1}.jpg'
                    (stage/'previews').mkdir(exist_ok=True)
                    with new_file(stage/item['thumbnail'], created) as thumb:
                        thumb.write(row['thumb'])
                data['stories'].append(item)
            with new_file(stage/'mosaic-library.json', created, 'x') as manifest:
                json.dump(data, manifest, indent=2)
            # Publish the entry point only after every story has been checked.
            render_index(stage/'index.html', data, created)
        return dict(path=str(target), count=len(entries))
