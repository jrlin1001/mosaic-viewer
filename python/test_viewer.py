"""Run from the checkout with python -m unittest discover -s python."""
from pathlib import Path
import tempfile
import unittest

from mosaicviewer import Viewer
from mosaicviewer.storage import Story


class FileTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.path = Path(self.folder.name) / 'trial.html'
        self.before = (Path(__file__).resolve().parents[1]/'tutorial/XT344.html').read_bytes()
        self.path.write_bytes(self.before)
        self.v = Viewer.open(self.path)
        self.addCleanup(self.v.close)

    def test_no_implicit_saves(self):
        self.v.set_group('Lymphocytes')
        self.v.close()
        self.assertEqual(self.path.read_bytes(), self.before)

    def test_atomic_command(self):
        before = self.v.state()
        with self.assertRaises(ValueError):
            self.v.command(group='Lymphocytes', channel=dict(name='CD45', gain=220))
        self.assertEqual(self.v.state(), before)
        for args in [dict(waypoint=-1), dict(group='missing'), dict(rotation=float('nan')),
                     dict(roi=dict(kind='ellipse', points=[[0,0],[0,1]]))]:
            with self.assertRaises(ValueError):
                self.v.command(**args)
        self.assertEqual(self.v.state(), before)

    def test_full(self):
        self.v.add_waypoint('Large', 'data'*300000)
        with self.assertRaisesRegex(ValueError, 'area full'):
            self.v.update_master()
        self.assertEqual(self.path.read_bytes(), self.before)

    def test_cannot_replace_copy(self):
        with self.assertRaises(FileExistsError):
            self.v.save_as(self.path)
        self.assertEqual(self.path.read_bytes(), self.before)

    def test_stale_copy(self):
        self.path.write_bytes(self.before[:-20])
        dest = self.path.parent / 'stale.html'
        with self.assertRaisesRegex(ValueError, 'changed'):
            self.v.save_as(dest)
        self.assertFalse(dest.exists())

    def test_roundtrip(self):
        w = self.v.state()['waypoint']
        self.v.add_roi('polyline', [[13,24],[25,36],[46,90]], units='source', layer='Test')
        self.v.command(rotation=-25,flip_v=True,zoom=4,center=[930,940])
        self.v.command(waypoint=w+1)
        self.v.command(waypoint=w)
        self.v.update_master()
        with Viewer.open(self.path) as v:
            self.assertTrue(v.state()['flip_v'])
            self.assertEqual(v.state()['rotation'],-25)
            r = v.get_rois('source','Test')[0]
            self.assertAlmostEqual(r['points'][0][0],13)
            self.assertAlmostEqual(v.state()['center'][1],940)
        story = Story(self.path)
        stop = story.start + story.info['room']
        self.assertEqual(self.path.read_bytes()[stop:], self.before[stop:])

    def test_calibration(self):
        self.v._ex['MosaicRegion'] = dict(x=500, y=300)
        self.v.add_roi('point', [[580,460]], units='source')
        self.assertEqual(self.v.get_rois()[0]['points'], [[10,20]])
        self.v._ex.pop('PixelsPerMicron')
        with self.assertRaisesRegex(ValueError, 'calibration'):
            self.v.get_rois('um')

    def test_rendering(self):
        self.v.create_group('Double', {'SMA':'ff0033', 'CD45':'0055ff'})
        self.v.set_group('Double')
        self.v.set_brightness('SMA',1.55)
        self.v.set_channel('CD45', on=False)
        on = [l for l in self.v.state()['layers'] if l['on']]
        self.assertEqual(on, [dict(name='SMA',on=True,gain=155,color='#ff0033')])
