import sqlite3
import tempfile
import unittest
from pathlib import Path

from catalog import Catalog, status
from server import make_server, viewer


class LibraryTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name)
        self.db = self.base/'test.sqlite'
        self.cat = Catalog(self.db)
        self.file = self.base/'Case #1.ome.tiff'
        self.file.write_bytes(b'catalog tests do not decode pixels')
        self.project = self.node('project', 'Study')
        self.folder = self.node('folder', 'Cases', self.project)
        self.data = self.node('dataset', 'Baseline', self.folder)

    def node(self, kind, name, parent=None):
        return self.cat.update('create', dict(kind=kind, name=name, parent=parent))

    def add(self):
        key, = self.cat.update('add', dict(paths=[str(self.file)], dataset=self.data))
        return key

    def test_tree(self):
        with self.assertRaises(ValueError):
            self.node('folder', 'Child', self.data)
        with self.assertRaises(ValueError):
            self.node('project', 'Child', self.folder)
        with self.assertRaises(sqlite3.IntegrityError):
            self.node('project', 'study')
        with self.assertRaises(ValueError):
            self.cat.update('removeNode', dict(id=self.folder))
        self.cat.update('rename', dict(id=self.folder, name='Specimens'))
        self.assertTrue(any(n['name']=='Specimens' for n in self.cat.state()['nodes']))

    def test_links(self):
        key = self.add()
        self.assertEqual(key, self.add())
        second = self.node('dataset', 'Follow up', self.project)
        self.cat.update('link', dict(id=key, dataset=second))
        self.cat.update('edit', dict(id=key, title='Research', tags='Tissue', notes='Review'))
        self.cat.update('unlink', dict(id=key, dataset=self.data))
        images = Catalog(self.db).state()['images']
        self.assertEqual(len(images), 1)
        self.assertEqual(images[0]['datasets'], [second])
        self.assertEqual(images[0]['notes'], 'Review')
        with self.assertRaises(ValueError):
            self.cat.update('forget', dict(id=key))
        self.cat.update('unlink', dict(id=key, dataset=second))
        self.cat.update('forget', dict(id=key))
        self.assertTrue(self.file.is_file())
        self.assertFalse(self.cat.state()['images'])

    def test_failed_batch_rolls_back(self):
        with self.assertRaises(OSError):
            self.cat.update('add', dict(paths=[str(self.file), str(self.base/'absent.tif')]))
        self.assertEqual(self.cat.state()['images'], [])

    def test_relink(self):
        key = self.add()
        other = self.file.rename(self.base/'moved.tif')
        self.assertEqual(status(self.cat.image(key)), 'Missing')
        other.write_bytes(b'replacement')
        self.cat.update('relink', dict(id=key, path=str(other)))
        self.assertEqual(status(self.cat.image(key)), 'Available')
        other.write_bytes(b'changed data')
        self.assertEqual(status(self.cat.image(key)), 'Changed')

    def test_inert_html(self):
        f = self.base/'story.html'
        f.write_text('<script>alert("UNTRUSTED_CONTENT")</script>')
        key, = self.cat.update('add', dict(paths=[str(f)]))
        with make_server(self.db) as server:
            page = viewer(self.cat.image(key), server)
            self.assertNotIn('UNTRUSTED_CONTENT', page)
            self.assertNotIn(str(self.base), page)
            self.assertNotIn(server.prefix, page)
            self.assertEqual(server.server_address[0], '127.0.0.1')


if __name__ == '__main__':
    unittest.main()
