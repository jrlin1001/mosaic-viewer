"""Optional 1 GB ZIP round trip. Requires Chromium and several GB of disk/RAM."""
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]


def run(tmp, pw):
    story = dict(Title='ZIP test', Images=[dict(Path='images', Width=5120, Height=5120,
                                                 MaxLevel=0, TileSize=[512, 512])],
                 Groups=[dict(Name='Layer', Path='layer')],
                 Stories=[dict(Waypoints=[dict(Name=str(x), Pan=[x, x], Zoom=20, Group='Layer')
                                          for x in (.05, .95)])])
    tile = (ROOT/'images/c0/0_0_0.jpg').read_bytes().ljust(10_000_000, bytes(1))
    source = tmp/'source.zip'
    with ZipFile(source, 'w') as archive:
        archive.writestr('exhibit.json', json.dumps(story))
        for x in range(10):
            for y in range(10):
                archive.writestr(f'images/layer/0_{x}_{y}.jpg', tile)
    print('Source archive bytes', source.stat().st_size, flush=True)
    result = tmp/'result.zip'
    for path in (source, result):
        browser = pw.chromium.launch(executable_path=os.environ.get('CHROMIUM') or None)
        page = browser.new_page(offline=True)
        page.set_default_timeout(240000)
        errors = []
        page.on('pageerror', lambda error: errors.append(str(error)))
        page.goto((ROOT/'index.html').as_uri())
        page.click('#open')
        page.set_input_files('#archive', path)
        page.wait_for_selector('#importNow,#error:visible')
        assert not page.is_visible('#error'), page.inner_text('#error')
        page.click('#importNow')
        for i in range(2):
            if i:
                page.click('#next')
            for _ in range(200):
                if page.evaluate('!dirty && !waiting'):
                    break
                page.wait_for_timeout(50)
            assert not errors, errors
            assert page.evaluate('[index,waiting,missing,files.size]') == [i, 0, 0, 100]
            assert page.evaluate('ctx.getImageData(canvas.width/2,canvas.height/2,1,1).data[0]') > 0
        print('Opened both views offline in', path.name, flush=True)
        if path == source:
            page.click('#export')
            page.evaluate("()=>{const f=files.values().next().value;f.value=new Blob([f.value,'x'])}")
            page.click('#zip')
            assert '1 GB' in page.inner_text('#error')
            page.evaluate('()=>{const f=files.values().next().value;f.value=f.value.slice(0,-1)}')
            with page.expect_download() as download:
                page.click('#zip')
            download.value.save_as(result)
            print('Browser archive bytes', result.stat().st_size, flush=True)
            with ZipFile(result) as archive:
                assert archive.testzip() is None
                assert sum(f.file_size for f in archive.infolist() if f.filename.endswith('.jpg')) == 1_000_000_000
        browser.close()


if __name__ == '__main__':
    with TemporaryDirectory(dir=Path.cwd()) as tmp, sync_playwright() as pw:
        run(Path(tmp), pw)
