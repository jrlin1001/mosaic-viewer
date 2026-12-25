"""Local, preview-bound batch updates to standalone Mosaic HTML stories."""
from contextlib import contextmanager
from copy import deepcopy
from datetime import datetime
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import tempfile
from threading import Event, Lock, Thread
from uuid import uuid4

from catalog import add_image, status
from folder_import import LIMIT
from live import ASSETS, asset_path, ordinary, read_manifest
from rendering import Unmatched, channels, encode, header, opening, require, transform, verify_tiles
from sharing import connected, retry_locked


def digest(path):
    h = sha256()
    with path.open('rb') as stream:
        while data := stream.read(1024*1024):
            h.update(data)
    return h.hexdigest()


def identity(path):
    s = ordinary(path).stat()
    return str(path), s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns


def safe_dir(storage, name):
    directory = storage.file.parent/name
    storage.check_local(storage.dropbox, directory)
    directory.mkdir(mode=0o700, exist_ok=True)
    require(directory.resolve()==directory, 'Choose local storage without symbolic links.')
    return directory


@contextmanager
def staging(parent):
    with tempfile.NamedTemporaryFile(dir=parent, suffix='.part', delete=False) as stream:
        path = Path(stream.name)
    try:
        yield path
    finally:
        path.unlink(missing_ok=True)


def copy_verified(src, dest):
    with src.open('rb') as f, dest.open('wb') as out:
        shutil.copyfileobj(f, out, 1024*1024)
        out.flush()
        os.fsync(out.fileno())
    result = digest(dest)
    require(result==digest(src), 'File changed or copy failed verification.')
    return result


def rewrite(src, tmp, start, end, payload):
    """Only replace the JSON. Hash the exact expected output as it streams to disk."""
    expected = sha256()
    with src.open('rb') as f, tmp.open('wb') as out:
        def write(data):
            expected.update(data)
            out.write(data)
        write(f.read(start))
        write(payload)
        f.seek(end)
        while chunk := f.read(1024*1024):
            write(chunk)
        out.flush()
        os.fsync(out.fileno())
    require(digest(tmp)==expected.hexdigest(), 'Written file failed verification.')
    _, offset, doc = header(tmp)
    require(doc==json.loads(payload), 'Written settings failed verification.')
    verify_tiles(tmp,offset,doc)
    return expected.hexdigest()


def error_text(exc):
    if isinstance(exc, (KeyError, TypeError, IndexError, AttributeError, StopIteration)):
        return 'Invalid or unsupported Mosaic story metadata.'
    return str(exc) or 'Could not process this story.'


class Rendering:
    def __init__(self, server):
        self.s = server
        self.cat = server.catalog
        self.lock = Lock()
        self.source = self.plan = None
        self.state = dict(running=False)
        self.cancel = Event()

    def record(self, key):
        row = self.cat.image(key)
        require(row['kind']=='Mosaic HTML' and row['bytes']<=LIMIT,
                'Choose a standalone Mosaic HTML story up to 300 MB.')
        require(status(row)=='Available', 'File missing or changed. Relink it in Check files.')
        path = ordinary(Path(row['path']))
        return row, path, identity(path)

    def local(self, path):
        root = self.s.storage.dropbox
        require(not (root and path.is_relative_to(root)) and ASSETS.casefold() not in
                [p.casefold() for p in path.parts] and not (path.parent/'mosaic-library.json').exists()
                and not (path.parent.name=='Stories' and (path.parent.parent/'mosaic-shared.json').exists()),
                'Shared file protected. Choose Create local copies.')
        require(path.stat().st_nlink==1, 'Hard-linked file. Choose Create local copies.')

    def select(self, args):
        row,path,fingerprint = self.record(args['id'])
        _,_,doc = header(path)
        ex = doc['exhibit']
        mix = args.get('mix')
        if mix is not None:
            require(str(row['stamp'])==args['stamp'] and isinstance(mix,dict) and
                    mix.get('Group') in [g['Name'] for g in ex['Groups']],
                    'Save any new groups and reopen the exported file first.')
            require(isinstance(mix.get('MosaicLayers'),list) and len(mix['MosaicLayers'])==len(channels(ex)),
                    'Source channel list changed. Reopen the file.')
            ex['Stories'] = [dict(Waypoints=[mix])]
            ex['MosaicStart'] = 0
        view = opening(ex)
        info = dict(id=row['id'],title=row['title'],groups=[g['Name'] for g in ex['Groups']],
                    current=view.get('Group') or ex['Groups'][0]['Name'], live=mix is not None,
                    hasMix=bool(view.get('MosaicLayers')), hasView=bool(view.get('Lensing') or view.get('MosaicComparison')))
        self.source = (info,ex,fingerprint)
        self.plan = None
        return info

    def checked_source(self):
        require(self.source, 'Choose Copy rendering settings on a source story first.')
        info,ex,fingerprint = self.source
        require(self.record(info['id'])[2]==fingerprint, 'Source changed. Copy its settings again.')
        return info,ex

    def prepare(self, key, source, options, manual):
        row,path,stamp = self.record(key)
        if not options.get('copy'):
            self.local(path)
        start,end,doc = header(path)
        before = encode(doc)
        changes = transform(source, doc['exhibit'], options, manual)
        payload = encode(doc)
        require(payload!=before, 'Settings already match.')
        if 'mosaicSave' in doc:
            from portable import portable_payload
            payload = portable_payload(doc['exhibit'],doc['tiles'],doc['blockSize'],
                                       fresh=False,info=doc['mosaicSave'])
            changes['partialSave'] = not options.get('copy')
        size = row['bytes']+len(payload)-(end-start)
        require(size<=LIMIT, 'Updated HTML would exceed 300 MB.')
        with self.cat.connection() as db:
            links = [r[0] for r in db.execute('SELECT dataset FROM membership WHERE image=? ORDER BY dataset',(key,))]
        token = stamp, sha256(payload).hexdigest(), links
        return row,path,token,start,end,payload,changes

    def preview(self, args):
        info,ex = self.checked_source()
        require(args['source']==info['id'], 'The source changed. Reopen Apply rendering.')
        keys = args['ids']
        require(isinstance(keys,list) and 0<len(keys)<=1000, 'Select 1–1,000 stories.')
        options = args['options']
        require(isinstance(options,dict) and (options.get('membership',True) or
                options.get('gains',True) or options.get('colors',True)), 'Choose settings to apply.')
        manual = args.get('manual',{})
        results, entries = [], {}
        for key in dict.fromkeys(keys):
            title = 'Unavailable record'
            try:
                title = self.cat.image(key)['title']
                require(key!=info['id'], 'Source story excluded.')
                data = self.prepare(key,ex,options,manual.get(key,{}))
                changes = data[-1]
                if not changes['missing']:
                    del changes['markers']
                partial = bool(changes['missing'] or changes['skipped'])
                results.append(dict(id=key,title=title,status='Partial' if partial else 'Ready',**changes))
                entries[key] = data[2]
            except Unmatched as exc:
                results.append(dict(id=key,title=title,status='Skipped',reason=str(exc),
                                    markers=exc.markers,missing=exc.missing))
            except Exception as exc:
                results.append(dict(id=key,title=title,status='Skipped',reason=error_text(exc)))
        token = uuid4().hex
        self.plan = dict(token=token,options=options,entries=entries,manual=manual,
                         catalog=self.cat.path,location=self.s.storage.dropbox,
                         publishing=self.s.live.info().get('role')=='publish')
        return dict(token=token,results=results,publishing=self.plan['publishing'],
                    size=sum(entry[0][3] for entry in entries.values()))

    def preview_upgrade(self, keys):
        require(isinstance(keys,list) and 0<len(keys)<=1000, 'Select 1–1,000 stories.')
        results,entries = [],{}
        for key in dict.fromkeys(keys):
            title = 'Unavailable record'
            try:
                title = self.cat.image(key)['title']
                row,path,stamp = self.record(key)
                self.local(path)
                require('mosaicSave' not in header(path,settings=True)[2], 'Already upgraded.')
                results.append(dict(id=key,title=title,status='Ready'))
                entries[key] = stamp
            except Exception as exc:
                results.append(dict(id=key,title=title,status='Skipped',reason=error_text(exc)))
        self.plan = dict(token=uuid4().hex,upgrade=True,entries=entries,catalog=self.cat.path,
                         location=self.s.storage.dropbox,publishing=self.s.live.info().get('role')=='publish')
        return dict(token=self.plan['token'],results=results,publishing=self.plan['publishing'],
                    size=sum(entry[3] for entry in entries.values()))

    def backup(self, path):
        folder = safe_dir(self.s.storage,'Rendering backups')
        dest = folder/(uuid4().hex+'.bak')
        with staging(folder) as tmp:
            sha = copy_verified(path,tmp)
            os.replace(tmp,dest)
        dest.with_suffix('.json').write_bytes(encode(dict(source=str(path),sha256=sha,
                                                        saved=datetime.now().isoformat(timespec='seconds'))))
        return dest,sha

    def replace(self, row, path, stamp, tmp, after):
        backup,before = self.backup(path)
        changed = False
        try:
            with self.cat.connection() as db:
                db.execute('BEGIN IMMEDIATE')
                require(identity(path)==stamp and self.record(row['id'])[2]==stamp,
                        'Destination changed after preview.')
                shutil.copymode(path,tmp)
                retry_locked(os.replace,tmp,path)
                changed = True
                stat = path.stat()
                db.execute("UPDATE images SET bytes=?,stamp=?,thumb=NULL,details='' WHERE id=?",
                           (stat.st_size,stat.st_mtime_ns,row['id']))
                db.execute('INSERT INTO render_history(image,source,backup,original,modified,saved) VALUES (?,?,?,?,?,?)',
                           (row['id'],str(path),backup.name,before,after,datetime.now().isoformat(timespec='seconds')))
        except BaseException:
            if changed:
                try:
                    with staging(path.parent) as recovery:
                        copy_verified(backup,recovery)
                        os.utime(recovery,ns=(row['stamp'],row['stamp']))
                        retry_locked(os.replace,recovery,path)
                except Exception as exc:
                    raise ValueError('Restore manually from '+str(backup)) from exc
            raise
        return str(backup)

    def write_one(self, key, plan):
        import partial
        if plan.get('upgrade'):
            row,path,stamp = self.record(key)
            self.local(path)
            require(stamp==plan['entries'][key], 'Story changed. Preview again.')
            result = partial.upgrade(self,row,path,stamp)
            return key, 'Upgraded. Backup: '+result['backup']
        _,source = self.checked_source()
        options = plan['options']
        row,path,token,start,end,payload,_ = self.prepare(key,source,options,plan['manual'].get(key,{}))
        require(token==plan['entries'][key], 'File or dataset links changed. Preview again.')
        copying = options.get('copy')
        target = json.loads(payload)
        if 'mosaicSave' in target:
            if not copying:
                doc = header(path)[2]
                result = partial.patch(self,row,path,token[0],start,doc,target['exhibit'])
                return key, f"{result['bytesWritten']:,} settings bytes saved. Backup: "+result['backup']
            from portable import portable_payload
            payload = portable_payload(target['exhibit'],target['tiles'],target['blockSize'],
                                       minimum=target['mosaicSave']['room'])
        folder = safe_dir(self.s.storage,'Rendered stories') if copying else path.parent
        with staging(folder) as tmp:
            sha = rewrite(path,tmp,start,end,payload)
            require(identity(path)==token[0], 'File changed while reading.')
            if not copying:
                return key, 'Backup: '+self.replace(row,path,token[0],tmp,sha)
            dest = folder/(path.stem[:90]+'-rendered-'+uuid4().hex[:12]+'.html')
            retry_locked(os.rename if os.name=='nt' else os.link,tmp,dest)
            try:
                with self.cat.connection() as db:
                    new = add_image(db,str(dest),None)
                    db.execute('UPDATE images SET title=?,tags=?,notes=? WHERE id=?',
                               (row['title'][:148]+' · Rendered',row['tags'],row['notes'],new))
                    db.executemany('INSERT INTO membership(dataset,image) VALUES (?,?)',[(d,new) for d in token[2]])
            except BaseException:
                dest.unlink(missing_ok=True)
                raise
            return new, 'Copy: '+str(dest)

    def history(self):
        with self.cat.connection() as db:
            return [dict(r) for r in db.execute('''SELECT h.id, i.title, h.saved, h.source
                FROM render_history h JOIN images i ON i.id=h.image
                WHERE h.id IN (SELECT MAX(id) FROM render_history GROUP BY image) ORDER BY h.id DESC''')]

    def restore(self, number):
        with self.cat.connection() as db:
            item = db.execute('SELECT * FROM render_history WHERE id=?',(number,)).fetchone()
        require(item, 'Backup no longer available.')
        row,path,stamp = self.record(item['image'])
        self.local(path)
        if item['modified'].startswith('settings:'):
            import partial
            return partial.restore(self,row,path,stamp,item)
        require(str(path)==item['source'] and digest(path)==item['modified'],
                'The file has changed since this batch. Automatic restore stopped.')
        folder = safe_dir(self.s.storage,'Rendering backups')
        backup = ordinary(folder/Path(item['backup']).name)
        with staging(path.parent) as tmp:
            require(copy_verified(backup,tmp)==item['original'], 'Backup failed verification.')
            _,end,doc = header(tmp,settings=True)
            verify_tiles(tmp,end,doc)
            self.replace(row,path,stamp,tmp,item['original'])
        return row['title']

    def run(self, plan, keys):
        try:
            for key in keys:
                if self.cancel.is_set():
                    break
                title = 'Unavailable record'
                try:
                    with self.cat._mutex:
                        title = self.cat.image(key)['title']
                        self.state['current'] = title
                        saved,detail = self.write_one(key,plan)
                    result = dict(id=saved,title=title,ok=True,detail=detail)
                except Exception as exc:
                    result = dict(title=title,ok=False,detail=error_text(exc))
                self.state['results'].append(result)
            if plan['publishing'] and any(r['ok'] for r in self.state['results']):
                self.state['current'] = 'Updating shared library…'
                try:
                    config,previous = self.s.live.load()
                    self.s.live.sync(config,previous)
                    self.state['publication'] = 'Shared manifest updated. Allow time for Dropbox to sync.'
                except Exception as exc:
                    self.s.live.message = error_text(exc)
                    self.state['publication'] = 'Local changes saved. Publication pending: '+error_text(exc)
        finally:
            self.s.sharing.lock.release()
            self.state['running'] = False

    def command(self, args):
        require(not self.s.live.collaborator, 'Batch rendering is disabled in the collaborator edition.')
        action = args['action']
        if action=='status':
            return deepcopy(self.state)
        if action=='cancel':
            self.cancel.set()
            return True
        with self.lock:
            require(not self.state['running'], 'A batch is running. Wait for it to finish.')
            if action=='source':
                return self.source[0] if self.source else None
            if action=='history':
                return self.history()
            if action=='select':
                return self.select(args)
            if action=='upgradePreview':
                self.plan = None
                return self.preview_upgrade(args['ids'])
            if action=='preview':
                self.plan = None
                return self.preview(args)
            require(self.s.sharing.lock.acquire(False), 'Publication or transfer in progress. Try again shortly.')
            started = False
            try:
                if action=='save':
                    import partial
                    with self.cat._mutex:
                        return partial.save(self,args)
                if action=='restore':
                    require(args.get('confirm') is True, 'Confirm restoration.')
                    with self.cat._mutex:
                        return self.restore(args['id'])
                if action in ('reviewCleanup','cleanup'):
                    with self.cat._mutex:
                        return self.cleanup(args)
                require(action=='apply' and args.get('confirm') is True, 'Preview and confirm the batch.')
                plan = self.plan
                require(plan and args['token']==plan['token'] and self.cat.path==plan['catalog']
                        and self.s.storage.dropbox==plan['location'] and
                        plan['publishing']==(self.s.live.info().get('role')=='publish'),
                        'Preview expired or storage changed. Review the files again.')
                if not plan.get("upgrade"):
                    self.checked_source()
                keys = list(dict.fromkeys(args['ids']))
                require(keys and set(keys)<=plan['entries'].keys(), 'Select only reviewed, compatible stories.')
                self.plan = None
                self.cancel.clear()
                self.state = dict(running=True,current='',total=len(keys),results=[])
                Thread(target=self.run,args=(plan,keys),name='Mosaic rendering',daemon=False).start()
                started = True
                return deepcopy(self.state)
            finally:
                if not started:
                    self.s.sharing.lock.release()

    def cleanup(self, args):
        """Only quarantine known retired assets of this publisher, after a second review."""
        live = self.s.live
        config, doc = live.load()
        root = connected(self.s.storage)
        require(config.get('role')=='publish' and self.s.storage.publish and
                config['root']==str(root) and doc and doc['writer']==live.writer and
                doc==read_manifest(root), 'Sync as the original publisher before reviewing older copies.')
        live.verify(root,doc)
        active = {s[k] for s in doc['stories'] for k in ('asset','preview')}
        files = []
        with self.cat.connection() as db:
            local = {Path(r[0]).resolve() for r in db.execute('SELECT path FROM images')}
            retired = list(db.execute('SELECT digest,ext FROM retired_assets WHERE library=?',(doc['library'],)))
        for sha,ext in retired:
            if sha in active or ext not in ('.html','.jpg'):
                continue
            path = asset_path(root,sha,ext)
            if path.exists() and ordinary(path) not in local and path.stat().st_nlink==1:
                files.append((path.name, path.stat().st_size, path.stat().st_mtime_ns))
        token = sha256(encode([str(root),doc['library'],doc['revision'],sorted(files)])).hexdigest()
        if args['action']=='reviewCleanup':
            return dict(token=token,files=files,size=sum(x[1] for x in files))
        require(files and token==args['token'] and args.get('confirm') is True,
                'Obsolete file list changed. Review it again.')
        recovery = safe_dir(self.s.storage,'Retired assets')/uuid4().hex
        recovery.mkdir()
        for name,_,_ in files:
            path = ordinary(root/ASSETS/name)
            require(copy_verified(path,recovery/name)==path.stem, 'Unexpected file contents. Cleanup stopped.')
        for name,_,_ in files:
            path = ordinary(root/ASSETS/name)
            require(read_manifest(root)==doc and digest(path)==path.stem, 'Library changed. Cleanup stopped.')
            retry_locked(path.unlink)
        return dict(count=len(files),folder=str(recovery))
