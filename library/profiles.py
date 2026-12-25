"""Private workspaces and explicit, revision-checked writes to HTML masters."""
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
from uuid import uuid4

from batch import identity, safe_dir
from live import ordinary, read_manifest, story_path
from partial import compatible, patch
from portable import encode_json
from rendering import header, require


def shared_path(server, key):
    config,doc = server.live.load()
    require(doc and config.get('root')==server.storage.dropbox, 'Shared library disconnected.')
    root = Path(config['root'])
    require(doc.get('editable') and read_manifest(root)==doc,
            'Shared edits are disabled or the manifest changed. Sync the library first.')
    entry = next((s for s in doc['stories'] if 'shared-'+s['id']==key),None)
    require(entry and 'master' in entry,'This story is read-only.')
    path = ordinary(story_path(root,entry))
    require(path.stat().st_nlink==1 and not any(path.parent.glob(path.stem+' (*).html')),
            'Resolve conflicting Dropbox copies or hard links before editing.')
    return path


class Master:
    """The same bounded write and undo journal as a local story, without relinking."""
    def __init__(self, server):
        self.s = server
        self.cat = server.catalog

    def record(self, key):
        path = shared_path(self.s,key)
        row = self.s.live.image(key)
        require(path==Path(row['path']) and row['editable'],'Sync and reopen the shared story.')
        return row,path,identity(path)


def command(server,args):
    key,action = args['id'],args['action']
    require(isinstance(key,str),'Invalid story.')
    shared = key.startswith('shared-')
    with server.sharing.lock, server.catalog._mutex:
        owner = Master(server) if shared else server.rendering
        if shared:
            row = server.live.image(key)
            path = Path(row['path'])
            stamp = identity(path)
            writable = row['editable']
        else:
            row,path,stamp = owner.record(key)
            writable = not server.live.collaborator
            try:
                owner.local(path)
            except ValueError:
                writable = False
        token = str(stamp[4])
        if action=='check' and token==args.get('stamp') and not shared:
            return dict(stamp=token,writable=writable)
        start,_,doc = header(path,settings=True)
        info = doc.get('mosaicSave')
        require(info and info['id']==args.get('story'), 'The image changed. Reopen this story.')
        scope = (row['library'] if shared else 'private')+'/'+key+'/'+info['id']
        with server.catalog.connection() as db:
            pref = db.execute('SELECT * FROM personal_views WHERE scope=?',(scope,)).fetchone()
            name = db.execute('SELECT name FROM viewer_identity WHERE id=1').fetchone()
            if action=='backup':
                record=db.execute('SELECT backup,original FROM render_history WHERE image=? AND source=? '
                                  "AND modified LIKE 'settings:%' ORDER BY id DESC LIMIT 1",
                                  (key,str(path))).fetchone()
                require(record,'No previous master settings saved on this computer for this story.')
                folder=safe_dir(server.storage,'Rendering backups')
                data=ordinary(folder/Path(record['backup']).name).read_bytes()
                require(sha256(data).hexdigest()==record['original'],'Settings backup failed verification.')
                prior=json.loads(data)
                require(prior['mosaicSave']['id']==info['id'],'The backup belongs to another image.')
                compatible(doc['exhibit'],prior['exhibit'])
                return dict(exhibit=prior['exhibit'])
            if action in ('load','check'):
                result=dict(info=info,stamp=token,writable=writable)
                if action=='load':
                    result.update(profile=json.loads(pref['data']) if pref else None,
                                  version=pref['version'] if pref else None,editor=name[0] if name else '')
                if action=='load' or info['revision']!=args.get('revision'):
                    result['master']=doc['exhibit']
                return result
            require(args.get('version')==(pref['version'] if pref else None),
                    'Another tab changed your local settings. Use Save as or reopen the story.')
            if action=='personal':
                profile=args['profile']
                require(profile.get('mode') in ('local','master'),'Unknown view mode.')
                if profile.get('local') is not None:
                    compatible(doc['exhibit'],profile['local'])
                data=encode_json(profile)
                require(len(data)<=10_000_000,'Personal settings exceed 10 MB. Export a copy.')
                name=args.get('editor','').strip()
                require(len(name)<=80 and (not name or name.isprintable()),'Invalid display name.')
                if name:
                    db.execute('INSERT OR REPLACE INTO viewer_identity VALUES (1,?)',(name,))
                version=uuid4().hex
                db.execute('INSERT OR REPLACE INTO personal_views VALUES (?,?,?)',(scope,version,data))
                return dict(version=version)
        require(action=='update' and writable and args.get('confirm') is True,
                'Master updates require edit access and confirmation.')
        if info['revision']!=args.get('revision') or token!=args.get('stamp'):
            return dict(conflict=True,info=info,stamp=token,master=doc['exhibit'])
        require(not server.rendering.state['running'],'Wait for the batch to finish.')
        editor=args.get('editor','').strip()
        require(0<len(editor)<=80 and editor.isprintable(),'Enter a display name of up to 80 characters.')
        categories=args.get('categories')
        require(isinstance(categories,list) and categories and set(categories)<=
                {'annotations','groups','rendering','story','rotation','playback'},'Select settings to update.')
        if shared:
            require(owner.record(key)[2]==stamp,'The master changed. Review again.')
        else:
            owner.local(path)
        exhibit=args['exhibit']
        exhibit['MosaicEditor']=dict(name=editor,updated=datetime.now(timezone.utc).isoformat(timespec='seconds'),
                                     categories=categories)
        result=patch(owner,row,path,stamp,start,doc,exhibit)
        with server.catalog.connection() as db:
            db.execute('INSERT OR REPLACE INTO viewer_identity VALUES (1,?)',(editor,))
        return dict(info=result['info'],stamp=result['stamp'],bytesWritten=result['bytesWritten'],master=exhibit)
