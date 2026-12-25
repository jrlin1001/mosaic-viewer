"""Real HTML files, throwaway catalogs, and interruption recovery."""
from hashlib import sha256
from pathlib import Path
import tempfile
from time import monotonic, sleep
from unittest import TestCase
from unittest.mock import patch

from server import make_server
from test_rendering import exhibit, story
from rendering import header, verify_tiles
import partial


class PartialTests(TestCase):
    def setUp(self):
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        self.root = Path(td.name).resolve()
        self.db = self.root/'catalog.sqlite'
        self.server = make_server(self.db)
        self.addCleanup(self.server.server_close)
        self.cat = self.server.catalog
        self.owner = self.server.rendering
        self.old = story(exhibit(['CD8','CD45']))
        self.path = self.root/'A.html'
        self.path.write_bytes(self.old)
        self.key = self.cat.update('add',dict(paths=[str(self.path)],dataset=None))[0]

    def save_args(self):
        d = header(self.path)[2]
        return dict(action='save',id=self.key,stamp=str(self.cat.image(self.key)['stamp']),
                    exhibit=d['exhibit'],revision=d.get('mosaicSave',{}).get('revision'))

    def upgrade(self):
        return self.owner.command(dict(self.save_args(),upgrade=True))

    def apply(self,preview,key):
        state = self.owner.command(dict(action='apply',ids=[key],confirm=True,token=preview['token']))
        end = monotonic()+10
        while state['running']:
            self.assertLess(monotonic(),end)
            sleep(.02)
            state=self.owner.command(dict(action='status'))
        self.assertTrue(state['results'][0]['ok'],state)
        return Path(self.cat.image(state['results'][0]['id'])['path'])

    def test_upgrade_review_and_exact_rollback(self):
        with self.assertRaisesRegex(ValueError,'Confirm'):
            self.owner.command(self.save_args())
        self.assertEqual(self.path.read_bytes(),self.old)
        args=dict(action='upgradePreview',ids=[self.key])
        self.apply(self.owner.command(args),self.key)
        self.assertEqual(self.owner.command(args)['results'][0]['status'],'Skipped')
        _,end,d=header(self.path)
        self.assertEqual(1,d['mosaicSave']['version'])
        verify_tiles(self.path,end,d)
        self.owner.restore(self.owner.history()[0]['id'])
        self.assertEqual(self.path.read_bytes(),self.old)

    def test_bounded_write_and_undo(self):
        self.upgrade()
        old=self.path.read_bytes()
        start,end,doc=header(self.path)
        stop=start+doc['mosaicSave']['room']
        inode=self.path.stat().st_ino
        args=self.save_args()
        args['exhibit']['Title']='腎臓 </script> µm 🧫'
        with patch.object(partial,'write_checked',wraps=partial.write_checked) as writer:
            result=self.owner.command(args)
        self.assertEqual(writer.call_count,1)
        self.assertEqual(writer.call_args.args[1],start)
        self.assertEqual(len(writer.call_args.args[2]),result['bytesWritten'])
        self.assertLess(result['bytesWritten'],2048)
        self.assertLess(Path(result['backup']).stat().st_size,2048)
        self.assertEqual(header(self.path)[2]['exhibit'],args['exhibit'])
        self.assertEqual(self.path.stat().st_ino,inode)
        self.assertEqual(header(self.path)[1],end)
        self.assertEqual(self.path.read_bytes()[stop:],old[stop:])
        with self.assertRaisesRegex(ValueError,'newer version'):
            self.owner.command(args)
        self.owner.restore(self.owner.history()[0]['id'])
        self.assertEqual(header(self.path)[2]['exhibit'],doc['exhibit'])
        self.assertEqual(self.path.read_bytes()[stop:],old[stop:])

    def test_interrupted_write(self):
        self.upgrade()
        old=self.path.read_bytes()
        args=self.save_args()
        args['exhibit']['Title']='x'*6000
        write=partial.write_checked
        def fail(f,start,data):
            write(f,start,data[:300])
            raise OSError('Simulated interruption')
        with patch.object(partial,'write_checked',fail),patch.object(partial,'recover'):
            with self.assertRaises(OSError):
                self.owner.command(args)
        self.assertNotEqual(old,self.path.read_bytes())
        other=make_server(self.db)
        self.addCleanup(other.server_close)
        self.assertEqual(old,self.path.read_bytes())
        other.rendering.record(self.key)
        with other.catalog.connection() as db:
            self.assertFalse(db.execute('SELECT * FROM pending_settings').fetchall())

    def test_invalid_writes(self):
        self.upgrade()
        before=sha256(self.path.read_bytes()).digest()
        for name,value in [('Channels',[]),('Header','x'*1048576),('Images',[dict(Width=30)])]:
            args=self.save_args()
            args['exhibit'][name]=value
            with self.assertRaises(ValueError):
                self.owner.command(args)
        self.server.storage.dropbox=self.path.parent
        with self.assertRaisesRegex(ValueError,'Shared file'):
            self.owner.command(self.save_args())
        self.server.live.collaborator=True
        with self.assertRaisesRegex(ValueError,'collaborator'):
            self.owner.command(self.save_args())
        self.assertEqual(before,sha256(self.path.read_bytes()).digest())

    def test_rendered_legacy_group(self):
        ex=exhibit(['RGB'])
        del ex['Channels']
        ex['Groups']=[dict(Name='Tissue',Path='rgb')]
        self.path.write_bytes(story(ex))
        for operation in ['upgrade','edit']:
            if operation=='upgrade':
                self.cat.update('relink',dict(id=self.key,path=str(self.path)))
            data=header(self.path,settings=True)[2]
            data['exhibit']['Title']=operation
            self.owner.command(dict(action='save',id=self.key,stamp=str(self.cat.image(self.key)['stamp']),
                revision=data.get('mosaicSave',{}).get('revision'),upgrade=operation=='upgrade',exhibit=data['exhibit']))
            self.assertEqual(header(self.path,settings=True)[2]['exhibit']['Title'],operation)

    def test_batch_copy_is_independent(self):
        self.upgrade()
        source=self.root/'source.html'
        source.write_bytes(story(exhibit(['CD8','CD45'],gain=150)))
        key=self.cat.update('add',dict(paths=[str(source)],dataset=None))[0]
        self.owner.command(dict(action='select',id=key))
        review=self.owner.command(dict(action='preview',source=key,ids=[self.key],options=dict(copy=True)))
        copy=self.apply(review,self.key)
        self.assertNotEqual(header(copy)[2]['mosaicSave']['id'],header(self.path)[2]['mosaicSave']['id'])
        self.assertEqual(header(copy)[2]['exhibit']['Groups'][0]['MosaicGains'][0],150)
