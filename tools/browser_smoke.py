"""Offline integration test. Requires Playwright, Chromium and the TIFF dependencies."""
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZIP_DEFLATED
from playwright.sync_api import sync_playwright
from test_imports import fixture, make_tiff

ROOT=Path(__file__).resolve().parents[1]


def run(tmp,pw):
    browser=pw.chromium.launch(executable_path=os.environ.get('CHROMIUM') or None)
    page=browser.new_page(offline=True,viewport={'width':1280,'height':860})
    failures=[]
    page.on('pageerror',lambda error:failures.append(str(error)))
    page.on('request',lambda req:failures.append(req.url) if req.url.startswith('http') else None)
    page.set_default_timeout(8000)
    def ready():
        for _ in range(160):
            if failures:raise AssertionError(failures)
            if page.evaluate("!!im && !dirty && !waiting && !document.getElementById('dlg').open"):
                assert not page.evaluate('missing'),page.inner_text('#loading')
                return
            page.wait_for_timeout(75)
        raise AssertionError(page.inner_text('#dlg'))
    def open_view(file):
        page.goto(file.as_uri())
        ready()
    def download(kind,name):
        page.click('#export')
        with page.expect_download() as dl:
            page.click('#'+kind)
        dl.value.save_as(tmp/name)
    def active(selector):
        try:page.wait_for_selector(selector)
        except Exception as err: raise AssertionError(page.inner_text('#dlg')) from err
    def upload(selector,path):
        page.set_input_files(selector,str(path))
    project=tmp/'paired.story.json'
    project.write_text(json.dumps(fixture()))
    for mode,big,dtype in [('deflate',True,'uint16'),('lzw',False,'uint8'),(None,False,'uint16')]:
        tif=tmp/'data.ome.tiff'
        make_tiff(tif,compression=mode,bigtiff=big,dtype=dtype)
        open_view(ROOT/'index.html')
        page.click('#open')
        upload('#tiff',tif)
        active('#buildStory')
        assert page.input_value('#spacing')=='0.5'
        page.locator('.plane input[type=checkbox]').nth(1).uncheck()
        page.fill('#storyName','Converted markers')
        page.fill('#initialRotation','-22.5')
        page.check('#initialFlipH')
        page.click('#limits summary')
        for i,v in enumerate([50,10,611,523]):page.fill('#value'+str(i),str(v))
        page.click('#buildStory')
        ready()
        assert page.evaluate('channels.map(c=>c.name)')==['DNA','CD45']
        assert page.evaluate('[width,height,maxLevel,ex.PixelsPerMicron]')==[611,523,1,2]
        assert page.evaluate('files.size')==10
        assert page.evaluate('ex.Rotation===-22.5 && viewDegrees===-22.5 && flipH && !flipV')
        assert page.evaluate("ctx.getImageData(canvas.width/2,canvas.height/2,1,1).data[0]")>0
        print('TIFF passed',mode,big,dtype,flush=True)
    page.click('#add');page.fill('#name','ROI review');page.click('#save');ready()
    download('html','field.html')
    open_view(tmp/'field.html')
    page.click('#next');ready()
    assert page.inner_text('#storyTitle')=='ROI review'
    assert page.evaluate('viewDegrees===-22.5')
    page.click('#open');page.click('#pickAuthor')
    upload('#authorJSON',project);upload('#authorTIFF',tif)
    page.click('#pair');active('#buildStory');page.click('#buildStory');ready()
    assert page.evaluate('ex.Channels.map(c=>c.Name)')==['DNA','CD45','DNA (2)']
    assert page.evaluate('ex.Channels[1].DisplayWindow')==[.01*65535,.5*65535]
    page.click('#next');ready()
    assert page.evaluate('[marks.length,groups[group].name]')==[2,'Detail']
    download('zip','converted.zip')
    with ZipFile(tmp/'converted.zip') as z:
        assert not z.testzip()
        assert b'private-local-path' not in z.read('index.html')
        z.extractall(tmp/'extracted')
    open_view(tmp/'extracted/index.html')
    page.click('#open');upload('#archive',tmp/'converted.zip');active('#importNow')
    page.click('#importNow');ready()
    page.click('#next');ready()
    assert page.evaluate('[marks.length,ex.Rotation]')==[2,79]
    print('Author and Mosaic ZIP round trip passed',flush=True)
    with ZipFile(tmp/'published.zip','w',compression=ZIP_DEFLATED) as z:
        z.write(ROOT/'exhibit.json','outer/story/exhibit.json')
        for f in (ROOT/'images').rglob('*.jpg'):z.write(f,'outer/story/'+f.relative_to(ROOT).as_posix())
    for selector,src in [('#archive',tmp/'published.zip'),('#folder',tmp/'extracted')]:
        page.click('#open');upload(selector,src);active('#importNow')
        page.click('#importNow');ready()
        assert page.evaluate('steps.length')==(5 if selector=='#archive' else 2)
    print('Compressed nested ZIP and extracted folder passed',flush=True)
    assert not failures,failures
    browser.close()


if __name__=='__main__':
    with TemporaryDirectory() as tmp, sync_playwright() as pw:
        run(Path(tmp),pw)
