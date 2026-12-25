"""Private profiles, access boundaries and optimistic concurrency."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from live import read_manifest
from profiles import command
from rendering import header
from server import ROOT, make_server


class ProfileTests(TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name).resolve()
        self.share=self.root/'Team'
        self.share.mkdir()
        self.pub=make_server(self.root/'pub/db.sqlite')
        self.client=make_server(self.root/'client/db.sqlite',collaborator=True)
        for s in (self.pub,self.client):
            self.addCleanup(s.server_close)
            s.storage.connect(dict(previous='',path=str(self.share),publish=s is self.pub))
        cat=self.pub.catalog
        project=cat.update('create',dict(kind='project',name='Kidney'))
        ds=cat.update('create',dict(kind='dataset',name='Day 167',parent=project))
        self.file=self.root/'demo.html'
        self.file.write_bytes((ROOT/'tutorial/XT344.html').read_bytes())
        self.story=header(self.file)[2]['mosaicSave']['id']
        self.key=cat.update('add',dict(paths=[str(self.file)],dataset=ds))[0]
        self.settings=dict(action='publish',projects=[project],path=str(self.share),confirm=True)
        self.args=dict(id='shared-'+self.key,story=self.story)

    def publish(self,editable=True):
        self.pub.live.command(dict(self.settings,editable=editable))
        self.client.live.command(dict(action='follow',path=str(self.share)))
        self.shared=Path(self.client.live.image('shared-'+self.key)['path'])

    def load(self,server):
        return command(server,dict(self.args,action='load'))

    def write(self,server,initial,title):
        data=dict(initial['master'],Title=title)
        return command(server,dict(self.args,action='update',version=initial['version'],confirm=True,
            categories=['story'],editor='Jane',stamp=initial['stamp'],revision=initial['info']['revision'],exhibit=data))

    def test_readonly_personal_isolation(self):
        self.publish(False)
        state=self.load(self.client)
        self.assertFalse(state['writable'])
        with self.assertRaisesRegex(ValueError,'edit access'):
            self.write(self.client,state,'Changed')
        private=dict(mode='local',local=dict(state['master'],Title='Private'))
        req=dict(self.args,action='personal',profile=private,version=None)
        command(self.client,req)
        with self.assertRaisesRegex(ValueError,'Another tab'):
            command(self.client,req)
        self.assertIsNone(self.load(self.pub)['profile'])
        self.assertEqual(self.load(self.client)['profile'],private)
        self.assertEqual(self.shared.read_bytes(),self.file.read_bytes())
        self.assertNotIn('Private',json.dumps(read_manifest(self.share)))

    def test_two_users_and_republish(self):
        self.publish()
        a,b=self.load(self.pub),self.load(self.client)
        wrote=self.write(self.pub,a,'Reviewed')
        self.assertLess(wrote['bytesWritten'],20000)
        conflict=self.write(self.client,b,'Stale')
        self.assertTrue(conflict['conflict'])
        self.assertEqual(conflict['master']['Title'],'Reviewed')
        self.write(self.client,self.load(self.client),'Approved')
        self.pub.live.command(dict(action='sync'))
        self.assertEqual(self.load(self.pub)['master']['Title'],'Approved')
        self.assertTrue(list((self.root/'client').rglob('*.settings')))
        previous=command(self.client,dict(self.args,action='backup'))
        self.assertEqual(previous['exhibit']['Title'],'Reviewed')
        self.assertEqual(len(list(self.share.rglob('*.html'))),1)
        self.assertNotEqual(self.file.read_bytes(),self.shared.read_bytes())

    def test_revoke_editing_in_open_tab(self):
        self.publish()
        state=self.load(self.client)
        self.write(self.client,state,'First edit')
        state=self.load(self.client)
        self.pub.live.command(dict(self.settings,editable=False))
        with self.assertRaisesRegex(ValueError,'disabled'):
            self.write(self.client,state,'Prohibited')
        self.client.live.command(dict(action='sync'))
        r=self.load(self.client)
        self.assertFalse(r['writable'])
        self.assertEqual(r['master']['Title'],'First edit')

    def test_protect_tile_bytes_and_manifest(self):
        self.publish()
        before=self.load(self.client)
        data=before['master']
        data['Images'][0]['Width']+=1
        with self.assertRaisesRegex(ValueError,'image or source'):
            self.write(self.client,before,'Wrong')
        with self.shared.open('r+b') as f:
            f.seek(-24,2)
            f.write(b'X')
        with self.assertRaisesRegex(ValueError,'changed'):
            self.load(self.client)

    def test_existing_share_upgrade(self):
        self.publish(False)
        old=self.shared
        self.pub.live.command(dict(self.settings,editable=True))
        self.client.live.command(dict(action='sync'))
        state=self.load(self.client)
        self.assertTrue(state['writable'])
        self.write(self.client,state,'New')
        self.assertEqual(old.read_bytes(),self.file.read_bytes())
        self.assertEqual(self.load(self.pub)['master']['Title'],'New')
