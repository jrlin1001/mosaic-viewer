"""Small regression tests. Run python -m unittest -v in the tools folder."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from zipfile import ZipFile
from types import SimpleNamespace
from mosaic import package, convert, set_rotation


class PackageTests(TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.group = self.root/'images'/'layer'
        self.group.mkdir(parents=True)
        (self.group/'0_0_0.jpg').write_bytes(b'test')
        (self.group/'config.json').write_text('private metadata')
        self.data = dict(Images=[dict(Path='images', Width=1, Height=1, MaxLevel=0)],
                         Header='</script><script>alert(0)</script>',
                         Groups=[dict(Name='Legacy', Path='layer', Channels=['A', 'B'])])

    def test_legacy(self):
        target = self.root/'legacy.zip'
        package(self.data, self.root, target)
        with ZipFile(target) as f:
            self.assertEqual(set(f.namelist()), {'index.html', 'exhibit.json', 'images/layer/0_0_0.jpg'})
            self.assertIsNone(f.testzip())
            self.assertNotIn(b'<script>alert', f.read('index.html'))

    def test_single_html(self):
        target = self.root/'story.html'
        self.data['Channels'] = [dict(Name='A', Path='layer')]
        self.data['Groups'] = [dict(Name='Overview', Channels=['A'])]
        package(self.data, self.root, target)
        text = target.read_text(encoding='utf-8')
        self.assertIn('data:image/jpeg;base64,dGVzdA==', text)
        self.assertNotIn('private metadata', text)
        self.assertNotIn('<script>alert', text)

    def test_html_limit(self):
        # Sparse file. Reject before encoding or creating a partial output.
        with (self.group/'0_0_0.jpg').open('wb') as tile:
            tile.truncate(500_000_001)
        target = self.root/'too-large.html'
        with self.assertRaisesRegex(ValueError, '500 MB'):
            package(self.data, self.root, target)
        self.assertFalse(target.exists())

    def test_viewport_rotation(self):
        self.data['Rotation'] = -12.5
        target = self.root/'rotated.zip'
        package(self.data, self.root, target)
        with ZipFile(target) as f:
            self.assertEqual(json.loads(f.read('exhibit.json'))['Rotation'], -12.5)
        self.data['Rotation'] = 'Infinity'
        with self.assertRaisesRegex(ValueError, 'rotation'):
            package(self.data, self.root, self.root/'invalid.zip')

    def test_rotation_override(self):
        views = [dict(Arrows=[dict(Angle=30)]),
                 dict(MosaicRotation=45, Arrows=[dict(Angle=120)])]
        self.data.update(Rotation=-90, Stories=[dict(Waypoints=views)])
        set_rotation(self.data, -20.5)
        self.assertEqual(self.data['Rotation'], -20.5)
        self.assertNotIn('MosaicRotation', views[1])
        self.assertEqual([v['Arrows'][0]['Angle'] for v in views], [99.5, 54.5])
        with self.assertRaisesRegex(ValueError, 'rotation'):
            set_rotation(self.data, float('nan'))
        views[0]['MosaicRotation'] = 'bad'
        with self.assertRaisesRegex(ValueError, 'rotation'):
            package(self.data, self.root, self.root/'invalid.zip')

    def test_outside_root(self):
        self.data['Images'][0]['Path'] = '../other'
        with self.assertRaises(ValueError):
            package(self.data, self.root, self.root/'bad.zip')

    def test_tiff(self):
        try:
            import numpy as np
            import tifffile
            from PIL import Image
        except ImportError:
            self.skipTest('Optional TIFF dependencies unavailable')
        source = self.root/'data.ome.tif'
        a = np.arange(3*557*703, dtype='uint16').reshape((3,557,703))
        tifffile.imwrite(source, a, tile=(256,256), compression='deflate', photometric='minisblack',
                         metadata={'axes':'CYX','Channel':{'Name':['A','B','C']},
                                   'PhysicalSizeX':0.65,'PhysicalSizeY':0.65})
        args = SimpleNamespace(input=source, select='1,3', names=None, mpp=None,
                               title='Test', percentiles=(1,99.9))
        data = convert(args, self.root)
        self.assertEqual([c['Name'] for c in data['Channels']], ['A', 'C'])
        self.assertAlmostEqual(data['PixelsPerMicron'], 1/0.65)
        with Image.open(self.root/'images/c3/1_0_0.jpg') as img:
            self.assertEqual(img.size, (352,279))
        package(data, self.root, self.root/'converted.zip')
        with ZipFile(self.root/'converted.zip') as z:
            self.assertEqual(len(z.namelist()), 12)
            self.assertEqual(json.loads(z.read('exhibit.json'))['Title'], 'Test')
