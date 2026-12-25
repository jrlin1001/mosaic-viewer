from hashlib import sha256
import json
from pathlib import Path
import shutil
import tempfile
from unittest import TestCase
from unittest.mock import patch

from live import ASSETS, MANIFEST
from server import make_server
from test_folder_import import story


class LiveTests(TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name).resolve()
        self.root = self.base/'Dropbox'/'Shared'
        self.root.mkdir(parents=True)
        self.publisher = self.workstation('publisher',self.root,True)
        self.cat = self.publisher.catalog
        self.project = self.create('project','CRC / Orion')
        self.folder = self.create('folder','Kidney',self.project)
        self.ds = self.create('dataset','HTG-D',self.folder)
        self.second = self.create('dataset','HTG-B',self.project)
        self.empty = self.create('folder','Empty',self.project)
        self.other = self.create('project','Unrelated')
        self.private = self.create('dataset','Private',self.other)
        self.image = self.add('XT344',self.ds)
        self.cat.update('link',dict(id=self.image,dataset=self.second))
        self.cat.update('link',dict(id=self.image,dataset=self.private))
        self.add('secret',self.private)
        self.add('unfiled',None)
        self.cat.update('edit',dict(id=self.image,title='Case 344',tags='kidney',notes='local only'))
        self.options = dict(action='publish',path=str(self.root),projects=[self.project],tags=True,confirm=True)
        self.path = self.root/MANIFEST

    def workstation(self,name,root,writer=False):
        s = make_server(self.base/name/'catalog.sqlite',collaborator=not writer)
        self.addCleanup(s.server_close)
        s.storage.connect(dict(previous='',path=str(root),publish=writer))
        return s

    def create(self,kind,name,parent=None):
        return self.cat.update('create',dict(kind=kind,name=name,parent=parent))

    def add(self,name,target,content=None):
        file = self.base/(name+'.html')
        file.write_bytes(story(content or name))
        return self.cat.update('add',dict(paths=[str(file)],dataset=target))[0]

    def follow(self,host,root=None):
        return host.live.command(dict(action='follow',path=str(root or self.root)))

    def sync(self,host):
        return host.live.command(dict(action='sync'))

    def test_exact_hierarchy_duplicate_links_and_private_local_state(self):
        with self.cat.connection() as db:
            db.execute("UPDATE images SET thumb=?,details=? WHERE id=?",(b'\xff\xd8test','4 layers',self.image))
        self.add('backup',self.second,'XT344')
        self.publisher.live.command(self.options)
        raw = self.path.read_text()
        for private in [str(self.base),'local only','Private','unfiled','Unrelated','secret']:
            self.assertNotIn(private,raw)
        self.assertEqual(len(list((self.root/ASSETS).glob('*.html'))),1)
        self.assertFalse(list(self.root.rglob('*.sqlite')))
        self.assertEqual(self.publisher.sharing.command(dict(action='discover'))['count'],0)
        other = self.base/'Other team'/'Different root'
        shutil.copytree(self.root,other)
        user = self.workstation('user',other)
        user.catalog.update('create',dict(kind='project',name='CRC / Orion'))
        personal = user.catalog.state()
        self.follow(user,other)
        view = user.live.view()
        self.assertEqual(len(view['nodes']),5)
        self.assertEqual({n['name'] for n in view['nodes']},{'CRC / Orion','Kidney','HTG-D','HTG-B','Empty'})
        img = next(i for i in view['images'] if i['title']=='Case 344')
        self.assertEqual(set(img['datasets']),{self.ds,self.second})
        self.assertEqual((img['tags'],img['notes'],img['details']),('kidney','','4 layers'))
        self.assertTrue(Path(img['path']).is_relative_to(other))
        self.assertEqual(user.live.image(img['id'])['thumb'],b'\xff\xd8test')
        self.assertEqual(user.catalog.state(),personal)
        self.assertEqual(sha256((other/MANIFEST).read_bytes()).hexdigest(),sha256(self.path.read_bytes()).hexdigest())

    def test_updates_renames_moves_removals_restart_and_stop(self):
        self.publisher.live.command(dict(self.options,notes=True))
        user = self.workstation('user',self.root)
        self.follow(user)
        before=self.path.stat().st_mtime_ns
        self.sync(self.publisher)
        self.assertEqual(before,self.path.stat().st_mtime_ns)
        self.cat.update('rename',dict(id=self.folder,name='Retitled'))
        self.cat.update('moveNode',dict(id=self.second,parent=self.project,destination=self.folder))
        self.cat.update('removeNode',dict(id=self.empty))
        self.cat.update('edit',dict(id=self.image,title='New title',tags='updated',notes='updated notes'))
        self.cat.update('unlink',dict(id=self.image,dataset=self.ds))
        fresh = self.add('New story',self.ds)
        self.sync(self.publisher)
        self.sync(user)
        nodes = {n['id']:n for n in user.live.view()['nodes']}
        self.assertEqual(nodes[self.second]['parent'],self.folder)
        self.assertNotIn(self.empty,nodes)
        self.assertEqual(nodes[self.folder]['name'],'Retitled')
        images = {i['title']:i for i in user.live.view()['images']}
        self.assertEqual(images['New title']['datasets'],[self.second])
        self.assertEqual(images['New title']['notes'],'updated notes')
        self.assertEqual(len(images),2)
        self.cat.update('unlink',dict(id=fresh,dataset=self.ds))
        with make_server(self.cat.path) as restarted:
            self.assertEqual(restarted.live.info()['role'],'publish')
            self.assertEqual(self.sync(restarted)['revision'],3)
        with make_server(user.catalog.path,collaborator=True) as reopened:
            self.sync(reopened)
            self.assertEqual(len(reopened.live.view()['images']),1)
            reopened.live.command({'action':'stop'})
            self.assertNotIn('role',reopened.live.info())
        self.assertTrue((self.base/'New story.html').exists())
        self.assertEqual(len(list((self.root/ASSETS).glob('*.html'))),2)

    def test_manifest_arrives_first_and_corruption(self):
        self.publisher.live.command(self.options)
        remote=self.base/'copy'
        shutil.copytree(self.root,remote)
        user=self.workstation('user',remote)
        self.follow(user,remote)
        old=user.live.view()
        self.add('Next',self.ds)
        self.sync(self.publisher)
        shutil.copyfile(self.path,remote/MANIFEST)
        with self.assertRaisesRegex(ValueError,'Waiting'):
            self.sync(user)
        self.assertEqual(old,user.live.view())
        with make_server(user.catalog.path,collaborator=True) as restarted:
            with self.assertRaisesRegex(ValueError,'Waiting'):
                self.sync(restarted)
            self.assertEqual(old,restarted.live.view())
            restarted.live.image(old['images'][0]['id'])
        self.assertEqual(user.live.info()['revision'],1)
        shutil.copytree(self.root,remote,dirs_exist_ok=True)
        self.assertEqual(self.sync(user)['revision'],2)
        file=Path(user.live.view()['images'][0]['path'])
        file.write_bytes(file.read_bytes().replace(b'YWJj',b'YWJk'))
        with self.assertRaisesRegex(ValueError,'integrity'):
            self.sync(user)
        with self.assertRaises(ValueError):
            user.live.image(user.live.view()['images'][0]['id'])

    def test_unsafe_manifest_and_competing_writer(self):
        self.publisher.live.command(self.options)
        old = self.path.read_bytes()
        peer = self.workstation('other',self.root,True)
        key = peer.catalog.update('create',dict(kind='project',name='Accidental publisher'))
        with self.assertRaisesRegex(ValueError,'already has'):
            peer.live.command(dict(self.options,projects=[key]))
        self.assertEqual(self.path.read_bytes(),old)
        user=self.workstation('reader',self.root)
        with self.assertRaises(ValueError):
            user.live.command(self.options)
        self.follow(user)
        for change in ('cycle','path','malformed','fork','rollback'):
            doc=json.loads(old)
            if change=='cycle':
                n=next(n for n in doc['nodes'] if n['id']==self.folder)
                n['parent']=self.folder
            if change=='path':
                doc['stories'][0]['asset']='../../catalog.sqlite'
            if change=='fork':
                doc['stories'][0]['title']='conflicting change'
            if change=='rollback':
                doc['revision']=0
            self.path.write_text('{' if change=='malformed' else json.dumps(doc))
            with self.assertRaises(ValueError):
                self.sync(user)
            self.assertEqual(user.live.view()['images'][0]['title'],'Case 344')
        self.path.write_bytes(old)
        (self.root/"mosaic-shared (conflicted copy).json").write_bytes(old)
        with self.assertRaisesRegex(ValueError,'conflicting'):
            self.sync(self.publisher)

    def test_publisher_failure_and_disconnect(self):
        self.publisher.live.command(self.options)
        old=self.path.read_bytes()
        self.add('more',self.second)
        with patch('live.os.replace',side_effect=OSError('disk full')),self.assertRaises(OSError):
            self.sync(self.publisher)
        self.assertFalse(list(self.root.rglob('*.part')))
        self.assertEqual(self.path.read_bytes(),old)
        self.publisher.storage.connect(dict(previous=str(self.root),path=''))
        self.assertNotIn('role',self.publisher.live.info())
        self.assertEqual(self.path.read_bytes(),old)

    def test_reset_does_not_publish_empty_library(self):
        from reset import reset, review
        self.publisher.live.command(self.options)
        old=self.path.read_bytes()
        reset(self.publisher,dict(mode='catalog',confirmation='RESET',token=review(self.publisher.storage)['token']))
        self.sync(self.publisher)
        self.assertNotIn('role',self.publisher.live.info())
        self.assertEqual(self.path.read_bytes(),old)

    def test_first_sync_waits_for_chosen_publisher(self):
        import uuid
        self.publisher.live.command(self.options)
        remote=self.base/'late'
        remote.mkdir()
        shutil.copyfile(self.path,remote/MANIFEST)
        user=self.workstation('waiting',remote)
        with self.assertRaisesRegex(ValueError,'Waiting'):
            self.follow(user,remote)
        self.assertEqual(user.live.info()['revision'],0)
        foreign=json.loads(self.path.read_text())
        foreign['writer']=str(uuid.uuid4())
        (remote/MANIFEST).write_text(json.dumps(foreign))
        with self.assertRaisesRegex(ValueError,'library changed'):
            self.sync(user)
        shutil.copytree(self.root,remote,dirs_exist_ok=True)
        self.assertEqual(self.sync(user)['revision'],1)

    def test_failed_setup_does_not_leave_publisher_running(self):
        (self.base/'XT344.html').unlink()
        with self.assertRaisesRegex(ValueError,'relink'):
            self.publisher.live.command(self.options)
        self.assertNotIn('role',self.publisher.live.info())
        self.assertFalse(self.path.exists())

    def test_project_selection_and_consent_changes(self):
        self.publisher.live.command(self.options)
        new = self.create('project','Future project')
        dataset = self.create('dataset','Future dataset',new)
        self.add('future',dataset)
        self.assertEqual(self.sync(self.publisher)['revision'],1)
        self.assertNotIn('future',self.path.read_text())
        self.publisher.live.command(dict(self.options,projects=[new],tags=False))
        doc=json.loads(self.path.read_text())
        self.assertEqual([s['title'] for s in doc['stories']],['future'])
        self.assertEqual(len(list((self.root/ASSETS).glob('*.html'))),2)
        with self.assertRaisesRegex(ValueError,'Confirm'):
            self.publisher.live.command(dict(self.options,confirm=False))
        self.assertEqual(self.sync(self.publisher)['revision'],2)

    def test_reset_after_catalog_move_has_working_sync_state(self):
        from reset import reset, review
        storage=self.publisher.storage
        self.publisher.live.command(self.options)
        storage.configure(dict(storage.locations(),folder=str(self.base/'new local'),confirmCopy=True))
        reset(self.publisher,dict(mode='factory',confirmation='RESET',token=review(storage)['token']))
        self.assertNotIn('role',self.publisher.live.info())
        self.assertEqual(self.publisher.live.load(),({},None))
        self.assertTrue(self.path.exists())
