"""Optional Playwright check with real files and a temporary catalog."""
import os
import shutil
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


def check_organization(browser, work):
    server = serve(work/'organize.sqlite')
    cat = server.catalog
    def create(kind, name, parent=None):
        return cat.update('create', dict(kind=kind, name=name, parent=parent))
    project = create('project', 'Transplant')
    folder = create('folder', 'NHP', project)
    source = create('dataset', 'Baseline', folder)
    dest = create('dataset', 'Review', project)
    other = create('project', 'Archive')
    page = browser.new_page(viewport={'width': 1400, 'height': 860})
    page.set_default_timeout(5000)
    errors = []
    page.on('pageerror', lambda e: errors.append(str(e)))
    def tree(key):
        return page.locator('[data-node="'+key+'"]')
    def save():
        page.click('#save')
        page.wait_for_selector('dialog', state='hidden')
        assert not errors, errors
    def check_counts(a, b):
        for key, value in [(source,a),(dest,b)]:
            tree(key).locator('.count').get_by_text(str(value),exact=True).wait_for()
    def parent(key):
        return next(n['parent'] for n in cat.state()['nodes'] if n['id']==key)
    def shot(name):
        if 'SNAPSHOT' in os.environ:
            page.screenshot(path=os.environ['SNAPSHOT']+name+'.png')
    try:
        page.goto('http://'+server.host+server.prefix)
        tree(source).click()
        page.click('#samples')
        save()
        extra = work/'Test.ome.tiff'
        extra.write_bytes(b'fixture')
        cat.update('add',dict(paths=[str(extra)],dataset=source))
        page.click('#refresh')
        check_counts(3,0)
        cards = page.locator('.card')
        cards.first.click()
        cards.last.click(modifiers=['Control'])
        assert page.locator('.chosen').count()==2
        cards.nth(1).locator('.check').click()
        assert page.locator('.chosen').count()==3
        page.keyboard.press('Escape')
        page.click('#list')
        cards.first.click()
        cards.last.click(modifiers=['Shift'])
        assert page.locator('.chosen').count()==3
        shot('selection')
        cards.first.drag_to(tree(dest))
        page.wait_for_selector('dialog[open]')
        assert page.input_value('[name=source]')==source
        assert page.input_value('[name=dataset]')==dest
        shot('move')
        save()
        check_counts(0,3)
        page.keyboard.press('Control+z')
        check_counts(3,0)
        page.click('#grid')
        page.keyboard.press('Control+a')
        cards.last.click(button='right')
        page.locator('#menu').get_by_text('Copy links to…').click()
        page.select_option('[name=dataset]',dest)
        save()
        check_counts(3,3)
        assert tree(project).locator('.count').inner_text()=='3'
        page.locator('#selection .remove').click()
        save()
        check_counts(0,3)
        page.click('#notice button')
        check_counts(3,3)
        page.click('#undo')
        check_counts(3,0)
        tree(source).drag_to(tree(other))
        save()
        assert parent(source)==other
        page.click('#undo')
        page.wait_for_selector('#undo:disabled')
        assert parent(source)==folder
        tree(folder).click(button='right')
        page.locator('#menu').get_by_text('Move to…').click()
        page.select_option('[name=destination]',other)
        save()
        assert parent(folder)==other and parent(source)==folder
        assert page.locator('#crumbs').inner_text().startswith('Archive')
        page.click('#undo')
        page.wait_for_selector('#undo:disabled')
        assert parent(folder)==project
        page.fill('#search','XT344')
        page.click('#selectAll')
        assert len(page.query_selector_all('.chosen'))==1
        page.locator('#selection button').first.click()
        save()
        check_counts(2,1)
        page.click('#undo')
        check_counts(3,0)
        page.set_viewport_size({'width': 390, 'height': 844})
        cards.first.locator('.more').click()
        shot('mobile')
        page.keyboard.press('Escape')
        page.locator('#selection').get_by_text('Details').click()
        page.wait_for_selector('aside.expanded')
        page.click('#hide')
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        assert not errors, errors
        assert extra.read_bytes()==b'fixture'
        print('Multi-select, menus, image and dataset drops, folder moves, undo, filtering and narrow layout passed')
    finally:
        page.close()
        server.shutdown()
        server.server_close()


def check_folder_import(browser, work):
    server = serve(work/'folder.sqlite')
    page = browser.new_page(viewport={'width': 1440, 'height': 940})
    page.set_default_timeout(10000)
    errors = []
    page.on('pageerror', lambda e: errors.append(str(e)))
    def shot(name):
        if 'SNAPSHOT' in os.environ:
            page.screenshot(path=os.environ['SNAPSHOT']+name+'.png')
    def scan():
        page.click('#folderImport')
        page.fill('#folderPath', str(root))
        page.select_option('#inputs [name=parent]', '')
        page.click('#save')
        page.get_by_text('Review folder', exact=True).wait_for()
    try:
        root = work/'Xenografts'
        folder = root/'NHP'/'Kidney'
        folder.mkdir(parents=True)
        original = (ROOT/'tutorial/XT344.html').read_bytes()
        (folder/'XT344.HTML').write_bytes(original)
        (folder/'XT344-copy.html').write_bytes(original)
        (root/'notes.html').write_text('<script>throw new Error("Never run")</script>')
        (root/'notes.txt').write_text('Ignore me')
        page.goto('http://'+server.host+server.prefix)
        scan()
        assert page.locator('.stats strong').all_text_contents()==['1','1','1']
        assert not server.catalog.state()['nodes']
        assert 'Xenografts / NHP / Kidney' in page.locator('#folderReport').inner_text()
        shot('folder-preview')
        page.click('#back')
        page.click('#save')
        page.get_by_text('Review folder', exact=True).wait_for()
        page.click('#save')
        page.get_by_text('Import complete',exact=True).wait_for()
        with page.expect_download() as download:
            page.get_by_text('Download report',exact=True).click()
        report = download.value.path().read_text(encoding='utf8')
        assert 'XT344' in report and 'notes.html' in report and 'Identical to' in report
        shot('folder-complete')
        page.click('#save')
        assert page.locator('#heading').inner_text()=='Xenografts'
        assert page.locator('.card').count()==1
        with page.expect_popup() as popup:
            page.locator('.card').first.dblclick()
        popup.value.wait_for_function('()=>!!im&&!dirty&&!missing&&!waiting')
        assert popup.value.evaluate('steps.length===8')
        popup.value.close()
        page.set_viewport_size({'width':390,'height':844})
        scan()
        assert page.locator('.stats strong').all_text_contents()==['0','2','1']
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        shot('folder-mobile')
        page.click('#save')
        assert len(server.catalog.state()['images'])==1
        assert not errors,errors
        print('Folder preview, duplicate skipping, error report, XT344 opening and reimport passed')
    finally:
        page.close()
        server.shutdown()
        server.server_close()


def check_live(browser, work):
    from unittest.mock import patch
    import live
    root = work/'Shared Stories'
    root.mkdir()
    author = make_server(work/'publisher'/'catalog.sqlite')
    follower = make_server(work/'subscriber'/'catalog.sqlite',collaborator=True)
    pages = []
    started = []
    errors = []

    def page_for(server):
        started.append(server)
        Thread(target=server.serve_forever,daemon=True).start()
        page = browser.new_page(viewport={'width':1366,'height':880})
        page.set_default_timeout(15000)
        page.on('pageerror',lambda err: errors.append(str(err)))
        page.goto('http://'+server.host+server.prefix)
        pages.append(page)
        return page

    def connect(page, publish):
        page.click('#liveLibrary')
        page.fill('#dropboxPath',str(root))
        if publish:
            page.check('#allowPublish')
        else:
            assert not page.is_visible('#allowPublish')
        page.click('#save')
        page.get_by_role('heading',name='Shared library',exact=True).wait_for()

    def shot(page,label):
        if 'SNAPSHOT' in os.environ:
            page.screenshot(path=os.environ['SNAPSHOT']+label+'.png')

    with patch.object(live,'INTERVAL',1):
        try:
            cat=author.catalog
            pj=cat.update('create',dict(kind='project',name='Kidney'))
            folder=cat.update('create',dict(kind='folder',name='Orion',parent=pj))
            ds=cat.update('create',dict(kind='dataset',name='HTG-D',parent=folder))
            user=page_for(author)
            user.click('#samples')
            user.select_option('#inputs select',ds)
            user.click('#save')
            user.wait_for_selector('dialog',state='hidden')
            connect(user,True)
            user.check('#shareAll')
            user.check('#liveTags')
            user.check('#liveConsent')
            shot(user,'live-setup')
            user.click('#save')
            user.wait_for_selector('#liveBar')
            assert user.locator('.card').count()==1
            viewer=page_for(follower)
            connect(viewer,False)
            viewer.click('#save')
            viewer.wait_for_selector('#liveBar')
            assert viewer.locator('.card').count()==1
            assert not viewer.is_visible('#add') and not viewer.is_visible('#project')
            viewer.locator('.card').first.click()
            assert not viewer.get_by_text('Edit details',exact=True).is_visible()
            shot(viewer,'live-view')
            with viewer.expect_popup() as pop:
                viewer.locator('.card').first.dblclick()
            pop.value.wait_for_load_state('load')
            pop.value.wait_for_function('()=>!!im&&!dirty&&!missing&&!waiting')
            assert pop.value.evaluate('steps.length===8')
            pop.value.close()
            user.click('#myLibrary')
            key = next(i['id'] for i in cat.state()['images'] if 'XT344' in i['title'])
            cat.update('edit',dict(id=key,title='Updated title',tags='kidney, trial',notes='private notes'))
            cat.update('rename',dict(id=folder,name='Renamed folder'))
            second = work/'Another case.html'
            shutil.copyfile(ROOT/'tutorial/XT344.html',second)
            cat.update('add',dict(paths=[str(second)],dataset=ds))
            # Both launchers must propagate changes without clicking Sync or reloading.
            viewer.get_by_text('Renamed folder',exact=True).first.wait_for()
            viewer.locator('.card').filter(has_text='Updated title').wait_for()
            viewer.locator('.card').filter(has_text='Another case').wait_for()
            assert viewer.locator('.card').count()==2
            assert 'private notes' not in viewer.locator('body').inner_text()
            assert not follower.catalog.state()['images']
            viewer.reload()
            viewer.wait_for_selector('#liveBar')
            viewer.set_viewport_size({'width':390,'height':844})
            assert viewer.evaluate('document.documentElement.scrollWidth<=innerWidth')
            shot(viewer,'live-mobile')
            viewer.click('#manageLive')
            viewer.get_by_text('Stop sync',exact=True).click()
            viewer.click('#save')
            viewer.wait_for_selector('#liveBar',state='hidden')
            assert not errors,errors
            print('Two launchers, automatic updates, private notes, shared XT344, reconnect and stop passed')
        finally:
            for page in pages:
                page.close()
            for server in (author,follower):
                if server in started:
                    server.shutdown()
                server.server_close()


def check_reset(browser, work):
    local = work/'reset'
    server = serve(local/'catalog.sqlite')
    page = browser.new_page(viewport={'width':1280,'height':860})
    page.set_default_timeout(10000)
    errors = []
    page.on('pageerror',lambda e: errors.append(str(e)))
    def choose(mode):
        page.click('#settings')
        page.click('#resetLibrary')
        page.check(f'input[value="{mode}"]')
        page.fill('#confirmation','reset')
        assert page.is_disabled('#save')
        page.fill('#confirmation','RESET')
        assert page.is_enabled('#save')
    def commit():
        page.click('#save')
        page.get_by_text('Reset complete',exact=True).wait_for()
        assert str(local/'Backups') in page.locator('#inputs').inner_text()
        page.click('#save')
        page.wait_for_selector('dialog',state='hidden')
    def samples():
        page.click('#samples')
        page.click('#save')
        page.wait_for_selector('.card')
    try:
        page.goto('http://'+server.host+server.prefix)
        root = work/'Team'
        root.mkdir()
        page.click('#dropbox')
        page.fill('#dropboxPath',str(root))
        page.click('#save')
        page.wait_for_selector('dialog',state='hidden')
        samples()
        choose('factory')
        page.check('input[value="catalog"]')
        assert not page.input_value('#confirmation') and page.is_disabled('#save')
        page.click('#back')
        assert len(server.catalog.state()['images'])==2
        assert not (local/'Backups').exists()
        choose('catalog')
        if 'SNAPSHOT' in os.environ:
            page.screenshot(path=os.environ['SNAPSHOT']+'reset.png')
        commit()
        assert page.is_visible('#start') and server.storage.dropbox==str(root)
        samples()
        page.set_viewport_size({'width':390,'height':844})
        choose('settings')
        assert page.evaluate('document.querySelector("dialog").scrollWidth <= document.querySelector("dialog").clientWidth')
        commit()
        assert len(server.catalog.state()['images'])==2 and not server.storage.dropbox
        choose('factory')
        commit()
        assert page.is_visible('#start')
        assert len(list((local/'Backups').glob('*/catalog.sqlite')))==3
        assert not errors,errors
        print('Cancel, typed confirmation, all three resets, automatic backups and mobile layout passed')
    finally:
        page.close()
        server.shutdown()
        server.server_close()


def check_sharing(browser, work):
    import shutil
    local = work/'Local'
    share = work/'Dropbox'/'TIP'
    share.mkdir(parents=True)
    server = serve(local/'catalog.sqlite')
    page = browser.new_page(viewport={'width':1280,'height':860})
    page.set_default_timeout(12000)
    errors = []
    page.on('pageerror', lambda e: errors.append(str(e)))
    def click(name):
        page.click('#'+name)
    def shot(name):
        if 'SNAPSHOT' in os.environ:
            page.screenshot(path=os.environ['SNAPSHOT']+name+'.png')
    try:
        cat = server.catalog
        project = cat.update('create',dict(kind='project',name='Kidney <study>'))
        ds = cat.update('create',dict(kind='dataset',name='HTG-D',parent=project))
        page.goto('http://'+server.host+server.prefix)
        click('dropbox')
        page.fill('#dropboxPath',str(share))
        assert not page.is_checked('#allowPublish')
        page.check('#allowPublish')
        shot('connect')
        click('save')
        page.wait_for_selector('dialog', state='hidden')
        # Load XT344 and CRC01 into a single dataset. Only the standalone story can travel.
        click('samples')
        page.select_option('#inputs select',ds)
        click('save')
        page.wait_for_selector('dialog',state='hidden')
        click('dropbox')
        page.select_option('[name=shareCollection]',project)
        shot('publish')
        page.get_by_text('Review publication',exact=True).click()
        page.wait_for_selector('#shareNotes')
        assert not page.is_checked('#shareNotes')
        assert 'Skipped · Exhibit' in page.locator('.shareList').inner_text()
        shot('review')
        click('save')
        page.get_by_text('Snapshot created',exact=True).wait_for()
        click('save')
        page.wait_for_selector('dialog',state='hidden')
        snapshot, = share.iterdir()
        # A second computer can open the copied snapshot with the launcher offline.
        moved = work/'Recipient'
        shutil.copytree(snapshot,moved)
        index = browser.new_page()
        index.on('pageerror',lambda e: errors.append(str(e)))
        index.goto((moved/'index.html').as_uri())
        assert index.locator('img').evaluate('img=>img.naturalWidth>0')
        index.fill('input','absent')
        assert not index.locator('a').is_visible()
        index.fill('input','xt344')
        with index.expect_popup() as pop:
            index.locator('a').click()
        pop.value.wait_for_load_state('load')
        pop.value.wait_for_function('()=>!!im&&!dirty&&!missing&&!waiting')
        assert pop.value.evaluate('steps.length===8')
        pop.value.close()
        index.close()
        page.reload()
        page.get_by_text('1 unlinked', exact=True).wait_for()
        page.set_viewport_size({'width':390,'height':844})
        click('dropbox')
        shot('share-mobile')
        assert page.evaluate('document.querySelector("dialog").scrollWidth <= document.querySelector("dialog").clientWidth')
        click('save')
        assert page.input_value('#folderPath')==str(share)
        click('save')
        page.get_by_text('Review folder',exact=True).wait_for()
        assert page.locator('.stats strong').all_text_contents()==['0','1','0']
        click('save')
        assert not errors, errors
        print('Dropbox setup, publication, offline index, XT344 playback and duplicate review passed')
    finally:
        page.close()
        server.shutdown()
        server.server_close()


def check_online(browser, work):
    """Exercise both save formats and the public-page boundary without network access."""
    import io
    import json
    from storage import startup

    base = work/'v04'
    server = serve(base/'catalog.sqlite')
    cat = server.catalog
    project = cat.update('create', dict(kind='project',name='Cases'))
    ds = cat.update('create',dict(kind='dataset',name='Kidney',parent=project))
    page = browser.new_page(viewport={'width':1280,'height':900})
    page.set_default_timeout(12000)
    errors,requests = [],[]
    page.on('pageerror',lambda e: errors.append(str(e)))
    url = 'https://www.cycif.org/data/orion-crc/P37_S30-CRC02'
    tiles = 'https://public.example.org/slides/'
    image = next((ROOT/'images').rglob('2_0_0.jpg')).read_bytes()
    config = dict(Images=[dict(Name='i0',Width=960,Height=720,MaxLevel=0,Path=tiles)],
                  Groups=[dict(Name='IF',Path='if'),dict(Name='H&E',Path='he')],
                  Stories=[dict(Name='Pilot',Waypoints=[dict(Name='Biopsy',Group='IF')])])
    archive = io.BytesIO()
    with ZipFile(archive,'w') as z:
        z.writestr('export/exhibit.json',json.dumps(dict(config,Images=[dict(config['Images'][0],Path='images')])))
        for channel in ('if','he'):
            z.writestr('export/images/'+channel+'/0_0_0.jpg',image)
    blocked = True
    def handle(route):
        req = route.request
        requests.append(req.url)
        assert 'referer' not in req.headers and 'cookie' not in req.headers
        status = 200
        if req.url==url:
            data='<script>window.injected=true;build({exhibit:'+json.dumps(config)+'})</script>'
        elif req.url==tiles+'sample.zip':
            data = archive.getvalue()
        elif req.url.startswith(tiles):
            data = image
            if blocked and '/he/' in req.url:
                status = 404
        else:
            errors.append(req.url)
            return route.abort()
        route.fulfill(body=data,status=status,headers={'Access-Control-Allow-Origin':'*'})
    page.route('https://**/*',handle)

    def click(key):
        page.click('#'+key)
    def finish():
        page.wait_for_selector('dialog',state='hidden')
        assert not errors,errors
    def inspect(address):
        click('fromURL')
        page.fill('#minervaURL',address+'#s=1#w=0#g=1#v=2_0.4_0.5')
        click('save')
        page.wait_for_selector('#netStream')
        assert page.input_value('[name=dataset]')==ds
        assert not page.frames[-1].evaluate('window.injected')
    try:
        page.goto('http://'+server.host+server.prefix)
        page.locator('[data-node="'+ds+'"]').click()
        click('settings')
        page.fill('#folder',str(base/'Catalog two'))
        page.fill('#downloads',str(base/'Downloads'))
        page.check('.compareCopies input')
        click('save')
        finish()
        assert startup(base)[0]==cat.path and cat.path.parent==base/'Catalog two'
        inspect(url)
        assert requests==[url]
        # Let the first tile verify before the simulated second tile failure.
        page.frames[-1].evaluate("""()=>{
            const original=window.initialFetch=window.fetch;
            window.fetch=async (input,opts)=>{
                if(String(input).includes('/he/')){
                    const progress=parent.document.querySelector('.netStatus progress');
                    while(!progress.value && !opts.signal.aborted)await new Promise(done=>setTimeout(done,20));
                }
                return original(input,opts);
            };
        }""")
        click('save')
        page.get_by_text('Retry save',exact=True).wait_for()
        assert '404' in page.inner_text('#error')
        assert not cat.state()['images']
        blocked=False
        page.frames[-1].evaluate("()=>{window.fetch=window.initialFetch}")
        click('save')
        finish()
        row, = cat.state()['images']
        assert row['datasets']==[ds] and row['kind']=='Mosaic HTML'
        path=Path(row['path'])
        assert path.parent==base/'Downloads' and 'token' not in row['notes']
        text=path.read_text(encoding='utf8')
        assert 'window.libraryEngine' not in text and str(work) not in text and server.prefix not in text
        assert requests.count(tiles+'if/0_0_0.jpg')==1
        standalone=browser.new_page()
        standalone.goto(path.as_uri())
        standalone.wait_for_function('()=>!!im&&!dirty&&!waiting')
        assert standalone.evaluate('!missing && !remote && group===1 && steps.length===1')
        standalone.close()
        inspect(url)
        click('save')
        finish()
        assert len(cat.state()['images'])==1
        inspect(tiles+'sample.zip')
        page.select_option('#netFormat','zip')
        click('save')
        finish()
        entry, = [r for r in cat.state()['images'] if r['kind']=='ZIP']
        with ZipFile(entry['path']) as z:
            assert z.testzip() is None and 'index.html' in z.namelist()
            assert json.loads(z.read('exhibit.json'))['Stories'][0]['Waypoints'][0]['Group']=='H&E'
        assert not errors,errors
        print('URL inspection, transfer retry, duplicate reuse, HTML deep link, ZIP and storage settings passed')
    finally:
        page.close()
        server.shutdown()
        server.server_close()


if __name__=='__main__':
    with tempfile.TemporaryDirectory() as td, sync_playwright() as pw:
        b=pw.chromium.launch(executable_path=os.getenv('CHROMIUM') or None)
        check_live(b,Path(td))
        check_reset(b,Path(td))
        check_sharing(b,Path(td))
        check_online(b,Path(td))
        check_folder_import(b,Path(td))
        check_organization(b,Path(td))
        run(b,Path(td))
        b.close()
