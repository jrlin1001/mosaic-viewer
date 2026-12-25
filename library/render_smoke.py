"""Exercise a live mix, two XT344 copies, offline viewing and restoration in Chromium."""
import os
from pathlib import Path
import shutil
import tempfile

from playwright.sync_api import sync_playwright

from smoke import ROOT, serve
from rendering import header


def run(browser,work):
    original = ROOT/'tutorial/XT344.html'
    app = serve(work/'catalog.sqlite')
    page = browser.new_page(viewport={'width':1440,'height':900})
    page.set_default_timeout(13000)
    errors = []
    def watch(p):
        p.on('pageerror',lambda e:errors.append(str(e)))
    watch(page)
    def shot(name):
        if os.environ.get('SNAPSHOT'):
            page.screenshot(path=os.environ['SNAPSHOT']+name+'.png')
    def card(name):
        return page.locator('.card').filter(has_text=name)
    def ready(tab):
        tab.wait_for_function('()=>!!im&&!dirty&&!missing&&!waiting')
    try:
        files=[work/(n+'.html') for n in ['XT344 reference','Kidney A','Kidney B']]
        for file in files:
            shutil.copyfile(original,file)
        cat=app.catalog
        pj=cat.update('create',dict(kind='project',name='Kidney'))
        ds=cat.update('create',dict(kind='dataset',name='Orion',parent=pj))
        cat.update('add',dict(paths=[str(p) for p in files],dataset=ds))
        page.goto('http://'+app.host+app.prefix)
        card('XT344').click(button='right')
        page.locator('#menu').get_by_text('Copy rendering settings').click()
        page.wait_for_function("()=>$('notice').textContent.includes('Copied settings')")
        with page.expect_popup() as pop:
            card('XT344').dblclick()
        tab=pop.value
        watch(tab)
        ready(tab)
        tab.locator('#layers input[type=range]').first.fill('145')
        tab.locator('#layers button').nth(1).click()
        tab.click('#copyRendering')
        tab.wait_for_function("()=>$('notice').textContent.includes('Settings copied')")
        tab.close()
        card('Kidney A').click()
        card('Kidney B').click(modifiers=['Control'])
        page.locator('#selection').get_by_text('Apply rendering…').click()
        page.check('#render-waypoints')
        assert page.is_checked('#render-mix')
        shot('options')
        page.click('#save')
        page.locator('.renderBadge.Ready').first.wait_for()
        assert page.locator('.renderBadge.Ready').count()==2
        page.check('#renderConfirm')
        shot('review')
        page.click('#save')
        page.get_by_role('heading',name='Batch report').wait_for()
        assert '2 saved' in page.locator('dialog').inner_text(),page.locator('dialog').inner_text()
        page.click('#save')
        page.wait_for_function("()=>!buildingPreviews",timeout=30000)
        assert all(i['preview'] for i in cat.state()['images'] if i['title'].startswith('Kidney'))
        assert files[0].read_bytes()==original.read_bytes()
        for file in files[1:]:
            assert header(file)[2]['exhibit']['Groups'][4]['MosaicGains'][0]==145
            story=browser.new_page(offline=True)
            watch(story)
            story.goto(file.as_uri())
            ready(story)
            assert story.evaluate("layers[channels.findIndex(c=>c.name==='CD45')].gain===145 && !layers[channels.findIndex(c=>c.name==='Podocin')].on")
            assert not story.locator('#copyRendering').count()
            story.close()
        page.click('#renderTools')
        page.get_by_text('Restore a rendering backup…').click()
        page.check('#restoreConfirm')
        page.click('#save')
        page.wait_for_selector('dialog',state='hidden')
        assert sum(header(f)[2]['exhibit']==header(original)[2]['exhibit'] for f in files[1:])==1
        page.set_viewport_size({'width':390,'height':844})
        page.click('#renderTools')
        page.get_by_text('Last batch report').click()
        shot('mobile')
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
        assert not errors,errors
        print('Copy settings, live mix, batch preview, two offline XT344 renders and restore passed')
    finally:
        page.close()
        app.shutdown()
        app.server_close()


if __name__=='__main__':
    with tempfile.TemporaryDirectory() as td, sync_playwright() as pw:
        b=pw.chromium.launch(executable_path=os.environ.get('CHROMIUM') or None)
        run(b,Path(td))
        b.close()
