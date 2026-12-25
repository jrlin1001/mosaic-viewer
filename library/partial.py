"""Fixed-position saves and one-time conversion of standalone HTML."""
from datetime import datetime
from hashlib import sha256
import json
import os
from pathlib import Path
from uuid import uuid4

from batch import digest, identity, safe_dir, staging
from folder_import import PAYLOAD, END, LIMIT
from live import ordinary
from portable import BOUNDARY, check_info, portable_payload, prefix
from rendering import header, require, validate_settings, verify_tiles


def compatible(old, new):
    validate_settings(new)
    def rendered(ex):
        return sorted(g['Path'] for g in ex['Groups'] if g.get('Path'))
    require(rendered(old)==rendered(new),'Rendered image sources changed. Use Save as.')
    def image_data(ex):
        return [{k:v for k,v in im.items() if k!='Description'} for im in ex['Images']]
    require(image_data(old)==image_data(new) and old.get('Channels')==new.get('Channels'),
            'The image or source channels changed. Use Save as.')


def upgrade(owner, row, path, stamp, exhibit=None):
    _, end, doc = header(path,settings=True)
    require('mosaicSave' not in doc, 'Already upgraded.')
    if exhibit is None:
        exhibit = doc['exhibit']
    compatible(doc['exhibit'], exhibit)
    payload = portable_payload(exhibit, doc['tiles'], doc['blockSize'])
    template = (Path(__file__).resolve().parents[1]/'index.html').read_bytes()
    start = template.index(PAYLOAD)+len(PAYLOAD)
    tail = template[template.index(END,start):]
    last = verify_tiles(path,end,doc)
    total = start + len(payload) + last-end + len(tail)
    require(total<=LIMIT, 'Upgraded HTML would exceed the 300 MB Library limit.')
    with staging(path.parent) as tmp:
        # Use our own viewer code. Only vetted image blocks cross from the old shell.
        with tmp.open('wb') as out, path.open('rb') as src:
            out.write(template[:start])
            out.write(payload)
            src.seek(end)
            remaining = last-end
            while remaining:
                chunk = src.read(min(remaining, 1024*1024))
                require(chunk, 'Unexpected end of story.')
                out.write(chunk)
                remaining -= len(chunk)
            out.write(tail)
            out.flush()
            os.fsync(out.fileno())
        _, pos, updated = header(tmp,settings=True)
        verify_tiles(tmp,pos,updated)
        require(updated==json.loads(payload) and tmp.stat().st_size==total and identity(path)==stamp,
                'Story changed during upgrade. Reopen it and retry.')
        backup = owner.replace(row,path,stamp,tmp,digest(tmp))
    return dict(info=updated['mosaicSave'],stamp=str(path.stat().st_mtime_ns),
                bytesWritten=total,backup=backup)


def read_prefix(path, start, doc):
    info = doc['mosaicSave']
    check_info(info)
    with path.open('rb') as f:
        f.seek(start)
        raw = f.read(info['room'])
        old = raw.rstrip(b' ')
        require(len(raw)==info['room'] and f.read(len(BOUNDARY))==BOUNDARY and
                json.loads(old+b'}')==dict(mosaicSave=info,exhibit=doc['exhibit']),
                'Invalid settings boundary. Use Save as.')
    return old


def write_checked(stream, start, data):
    stream.seek(start)
    require(stream.write(data)==len(data), 'Short write while saving settings.')
    stream.flush()
    os.fsync(stream.fileno())
    stream.seek(start)
    require(stream.read(len(data))==data, 'Could not verify the saved settings.')


def undo_pending(owner, db, item):
    path = ordinary(Path(item['source']))
    if item['image'].startswith('shared-'):
        from profiles import shared_path
        require(shared_path(owner.s,item['image'])==path,'Shared master moved. Recovery paused.')
        row = dict(path=str(path),stamp=item['stamp'])
    else:
        owner.local(path)
        row = db.execute('SELECT * FROM images WHERE id=?',(item['image'],)).fetchone()
    start, old, new = item['offset'], item['prior'], item['patch']
    info = json.loads(old.rstrip(b' ')+b'}')['mosaicSave']
    check_info(info)
    with path.open('r+b') as f:
        stat = os.fstat(f.fileno())
        require(row and row['path']==str(path) and row['stamp']==item['stamp'] and
                str((stat.st_dev,stat.st_ino,stat.st_size))==item['fileid'] and
                len(new)==len(old)<=info['room'] and len(PAYLOAD)<=start<=524288 and
                f.read(start).endswith(PAYLOAD), 'File identity changed. Recovery paused.')
        f.seek(start+info['room'])
        require(f.read(len(BOUNDARY))==BOUNDARY, 'File layout changed. Recovery paused.')
        f.seek(start)
        live = f.read(len(old))
        require(len(live)==len(old) and all(c==a or c==b for c,a,b in zip(live,old,new)),
                'External edit detected. Recovery paused.')
        if live!=old:
            write_checked(f,start,old)
    os.utime(path,ns=(stat.st_atime_ns,item['stamp']))
    db.execute('DELETE FROM pending_settings WHERE image=?',(item['image'],))


def recover(owner, key=None):
    with owner.cat.connection() as db:
        db.execute('BEGIN IMMEDIATE')
        for item in db.execute('SELECT * FROM pending_settings').fetchall():
            if key is None and owner.s.live.collaborator and not item['image'].startswith('shared-'):
                continue
            if key is None or key==item['image']:
                try:
                    undo_pending(owner,db,item)
                except (ValueError,OSError) as exc:
                    if key is not None:
                        raise
                    print('Settings recovery pending for',item['source'],exc,flush=True)


def patch(owner,row,path,stamp,start,doc,exhibit):
    compatible(doc['exhibit'],exhibit)
    old = read_prefix(path,start,doc)
    info = dict(doc['mosaicSave'],revision=uuid4().hex)
    new = prefix(exhibit,info)
    length = max(len(old),len(new))
    require(length<=info['room'], 'Settings area full. Use Save as for a larger story.')
    old_bytes,new_bytes = old.ljust(length),new.ljust(length)
    key = row['id']
    folder = safe_dir(owner.s.storage,'Rendering backups')
    backup = folder/(uuid4().hex+'.settings')
    before = sha256(old+b'}').hexdigest()
    with backup.open('xb') as f:
        f.write(old+b'}')
        f.flush()
        os.fsync(f.fileno())
    require(digest(backup)==before, 'Settings backup failed verification.')
    # Persist both sides before touching the HTML. The second transaction either
    # commits history + catalog together or leaves a replayable undo record.
    with owner.cat.connection() as db:
        db.execute('BEGIN IMMEDIATE')
        require(not db.execute('SELECT 1 FROM pending_settings WHERE image=?',(key,)).fetchone(),
                'Unfinished save. Reopen Library to recover it.')
        require(owner.record(key)[2]==stamp,'File changed. Reopen it before saving.')
        db.execute('INSERT INTO pending_settings VALUES (?,?,?,?,?,?,?)',
                   (key,str(path),str(stamp[1:4]),row['stamp'],start,old_bytes,new_bytes))
    try:
        with owner.cat.connection() as db:
            db.execute('BEGIN IMMEDIATE')
            require(db.execute('SELECT 1 FROM pending_settings WHERE image=? AND patch=?',(key,new_bytes)).fetchone()
                    and owner.record(key)[2]==stamp,'File changed. Reopen it before saving.')
            with path.open('r+b') as f:
                stat = os.fstat(f.fileno())
                f.seek(start)
                require((stat.st_dev,stat.st_ino,stat.st_size)==stamp[1:4] and
                        f.read(length)==old_bytes, 'Story changed before save.')
                write_checked(f,start,new_bytes)
            saved = path.stat()
            require(saved.st_size==stamp[3], 'File size changed while saving.')
            db.execute("UPDATE images SET stamp=?,thumb=NULL,details='' WHERE id=?",(saved.st_mtime_ns,key))
            db.execute('INSERT INTO render_history(image,source,backup,original,modified,saved) VALUES (?,?,?,?,?,?)',
                       (key,str(path),backup.name,before,'settings:'+sha256(new).hexdigest(),
                        datetime.now().isoformat(timespec='seconds')))
            db.execute('DELETE FROM pending_settings WHERE image=?',(key,))
    except BaseException:
        recover(owner,key)
        raise
    return dict(info=info,stamp=str(saved.st_mtime_ns),bytesWritten=length,backup=str(backup))


def restore(owner,row,path,stamp,item):
    start,_,doc = header(path,settings=True)
    require(str(path)==item['source'] and 'mosaicSave' in doc and
            'settings:'+sha256(read_prefix(path,start,doc)).hexdigest()==item['modified'],
            'This story has changed. Automatic restore stopped.')
    backup = ordinary(safe_dir(owner.s.storage,'Rendering backups')/Path(item['backup']).name)
    data = backup.read_bytes()
    require(sha256(data).hexdigest()==item['original'], 'Backup failed verification.')
    prior = json.loads(data)
    require(prior['mosaicSave']['id']==doc['mosaicSave']['id'],'Different story. Restore stopped.')
    patch(owner,row,path,stamp,start,doc,prior['exhibit'])
    return row['title']


def save(owner,args):
    row,path,stamp = owner.record(args['id'])
    owner.local(path)
    start,_,doc = header(path,settings=True)
    require(str(row['stamp'])==args.get('stamp') and
            doc.get('mosaicSave',{}).get('revision')==args.get('revision'),
            'A newer version exists. Reopen it or use Save as.')
    if 'mosaicSave' not in doc:
        require(args.get('upgrade') is True,'Confirm the one-time upgrade before saving.')
        return upgrade(owner,row,path,stamp,args['exhibit'])
    return patch(owner,row,path,stamp,start,doc,args['exhibit'])
