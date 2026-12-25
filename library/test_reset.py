"""Only temporary catalogs and synthetic sources are used for reset tests."""
import json
from contextlib import contextmanager
from pathlib import Path
import sqlite3
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from catalog import Catalog
from reset import reset, review
from server import make_server
from storage import startup


class ResetTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name).resolve()
        self.local = self.base/'local'
        db, settings = startup(self.local)
        self.server = make_server(db, settings)
        self.addCleanup(self.server.server_close)
        self.storage = self.server.storage
        self.cat = self.server.catalog
        self.root = self.base/'Dropbox'/'Shared'
        self.root.mkdir(parents=True)
        self.source = self.root/'case.html'
        self.source.write_bytes(b'original')
        self.files = self.base/'Downloads'
        self.storage.configure(dict(self.storage.locations(),downloads=str(self.files)))
        self.download = self.files/'story.zip'
        self.download.write_bytes(b'download')
        self.storage.connect(dict(previous='',path=str(self.root),publish=True))
        parent = None
        for kind in ('project','folder','dataset'):
            parent = self.cat.update('create',dict(kind=kind,name=kind,parent=parent))
        key, = self.cat.update('add',dict(paths=[str(self.source)],dataset=parent))
        self.cat.update('edit',dict(id=key,title='Case',tags='CyCIF',notes='private'))
        with self.cat.connection() as conn:
            conn.execute('UPDATE images SET thumb=? WHERE id=?',(b'thumb',key))
        self.server.tiles[key] = {'tile.jpg'}
        self.cat.update('unlink',dict(id=key,dataset=parent))
        self.cat.update('undo',dict(token=self.cat.state()['undo']['token']))
        empty = self.cat.update('create',dict(kind='project',name='Empty'))
        self.cat.update('removeNode',dict(id=empty))
        self.assertTrue(self.cat.state()['undo'])
        self.before = self.cat.state()

    def request(self, mode):
        return dict(mode=mode,confirmation='RESET',token=review(self.storage)['token'])

    def run_reset(self, mode):
        config = self.storage.file.read_bytes()
        outcome = reset(self.server, self.request(mode))
        folder = Path(outcome['backup'])
        self.assertEqual(folder.parent,self.local/'Backups')
        self.assertEqual((folder/'settings.json').read_bytes(),config)
        self.assertTrue((folder/'RESTORE.txt').is_file())
        restored = Catalog(folder/'catalog.sqlite')
        self.assertEqual(restored.state(),dict(self.before,undo=None))
        if self.before['images']:
            self.assertEqual(restored.image(self.before['images'][0]['id'])['thumb'],b'thumb')
        self.assertEqual(self.source.read_bytes(),b'original')
        self.assertEqual(self.download.read_bytes(),b'download')
        self.assertEqual(list(self.root.iterdir()),[self.source])
        self.assertEqual(startup(self.local)[0],self.cat.path)
        self.assertEqual(Catalog(self.cat.path).state(),dict(self.cat.state(),undo=None))
        return folder

    def test_clear_keeps_settings(self):
        original = self.storage.locations()
        self.server.folders.job = SimpleNamespace(phase='review')
        self.run_reset('catalog')
        self.assertEqual(self.storage.locations(),original)
        self.assertEqual(self.cat.state(),dict(nodes=[],images=[],undo=None))
        self.assertFalse(self.server.tiles)
        self.assertIsNone(self.server.folders.job)
        with self.assertRaises(ValueError):
            self.cat.update('undo',dict(token=self.before['undo']['token']))

    def test_settings_keeps_catalog(self):
        self.run_reset('settings')
        self.assertEqual(self.cat.state(),self.before)
        self.assertTrue(self.server.tiles)
        self.assertEqual(self.storage.downloads,self.local/'Stories')
        self.assertFalse(self.storage.dropbox)
        self.assertFalse(self.storage.publish)
        self.assertFalse(json.loads(self.storage.file.read_text()).get('publishFolder'))

    def test_factory_and_repeated_backups(self):
        first = self.run_reset('factory')
        self.assertFalse(self.storage.dropbox)
        self.assertFalse(self.storage.publish)
        self.assertEqual(self.storage.downloads,self.local/'Stories')
        self.assertEqual(self.cat.state(),dict(nodes=[],images=[],undo=None))
        self.before = self.cat.state()
        second = self.run_reset('factory')
        self.assertNotEqual(first,second)
        self.assertEqual(len(Catalog(first/'catalog.sqlite').state()['images']),1)

    def test_relocated_catalog_preserves_both_old_copies(self):
        old = self.cat.path
        self.storage.configure(dict(self.storage.locations(),folder=str(self.base/'moved'),confirmCopy=True))
        moved = self.cat.path
        self.cat.update('create',dict(kind='project',name='After move'))
        self.before = self.cat.state()
        self.run_reset('settings')
        self.assertEqual(self.cat.path.parent,self.local)
        self.assertNotEqual(self.cat.path,old)
        self.assertEqual(self.cat.state(),self.before)
        self.assertEqual(len(Catalog(old).state()['nodes']),3)
        self.assertEqual(len(Catalog(moved).state()['nodes']),4)
        self.storage.configure(dict(self.storage.locations(),folder=str(self.base/'other'),confirmCopy=True))
        self.run_reset('factory')
        self.assertEqual(self.cat.path.parent,self.local)
        self.assertFalse(self.cat.state()['images'])
        self.assertEqual(len(Catalog(old).state()['nodes']),3)

    def test_guardrails(self):
        args = self.request('catalog')
        for bad in [dict(confirmation=''),dict(mode='all'),dict(token='wrong')]:
            with self.assertRaises(ValueError):
                reset(self.server,dict(args,**bad))
        for lock in [self.server.sharing.lock,self.server.transfer]:
            with lock,self.assertRaises(ValueError):
                reset(self.server,args)
        for phase in ('scanning','importing'):
            self.server.folders.job = SimpleNamespace(phase=phase)
            with self.assertRaises(ValueError):
                reset(self.server,args)
        self.assertEqual(self.cat.state(),self.before)
        self.server.folders.job = None
        self.cat.update('create',dict(kind='project',name='New project'))
        with self.assertRaisesRegex(ValueError,'changed'):
            reset(self.server,args)
        self.assertFalse((self.local/'Backups').exists())

    def test_fail_closed(self):
        saved = self.storage.file.read_bytes()
        for mode in ('catalog','settings','factory'):
            with patch('reset.snapshot',side_effect=sqlite3.Error('no space')),self.assertRaisesRegex(ValueError,'Backup failed'):
                reset(self.server,self.request(mode))
            self.assertEqual(self.cat.state(),self.before)
        with patch.object(self.storage,'persist',side_effect=OSError('no space')),self.assertRaisesRegex(ValueError,'Reset failed'):
            reset(self.server,self.request('factory'))
        self.assertEqual(self.storage.file.read_bytes(),saved)
        self.assertEqual(self.cat.state(),self.before)

    def test_late_commit_failure_restores_preferences(self):
        original = self.cat.connection

        @contextmanager
        def fail_deletes():
            with original() as conn:
                yield conn
                if conn.total_changes:
                    raise sqlite3.OperationalError('simulated commit error')

        config = self.storage.file.read_bytes()
        with patch.object(self.cat,'connection',fail_deletes),self.assertRaisesRegex(ValueError,'Reset failed'):
            reset(self.server,self.request('factory'))
        self.assertEqual(self.storage.file.read_bytes(),config)
        self.assertEqual(self.cat.state(),self.before)

    def test_fixed_catalog_without_preferences(self):
        fixed = self.base/'fixed'/'explicit.sqlite'
        server = make_server(*startup(self.local,fixed),fixed=True)
        self.addCleanup(server.server_close)
        server.catalog.update('add',dict(paths=[str(self.source)]))
        result = reset(server,dict(mode='factory',token=review(server.storage)['token'],confirmation='RESET'))
        self.assertEqual(server.catalog.path,fixed)
        self.assertFalse(Catalog(fixed).state()['images'])
        self.assertEqual(server.storage.downloads,fixed.parent/'Stories')
        self.assertEqual(self.cat.state(),self.before)
        self.assertEqual((Path(result['backup'])/'settings.json').read_text(),'{}')


if __name__=='__main__':
    unittest.main()
