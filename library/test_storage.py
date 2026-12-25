import io
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from catalog import Catalog
from server import ROOT
from storage import Storage, startup


class StorageTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name)
        db, self.settings = startup(self.base)
        self.cat = Catalog(db)
        self.storage = Storage(self.cat, self.settings)
        self.options = dict(format='html', title='Case / XT344', source='https://example.org/story',
                            downloads=str(self.storage.downloads))
        self.old = self.cat.path

    def save(self, **opts):
        source = ROOT/'tutorial/XT344.html'
        with source.open('rb') as f:
            return self.storage.receive(f, source.stat().st_size, dict(self.options, **opts))

    def test_relocation_and_restart(self):
        first = self.save()
        before = self.cat.state()
        new = self.base/'other'/'catalog.sqlite'
        folder = self.base/'Offline copies'
        self.storage.configure(dict(self.storage.locations(), folder=str(new.parent),
                                    downloads=str(folder), confirmCopy=True))
        self.assertEqual(startup(self.base), (new, self.settings))
        self.assertEqual(self.cat.path, new)
        self.assertEqual(self.cat.state(),before)
        self.assertTrue(Path(first['path']).is_file())
        second = self.save(title='New story', downloads=str(folder))
        self.assertEqual(Path(second['path']).parent,folder)
        self.assertEqual(Catalog(self.old).state(),before)
        restarted = Storage(Catalog(new),self.settings)
        self.assertEqual(restarted.downloads,folder)
        self.assertEqual(len(restarted.catalog.state()['images']),2)
        new.rename(new.with_suffix('.moved'))
        with self.assertRaises(ValueError):
            startup(self.base)

    def test_no_overwrite_and_failed_preference_write(self):
        target = self.base/'new'/'catalog.sqlite'
        target.parent.mkdir()
        args = dict(self.storage.locations(),folder=str(target.parent))
        with self.assertRaises(ValueError):
            self.storage.configure(args)
        args['confirmCopy'] = True
        target.write_bytes(b'existing catalog')
        with self.assertRaises(ValueError):
            self.storage.configure(args)
        self.assertEqual(target.read_bytes(),b'existing catalog')
        target.unlink()
        with patch('storage.os.replace',side_effect=OSError('cannot save')):
            with self.assertRaises(OSError):
                self.storage.configure(args)
        self.assertFalse(target.exists())
        self.assertEqual(self.cat.path,self.old)

    def test_no_partial_downloads(self):
        for data,expected in [(b'partial',999), (b'<script>bad</script>',20)]:
            with self.assertRaises(ValueError):
                self.storage.receive(io.BytesIO(data),expected,self.options)
        with self.assertRaises(ValueError):
            self.save(dataset='deleted')
        with self.assertRaises(ValueError):
            self.save(source='https://example.org/?secret=123')
        self.assertFalse(self.cat.state()['images'])
        self.assertFalse(list(self.storage.downloads.iterdir()))

    def test_reuse_download(self):
        item = self.save()
        self.cat.update('edit',dict(id=item['id'],title='My notes',tags='kidney',notes='preserve'))
        project = self.cat.update('create',dict(kind='project',name='Study'))
        dataset = self.cat.update('create',dict(kind='dataset',name='Cases',parent=project))
        other = self.save(dataset=dataset)
        self.assertTrue(other['reused'])
        self.assertEqual(item['id'],other['id'])
        image, = self.cat.state()['images']
        self.assertEqual(image['notes'],'preserve')
        self.assertEqual(image['datasets'],[dataset])
        path = Path(item['path'])
        self.assertEqual(path.parent,self.storage.downloads)
        path.write_bytes(b'changed content')
        with self.assertRaises(ValueError):
            self.save()
        self.assertEqual(path.read_bytes(),b'changed content')

    def test_command_line_override(self):
        db, path = startup(self.base,self.base/'explicit.sqlite')
        storage = Storage(Catalog(db),path,fixed=True)
        storage.configure(dict(storage.locations(),downloads=str(self.base/'new')))
        self.assertNotEqual(path,self.settings)
        self.assertEqual(startup(self.base)[0],self.old)
        with self.assertRaises(ValueError):
            storage.configure(dict(storage.locations(),folder=str(self.base/'elsewhere'),confirmCopy=True))


if __name__ == '__main__':
    unittest.main()
