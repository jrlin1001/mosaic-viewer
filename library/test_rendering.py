"""Use only temporary catalog and shared paths. No Dropbox account required."""
import json
from pathlib import Path
import shutil
import tempfile
from time import monotonic, sleep
from unittest import TestCase
from unittest.mock import patch

from catalog import status
from folder_import import PAYLOAD, END, BLOCK
from live import ASSETS
from rendering import header, transform
from server import make_server, ROOT


def exhibit(names, label='Tissue', gain=100):
    return dict(Title='test', Images=[dict(Name='Slide')], Rotation=23,
                Channels=[dict(Name=n,Path='c'+str(i)) for i,n in enumerate(names)],
                Groups=[dict(Name=label,Channels=names,Colors=['ff0000','00ff00','0000ff'][:len(names)],
                             MosaicGains=[gain]*len(names))],
                Stories=[dict(Waypoints=[dict(Name='Field',Description='Keep me',Group=label,
                        Overlays=[dict(x=0,y=0,width=1,height=1)],Pan=[.5,.5],Zoom=2,
                        MosaicLayers=[dict(color='#111111',on=True,gain=60) for n in names])])])


def story(ex):
    data = dict(exhibit=ex,tiles=[['tile.jpg',3]],blockSize=32)
    return b'<html>'+PAYLOAD+json.dumps(data).encode()+END+BLOCK+b'data:image/jpeg;base64,YWJj'+END+b'</html>'


class BatchTests(TestCase):
    def setUp(self):
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        self.root = Path(td.name).resolve()
        self.s = make_server(self.root/'local'/'catalog.sqlite')
        self.addCleanup(self.s.server_close)
        self.cat = self.s.catalog
        self.project = self.cat.update('create',dict(kind='project',name='Orion'))
        self.ds = self.cat.update('create',dict(kind='dataset',name='CRC',parent=self.project))
        self.src = self.add('source',exhibit(['CD8a','Pan-CK'],gain=138))
        self.dst = self.add('dest',exhibit(['PanCK','CD8A','SMA']))
        self.file = self.root/'dest.html'
        self.original = self.file.read_bytes()
        self.call('select',id=self.src)

    def add(self,name,ex):
        p = self.root/(name+'.html')
        p.write_bytes(story(ex))
        return self.cat.update('add',dict(paths=[str(p)],dataset=self.ds))[0]

    def call(self,op,**kw):
        return self.s.rendering.command(dict(action=op,**kw))

    def preview(self,ids=None,**options):
        return self.call('preview',ids=ids or [self.dst],source=self.src,options=options)

    def apply(self,preview,ids=None):
        r=self.call('apply',ids=ids or [self.dst],token=preview['token'],confirm=True)
        deadline=monotonic()+15
        while r['running']:
            self.assertLess(monotonic(),deadline)
            sleep(.02)
            r=self.call('status')
        return r

    def test_batch_reorder_recovery_preserve_bytes(self):
        other=self.add('other',exhibit(['CD8a','Pan-CK']))
        review=self.preview([self.dst,other,self.src],waypoints=True)
        self.assertEqual([r['status'] for r in review['results']],['Ready','Ready','Skipped'])
        self.assertEqual(self.file.read_bytes(),self.original)
        r=self.apply(review,[self.dst,other])
        self.assertTrue(all(item['ok'] for item in r['results']),r)
        new = self.file.read_bytes()
        self.assertEqual(new.split(END,1)[1],self.original.split(END,1)[1])
        ex=header(self.file)[2]['exhibit']
        self.assertEqual(ex['Groups'][0]['Channels'],['CD8A','PanCK'])
        self.assertEqual(ex['Rotation'],23)
        wp=ex['Stories'][0]['Waypoints'][0]
        self.assertEqual(wp['Description'],'Keep me')
        self.assertEqual(wp['MosaicLayers'][0],dict(on=True,color='#00ff00',gain=138))
        self.assertFalse(wp['MosaicLayers'][2]['on'])
        self.assertEqual(status(self.cat.image(self.dst)),'Available')
        with make_server(self.cat.path) as restarted:
            records = restarted.rendering.history()
            self.assertEqual(len(records),2)
            restarted.rendering.command(dict(action='restore',id=records[-1]['id'],confirm=True))
        self.assertEqual(self.file.read_bytes(),self.original)

    def test_partial_ambiguous_orphan_and_append(self):
        dst=self.add('partial',exhibit(['pan_ck','panck','CD8a']))
        review=self.preview([dst])
        self.assertEqual(review['results'][0]['missing'],{'Pan-CK':'ambiguous'})
        new=self.call('preview',source=self.src,ids=[dst],options={},manual={dst:{'Pan-CK':'panck'}})
        self.assertEqual(new['results'][0]['status'],'Ready')
        self.assertEqual(self.preview(policy='append')['results'][0]['status'],'Skipped')
        labeled=self.add('custom',exhibit(['CD8a','Pan-CK'],'Custom'))
        self.assertIn('referenced',self.preview([labeled],policy='replace')['results'][0]['reason'])
        self.assertEqual(self.preview([labeled],policy='append')['results'][0]['status'],'Ready')
        self.assertEqual(self.preview([self.add('none',exhibit(['CD3']))])['results'][0]['status'],'Skipped')

    def test_live_mix_and_preserve_custom_waypoints(self):
        mix=dict(Group='Tissue',MosaicLayers=[dict(on=False,color='#abcabc',gain=12),
                                             dict(on=True,color='#00cc22',gain=133)])
        self.call('select',id=self.src,mix=mix,stamp=str(self.cat.image(self.src)['stamp']))
        result=self.apply(self.preview(mix=True))
        self.assertTrue(result['results'][0]['ok'],result)
        ex=header(self.file)[2]['exhibit']
        self.assertEqual(ex['Groups'][0]['Channels'],['PanCK'])
        self.assertEqual(ex['Groups'][0]['MosaicGains'],[133])
        self.assertEqual(ex['Stories'][0]['Waypoints'][0]['MosaicLayers'][0]['gain'],60)

    def test_copy_and_stale_preview(self):
        r=self.apply(self.preview(copy=True))
        self.assertTrue(r['results'][0]['ok'],r)
        self.assertEqual(self.file.read_bytes(),self.original)
        self.assertEqual(len(self.cat.state()['images']),3)
        review=self.preview()
        self.file.write_bytes(b'changed after preview')
        r=self.apply(review)
        self.assertFalse(r['results'][0]['ok'])
        self.assertEqual(self.file.read_bytes(),b'changed after preview')

    def test_confirmation_and_failed_replace(self):
        review=self.preview()
        with self.assertRaises(ValueError):
            self.call('apply',ids=[self.dst],token=review['token'])
        with self.assertRaises(ValueError):
            self.call('apply',ids=[self.src],token=review['token'],confirm=True)
        with patch('batch.retry_locked',side_effect=OSError('locked')):
            r=self.apply(review)
        self.assertFalse(r['results'][0]['ok'])
        self.assertEqual(self.file.read_bytes(),self.original)
        self.assertFalse(list(self.root.rglob('*.part')))

    def test_malformed_block_not_overwritten(self):
        bad=self.add('bad',exhibit(['CD8A']))
        path=self.root/'bad.html'
        path.write_bytes(path.read_bytes().replace(b'YWJj',b'!!??'))
        self.cat.update('relink',dict(id=bad,path=str(path)))
        before=path.read_bytes()
        r=self.apply(self.preview([bad,self.dst]),[bad,self.dst])
        self.assertEqual([i['ok'] for i in r['results']],[False,True])
        self.assertEqual(path.read_bytes(),before)

    def test_republication_reader_and_quarantine(self):
        share=self.root/'Dropbox'
        share.mkdir()
        self.s.storage.connect(dict(previous='',path=str(share),publish=True))
        self.s.live.command(dict(action='publish',projects=[self.project],path=str(share),confirm=True))
        with make_server(self.root/'reader'/'db.sqlite',collaborator=True) as follower:
            follower.storage.connect(dict(previous='',path=str(share),publish=False))
            follower.live.command(dict(action='follow',path=str(share)))
            old=Path(follower.live.image('shared-'+self.dst)['path'])
            r=self.apply(self.preview())
            self.assertIn('updated',r['publication'])
            self.assertEqual(follower.live.command(dict(action='sync'))['revision'],2)
            new=Path(follower.live.image('shared-'+self.dst)['path'])
            self.assertNotEqual(old,new)
            self.assertEqual(new.read_bytes(),self.file.read_bytes())
            self.assertTrue(old.exists())
            unknown=share/ASSETS/('0'*64+'.html')
            unknown.write_bytes(b'untracked')
            plan=self.call('reviewCleanup')
            self.assertEqual(len(plan['files']),1)
            with self.assertRaises(ValueError):
                self.call('cleanup',token=plan['token'])
            result=self.call('cleanup',token=plan['token'],confirm=True)
            self.assertFalse(old.exists())
            self.assertTrue(new.exists() and unknown.exists())
            self.assertEqual((Path(result['folder'])/old.name).read_bytes(),self.original)
            self.cat.update('relink',dict(id=self.dst,path=str(new)))
            self.assertIn('protected',self.preview()['results'][0]['reason'])

    def test_xt344_real_html(self):
        path=self.root/'XT344.html'
        shutil.copyfile(ROOT/'tutorial/XT344.html',path)
        dest=self.cat.update('add',dict(paths=[str(path)],dataset=self.ds))[0]
        r=self.apply(self.preview([dest]),[dest])
        self.assertTrue(r['results'][0]['ok'],r)
        a,b=[p.read_bytes().split(PAYLOAD,1)[1].split(END,1)[1] for p in [ROOT/'tutorial/XT344.html',path]]
        self.assertEqual(a,b)

    def test_selective_settings_and_secondary_plane_order(self):
        src=exhibit(['CD8a','Pan-CK'],gain=145)
        dst=exhibit(['PanCK','CD8A','SMA'])
        transform(src,dst,dict(membership=False,colors=False,waypoints=True),{})
        self.assertEqual(dst['Groups'][0]['Channels'],['PanCK','CD8A','SMA'])
        layers=dst['Stories'][0]['Waypoints'][0]['MosaicLayers']
        self.assertEqual(layers[0],dict(color='#111111',gain=145,on=True))
        self.assertEqual(layers[2]['gain'],60)
        src['Groups'].append(dict(Name='Immune',Channels=['CD8a'],Colors=['ffcccc']))
        view=src['Stories'][0]['Waypoints'][0]
        view['MosaicComparison']=dict(Group='Immune',MosaicLayers=[
            dict(on=True,color='#ffaacc',gain=181),dict(on=False,color='#ffff00',gain=44)])
        transform(src,dst,dict(view=True,mix=True),{})
        right=dst['Stories'][0]['Waypoints'][0]['MosaicComparison']
        self.assertEqual(right['MosaicLayers'][1],dict(on=True,color='#ffaacc',gain=181))
        self.assertFalse(right['MosaicLayers'][0]['on'])
        del view['MosaicComparison']
        view['Lensing']=dict(Group='Immune',Rad=95,MosaicOpacity=.75)
        transform(src,dst,dict(view=True),{})
        self.assertEqual(dst['Stories'][0]['Waypoints'][0]['Lensing'],view['Lensing'])

    def test_remap_fully_unmatched_and_preserve_qualifiers(self):
        key=self.add('clone',exhibit(['CD8','Pan-CK-']))
        result=self.preview([key])['results'][0]
        self.assertEqual(result['status'],'Skipped')
        self.assertEqual(set(result['missing']),{'CD8a','Pan-CK'})
        mapped=self.call('preview',source=self.src,ids=[key],options={},manual={key:{'CD8a':'CD8'}})
        self.assertEqual(mapped['results'][0]['status'],'Partial')

    def test_read_only_and_recovery_guards(self):
        with make_server(self.root/'readonly.sqlite',collaborator=True) as guest:
            with self.assertRaisesRegex(ValueError,'disabled'):
                guest.rendering.command(dict(action='select',id=self.dst))
        self.apply(self.preview())
        record=self.call('history')[0]
        self.file.write_bytes(b'User changes')
        self.cat.update('relink',dict(id=self.dst,path=str(self.file)))
        with self.assertRaisesRegex(ValueError,'changed'):
            self.call('restore',id=record['id'],confirm=True)
        self.assertEqual(self.file.read_bytes(),b'User changes')


class SlideportGroups(TestCase):
    def test_reordered_membership_keeps_target_omero_planes(self):
        src = exhibit(['CD8', 'CD4'])
        src['Groups'][0].update(MosaicChannelActive=[False, True], OMEROChannelNumbers=[5, 6],
                                DisplayWindows=[[3, 1024], [9, 4095]])
        dst = exhibit(['CD4', 'CD8', 'CD3'])
        for i, plane in enumerate(dst['Channels']):
            plane.update(OMEROChannelNumber=i+1, DisplayWindow=[i, 255])
        dst['Groups'][0].update(MosaicChannelActive=[True, True, True])
        transform(src, dst, dict(waypoints=True), {})
        group, = dst['Groups']
        self.assertEqual(group['MosaicChannelActive'], [False, True])
        self.assertEqual(group['OMEROChannelNumbers'], [2, 1])
        self.assertEqual(group['DisplayWindows'], [[1, 255], [0, 255]])
        wp = dst['Stories'][0]['Waypoints'][0]
        self.assertEqual([l['on'] for l in wp['MosaicLayers']], [True, False, False])

    def test_all_off_and_colors_only(self):
        src, dst = exhibit(['A', 'B']), exhibit(['B', 'A'])
        src['Groups'][0]['MosaicChannelActive'] = [False, False]
        dst['Groups'][0]['MosaicChannelActive'] = [True, False]
        transform(src, dst, dict(membership=False, waypoints=True), {})
        self.assertEqual(dst['Groups'][0]['MosaicChannelActive'], [True, False])
        transform(src, dst, dict(waypoints=True), {})
        self.assertEqual(dst['Groups'][0]['MosaicChannelActive'], [False, False])
        self.assertFalse(any(l['on'] for l in dst['Stories'][0]['Waypoints'][0]['MosaicLayers']))

    def test_malformed_flags(self):
        for flags in [[False], ['false', True], None]:
            src = exhibit(['A', 'B'])
            src['Groups'][0]['MosaicChannelActive'] = flags
            with self.assertRaisesRegex(ValueError, 'visibility'):
                transform(src, exhibit(['A', 'B']), {}, {})
