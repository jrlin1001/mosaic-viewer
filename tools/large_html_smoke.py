"""Optional 500 MB HTML boundary test. Allow several GB of free RAM and disk."""
import os
from pathlib import Path
from tempfile import TemporaryDirectory

from playwright.sync_api import sync_playwright
from mosaic import package

ROOT = Path(__file__).resolve().parents[1]


def run(tmp, pw):
    folder = tmp / 'images' / 'layer'
    folder.mkdir(parents=True)
    # Valid JPEG with trailing padding. Cross a block boundary in every tile.
    tile = (ROOT / 'images/c0/0_0_0.jpg').read_bytes().ljust(5_000_000, b'\0')
    for x in range(10):
        for y in range(10):
            (folder / f'0_{x}_{y}.jpg').write_bytes(tile)
    story = dict(Title='Large test', Images=[dict(Path='images', Width=5120, Height=5120,
                                                 MaxLevel=0, TileSize=[512, 512])],
                 Groups=[dict(Name='Layer', Path='layer')],
                 Stories=[dict(Waypoints=[dict(Name=str(x), Pan=[x, x], Zoom=20, Group='Layer')
                                          for x in (.05, .95)])])
    source = tmp / 'python.html'
    package(story, tmp, source)
    print('Python built', source.stat().st_size, 'bytes', flush=True)
    output = tmp / 'browser.html'
    for path in (source, output):
        browser = pw.chromium.launch(executable_path=os.environ.get('CHROMIUM') or None)
        page = browser.new_page(offline=True)
        page.set_default_timeout(180000)
        errors = []
        page.on('pageerror', lambda e: errors.append(str(e)))
        page.goto(path.as_uri())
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
            page.evaluate('files.values().next().value.value.size++')
            page.click('#html')
            assert '500 MB' in page.inner_text('#error')
            page.evaluate('files.values().next().value.value.size--')
            with page.expect_download() as download:
                page.click('#html')
            download.value.save_as(output)
            print('Browser built', output.stat().st_size, 'bytes', flush=True)
        browser.close()


if __name__ == '__main__':
    with TemporaryDirectory(dir=Path.cwd()) as tmp, sync_playwright() as pw:
        run(Path(tmp), pw)
