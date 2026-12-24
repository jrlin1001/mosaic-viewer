"""Programmatic migration tests. Fixtures have no study identifiers or real data."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase
from zipfile import ZIP_DEFLATED, ZipFile
from minerva import read_project, unpack_published
from mosaic import convert, package


def fixture():
    return {
        'sample_info': {'name': 'Paired example', 'rotation': 79, 'text': 'Introduction', 'pixels_per_micron': 2},
        'in_file': 'private-local-path.ome.tiff',
        'groups': [
            {'label': 'Context', 'channels': [
                dict(id=0, label='DNA', color='aabbff', min=0, max=.8),
                dict(id=2, label='CD45', color='ff147a', min=.01, max=.5)]},
            {'label': 'Detail', 'channels': [
                dict(id=0, label='DNA', color='00ffff', min=.1, max=.6),
                dict(id=2, label='CD45', color='ff8000', min=.01, max=.5)]}],
        'waypoints': [
            dict(name='Overview', text='Introduction', group='Context', pan=[.5,.5], zoom=1),
            dict(name='Detail', text='A <region> & more', group='Detail', pan=[.6,.4], zoom=3,
                 overlays=[[.4,.2,.2,.3]], arrows=[dict(position=[.54,.36], angle=35, text='Cell', hide=False)])]
    }


def make_tiff(path, compression='deflate', bigtiff=False, dtype='uint16'):
    import numpy as np
    import tifffile
    h,w=541,705
    grid=np.arange(h*w).reshape(h,w)
    planes=np.stack([grid, grid//15, grid[::-1,:]]).astype(dtype)
    tifffile.imwrite(path,planes,ome=True,bigtiff=bigtiff,tile=(128,128),
                     compression=compression,photometric='minisblack',
                     metadata={'axes':'CYX','Channel':{'Name':['DNA','CD3','CD45']},
                               'PhysicalSizeX':500,'PhysicalSizeY':500,
                               'PhysicalSizeXUnit':'nm','PhysicalSizeYUnit':'nm'})
    return planes


class ImportTests(TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.story=self.root/'example.story.json'
        self.story.write_text(json.dumps(fixture()),encoding='utf-8')

    def test_windows_and_annotations(self):
        jobs,d=read_project(self.story,3,65535)
        self.assertEqual([job[0] for job in jobs],[0,2,0])
        self.assertEqual(jobs[-1][2],(.1*65535,.6*65535))
        self.assertEqual(d['Groups'][1]['Channels'],['DNA (2)','CD45'])
        self.assertEqual(d['Groups'][1]['Colors'],['00ffff','ff8000'])
        detail=d['Stories'][0]['Waypoints'][1]
        self.assertEqual(detail['Pan'],[.6,.4])
        self.assertEqual(detail['Arrows'][0]['Point'],[.54,.36])
        self.assertEqual(detail['Overlays'][0]['width'],.2)
        self.assertNotIn('private-local-path',json.dumps(d))

    def test_missing_marker(self):
        with self.assertRaisesRegex(ValueError,'missing'):
            read_project(self.story,2,255)

    def test_published_zip(self):
        src=self.root/'published.zip'
        with ZipFile(src,'w',compression=ZIP_DEFLATED) as z:
            z.writestr('story/exhibit.json','{}')
            z.writestr('story/images/c1/0_0_0.jpg',b'tile')
            z.writestr('story/index.html','ignored')
        dest=self.root/'out'
        dest.mkdir()
        self.assertEqual(unpack_published(src,dest),dest/'exhibit.json')
        self.assertTrue((dest/'images/c1/0_0_0.jpg').exists())
        self.assertFalse((dest/'index.html').exists())

    def test_unsafe_zip(self):
        src=self.root/'published.zip'
        with ZipFile(src,'w') as z:
            z.writestr('exhibit.json','{}')
            z.writestr('../0_0_0.png',b'tile')
        with self.assertRaisesRegex(ValueError,'path'):
            unpack_published(src,self.root)

    def test_author_to_package_and_region(self):
        try:
            import tifffile, numpy, PIL
        except ImportError:
            self.skipTest('Optional imaging packages unavailable')
        tif=self.root/'test.ome.tiff'
        make_tiff(tif,bigtiff=True)
        args=SimpleNamespace(input=tif,story=self.story,mpp=None,select=None,names=None,
                             title=None,percentiles=(1,99.9))
        d=convert(args,self.root)
        self.assertEqual(d['Channels'][1]['SourceChannel'],3)
        self.assertEqual(d['PixelsPerMicron'],2)
        self.assertEqual(d['Rotation'],79)
        package(d,self.root,self.root/'test.zip')
        with ZipFile(self.root/'test.zip') as z:
            self.assertIsNone(z.testzip())
            self.assertNotIn(b'private-local-path',z.read('index.html'))
        args.story=None
        args.region=(1,2,401,305)
        args.select='3,1'
        d=convert(args,self.root/'crop')
        self.assertEqual([c['Name'] for c in d['Channels']],['CD45','DNA'])
        self.assertEqual(d['Images'][0]['Width'],401)
        self.assertEqual(d['MosaicRegion']['y'],2)
