"""Two real local servers, two user catalogs, one synced-folder fixture."""
import os
from pathlib import Path
import tempfile
from threading import Thread
from playwright.sync_api import sync_playwright

from server import make_server,ROOT
from rendering import header


def run(browser,work):
    share=work/'Team'
    share.mkdir()
    source=work/'Kidney.html'
    source.write_bytes((ROOT/'tutorial/XT344.html').read_bytes())
    pub=make_server(work/'publisher/catalog.sqlite')
    member=make_server(work/'member/catalog.sqlite',collaborator=True)
    errors=[]
    def open_page(server,key):
        tab=browser.new_page(viewport=dict(width=1450,height=900))
        tab.set_default_timeout(17000)
        tab.on('pageerror',lambda e:errors.append(str(e)))
        tab.goto('http://'+server.host+server.prefix+'view/'+key+'/')
        tab.wait_for_function('()=>!!personal&&!dirty&&!missing&&!waiting')
        return tab
    def gain(tab):
        return tab.locator('#layers input[type=range]').first
    def review(tab,name,category):
        tab.click('#publishProfile')
        tab.fill('#profileName',name)
        tab.check('#partChoices input[value='+category+']')
    def confirm(tab):
        tab.click('#commitParts')
        tab.wait_for_function("()=>!$('dlg').open||$('error').textContent")
        assert not tab.locator('#dlg').is_visible(),tab.locator('#dlg').inner_text()
    for app in (pub,member):
        Thread(target=app.serve_forever,daemon=True).start()
    try:
        cat=pub.catalog
        project=cat.update('create',dict(kind='project',name='Kidney'))
        ds=cat.update('create',dict(kind='dataset',name='Orion',parent=project))
        key=cat.update('add',dict(paths=[str(source)],dataset=ds))[0]
        pub.storage.connect(dict(previous='',path=str(share),publish=True))
        pub.live.command(dict(action='publish',projects=[project],path=str(share),confirm=True,editable=True))
        member.storage.connect(dict(previous='',path=str(share),publish=False))
        member.live.command(dict(action='follow',path=str(share)))
        master=Path(member.live.image('shared-'+key)['path'])
        original=master.read_bytes()
        a=open_page(pub,'shared-'+key)
        b=open_page(member,'shared-'+key)
        assert a.evaluate("""()=>{
          const base=normalizeViews(ex), edited=clone(base);
          edited.Rotation=90;edited.MosaicPlayback={seconds:17,loop:true};
          edited.Groups.push({Name:'Pair',Channels:['CD45','Podocin'],Colors:['11ee22','123456'],MosaicGains:[140,180]});
          const groupsOnly=combineSettings(base,edited,['groups']);
          const together=combineSettings(base,edited,['groups','rendering']);
          const play=combineSettings(base,edited,['playback']);
          const rot=combineSettings(base,edited,['rotation']);
          return groupsOnly.Groups.at(-1).Name==='Pair' && groupsOnly.Rotation===base.Rotation
            && together.Groups.at(-1).MosaicGains[0]===140 && play.MosaicPlayback.seconds===17
            && play.Groups.length===base.Groups.length && rot.Rotation===90 && rot.Groups.length===base.Groups.length
        }""")
        gain(a).fill('134')
        a.keyboard.press('Control+s')
        a.wait_for_function("()=>$('notice').textContent.includes('Saved locally')")
        a.click('#myMaster')
        a.wait_for_function("()=>$('myMaster').getAttribute('aria-pressed')==='true'")
        assert gain(a).input_value()=='100'
        a.click('#myLocal')
        a.wait_for_function("()=>$('myLocal').getAttribute('aria-pressed')==='true'")
        assert gain(a).input_value()=='134'
        a.click('#compareProfile')
        a.wait_for_function('()=>!!profilePair')
        assert a.evaluate("""()=>{const i=channels.findIndex(c=>c.name==='CD45');
          return layers[i].gain===134 && comparison.MosaicLayers[i].gain===100 && seq===1}""")
        a.click('#myLocal')
        a.wait_for_function('()=>!profilePair')
        assert master.read_bytes()==original
        print('Private settings, switching and single-cache comparison passed')
        b.evaluate("""()=>{marks.push({type:'box',x:.1,y:.2,u:.3,v:.4,name:'Review',category:'Immune'},
          {...pen,type:'point',points:[[.4,.4]],name:'Check',category:'Unclassified',number:3});storyUI();redraw()}""")
        gain(b).fill('182')
        review(b,'Reviewer','annotations')
        review(a,'Publisher','rendering')
        confirm(a)
        b.click('#commitParts')
        b.wait_for_function("()=>$('commitParts')?.textContent==='Overwrite selected'")
        assert 'Publisher' in b.locator('#masterText').inner_text()
        confirm(b)
        start,_,d=header(master)
        w=d['exhibit']['Stories'][0]['Waypoints'][d['exhibit']['MosaicStart']]
        assert any(l['gain']==134 for l in w['MosaicLayers'])
        assert w['MosaicRegionInfo']['box'][-1]['name']=='Review'
        assert w['MosaicPaths'][0]['points']==[[.4,.4]]
        assert w['MosaicPaths'][0]['number']==3
        assert d['exhibit']['MosaicEditor']['name']=='Reviewer'
        end=start+d['mosaicSave']['room']
        assert original[end:]==master.read_bytes()[end:]
        assert source.read_bytes()==original
        pub.live.command(dict(action='sync'))
        member.live.command(dict(action='sync'))
        assert header(master)[2]==d
        print('Stale editor warning, selective overwrite, unchanged tiles and publisher resync passed')
        a.click('#mixProfile')
        a.uncheck('#partChoices input[value=annotations]')
        a.click('#commitParts')
        a.wait_for_function("()=>$('mixProfile').getAttribute('aria-pressed')==='true'")
        assert a.evaluate("marks.some(m=>m.name==='Review')&&marks.some(m=>m.name==='Check'&&m.number===3)")
        assert gain(a).input_value()=='134'
        b.reload()
        b.wait_for_function('()=>!!personal&&!dirty')
        assert gain(b).input_value()=='182'
        b.click('#profileOptions')
        b.once('dialog',lambda d:d.accept())
        b.click('#resetProfile')
        b.wait_for_selector('#dlg',state='hidden')
        assert gain(b).input_value()=='134'
        b.click('#myMaster')
        b.wait_for_function("()=>$('myMaster').getAttribute('aria-pressed')==='true'")
        b.wait_for_timeout(400)
        b.reload()
        b.wait_for_function("()=>!!personal&&$('myMaster').getAttribute('aria-pressed')==='true'")
        assert b.is_disabled('#publishProfile')
        assert not errors,errors
        print('Mixed display, local recovery after reload, reset and preferred mode passed')
        a.close();b.close()
    finally:
        for app in (pub,member):
            app.shutdown();app.server_close()


if __name__=='__main__':
    with tempfile.TemporaryDirectory() as td,sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=os.environ.get('CHROMIUM'))
        run(browser,Path(td))
        browser.close()
