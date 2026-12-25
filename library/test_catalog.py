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

    def undo(self):
        self.cat.update('undo', self.cat.state()['undo'])

    def test_bulk_move_and_preserve_existing_links(self):
        a = self.add()
        f = self.base/'2.tif'
        f.write_bytes(b'two')
        b, = self.cat.update('add', dict(paths=[str(f)], dataset=self.data))
        dest = self.node('dataset', 'Review', self.project)
        other = self.node('dataset', 'Archive', self.folder)
        self.cat.update('link', dict(id=a, dataset=dest))
        self.cat.update('link', dict(id=b, dataset=other))
        original = self.cat.state()
        self.cat.update('arrange', dict(mode='move', images=[a,b,b], source=self.data, dataset=dest))
        state = self.cat.state()
        self.assertEqual({r['id']: set(r['datasets']) for r in state['images']},
                         {a: {dest}, b: {dest,other}})
        self.assertEqual(state['undo']['label'], 'Moved 2 images')
        self.undo()
        self.assertEqual(self.cat.state(), original)
        self.assertEqual(f.read_bytes(), b'two')

    def test_stale_or_invalid_commands(self):
        key = self.add()
        dest = self.node('dataset', 'Review', self.project)
        self.cat.update('arrange', dict(mode='copy', images=[key], dataset=dest))
        before = self.cat.state()
        self.cat.update('arrange', dict(mode='copy', images=[key], dataset=dest))
        for args in [dict(mode='move', images=[key,'unknown'], source=self.data, dataset=dest),
                     dict(mode='move', images=[key], source=dest, dataset=dest),
                     dict(mode='copy', images=[key], dataset=self.folder),
                     dict(mode='remove', images=[], source=dest)]:
            with self.assertRaises(ValueError):
                self.cat.update('arrange', args)
        self.assertEqual(self.cat.state(), before)
        self.cat.update('unlink', dict(id=key,dataset=dest))
        with self.assertRaises(ValueError):
            self.cat.update('undo', before['undo'])
        self.undo()
        self.undo()
        self.assertEqual(self.cat.state()['images'][0]['datasets'], [self.data])

    def test_reparent(self):
        self.add()
        project = self.node('project','Archive')
        child = self.node('folder','Nested', self.folder)
        before = self.cat.state()
        for dest in (self.folder, self.data, child, self.project):
            with self.assertRaises(ValueError):
                self.cat.update('moveNode',dict(id=self.folder,parent=self.project,destination=dest))
        self.assertEqual(before, self.cat.state())
        self.cat.update('moveNode',dict(id=self.folder,parent=self.project,destination=project))
        self.cat.update('moveNode',dict(id=self.data,parent=self.folder,destination=child))
        self.assertEqual(before['images'],self.cat.state()['images'])
        self.undo()
        self.undo()
        self.assertEqual(before, self.cat.state())
        self.node('folder','CASES',project)
        with self.assertRaises(ValueError):
            self.cat.update('moveNode',dict(id=self.folder,parent=self.project,destination=project))

    def test_undo_removals(self):
        key = self.add()
        self.cat.update('edit',dict(id=key,title='Slide 1',tags='IF',notes='Review'))
        before = self.cat.state()
        self.cat.update('arrange',dict(mode='remove',images=[key],source=self.data))
        self.cat.update('forget',dict(id=key))
        self.cat.update('removeNode',dict(id=self.data))
        for _ in range(3):
            self.undo()
        self.assertEqual(self.cat.state(),before)
        self.assertTrue(self.file.is_file())

    def test_history_is_bounded_and_local(self):
        key = self.add()
        for i in range(21):
            self.cat.update('link' if i%2 else 'unlink',dict(id=key,dataset=self.data))
        self.assertIsNone(Catalog(self.db).state()['undo'])
        for _ in range(20):
            self.undo()
        self.assertIsNone(self.cat.state()['undo'])
        self.assertEqual(self.cat.state()['images'][0]['datasets'],[])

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
