import json
import os
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import patch

from catalog import Catalog
from folder_import import FolderImport, PAYLOAD, END, BLOCK, LIMIT


def story(name):
    data = dict(exhibit={'Images': [{'Name': name}]}, tiles=[['tile.jpg', 3]], blockSize=32)
    return (PAYLOAD + json.dumps(data).encode() + END + BLOCK +
            b'data:image/jpeg;base64,YWJj' + END + b'</html>')


class FolderTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)/'Study'
        self.root.mkdir()
        self.cat = Catalog(self.root.parent/'test.sqlite')
        self.jobs = FolderImport(self.cat)

    def write(self, name, title='one'):
        path = self.root/name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(story(title))
        return path

    def wait(self, action, **args):
        state = self.jobs.command(dict(action=action, **args))
        deadline = time.monotonic()+20
        while state['phase'] in ('scanning','importing'):
            self.assertLess(time.monotonic(), deadline)
            time.sleep(.005)
            state = self.jobs.command(dict(action='status', token=state['token']))
        return state

    def scan(self, **args):
        state = self.wait('scan', path=str(self.root), **args)
        self.assertEqual(state['phase'], 'review', state['failure'])
        return state

    def save(self, state):
        result = self.wait('import', token=state['token'])
        self.assertEqual(result['phase'], 'complete', result['failure'])
        self.assertEqual(result['done'], result['ready'])
        return result

    def test_mixed_hierarchy_and_rescan(self):
        self.write('Slide.HTML')
        self.write('NHP/Slide.htm', 'two')
        self.write('NHP/Kidney/Slide.html', 'tri')
        (self.root/'unused').mkdir()
        (self.root/'readme.txt').write_text('ignore')
        preview = self.scan()
        self.assertFalse(self.cat.state()['nodes'])
        self.assertEqual(dict(preview['datasets']), {
            'Study / Study': 1, 'Study / NHP / Direct stories': 1, 'Study / NHP / Kidney': 1})
        result = self.save(preview)
        self.assertEqual((result['found'],result['added'],result['errors']), (3,3,0))
        before = self.cat.state()
        self.assertEqual(len(before['nodes']),5)
        self.assertEqual(self.scan()['skipped'],3)
        self.write('NHP/Kidney/Slide2.html','four')
        result = self.save(self.scan())
        self.assertEqual((result['added'],result['skipped']), (1,3))
        self.assertEqual(before['nodes'],self.cat.state()['nodes'])

    def test_duplicate_paths_and_exact_copies(self):
        self.write('a.html')
        self.write('b.html')
        self.write('c.html','two')
        result = self.save(self.scan())
        self.assertEqual((result['added'],result['skipped']), (2,1))
        self.assertEqual(self.scan()['skipped'],3)
        result = self.save(self.scan(compare=False))
        self.assertEqual((result['added'],result['skipped']), (1,2))
        self.assertEqual(len(self.cat.state()['images']), 3)

    def test_invalid_oversized_and_linked(self):
        self.write('ok.html')
        (self.root/'ordinary.HTML').write_bytes(b'<html><script>throw 42</script></html>')
        (self.root/'linked.html').write_bytes(PAYLOAD+b'{"linked":true}'+END)
        (self.root/'broken.html').write_bytes(story('broken')[:-8])
        with (self.root/'oversized.html').open('wb') as f:
            f.truncate(LIMIT+1)
        result = self.save(self.scan())
        self.assertEqual((result['added'],result['errors']), (1,4))
        self.assertEqual({name for name,_ in result['issues']},
                         {'ordinary.HTML','linked.html','broken.html','oversized.html'})

    def test_stale_preview_and_file_changes(self):
        file = self.write('Missing/one.html')
        other = self.write('Changed/two.html','two')
        self.write('Keep/three.html','three')
        old = self.scan()
        current = self.scan()
        with self.assertRaises(ValueError):
            self.save(old)
        file.unlink()
        other.write_bytes(story('replacement'))
        result = self.save(current)
        self.assertEqual((result['added'],result['errors']), (1,2))
        self.assertEqual({n['name'] for n in self.cat.state()['nodes']}, {'Study','Keep'})
        with self.assertRaises(ValueError):
            self.save(current)

    def test_existing_destination_and_conflicts(self):
        project = self.cat.update('create', dict(kind='project', name='Existing'))
        folder = self.cat.update('create', dict(kind='folder', parent=project, name='Study'))
        self.cat.update('create', dict(kind='folder', parent=folder, name='Conflict'))
        self.write('Conflict/slide.html')
        self.write('Good/other.html','two')
        result = self.save(self.scan(parent=project))
        self.assertEqual((result['added'],result['errors']), (1,1))
        self.assertEqual(result['location'],project)
        self.assertIn('already exists',result['issues'][0][1])
        self.assertEqual(len(self.cat.state()['images']),1)

    def test_more_than_200_files(self):
        for i in range(215):
            self.write(f'Folder{i%5}/image{i}.html', str(i))
        result = self.save(self.scan())
        self.assertEqual((result['found'], result['added'], len(result['datasets'])), (215,215,5))
        self.assertEqual(len(Catalog(self.cat.path).state()['images']),215)

    def test_empty_and_missing_folder(self):
        self.assertEqual(self.scan()['found'],0)
        self.assertEqual(self.wait('scan',path=str(self.root/'missing'))['phase'],'failed')
        self.assertFalse(self.cat.state()['nodes'])

    def test_path_race_and_cancellation(self):
        file = self.write('one.html')
        plan = self.scan()
        self.cat.update('add',dict(paths=[str(file)]))
        self.assertEqual(self.save(plan)['skipped'],1)
        self.assertFalse(self.cat.state()['nodes'])
        def block(root, errors, stop):
            stop.wait(5)
            return []
        with patch('folder_import.children', block):
            data = self.jobs.command(dict(action='scan',path=str(self.root)))
            self.assertEqual(data['phase'],'scanning')
            with self.assertRaises(ValueError):
                self.scan()
            self.assertEqual(self.wait('cancel',token=data['token'])['phase'],'cancelled')

    @unittest.skipIf(os.name=='nt', 'Creating Windows symlinks requires additional privileges')
    def test_skip_symlinks(self):
        f = self.write('one.html')
        (self.root/'alias.html').symlink_to(f)
        (self.root/'loop').symlink_to(self.root, target_is_directory=True)
        self.assertEqual(self.scan()['found'],1)


if __name__ == '__main__':
    unittest.main()
