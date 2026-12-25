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
