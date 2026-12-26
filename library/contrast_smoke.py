"""Analytic fixtures for the browser OME importer and the Library cohort workflow."""
import io
import json
import os
from pathlib import Path
import tempfile
from zipfile import ZipFile

import numpy as np
from PIL import Image
import tifffile
from playwright.sync_api import sync_playwright

from smoke import ROOT, serve
from rendering import header, verify_tiles


def fixture(path, low, high, reverse=False, flat=False, dtype='uint16'):
    # DAPI covers exactly the central quarter. An intense corner outside the
    # tissue must not influence the display range or disappear in the tiles.
    dna = np.zeros((256, 256), dtype=dtype)
    dna[64:192, 64:192] = 0 if flat else 200
    cd3 = np.zeros_like(dna)
    cd3[64:192, 64:128] = low
    cd3[64:192, 128:192] = high
    cd3[:32, :32] = np.iinfo(dtype).max
    order = [('DAPI', dna), ('CD3', cd3), ('CK', cd3.copy())]
    if reverse:
        order.reverse()
    tifffile.imwrite(path, np.stack([p for _, p in order]), ome=True, compression='deflate',
                     photometric='minisblack', tile=(128, 128),
                     metadata={'axes': 'CYX', 'Channel': {'Name': [n for n, _ in order]}})


def run(browser, work):
    src = work/'input'
    src.mkdir()
    a = src/'A.ome.tif'
    fixture(a, 100, 300)
    fixture(src/'B.ome.tif', 200, 900, reverse=True)
    fixture(src/'C.ome.tif', 10, 20, flat=True)
    fixture(src/'D.ome.tif', 1, 2, dtype='uint8')
    errors = []
    page = browser.new_page(viewport={'width':1280,'height':900})
    page.set_default_timeout(16000)
    page.on('pageerror', lambda e: errors.append(str(e)))

    def shot(name):
        if os.getenv('SNAPSHOT'):
            page.locator('dialog').screenshot(path=os.environ['SNAPSHOT']+name+'.png')

    def controls():
        return [float(page.input_value('#ce'+k)) for k in ['Min','Max','Gamma']]

    def preview():
        page.click('#previewContrast')
        page.wait_for_selector('#ceMarker')
        page.select_option('#ceMarker','CD3')
        return controls()

    app = serve(work/'catalog.sqlite')
    try:
        page.context.set_offline(True)
        page.goto((ROOT/'index.html').as_uri())
        page.click('#open')
        page.set_input_files('#tiff',a)
        assert preview()==[0,65535,1]
        page.select_option('#tissueReference','DAPI')
        assert page.locator('#ceMarker').count()==0
        page.locator('.plane input[type=checkbox]').first.uncheck()
        assert preview()==[100,300,1]
        assert '25.0%' in page.inner_text('#ceCoverage')
        page.click('#ceMask')
        assert page.get_attribute('#ceMask','aria-pressed')=='true'
        page.fill('#ceMin','350')
        page.click('#buildStory')
        assert 'Correct' in page.inner_text('#error')
        page.click('#ceReset')
        assert controls()==[100,300,1]
        page.fill('#ceMin','0')
        page.fill('#ceMax','400')
        page.fill('#ceGamma','2')
        page.select_option('#ceMarker','CK')
        assert controls()==[100,300,1]
        page.select_option('#ceMarker','CD3')
        assert controls()==[0,400,2]
        shot('single')
        page.click('#buildStory')
        page.wait_for_function('()=>ex.Title==="A"&&!dirty&&!waiting')
        channels=page.evaluate('ex.Channels')
        assert len(channels)==2 and channels[0]['DisplayGamma']==2
        assert channels[0]['DisplayWindow']==[0,400] and channels[1]['DisplayWindow']==[100,300]
        page.click('#export')
        with page.expect_download() as download:
            page.click('#zip')
        with ZipFile(download.value.path()) as z:
            tile=Image.open(io.BytesIO(z.read('images/c0/0_0_0.jpg'))).convert('L')
            assert abs(tile.getpixel((85,100))-127)<=2 and tile.getpixel((10,10))>=250
            assert json.loads(z.read('exhibit.json'))['MosaicContrast']['Tissue']['Included']==16384
        print('Offline tissue mask, clipping, gamma, validation, JPEG pixels and ZIP passed')
        page.context.set_offline(False)
        page.goto('http://'+app.host+app.prefix)
        page.click('#batchOME')
        page.set_input_files('#omeFolder',src)
        page.fill('#omeMarkers','CD3,CK')
        page.select_option('#omeBasis','tissue')
        page.select_option('#omeScope','shared')
        page.select_option('#omeResolution','2')
        page.click('#omePreview')
        page.wait_for_selector('#ceMarker')
        assert not app.catalog.state()['images']
        assert controls()==[100,900,1] and '2 images' in page.inner_text('#ceCoverage')
        assert 'bit depth' in page.inner_text('#omeReport') and 'No variation' in page.inner_text('#omeReport')
        page.select_option('#ceMarker','CK')
        page.fill('#ceMin','20')
        page.fill('#ceMax','920')
        page.fill('#ceGamma','1.4')
        shot('cohort')
        page.click('#save')
        page.wait_for_selector('#save:enabled')
        assert '2 created · 0 reused · 2 failed' in page.inner_text('#omeSummary'), page.inner_text('#omeReport')
        rows=app.catalog.state()['images']
        assert len(rows)==2
        for row in rows:
            story=Path(row['path'])
            _,end,doc=header(story)
            verify_tiles(story,end,doc)
            d=doc['exhibit']
            assert d['MosaicContrast']['Scope']=='pooled'
            assert d['MosaicContrast']['Tissue']['Included']==4096
            assert d['Channels'][0]['DisplayWindow']==[100,900]
            assert d['Channels'][0]['DisplayImages']==2 and d['Channels'][0]['DisplayMethod']=='pooled'
            assert d['Channels'][1]['DisplayWindow']==[20,920] and d['Channels'][1]['DisplayGamma']==1.4
        page.select_option('#omeResolution','1')
        assert not page.locator('#ceMarker').count()
        page.set_input_files('#omeFiles',[a,src/'B.ome.tif'])
        page.click('#save')
        page.wait_for_selector('#save:enabled')
        assert '2 created' in page.inner_text('#omeSummary')
        assert all(header(Path(r['path']))[2]['exhibit']['Channels'][0]['DisplayWindow']==[100,900]
                   for r in app.catalog.state()['images'])
        page.select_option('#omeScope','image')
        page.click('#omePreview')
        page.wait_for_selector('#ceMarker')
        assert controls()==[100,300,1]
        page.fill('#ceMax','600')
        page.click('#save')
        page.wait_for_selector('#save:enabled')
        assert '2 created' in page.inner_text('#omeSummary')
        assert page.locator('#omeReport').text_content().count('CD3 · 100–600')==2
        assert 'CK · 200–900' in page.locator('#omeReport').text_content()
        assert not errors,errors
        print('Cohort scan, reversed markers, exclusions, downsampling, shared overrides and direct generation passed')
    finally:
        if errors:
            print(errors)
        if errors and page.locator('dialog[open]').count():
            print(page.inner_text('dialog[open]')[-900:])
        page.close()
        app.shutdown()
        app.server_close()


if __name__=='__main__':
    with tempfile.TemporaryDirectory() as td, sync_playwright() as pw:
        b=pw.chromium.launch(executable_path=os.environ.get('CHROMIUM') or None)
        run(b,Path(td))
        b.close()
