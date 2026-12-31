from pathlib import Path
from zipfile import ZipFile
from hashlib import sha256
from playwright.sync_api import sync_playwright
site='https://jrlin1001.github.io/mosaic-viewer/api/'
with sync_playwright() as pw:
    browser=pw.chromium.launch(channel='chrome')
    t=browser.new_page(viewport={'width':1350,'height':1100})
    errors=[]
    t.on('pageerror',lambda e:errors.append(str(e)))
    t.goto(site+'#matlab',wait_until='domcontentloaded')
    for lang,ext in [('matlab','mlx'),('python','ipynb')]:
        t.locator('#'+lang).click()
        link=t.locator(f'.lesson a[href$=".{ext}"]:visible')
        link.wait_for()
        assert t.locator('.lesson a[download]:visible').count()==2
        assert t.locator('pre:visible').count()==3
        assert lang in t.locator('video:visible').get_attribute('src')
        with t.expect_download() as dl: link.click()
        target='XT344_Viewer.'+ext
        assert dl.value.suggested_filename==target
        dl.value.save_as('received-'+target)
        for width in [360,1280]:
            t.set_viewport_size(dict(width=width,height=820))
            assert t.evaluate('document.documentElement.scrollWidth<=innerWidth')
        print('PASS lesson download and mobile layout',lang)
    with t.expect_download() as dl: t.locator('.lesson a[href$=".zip"][download]').click()
    dl.value.save_as('labs.zip')
    assert not errors,errors
    browser.close()
assert sha256(Path('labs.zip').read_bytes()).hexdigest()=='16c637a372c33cb739618e743b16aa805e0b7d440e613bbfa6eee2ce017f4185'
with ZipFile('labs.zip') as z:
    assert z.testzip() is None
    for ext in ['mlx','ipynb']:
        assert z.read('Mosaic-XT344-API/XT344_Viewer.'+ext)==Path('received-XT344_Viewer.'+ext).read_bytes()
    z.extractall()
print('PASS verified public ZIP and both individual downloads')
