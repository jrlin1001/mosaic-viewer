import json
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch

from catalog import Catalog
from folder_import import Job
from sharing import Sharing
from storage import Storage
from test_folder_import import story


class SharingTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name).resolve()
        self.root = self.base/'Dropbox'/'Lab'
        self.root.mkdir(parents=True)
        self.catalog = Catalog(self.base/'private'/'catalog.sqlite')
        self.settings = self.catalog.path.parent/'settings.json'
        self.storage = Storage(self.catalog, self.settings)
        self.share = Sharing(self.storage)
        self.project = self.catalog.update('create', dict(kind='project',name='../Kidney <study>'))
        self.dataset = self.catalog.update('create', dict(kind='dataset',parent=self.project,name='HTG/D'))
        self.file = self.base/'private'/'patient-id.html'
        self.file.write_bytes(story('test'))
        self.key, = self.catalog.update('add',dict(paths=[str(self.file)],dataset=self.dataset))
        self.catalog.update('edit',dict(id=self.key, title='Kidney <script> & "HTG"',
                                        tags='Orion', notes='private text'))

    def connect(self, enabled=False, root=None):
        return self.share.command(dict(action='connect', path=str(root or self.root),
                                       previous=self.storage.dropbox, publish=enabled))

    def request(self, action, **kw):
        return self.share.command(dict(action=action, id=self.project, path=str(self.root), **kw))

    def publish(self, **kw):
        review = self.request('review')
        return Path(self.request('publish',token=review['token'],**kw)['path'])

    def test_restart_readonly_disconnect(self):
        self.connect()
        self.storage.configure(self.storage.locations())
        saved = Storage(self.catalog, self.settings)
        self.assertEqual(saved.dropbox,str(self.root))
        self.assertFalse(saved.publish)
        with self.assertRaises(ValueError):
            self.request('publish')
        with self.assertRaises(ValueError):
            self.storage.configure(dict(saved.locations(),downloads=str(self.root/'copies')))
        with self.assertRaises(ValueError):
            self.storage.configure(dict(saved.locations(),folder=str(self.root/'db'),confirmCopy=True))
        self.assertFalse(list(self.root.iterdir()))
        with self.assertRaises(ValueError):
            self.connect(root=self.base)
        self.root.rename(self.base/'elsewhere')
        with self.assertRaises(ValueError):
            self.request('discover')
        self.assertFalse(self.root.exists())
        self.share.command(dict(action='connect',previous=str(self.root),path=''))
        self.assertFalse(Storage(self.catalog,self.settings).dropbox)
        self.assertEqual(self.catalog.image(self.key)['notes'],'private text')

    def test_discovery_without_reading_content(self):
        self.connect()
        first = self.root/'Story.HTML'
        first.write_bytes(story('one'))
        (self.root/'ignore.zip').touch()
        self.catalog.update('add',dict(paths=[str(first)]))
        (self.root/'Another.htm').touch()
        with patch.object(Path,'open',side_effect=AssertionError('Unexpected open')):
            info = self.request('discover')
        self.assertEqual((info['count'],info['unlinked']),(2,1))
        self.assertEqual(len(self.catalog.state()['images']),2)

    def test_private_fields_and_portability(self):
        self.connect(True)
        with self.catalog.connection() as db:
            db.execute('UPDATE images SET thumb=? WHERE id=?',(b'preview',self.key))
        package = self.publish()
        page = (package/'index.html').read_text(encoding='utf8')
        manifest = (package/'mosaic-library.json').read_text(encoding='utf8')
        self.assertIn('&lt;script&gt;',page)
        for private in ('patient-id', 'private text', 'Orion', str(self.base), self.key):
            self.assertNotIn(private, page+manifest)
        item, = json.loads(manifest)['stories']
        self.assertEqual((package/item['file']).read_bytes(),self.file.read_bytes())
        self.assertEqual((package/item['thumbnail']).read_bytes(),b'preview')
        self.assertEqual(self.request('discover')['count'],1)
        self.assertFalse(list(package.rglob('*.sqlite')))
        second = self.publish(notes=True,tags=True)
        self.assertNotEqual(second,package)
        self.assertTrue(package.is_dir())
        moved = self.base/'Another computer'
        shutil.copytree(second,moved)
        recipient = Catalog(self.base/'recipient.sqlite')
        job = Job(recipient,dict(path=str(moved)))
        job.scan()
        self.assertEqual(len(job.plan),1)
        self.assertFalse(job.errors)
        job.save()
        row, = recipient.state()['images']
        self.assertEqual((row['title'], row['tags'], row['notes']),
                         ('Kidney <script> & "HTG"','Orion','private text'))
        self.assertTrue(Path(row['path']).is_relative_to(moved))

    def test_stale_review_and_failure_cleanup(self):
        self.connect(True)
        self.assertTrue(Storage(self.catalog, self.settings).publish)
        token = self.request('review')['token']
        self.catalog.update('rename',dict(id=self.dataset,name='Changed'))
        with self.assertRaises(ValueError):
            self.request('publish',token=token)
        with patch('sharing.shutil.copyfileobj',side_effect=OSError('disk full')):
            with self.assertRaises(OSError):
                self.publish()
        self.assertFalse(list(self.root.iterdir()))
        self.file.write_bytes(b'unavailable')
        self.assertEqual(self.request('review')['items'],[])
        with self.assertRaises(ValueError):
            self.publish()
        self.assertFalse(list(self.root.iterdir()))

    @patch('sharing.WINDOWS', True)
    def test_windows_locked_folder_and_transient_story_locks(self):
        self.connect(True)
        other = self.file.with_name('other.html')
        other.write_bytes(story('other'))
        self.catalog.update('add',dict(paths=[str(other)],dataset=self.dataset))
        locked = PermissionError('sharing violation')
        locked.winerror = 32
        from folder_import import check_story
        attempted = []
        def readback(path, size):
            if self.root in path.parents:
                attempted.append(path)
                self.assertEqual(self.request('discover')['count'],0)
                self.assertFalse(list(self.root.rglob('index.html')))
                if len(attempted)<=2:
                    raise locked
            check_story(path,size)
        with patch.object(Path,'rename',side_effect=locked) as rename, \
             patch('sharing.check_story',side_effect=readback), patch('sharing.time.sleep') as sleep:
            package = self.publish(tags=True,notes=True)
        rename.assert_not_called()
        self.assertEqual(sleep.call_count,2)
        self.assertEqual(len(attempted),4)
        self.assertEqual(len(list(self.root.iterdir())),1)
        self.assertFalse((package/'.mosaic-incomplete').exists())
        self.assertEqual(self.request('discover')['count'],2)
        stories = json.loads((package/'mosaic-library.json').read_text())['stories']
        self.assertEqual(len(stories),2)
        self.assertEqual({(package/e['file']).read_bytes() for e in stories},
                         {self.file.read_bytes(),other.read_bytes()})
        self.assertIn('private text',(package/'index.html').read_text(encoding='utf8'))

    @patch('sharing.WINDOWS', True)
    def test_windows_lock_timeout_and_unrelated_errors(self):
        self.connect(True)
        locked = PermissionError('locked')
        locked.winerror = 33
        with patch('sharing.time.sleep') as sleep, patch('sharing.check_story',side_effect=locked):
            with self.assertRaisesRegex(ValueError,'WinError 33'):
                self.publish()
            self.assertEqual(sleep.call_count,5)
        with patch('sharing.time.sleep') as sleep, patch('sharing.shutil.copyfileobj',side_effect=OSError('disk full')):
            with self.assertRaisesRegex(OSError,'disk full'):
                self.publish()
            sleep.assert_not_called()
        self.assertFalse(list(self.root.iterdir()))
        self.assertEqual(self.file.read_bytes(),story('test'))

    @patch('sharing.WINDOWS', True)
    def test_windows_incomplete_snapshot_stays_hidden(self):
        self.connect(True)
        locked = PermissionError('sharing violation')
        locked.winerror = 32
        with patch.object(Path,'unlink',side_effect=locked),patch('sharing.time.sleep'):
            with self.assertRaisesRegex(ValueError,'All files were written'):
                self.publish()
        folder, = self.root.iterdir()
        self.assertTrue((folder/'index.html').is_file())
        self.assertEqual(self.request('discover')['count'],0)
        job = Job(self.catalog,dict(path=str(folder)))
        job.scan()
        self.assertFalse(job.plan)
        self.assertIn('incomplete',job.errors[0][1])
        (folder/'.mosaic-incomplete').unlink()
        self.assertEqual(self.request('discover')['count'],1)

    @patch('sharing.WINDOWS', True)
    def test_windows_never_overwrites_a_snapshot(self):
        self.connect(True)
        with patch('sharing.uuid4') as uid,patch('sharing.datetime') as clock:
            uid.return_value.hex = 'deadbeef'
            clock.now.return_value.strftime.return_value = '20261225-143503'
            first = self.publish()
            with self.assertRaises(FileExistsError):
                self.publish()
        self.assertTrue((first/'index.html').is_file())
        self.assertEqual(self.request('discover')['count'],1)

    def test_missing_root_and_symlinks(self):
        with self.assertRaises(ValueError):
            self.connect(root=self.root/'absent')
        self.connect(True)
        try:
            (self.root/'pointer').symlink_to(self.file.parent,target_is_directory=True)
        except OSError:
            self.skipTest('Symlinks unavailable')
        self.assertEqual(self.request('discover')['count'],0)
        self.file.rename(self.base/'original.html')
        self.file.symlink_to(self.base/'original.html')
        with self.assertRaises(ValueError):
            self.publish()
        self.assertFalse(list(self.root.glob('Mosaic*')))


if __name__ == '__main__':
    unittest.main()
