"""End-to-end save and offline upgrade check. Chromium supplies the real writable stream."""
import json
import os
from pathlib import Path
import tempfile
from playwright.sync_api import sync_playwright

from smoke import ROOT, serve
from rendering import header, verify_tiles


def run(browser, work):
    sample = ROOT/'tutorial/XT344.html'
    a,b,doc = header(sample)
    original = sample.read_bytes()
    doc.pop('mosaicSave')
    old = work/'Legacy.html'
    fixture = original[:a]+json.dumps(doc).encode()+original[b:]
    old.write_bytes(fixture)
    app = serve(work/'catalog.sqlite')
    page = browser.new_page(viewport={'width':1500,'height':900})
    page.set_default_timeout(22000)
    errors = []
    page.on('pageerror',lambda e:errors.append(str(e)))
    def ready():
        page.wait_for_function('()=>!!im&&!dirty&&!missing&&!waiting')
    def save():
        if page.evaluate('!!personal'):
            page.keyboard.press('Control+Shift+s')
            page.fill('#profileName','Reviewer')
            page.click('#allParts')
            page.click('#commitParts')
        else:
            page.keyboard.press('Control+s')
            page.click('#writeSettings')
        page.wait_for_function("()=>!$('dlg').open||$('error').textContent.length")
        assert not page.locator('#dlg').is_visible(),page.locator('#dlg').inner_text()
    try:
        cat=app.catalog
        key=cat.update('add',dict(paths=[str(old)],dataset=None))[0]
        page.goto('http://'+app.host+app.prefix+'view/'+key+'/')
        ready()
        page.locator('#layers input[type=range]').first.fill('139')
        save()
        start,end,d=header(old)
        assert old.read_bytes()[end:verify_tiles(old,end,d)]==original[b:verify_tiles(sample,b,doc)]
        assert next(work.rglob('*.bak')).read_bytes()==fixture
        prior=old.read_bytes()
        inode=old.stat().st_ino
        page.locator('#layers input[type=range]').first.fill('157')
        save()
        now=old.read_bytes()
        assert len(prior)==len(now) and old.stat().st_ino==inode
        assert prior[:start]==now[:start] and prior[start+1048576:]==now[start+1048576:]
        assert prior!=now
        print('XT344 in place',len(now),'bytes. Settings backup',next(work.rglob('*.settings')).stat().st_size)
        page.click('#export')
        with page.expect_download() as dl:
            page.click('#html')
        clone=work/'copy.html'
        dl.value.save_as(clone)
        assert header(clone)[2]['mosaicSave']['id']!=d['mosaicSave']['id']
        assert b'copyRendering' not in clone.read_bytes()
        page.context.set_offline(True)
        page.goto(old.as_uri())
        ready()
        assert page.locator('#layers input[type=range]').first.input_value()=='157'
        # Standalone upgrade must leave the legacy original alone.
        source=work/'source.html'
        source.write_bytes(fixture)
        page.click('#open')
        with page.expect_file_chooser() as picker:
            page.click('#upgradeHTML')
        with page.expect_download() as dl:
            picker.value.set_files(str(source))
        upgraded=work/'upgraded.html'
        dl.value.save_as(upgraded)
        assert source.read_bytes()==fixture
        _,offset,info=header(upgraded)
        assert upgraded.read_bytes()[offset:verify_tiles(upgraded,offset,info)]==original[b:verify_tiles(sample,b,doc)]
        page.goto(upgraded.as_uri())
        ready()
        # file: pages have no origin-private filesystem. Host a test copy on
        # loopback and substitute an OPFS handle for the OS picker.
        page.context.set_offline(False)
        fixture_url='http://'+app.host+app.prefix+'writable'
        page.route(fixture_url,lambda r:r.fulfill(content_type='text/html',body=upgraded.read_bytes().replace(
            b"writableStory&&location.protocol==='file:'",b"writableStory")))
        page.goto(fixture_url)
        ready()
        with page.expect_file_chooser() as picker:
            page.evaluate("""()=>{window.inp=document.createElement('input');inp.type='file';inp.click()}""")
        picker.value.set_files(str(upgraded))
        page.evaluate("""async()=>{
          const dir=await navigator.storage.getDirectory();
          window.handle=await dir.getFileHandle('X.html',{create:true});
          const stream=await handle.createWritable();
          await stream.write(inp.files[0]);await stream.close();
          window.showOpenFilePicker=async()=>[handle];
        }""")
        page.locator('#layers input[type=range]').first.fill('174')
        save()
        assert page.evaluate("""async()=>{
          const f=await handle.getFile(),h=await readEmbedded(f);
          const orig=inp.files[0],off=h.start+h.data.mosaicSave.room;
          return f.size===orig.size&&h.data.exhibit.Stories[0].Waypoints[h.data.exhibit.MosaicStart].MosaicLayers.some(x=>x.gain===174)
            &&await f.slice(off).text()===await orig.slice(off).text()
        }""")
        page.click('#publishProfile')
        page.click('#allParts')
        page.evaluate('''async()=>{
          const f=await handle.getFile(),h=await readEmbedded(f);
          const next={...h.data.mosaicSave,revision:revisionID()};
          const stream=await handle.createWritable({keepExistingData:true});
          await stream.write({type:'write',position:h.start,data:settingsBytes(h.data.exhibit,next)});
          await stream.close()
        }''')
        page.click('#commitParts')
        page.wait_for_function("()=>$('commitParts')?.textContent==='Overwrite selected'")
        assert not errors,errors
        print('Offline reopen, Save as, standalone upgrade, Chromium file write and stale revision refusal passed')
    finally:
        page.close()
        app.shutdown()
        app.server_close()


if __name__=='__main__':
    with tempfile.TemporaryDirectory() as td, sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=os.environ.get('CHROMIUM'))
        run(browser,Path(td))
        browser.close()
