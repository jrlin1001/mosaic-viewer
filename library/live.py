"""One hierarchy publisher with optional editable HTML masters."""
from datetime import datetime, timezone
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import sqlite3
import tempfile
from threading import Event, Thread
from uuid import uuid4

from catalog import label, status
from folder_import import LIMIT, check_story, is_link
from sharing import connected, retry_locked

MANIFEST = 'mosaic-shared.json'
ASSETS = 'Mosaic.assets'
FORMAT = 'mosaic-shared/1'
WORKSPACE = 'mosaic-shared/2'
MAX_JSON = 16_000_000
INTERVAL = 30


def require(condition, message='Invalid shared library manifest. Check the publisher and Dropbox sync.'):
    if not condition:
        raise ValueError(message)


def encoded(data):
    raw = json.dumps(data, sort_keys=True, separators=(',',':'), allow_nan=False).encode()
    require(len(raw) <= MAX_JSON, 'Shared metadata exceeds 16 MB. Select fewer projects.')
    return raw


def valid_id(value):
    return isinstance(value, str) and re.fullmatch(r'[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}', value)


def validate(doc):
    """Never resolve paths supplied in JSON. Only verified digest names are used."""
    require(isinstance(doc, dict) and doc.get('format') in (FORMAT,WORKSPACE))
    if doc['format']==WORKSPACE:
        require(isinstance(doc['editable'],bool))
    else:
        require(not doc.get('editable'))
    require(valid_id(doc['library']) and valid_id(doc['writer']))
    require(type(doc['revision']) is int and doc['revision'] > 0)
    require(isinstance(doc['nodes'], list) and isinstance(doc['stories'], list))
    nodes, names, images = {}, set(), set()
    for n in doc['nodes']:
        key, parent, name, kind = n['id'], n['parent'], n['name'], n['kind']
        require(valid_id(key) and key not in nodes and label(name)==name)
        require(parent is None or valid_id(parent))
        require(kind in ('project','folder','dataset') and (kind=='project')==(parent is None))
        pair = (parent, name)
        require(pair not in names)
        names.add(pair)
        nodes[key] = n
    for n in nodes.values():
        parent = n['parent']
        depth = 0
        while parent is not None:
            depth += 1
            require(depth<=128 and parent in nodes and nodes[parent]['kind']!='dataset')
            parent = nodes[parent]['parent']
    for entry in doc['stories']:
        key, links = entry['id'], entry['datasets']
        require(valid_id(key) and key not in images)
        images.add(key)
        if 'master' in entry:
            require(doc['format']==WORKSPACE and re.fullmatch('[0-9a-f]{32}',entry['master']))
        elif doc.get('editable'):
            raise ValueError('Missing master identifier.')
        require(isinstance(links,list) and links and len(links)==len(set(links)))
        require(all(valid_id(d) and d in nodes and nodes[d]['kind']=='dataset' for d in links))
        require(label(entry['title'])==entry['title'])
        for field, limit in [('tags',600), ('notes',5000), ('details',2400)]:
            require(isinstance(entry[field], str) and len(entry[field])<=limit)
        require(type(entry['bytes']) is int and 0 < entry['bytes'] <= LIMIT)
        for digest in [entry['asset'], entry['preview'] or entry['asset']]:
            require(isinstance(digest,str) and re.fullmatch('[0-9a-f]{64}',digest))
        require(entry['preview'] is None or isinstance(entry['preview'],str) and entry['preview'])


def ordinary(path):
    require(not is_link(path.lstat()) and path.resolve(strict=True)==path and path.is_file(),
            'A shared file is a link or has moved. Check the synced folder.')
    return path


def read_manifest(root):
    path = root/MANIFEST
    if any(root.glob('mosaic-shared (*).json')):
        raise ValueError('Dropbox has conflicting manifests. Resolve the copies before syncing.')
    if not path.exists() and not path.is_symlink():
        return None
    with ordinary(path).open('rb') as f:
        raw = f.read(MAX_JSON+1)
    require(len(raw)<=MAX_JSON, 'The shared manifest is over 16 MB.')
    try:
        doc = json.loads(raw)
        validate(doc)
    except (ValueError, KeyError, TypeError, RecursionError, OverflowError) as exc:
        raise ValueError('Invalid or incomplete shared manifest. Keeping the last complete revision.') from exc
    return doc


def asset_path(root, digest, ext):
    folder = root/ASSETS
    require(folder.resolve()==folder and not folder.is_symlink(), 'Use a real Mosaic.assets directory.')
    require(re.fullmatch('[0-9a-f]{64}',digest))
    return folder/(digest+ext)


def story_path(root, item):
    if 'master' not in item:
        return asset_path(root,item['asset'],'.html')
    require(valid_id(item['id']))
    folder = root/'Stories'
    require(folder.resolve()==folder and not folder.is_symlink(), 'Choose an ordinary Stories directory.')
    return folder/(item['id']+'.html')


def install(data, path, *, manifest=False, create=False, expected=None):
    """Close and flush each small temporary file before replacing its final name."""
    if not manifest and path.exists():
        return
    with tempfile.NamedTemporaryFile(dir=path.parent, suffix='.part', delete=False) as stream:
        tmp = Path(stream.name)
        try:
            if isinstance(data, Path):
                digest = sha256()
                with data.open('rb') as src:
                    while chunk := src.read(1024*1024):
                        digest.update(chunk)
                        stream.write(chunk)
                require(digest.hexdigest()==(expected or path.stem), 'Story changed while copying. Sync again.')
            else:
                stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        except BaseException:
            stream.close()
            tmp.unlink(missing_ok=True)
            raise
    try:
        if not manifest and path.exists():
            return
        if create:
            # First publication must never overwrite another publisher on this volume.
            try:
                retry_locked(os.rename if os.name=='nt' else os.link, tmp, path)
            except FileExistsError as exc:
                raise ValueError('Another publisher created this library. Choose Follow instead.') from exc
        else:
            retry_locked(os.replace, tmp, path)
    finally:
        tmp.unlink(missing_ok=True)


def selection(catalog, projects):
    """Capture approved projects, including empty nodes and all dataset links."""
    with catalog.connection() as db:
        db.execute('BEGIN')
        nodes = [dict(r) for r in db.execute('SELECT * FROM nodes ORDER BY name,id')]
        selected = {n['id'] for n in nodes if n['kind']=='project' and n['id'] in projects}
        while True:
            more = {n['id'] for n in nodes if n['parent'] in selected} - selected
            if not more:
                break
            selected.update(more)
        links = {}
        for r in db.execute('SELECT dataset,image FROM membership ORDER BY dataset'):
            if r['dataset'] in selected:
                links.setdefault(r['image'],[]).append(r['dataset'])
        records, skipped = [], 0
        for key in sorted(links):
            r = db.execute('SELECT * FROM images WHERE id=?',(key,)).fetchone()
            if r['kind']!='Mosaic HTML' or r['bytes']>LIMIT:
                skipped += 1
                continue
            records.append(dict(r,datasets=links[key]))
        return [n for n in nodes if n['id'] in selected], records, skipped


class Live:
    def __init__(self, sharing, collaborator=False):
        self.storage = sharing.storage
        self.cat = self.storage.catalog
        self.lock = sharing.lock
        self.collaborator = collaborator
        self.hashes = {}
        self.stop = Event()
        self.message = ''
        self.checked = ''
        self.skipped = 0
        self.busy = False
        self.stamps = {}

    @property
    def writer(self):
        with self.cat.connection() as db:
            return db.execute('SELECT owner FROM shared_library').fetchone()[0]

    def load(self):
        with self.cat.connection() as db:
            row = db.execute('SELECT config,manifest FROM shared_library').fetchone()
        return json.loads(row['config']), json.loads(row['manifest'])

    def save(self, config, doc):
        with self.cat.connection() as db:
            if config.get('role')=='publish' and doc:
                old = json.loads(db.execute('SELECT manifest FROM shared_library').fetchone()[0])
                if old and old['library']==doc['library'] and old['writer']==self.writer:
                    active = {s[k] for s in doc['stories'] for k in ('asset','preview')}
                    db.executemany('INSERT OR IGNORE INTO retired_assets VALUES (?,?,?)',
                        [(doc['library'],s[k],ext) for s in old['stories']
                         for k,ext in [('asset','.html'),('preview','.jpg')] if s[k] and s[k] not in active])
            db.execute('UPDATE shared_library SET config=?,manifest=?',
                       (json.dumps(config), encoded(doc).decode()))

    def info(self):
        with self.cat.connection() as db:
            config = json.loads(db.execute('SELECT config FROM shared_library').fetchone()[0])
        return dict(**config, collaborator=self.collaborator, checked=self.checked, busy=self.busy,
                    error=self.message if config else '', interval=INTERVAL, skipped=self.skipped)

    def fingerprint(self, path, *, story=False):
        info = ordinary(path).stat()
        require(0<info.st_size<=(LIMIT if story else 200000), 'Invalid shared asset size.')
        token = (info.st_mtime_ns, info.st_size, info.st_ctime_ns, info.st_ino)
        previous = self.hashes.get(path)
        if previous and previous[0]==token:
            return previous[1]
        if story:
            check_story(path, info.st_size)
        digest = sha256()
        with path.open('rb') as f:
            while chunk := f.read(1024*1024):
                digest.update(chunk)
        result = digest.hexdigest()
        self.hashes[path] = token, result
        return result

    def master_digest(self, path, story_id):
        # Bind all bytes except the precisely bounded, editable settings area.
        from partial import read_prefix
        from rendering import header
        stat = ordinary(path).stat()
        require(stat.st_nlink==1, 'Shared masters cannot be hard links.')
        token = (story_id,stat.st_size,stat.st_mtime_ns,stat.st_ctime_ns,stat.st_ino)
        previous = self.hashes.get(path)
        if previous and previous[0]==token:
            return previous[1]
        start,_,doc = header(path,settings=True)
        require(doc.get('mosaicSave',{}).get('id')==story_id, 'A different story replaced the master.')
        read_prefix(path,start,doc)
        h = sha256()
        with path.open('rb') as f:
            h.update(f.read(start))
            f.seek(start+doc['mosaicSave']['room'])
            while chunk := f.read(1024*1024):
                h.update(chunk)
        self.hashes[path] = token,h.hexdigest()
        return h.hexdigest()

    def seed_master(self,root,story,src):
        from rendering import header
        doc = header(src,settings=True)[2]
        require('mosaicSave' in doc, 'Select local stories in Rendering → Upgrade HTML before enabling shared editing.')
        story['master'] = doc['mosaicSave']['id']
        dest = story_path(root,story)
        dest.parent.mkdir(exist_ok=True)
        story['asset'] = self.master_digest(src,story['master'])
        if not dest.exists():
            install(src,dest,create=True,expected=self.fingerprint(src,story=True))
        require(self.master_digest(dest,story['master'])==story['asset'],
                'A different master already exists. Keep its edits and add the new image as a separate record.')

    def build(self, root, config, old):
        nodes, rows, self.skipped = selection(self.cat, config['projects'])
        data = dict(format=FORMAT, library=config['library'], writer=self.writer,
                    revision=config['revision']+1, nodes=nodes, stories=[])
        files = {}
        existing = {s['id']:s for s in (old or {}).get('stories',[])}
        if config.get('editable') or (old and old['format']==WORKSPACE):
            data.update(format=WORKSPACE,editable=bool(config.get('editable')))
        for row in rows:
            src = Path(row['path'])
            previous = existing.get(row['id'],{})
            require('master' in previous or status(row)=='Available', f"Review or relink {row['title']} in Check files before syncing.")
            story = dict(id=row['id'], title=row['title'], datasets=row['datasets'], bytes=row['bytes'],
                         details=row['details'], tags=row['tags'] if config['tags'] else '',
                         notes=row['notes'] if config['notes'] else '', preview=None)
            if 'master' in previous:
                # Never reseed a master from the publisher's personal original.
                for k in ('asset','bytes','master'):
                    story[k] = previous[k]
            elif config.get('editable'):
                self.seed_master(root,story,src)
            else:
                story['asset'] = self.fingerprint(src,story=True)
                files[asset_path(root,story['asset'],'.html')] = src
            if row['thumb']:
                story['preview'] = sha256(row['thumb']).hexdigest()
                files[asset_path(root,story['preview'],'.jpg')] = row['thumb']
            data['stories'].append(story)
        validate(data)
        encoded(data)  # Check the metadata limit before copying any files.
        if files:
            (root/ASSETS).mkdir(exist_ok=True)
        for path, content in files.items():
            install(content,path)
        return old if old and dict(data,revision=old['revision'])==old else data

    def verify(self,root,doc):
        stamps = {}
        for item in doc['stories']:
            for key,ext in [('asset','.html'),('preview','.jpg')]:
                digest = item[key]
                if not digest:
                    continue
                path = story_path(root,item) if key=='asset' else asset_path(root,digest,ext)
                if not path.exists():
                    raise ValueError(f"Waiting for Dropbox to deliver {item['title']}. The previous view is still available.")
                if key=='asset':
                    require(path.stat().st_size==item['bytes'], 'Waiting for the complete story file.')
                    stamps[item['id']] = path.stat().st_mtime_ns
                actual = (self.master_digest(path,item['master']) if key=='asset' and 'master' in item
                          else self.fingerprint(path,story=key=='asset'))
                require(actual==digest,
                        'A shared file failed its integrity check. Wait for Dropbox or ask the publisher to restore it.')
        return stamps

    def sync(self, config, previous, configuring=False):
        storage = self.storage
        require(config['root']==storage.dropbox, 'The shared location changed. Reconnect Shared Library.')
        root = connected(storage)
        current = read_manifest(root)
        if previous:
            require(current and current['library']==previous['library'] and current['writer']==previous['writer'],
                    'Shared manifest missing or replaced. Keeping the last complete view.')
            require(current['revision']>previous['revision'] or current==previous,
                    'Stale or conflicting revision. Keeping the last complete view.')
        if config['role']=='publish':
            require(storage.publish and not self.collaborator, 'Enable publishing in Dropbox first.')
            require(current==previous and (not current or current['writer']==self.writer),
                    'Another publisher changed this library. Resolve the conflict before publishing.')
            doc = self.build(root, config, current)
        else:
            require(current, 'Waiting for mosaic-shared.json. Choose the same folder as the publisher.')
            require(current['library']==config['library'] and current['writer']==config['writer'],
                    'The shared library changed. Stop sync and verify the folder before following again.')
            doc = current
        stamps = self.verify(root,doc)
        if doc!=current:
            require(read_manifest(root)==current,'Manifest changed during publication. Check for a second publisher.')
            install(encoded(doc),root/MANIFEST,manifest=True,create=current is None)
        updated = dict(config,library=doc['library'], revision=doc['revision'], count=len(doc['stories']))
        updated['editable'] = doc.get('editable',False)
        if configuring or previous!=doc or updated!=config:
            self.save(updated,doc)
        self.stamps = stamps
        self.message = ''
        self.checked = datetime.now(timezone.utc).isoformat(timespec='seconds')

    def command(self, args):
        require(self.lock.acquire(blocking=False), 'A sync or publication is already running. Try again shortly.')
        self.busy = True
        try:
            action = args['action']
            if action=='stop':
                self.save({},None)
                self.message = ''
                self.checked = ''
                self.skipped = 0
                self.stamps = {}
                return self.info()
            config, previous = self.load()
            if action in ('publish','follow'):
                root = connected(self.storage)
                require(str(root)==args['path'], 'Dropbox folder changed. Review the location again.')
                current = read_manifest(root)
                if action=='publish':
                    require(self.storage.publish and not self.collaborator, 'Publishing is disabled.')
                    require(not current or current['writer']==self.writer, 'This library already has a publisher. Choose Follow instead.')
                    projects = args['projects']
                    require(isinstance(projects,list) and projects and all(valid_id(p) for p in projects),
                            'Choose at least one project.')
                    with self.cat.connection() as db:
                        known = {r[0] for r in db.execute("SELECT id FROM nodes WHERE kind='project'")}
                    require(set(projects)<=known, 'The project selection changed. Reopen Shared Library.')
                    require(args.get('confirm') is True, 'Confirm automatic publication first.')
                    if config:
                        require(config['root']==str(root) and previous==current,'Sync conflict. Resolve it before changing publication.')
                    config = dict(role=action,root=str(root),projects=projects,editable=args.get('editable') is True,tags=args.get('tags') is True,
                                  notes=args.get('notes') is True,library=current['library'] if current else str(uuid4()),
                                  revision=current['revision'] if current else 0)
                    previous=current
                else:
                    require(current,'No mosaic-shared.json yet. Wait for Dropbox or check the selected folder.')
                    require(current['writer']!=self.writer, 'This is your published library. Manage it as publisher.')
                    require(not config or config['role']=='follow','Stop publishing before following a library.')
                    if not config:
                        config=dict(role=action,root=str(root),library=current['library'],
                                    writer=current['writer'],revision=0)
                        # Remember the chosen source while waiting for its first assets.
                        self.save(config,None)
            elif action!='sync':
                raise ValueError('Unknown shared library action.')
            if config:
                self.sync(config,previous,configuring=action!='sync')
        except (ValueError, OSError, sqlite3.Error) as exc:
            self.message=str(exc)
            raise
        finally:
            self.busy=False
            self.lock.release()
        return self.info()

    def start(self):
        def watch():
            while not self.stop.is_set():
                try:
                    if not self.lock.locked() and self.info().get('role') and not self.busy:
                        self.command({'action':'sync'})
                except Exception as exc:
                    self.message=str(exc)
                self.stop.wait(INTERVAL)
        Thread(target=watch,daemon=True,name='Mosaic shared library').start()

    def view(self):
        config,doc=self.load()
        require(config and doc and config['root']==self.storage.dropbox,'No complete shared revision is available yet.')
        root=Path(config['root'])
        images=[]
        for e in doc['stories']:
            path=story_path(root,e)
            row=dict(id='shared-'+e['id'],path=str(path),title=e['title'],tags=e['tags'],notes=e['notes'],
                     kind='Mosaic HTML',datasets=e['datasets'],details=e['details'],bytes=e['bytes'],
                     preview=bool(e['preview']),added='',stamp=self.stamps.get(e['id'],0))
            if (not row['stamp'] or 'master' in e) and path.exists():
                # The previous complete revision remains usable after a restart
                # while a newer revision is still arriving.
                try:
                    if (self.master_digest(path,e['master']) if 'master' in e else self.fingerprint(path,story=True))==e['asset']:
                        row['stamp']=path.stat().st_mtime_ns
                except (ValueError, OSError):
                    pass
            row['status']=status(row)
            images.append(row)
        return dict(nodes=doc['nodes'],images=images,undo=None)

    def image(self,key):
        config,doc=self.load()
        require(config and doc and config['root']==self.storage.dropbox,'Shared Library is disconnected.')
        e=next((e for e in doc['stories'] if 'shared-'+e['id']==key),None)
        require(e,'Story is no longer shared. Refresh the library.')
        root=Path(config['root'])
        path=story_path(root,e)
        require((self.master_digest(path,e['master']) if 'master' in e else self.fingerprint(path,story=True))==e['asset'],'Shared file changed. Wait for synchronization.')
        thumb=None
        if e['preview']:
            file=asset_path(root,e['preview'],'.jpg')
            if file.exists() and self.fingerprint(file)==e['preview']:
                thumb=file.read_bytes()
        return dict(id=key,path=str(path),bytes=e['bytes'],stamp=path.stat().st_mtime_ns,kind='Mosaic HTML',
                    thumb=thumb,editable=bool(doc.get('editable') and 'master' in e),library=doc['library'])
