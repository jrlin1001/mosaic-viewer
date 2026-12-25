"""Rebuild the self-contained general tutorial from the bundled demo."""
import json
import shutil
from pathlib import Path
from tempfile import TemporaryDirectory

from mosaic import package

ROOT = Path(__file__).resolve().parents[1]


def build():
    data = json.loads((ROOT / 'exhibit.json').read_text(encoding='utf8'))
    image = data['Images'][0]
    # This demo has no physical calibration. Preserve normalized waypoint
    # positions while dropping the finest level to keep the lesson portable.
    assert not data.get('PixelsPerMicron') and image['MaxLevel'] >= 1
    for dim in ('Width', 'Height'):
        image[dim] = (image[dim] + 1) // 2
    image['MaxLevel'] -= 1
    data['MosaicDownsample'] = data.get('MosaicDownsample', 1) * 2
    data['Header'] += ' Tutorial preview at half the bundled example dimensions.'
    with TemporaryDirectory() as temp:
        work = Path(temp)
        for f in (ROOT / 'images').glob('*/*.jpg'):
            level, suffix = f.name.split('_', 1)
            if int(level) > 0:
                dest = work / f.parent.relative_to(ROOT) / f'{int(level)-1}_{suffix}'
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(f, dest)
        demo = work / 'demo.html'
        package(data, work, demo)
        payload = json.dumps(demo.read_text(encoding='utf8')).replace('<', r'\u003c')
    template = (ROOT / 'tools' / 'guide.template.html').read_text(encoding='utf8')
    assert template.count('__DEMO__') == 1
    output = ROOT / 'guide' / 'index.html'
    output.parent.mkdir(exist_ok=True)
    output.write_text(template.replace('__DEMO__', payload), encoding='utf8')


if __name__ == '__main__':
    build()
