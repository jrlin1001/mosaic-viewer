"""Run with Chromium, Playwright, tifffile and NumPy. No external data services."""
import json
import os
from pathlib import Path
import tempfile
from zipfile import ZipFile

from playwright.sync_api import sync_playwright
from smoke import ROOT, serve
from rendering import header, verify_tiles
from test_imports import make_tiff


def run(browser, work):
    app = serve(work/'catalog.sqlite')
    page = browser.new_page(viewport={'width':1440, 'height':900})
    page.set_default_timeout(12000)
    errors = []
    page.on('pageerror', lambda e: errors.append(str(e)))
    try:
        folder = work/'incoming'
        (folder/'nested').mkdir(parents=True)
        first = folder/'one.ome.tiff'
        make_tiff(first, bigtiff=True)
        make_tiff(folder/'nested'/'two.OME.TIF', dtype='uint8')
        (folder/'broken.ome.tif').write_bytes(b'bad')
        (folder/'ignored.txt').write_text('ignore')
        cat = app.catalog
        pj = cat.update('create',dict(kind='project',name='Kidney'))
        ds = cat.update('create',dict(kind='dataset',name='Orion',parent=pj))
        page.goto('http://'+app.host+app.prefix)
        page.click('#batchOME')
        page.select_option('select[name=dataset]',ds)
        page.set_input_files('#omeFolder',folder)
        page.select_option('#omePanel','2')
        page.select_option('#omeResolution','2')
        def build():
            page.click('#save')
            page.wait_for_selector('#save:enabled')
            result = page.inner_text('#omeSummary')
            print(result, page.inner_text('#omeReport'))
            return result
        assert build().startswith('2 created · 0 reused · 1 failed')
        assert build().startswith('0 created · 2 reused · 1 failed')
        rows = cat.state()['images']
        assert len(rows)==2 and all(p['datasets']==[ds] for p in rows)
        for row in rows:
            story=Path(row['path'])
            _,end,doc=header(story)
            verify_tiles(story,end,doc)
            ex=doc['exhibit']
            assert ex['MosaicDownsample']==2 and ex['PixelsPerMicron']==1
            assert ex['Images'][0]['Width']==353 and ex['Images'][0]['Height']==271
            assert len(ex['Stories'][0]['Waypoints'])==2
        page.set_input_files('#omeFiles',first)
        page.select_option('#omeFormat','zip')
        page.select_option('#omeResolution','0')
        page.fill('#omeMarkers','CD45, DNA')
        assert build().startswith('1 created')
        with ZipFile(next(p['path'] for p in cat.state()['images'] if p['kind']=='ZIP')) as z:
            ex=json.loads(z.read('exhibit.json'))
            assert ex['Groups'][0]['Channels']==['CD45','DNA']
            assert ex['Images'][0]['Width']==705 and ex['PixelsPerMicron']==2
        page.fill('#omeMarkers','Missing')
        assert '1 failed' in build() and 'Missing marker' in page.inner_text('#omeReport')
        # Force automatic reduction, with odd edges crossing read windows.
        import numpy as np
        import tifffile
        large=work/'large.ome.tif'
        tifffile.imwrite(large, np.zeros((4001,8011),dtype='uint8'), ome=True,
                         compression='deflate',rowsperstrip=64,photometric='minisblack')
        page.set_input_files('#omeFiles',large)
        page.fill('#omeMarkers','')
        assert '1 failed' in build() and 'Full resolution exceeds' in page.inner_text('#omeReport')
        page.select_option('#omeResolution','1')
        page.select_option('#omeFormat','html')
        page.click('#save')
        page.click('#omeStop')
        page.wait_for_selector('#save:enabled')
        assert 'Batch stopped' in page.inner_text('#omeStatus')
        assert '1 created' in build()
        path=Path(next(p['path'] for p in cat.state()['images'] if p['title']=='large'))
        assert header(path)[2]['exhibit']['Images'][0]['Width']==4006
        page.click('#back')
        page.context.set_offline(True)
        page.goto(story.as_uri())
        page.wait_for_function('()=>!!im&&!dirty&&!missing&&!waiting')
        page.click('#next')
        assert page.inner_text('#storyTitle')=='Panel 2'
        page.goto((ROOT/'tutorial/XT344.html').as_uri())
        page.wait_for_function('()=>!!im&&!dirty&&!missing&&!waiting')
        page.keyboard.press('m')
        page.wait_for_selector('#mapField')
        page.wait_for_function("()=>!dirty&&$('mapCaption').textContent==='Overview'")
        assert page.evaluate('()=>mapImage.getContext("2d").getImageData(0,0,mapImage.width,mapImage.height).data.some((v,i)=>i%4!==3&&v>50)')
        page.evaluate('zoom(6)')
        page.locator('#mapField').click(position={'x':54,'y':79})
        assert page.evaluate('()=>Math.abs(cx/width-54/mapField.clientWidth)<.02')
        page.keyboard.press('ArrowRight')
        assert page.evaluate('()=>Math.abs(cx/width-54/mapField.clientWidth-.05)<.02')
        page.click('#mapClose')
        page.click('#annotationLayers')
        page.fill('#layerName','Day 167')
        page.fill('#layerAuthor','Reviewer')
        page.click('#createLayer')
        page.click('#layerDone')
        box=page.locator('#view').bounding_box()
        x,y=box['x']+box['width']/2,box['y']+box['height']/2
        for tool in ['box','arrow']:
            page.click('#'+tool)
            page.mouse.move(x,y)
            page.mouse.down()
            page.mouse.move(x+81,y+47,steps=8)
            page.mouse.up()
        page.click('#annotationLayers')
        page.uncheck('input[data-filter=layer][value="Day 167"]')
        assert page.evaluate("()=>marks.filter(m=>m.layer==='Day 167'&&!visibleMark(m)).length===2")
        page.check('input[data-filter=layer][value="Day 167"]')
        page.uncheck('input[data-filter=author][value="Reviewer"]')
        assert page.evaluate("()=>marks.filter(m=>m.author==='Reviewer'&&!visibleMark(m)).length===2")
        page.click('#clearFilters')
        page.click('#layerDone')
        assert page.evaluate("()=>marks.every(visibleMark)")
        for fmt in ['csv','geojson','qupath']:
            with page.expect_download() as download:
                page.evaluate("f=>exportAreas(f,false,sourceFrame())",fmt)
            text=download.value.path().read_text()
            assert page.evaluate("""([s,csv])=>readAreas(s,csv,sourceFrame()).added.some(
                m=>m.layer==='Day 167'&&m.author==='Reviewer')""",[text,fmt=='csv'])
        page.click('#roiManager')
        page.click('#saveRegions')
        page.click('#save')
        page.click('#export')
        page.check('#openHere')
        with page.expect_download() as download:
            page.click('#html')
        download.value.save_as(work/'saved.html')
        page.goto((work/'saved.html').as_uri())
        page.wait_for_function('()=>!!im&&!dirty&&!missing&&!waiting')
        assert page.evaluate("""()=>marks.filter(m=>m.layer==='Day 167'&&m.author==='Reviewer').length===2""")
        assert not errors,errors
        print('Passed offline HTML, XT344 navigator and annotation filtering')
    finally:
        print('Browser errors',errors)
        page.close()
        app.shutdown()
        app.server_close()


if __name__=='__main__':
    with tempfile.TemporaryDirectory() as td, sync_playwright() as pw:
        b=pw.chromium.launch(executable_path=os.environ.get('CHROMIUM') or None)
        run(b,Path(td))
        b.close()
