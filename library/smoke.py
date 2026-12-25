"""Optional Playwright check with real files and a temporary catalog."""
import os
import sqlite3
import tempfile
from pathlib import Path
from threading import Thread
from zipfile import ZipFile

from playwright.sync_api import sync_playwright

from server import ROOT, make_server


def serve(db):
    server = make_server(db)
    Thread(target=server.serve_forever, daemon=True).start()
    return server


def run(browser, work):
    db = work/'test.sqlite'
    s = serve(db)
    url = 'http://'+s.host+s.prefix
    p = browser.new_page(viewport={'width': 1440, 'height': 930})
    p.set_default_timeout(9000)
    errors = []
    def watch(q):
        q.on('pageerror', lambda e: errors.append(str(e)))
        q.on('request', lambda r: errors.append(r.url) if not r.url.startswith(('http://127.0.0.1:', 'data:', 'blob:', 'file:')) else None)
    watch(p)
    def click(name):
        p.get_by_role('button', name=name, exact=True).first.click()
    def save():
        p.click('#save')
        p.wait_for_selector('dialog', state='hidden')
        assert not errors, errors
    def shoot(n):
        if 'SNAPSHOT' in os.environ:
            p.screenshot(path=os.environ['SNAPSHOT']+n+'.png')
    def open_view():
        with p.expect_popup() as popup:
            click('Open in Mosaic')
        v = popup.value
        watch(v)
        v.set_default_timeout(18000)
        return v
    def ready(v):
        v.wait_for_function('()=>!!im&&!dirty&&!missing&&!waiting')
        assert v.evaluate("!shell.includes('catalogNote') && !shell.includes(location.pathname)")
    def add(path):
        p.click('#add')
        p.fill('#paths',str(path))
        save()

    p.goto(url)
    p.wait_for_selector('#start:not([hidden])')
    shoot('welcome')
    for label, value in [('project','Kidney xenografts'),('folder','NHP'),('dataset','HTG-D')]:
        if label=='project':
            p.click('#project')
        else:
            click(label.capitalize())
        p.fill('#name',value)
        save()
    p.click('#samples')
    save()
    assert p.locator('.card').count()==2
    shoot('full')
    p.locator('.card').filter(has_text='XT344').click()
    click('Edit details')
    p.fill('#tags','kidney, Orion')
    p.fill('#notes','Pilot <test> & QC')
    save()
    p.locator('#tree button').first.click()
    click('Dataset')
    p.fill('#name','QC review')
    save()
    p.locator('#shortcuts button').first.click()
    p.fill('#search','Orion')
    assert p.locator('.card').count()==1
    p.locator('.card').first.click()
    click('Link to dataset')
    save()
    p.fill('#search','')
    assert p.locator('.card').count()==2
    assert p.locator('#details .row').count()==2
    shoot('catalog')
    v=open_view()
    ready(v)
    assert v.evaluate('steps.length===8 && viewDegrees===-137')
    v.click('#compare')
    ready(v)
    v.click('#export')
    with v.expect_download() as result:
        v.click('#zip')
    archive=work/'test.zip'
    result.value.save_as(archive)
    with ZipFile(archive) as z:
        assert b'catalogNote' not in z.read('index.html')
    v.close()
    p.click('#refresh')
    p.get_by_text('Display preview').wait_for()
    p.click('#details .row button')
    save()
    assert p.locator('#details .row').count()==1
    print('Tree, sample links, search, previews, tags, notes, unlink and XT344 export passed')
    add(archive)
    v=open_view()
    v.click('#importNow')
    ready(v)
    v.close()
    old=archive.read_bytes()
    moved=archive.rename(work/'moved.zip')
    p.click('#refresh')
    p.get_by_text('Missing',exact=True).first.wait_for()
    click('Relink file')
    p.fill('#path',str(moved))
    save()
    assert moved.read_bytes()==old
    p.click('#refresh')
    p.get_by_text('Open in Mosaic',exact=True).wait_for()
    p.locator('.card').filter(has_text='CRC01').click()
    v=open_view()
    ready(v)
    assert v.evaluate("im.Width===1920 && channels.length===9")
    v.close()
    print('ZIP import, missing source, relinking and local exhibit passed')
    if os.getenv('TEST_TIFF'):
        import numpy as np
        import tifffile
        tiff=work/'synthetic.ome.tiff'
        pixels=np.arange(3*128*256,dtype=np.uint16).reshape(3,128,256)
        tifffile.imwrite(tiff,pixels,ome=True,metadata={'axes':'CYX'},photometric='minisblack')
        add(tiff)
        v=open_view()
        v.click('#buildStory')
        ready(v)
        assert v.evaluate("channels.length===3 && im.Width===256")
        v.wait_for_timeout(700)
        v.close()
        print('OME-TIFF creation passed')
    with p.expect_download() as dl:
        p.locator('a[href=backup]').click()
    dl.value.save_as(work/'copy.sqlite')
    with sqlite3.connect(work/'copy.sqlite') as conn:
        assert conn.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
        assert conn.execute('SELECT count(*) FROM membership').fetchone()[0]==2
    s.shutdown()
    s.server_close()
    s = serve(db)
    p.goto('http://'+s.host+s.prefix)
    p.fill('#search','Pilot <test>')
    p.wait_for_selector('.card')
    p.locator('.card').first.click()
    assert 'Pilot <test> & QC' in p.locator('#details').inner_text(), p.locator('#details').inner_text()
    assert not errors,errors
    print('Backup, restart and persistent metadata passed')
    s.shutdown()
    s.server_close()


if __name__=='__main__':
    with tempfile.TemporaryDirectory() as td, sync_playwright() as pw:
        b=pw.chromium.launch(executable_path=os.getenv('CHROMIUM') or None)
        run(b,Path(td))
        b.close()
