// Settings overlays never hold image data or replace the active tile cache.
let personal=null, profilePair=null;
const partsList={annotations:'Annotations & ROIs',groups:'Channel groups',rendering:'Rendering & lens',
 story:'Waypoints & text',rotation:'Orientation',playback:'Playback'};
const partsKeys=Object.keys(partsList);
const partFields={
 annotations:['MosaicRegionInfo','Overlays','Overlay','MosaicEllipses','MosaicPolygons','MosaicPaths','Arrows','MosaicMarkOrder'],
 rendering:['MosaicLayers','Lensing','MosaicComparison','Group'],
 rotation:['MosaicRotation','MosaicFlipH','MosaicFlipV']
};
function takeFields(dest,src,keys){
 for(const k of keys){if(src[k]===undefined)delete dest[k];else dest[k]=clone(src[k])}
}
function normalizeViews(value){
 const p=parse(value);
 // Older exports could insert a view without assigning an ID before autosave.
 const used=new Set(),reserved=new Set(p.wps.map(w=>w.MosaicViewId));
 p.wps.forEach((w,i)=>{
  if(!w.MosaicViewId){
   w.MosaicViewId='initial-'+i;
   while(reserved.has(w.MosaicViewId))w.MosaicViewId+='-added'
  }
  requireThat(typeof w.MosaicViewId==='string'&&!used.has(w.MosaicViewId),'Invalid or duplicate waypoint identity.');
  used.add(w.MosaicViewId)
 });
 p.d.Stories=[{Name:p.d.Title,Waypoints:p.wps}];return p.d
}
function combineSettings(base,source,selected){
 const want=k=>selected.includes(k);
 if(partsKeys.every(want))return normalizeViews(source);
 const result=normalizeViews(base),src=normalizeViews(source);
 if(want('annotations'))takeFields(result,src,['MosaicCategories']);
 if(want('rotation'))takeFields(result,src,['Rotation','MosaicFlipH','MosaicFlipV']);
 if(want('playback'))takeFields(result,src,['MosaicPlayback']);
 if(want('story')){
  takeFields(result,src,['Title','Header','PixelsPerMicron','MosaicStart']);
  takeFields(result.Images[0],src.Images[0],['Description']);
  result.Stories[0].Name=src.Stories[0].Name
 }
 if(want('rendering'))takeFields(result,src,['Lensing','FirstGroup','DefaultGroup']);
 // Preserve unselected color, visibility and gain by group name and marker, even after reordering.
 const originals=new Map(result.Groups.map(g=>[g.Name,g]));
 const incoming=new Map(src.Groups.map(g=>[g.Name,g]));
 if(want('groups')||want('rendering')){
  result.Groups=(want('groups')?src.Groups:result.Groups).map(g=>{
   const next=clone(g),other=(want('rendering')?incoming:originals).get(g.Name);
   if(!g.Channels||g.Path)return next;
   if(want('rendering')&&want('groups'))return next;
   const fields=[['Colors','ffffff'],['MosaicGains',100]];
   if(g.MosaicChannelActive||other?.MosaicChannelActive)fields.push(['MosaicChannelActive',true]);
   for(const [field,fallback] of fields){
    next[field]=g.Channels.map((c,i)=>{
     const j=other?.Channels?.indexOf(c)??-1;
     if(j>=0)return other[field]?.[j]??fallback;
     return want('groups')&&field!=='MosaicChannelActive'?fallback:g[field]?.[i]??fallback
    })
   }
   return next
  })
 }
 if(selected.some(k=>k==='story'||partFields[k])){
  const dst=result.Stories[0].Waypoints,from=src.Stories[0].Waypoints;
  const byId=new Map(from.map(w=>[w.MosaicViewId,w]));
  requireThat(dst.length===from.length&&dst.every(w=>byId.has(w.MosaicViewId)),
   'The waypoint lists differ. Review both stories and select all categories to replace the list, or reset Local.');
  for(const w of dst){
   const edited=byId.get(w.MosaicViewId);
   for(const [key,fields] of Object.entries(partFields))if(want(key))takeFields(w,edited,fields);
   if(want('story'))takeFields(w,edited,['Name','Description','Pan','Zoom','MosaicFit'])
  }
  if(want('story')){
   const order=new Map(dst.map(w=>[w.MosaicViewId,w]));
   result.Stories[0].Waypoints=from.map(w=>order.get(w.MosaicViewId))
  }
 }
 const names=new Set(result.Groups.map(g=>g.Name));
 for(const w of result.Stories[0].Waypoints){
  requireThat([w.Group,w.Lensing?.Group,w.MosaicComparison?.Group].every(g=>!g||names.has(g)),
   'A view needs a missing group. Include both Channel groups and Rendering.')
 }
 return normalizeViews(result)
}
function applyView(data,preferred){
 const p=parse(data);
 requireThat(p.cc.length===channels.length&&p.cc.every((c,i)=>c.p===channels[i].p),'Image sources changed. Reopen the story.');
 ({d:ex,image:im,sets:groups,wps:steps}=p);
 initAreas();
 ex.Title=String(ex.Title||ex.Name||'Untitled story');
 put('title',ex.Title);put('sample',im.Description||im.Name||'Image');document.title=ex.Title+' • Mosaic';
 interval.value=ex.MosaicPlayback?.seconds||5;loop.checked=!!ex.MosaicPlayback?.loop;
 $('groups').replaceChildren(...groups.map((g,i)=>new Option(g.name,i)));
 const target=steps.findIndex(w=>w.MosaicViewId===preferred);
 visit(target>=0?target:steps[ex.MosaicStart]?ex.MosaicStart:0);
 changed=false
}
function profileBar(){
 if($('profileBar'))return;
 const el=document.createElement('div');el.id='profileBar';
 el.innerHTML='<div class="profileModes"><button id="myLocal">Local</button><button id="myMaster">Master</button></div>'+
  '<button id="mixProfile" title="Choose a source for each category">Mix</button><button id="compareProfile" title="Compare the two versions">Compare</button>'+
  '<span class="grow clip" role="status" id="profileStatus"></span><button id="profileOptions" title="Settings and reset">Options</button>'+
  '<button id="publishProfile" title="Update master (Ctrl+Shift+S)">Update master</button>';
 document.querySelector('header').after(el)
}
function editorText(story){
 const e=story?.MosaicEditor;
 return e?.name?'Last updated by '+e.name+' · '+new Date(e.updated).toLocaleString():'No recorded editor'
}
function profileMarks(w){
 const list=areaMarks(w);
 for(const a of w.Arrows||[]){
  const [u,v]=a.Point,r=(+a.Angle||0)*Math.PI/180-angle,k=66/scale/height;
  list.push({type:'arrow',u,v,...importedVector(a),...annotationTags(a.MosaicLayer,a.MosaicAuthor),x:a.MosaicTail?.[0]??u-k*Math.cos(r),y:a.MosaicTail?.[1]??v-k*Math.sin(r),text:a.Text||'',hide:a.HideArrow})
 }
 return list
}
function profileStandalone(data){
 const storageKey='mosaic.views.1.'+writableStory.id+'@'+location.pathname;
 const read=()=>JSON.parse(localStorage.getItem(storageKey)||'{}');
 const service=async(action,args)=>{
  if(action==='load')return {...read(),master:data,info:writableStory,writable:typeof window.showOpenFilePicker==='function'};
  if(action==='personal'){
   requireThat(read().version===args.version,'Local settings changed in another tab. Reopen this story.');
   const version=revisionID();
   localStorage.setItem(storageKey,JSON.stringify({profile:args.profile,version,editor:args.editor}));
   return {version}
  }
  if(action==='check'&&!localHandle)return {};
  if(action==='update'&&read().version!==args.version)throw Error('Another tab changed your settings. Reopen the file.');
  if(!localHandle){
   [localHandle]=await window.showOpenFilePicker({multiple:false,types:[{description:'Mosaic HTML',accept:{'text/html':['.html','.htm']}}]})
  }
  let live;
  try{
   live=await readEmbedded(await localHandle.getFile());
   requireThat(live.data.mosaicSave?.id===writableStory.id&&JSON.stringify(live.data.tiles)===initialTileIndex,
    'Choose the same HTML file you opened.')
  }catch(e){localHandle=null;throw e}
  const info=live.data.mosaicSave;
  if(info.revision!==args.revision)return {conflict:true,master:live.data.exhibit,info};
  if(action==='check')return {info};
  args.exhibit.MosaicEditor={name:args.editor,updated:new Date().toISOString(),categories:args.categories};
  const bytesWritten=await writeLocal(args.exhibit);
  return {master:args.exhibit,info:writableStory,bytesWritten}
 };
 return enableProfiles(service,false)
}
async function enableProfiles(service,catalog){
 const initial=await service('load',{});
 if(seq!==1)return;
 profileBar();
 let master=normalizeViews(initial.master),rev=initial.info.revision,stamp=initial.stamp;
 let writable=initial.writable,editor=initial.editor||'',version=initial.version;
 let pref=initial.profile||{},local=pref.local||null,base=pref.base||rev,mode=pref.mode||'local';
 let savedAt=pref.savedAt,baseline='',lastView='',currentStep=null,busy=false,persisting=Promise.resolve();
 let failed=false,latest=false,installing=false;
 const bar=$('profileBar');
 bar.hidden=false;
 const active=()=>personal===api&&seq===1;
 function status(msg){
  if(!active())return;
  const text=msg||(mode==='local'?(local?'Saved locally':'Using master defaults')+(local&&base!==rev?' · Master changed':''):
   mode==='master'?'Master preview · '+editorText(master):mode==='compare'?'Local on left · Master on right · Shared camera':'Mixed preview · Read only');
  put('profileStatus',text);$('profileStatus').title=text;
  $('myMaster').classList.toggle('newer',!!latest||!!local&&base!==rev);
  $('publishProfile').disabled=mode!=='local'||!writable;
  $('publishProfile').title=writable?'Update master (Ctrl+Shift+S)':'Read-only master. Save a personal copy instead.';
  $('saveStory').disabled=mode!=='local';
  $('saveStory').title='Save local settings (Ctrl+S)';
  $('saveStory').querySelector('span').textContent='Save local';
  $('myMaster').title=editorText(master);
  for(const [k,id] of Object.entries({local:'myLocal',master:'myMaster',compare:'compareProfile',mix:'mixProfile'})){
   $(id).setAttribute('aria-pressed',mode===k)
  }
 }
 function persist(){
  const values={mode:mode==='master'?'master':'local',local,base,savedAt};
  const editorName=editor;
  const job=persisting.then(async()=>{
   const r=await service('personal',{version,profile:values,editor:editorName});
   version=r.version;failed=false;
  });
  persisting=job.catch(e=>{failed=true;status('Local save failed · '+e.message)});
  return job
 }
 function snapshot(){
  steps.forEach(w=>{if(!w.MosaicViewId)w.MosaicViewId=revisionID()});
  return clone(savedStory(true,ex.Title,true))
 }
 // Fitting the same image to a resized window is not a personal edit.
 function signature(data){
  return JSON.stringify(data,function(key,value){
   return (key==='Zoom'||key==='Pan')&&this.MosaicFit?null:value
  })
 }
 function checkpoint(){
  currentStep=steps[index];lastView=JSON.stringify(capture());
  baseline=signature(snapshot())
 }
 async function storeLocal(force=false){
  if(!active()||mode!=='local'||installing||drag||playing||movie)return;
  const data=snapshot(),text=signature(data);
  if(text===baseline&&!force&&!failed)return;
  local=data;savedAt=new Date().toISOString();baseline=text;
  status('Saving locally…');
  await persist();
  if(active()&&mode==='local'&&baseline===text){changed=false;status();if(force)say('Saved locally. Master unchanged.')}
 }
 function beforeVisit(i){
  if(!installing&&mode==='local'&&currentStep===steps[index]&&i!==index&&!playing&&JSON.stringify(capture())!==lastView){
   Object.assign(steps[index],capture())
  }
 }
 function afterVisit(){
  if(!installing&&mode==='local'){currentStep=steps[index];lastView=JSON.stringify(capture())}
 }
 function receive(r){
  if(r.writable!==undefined)writable=r.writable;
  if(r.stamp)stamp=r.stamp;
  if(!r.info||r.info.revision===rev)return;
  requireThat(r.master,'Refresh the master before continuing.');
  master=normalizeViews(r.master);rev=r.info.revision;writableStory=r.info;
  latest=true;status('Master changed · '+editorText(master));say('A newer master is available. Choose Master to review.')
 }
 async function refresh(){receive(await service('check',{stamp,revision:rev}))}
 function display(next,selection=[]){
  const prior=steps[index]?.MosaicViewId;
  const mine=local||master;
  const data=next==='mix'?combineSettings(master,mine,selection):next==='master'?master:mine;
  const matching=next==='compare'?master.Stories[0].Waypoints.find(w=>w.MosaicViewId===prior):null;
  if(next==='compare')requireThat(matching,'This waypoint has no master counterpart. Choose a matching waypoint.');
  installing=true;
  try{
   profilePair=null;document.body.classList.remove('profileCompare');
   mode=next;document.body.classList.toggle('profilePreview',mode!=='local');
   applyView(data,next==='compare'||next==='mix'?prior:undefined);
   if(next==='compare'){
    const p=parse(master),g=p.sets.find(g=>g.name===matching.Group);
    const left=ex;ex=p.d;
    try{
     const mix=mixFor(g,matching.MosaicLayers);
     initAreas();profilePair={marks:profileMarks(matching),categories};
     comparison={Group:g.name,MosaicLayers:mix}
    }finally{ex=left;initAreas()}
    lens=null;comparisonUI();editPane(false);lensUI();
    document.body.classList.add('profileCompare');if(fitMode)fit();else constrain();
   }
   if(mode==='master')latest=false;
   checkpoint();status()
  }finally{installing=false}
 }
 async function switchMode(next,selection=[]){
  if(busy||drag||movie)return;
  busy=true;pausePlayback();
  try{
   await storeLocal();await refresh();
   display(next,selection);await persist()
  }finally{busy=false}
 }
 function options(){
  modal('Personal settings','<div id="profileForm"><p id="storageText"></p><p id="masterText"></p>'+
   '<label>Display name for master edits<input id="profileName" type="text" maxlength="80"></label>'+
   (catalog?'<button id="loadPrevious">Load previous master into Local…</button>':'')+
   '<div class="row"><button id="resetProfile">Reset local…</button><button class="primary grow" id="storePrefs">Done</button></div></div>');
  put('storageText',(catalog?'Local settings stay in this computer’s Library catalog.':'Local settings stay in this browser for this file.')+(savedAt?' Last saved '+new Date(savedAt).toLocaleString()+'.':''));
  put('masterText',editorText(master)+(writable?'':' · Read only'));
  $('profileName').value=editor;
  $('storePrefs').onclick=wrap(async()=>{
   editor=$('profileName').value.trim();await persist();$('dlg').close()
  });
  if(catalog)$('loadPrevious').onclick=wrap(async()=>{
   const data=await service('backup',{});
   if(!confirm('Replace your local settings with the master backup from this computer? The master will stay unchanged.'))return;
   local=normalizeViews(data.exhibit);savedAt=new Date().toISOString();
   display('local');await persist();$('dlg').close();say('Previous master loaded locally')
  });
  $('resetProfile').onclick=wrap(async()=>{
   if(!confirm('Discard your local settings and return to the latest master?'))return;
   await refresh();local=null;base=rev;savedAt=null;latest=false;
   display('local');await persist();$('dlg').close();say('Local settings reset')
  })
 }
 function selectParts(publish,chosen=publish?[]:partsKeys,conflict=false){
  const rows=Object.entries(partsList).map(([id,label])=>'<label class="partChoice"><input type="checkbox" value="'+id+'" '+(chosen.includes(id)?'checked':'')+'>'+label+'</label>').join('');
  modal(publish?'Update master settings':'Mix local and master','<div id="profileForm"><p id="masterText"></p>'+
   (publish?'<label>Display name<input type="text" id="profileName" maxlength="80"></label>':'')+
   '<p>'+(publish?'Replace only checked categories for all readers. Unchecked settings stay as they are.':'Check categories to use Local. Unchecked categories use Master. This preview is temporary.')+'</p>'+
   '<div id="partChoices">'+rows+'</div><div class="row"><button id="allParts">Select all</button><button id="noParts">Clear</button></div>'+
   (publish?'<p class="muted">'+(catalog?'A settings backup stays on this computer.':'Select the same HTML when prompted. Use Save as first for a backup.')+'</p>':'')+
   '<div class="row"><button id="cancelParts">Cancel</button><button class="grow primary" id="commitParts"></button></div></div>');
  put('masterText',(conflict?'Master changed since your edits. Review the latest version or explicitly overwrite selected categories. ':'')+editorText(master));
  $('masterText').classList.toggle('warning',conflict);
  if(publish)$('profileName').value=editor;
  const boxes=()=>$$('#partChoices input');
  $('allParts').onclick=()=>boxes().forEach(i=>i.checked=true);
  $('noParts').onclick=()=>boxes().forEach(i=>i.checked=false);
  $('cancelParts').onclick=()=>$('dlg').close();
  put('commitParts',publish?(conflict?'Overwrite selected':'Update master'):'Preview mix');
  $('commitParts').onclick=wrap(async()=>{
   const selected=boxes().filter(i=>i.checked).map(i=>i.value);
   if(!publish){await switchMode('mix',selected);$('dlg').close();return}
   requireThat(selected.length,'Select at least one category.');
   editor=$('profileName').value.trim();requireThat(editor,'Enter your display name.');
   const button=$('commitParts'),reviewed=rev;
   button.disabled=$('close').disabled=$('cancelParts').disabled=true;
   $('dlg').oncancel=e=>e.preventDefault();busy=true;
   try{
    await storeLocal(true);
    const exhibit=combineSettings(master,local,selected);
    const r=await service('update',{version,stamp,revision:reviewed,confirm:true,editor,exhibit,categories:selected});
    receive(r);
    if(r.conflict){selectParts(true,selected,true);return}
    latest=false;base=rev;
    await persist();$('dlg').close();status();say('Master updated · '+r.bytesWritten.toLocaleString()+' bytes written')
   }finally{
    busy=false;button.disabled=$('close').disabled=false;$('dlg').oncancel=null;
    if($('cancelParts'))$('cancelParts').disabled=false
   }
  })
 }
 async function update(){
  if(mode!=='local'||!writable||busy)return;
  pausePlayback();await storeLocal(true);await refresh();
  requireThat(writable,'Editing is disabled. Save as a copy instead.');
  selectParts(true,[],base!==rev)
 }
 function wrap(fn){return ()=>Promise.resolve().then(fn).catch(problem)}
 $('myLocal').onclick=wrap(()=>switchMode('local'));
 $('myMaster').onclick=wrap(()=>switchMode('master'));
 $('mixProfile').onclick=()=>selectParts(false);
 $('compareProfile').onclick=wrap(()=>switchMode(mode==='compare'?'local':'compare'));
 $('profileOptions').onclick=options;
 $('publishProfile').onclick=wrap(update);
 $('saveStory').onclick=wrap(()=>{pausePlayback();return storeLocal(true)});
 const timer=setInterval(()=>{
  if(!active()||busy||$('dlg').open||document.hidden||playing||movie||drag||failed)return;
  storeLocal().catch(()=>{})
 },1300);
 const watch=setInterval(()=>{
  if(active()&&!busy&&!document.hidden&&!$('dlg').open)refresh().catch(e=>status(e.message))
 },12000);
 function flush(){if(active()&&!busy)storeLocal().catch(()=>{})}
 function detach(){
  clearInterval(timer);clearInterval(watch);window.removeEventListener('pagehide',flush);
  profilePair=null;personal=null;bar.hidden=true;
  document.body.classList.remove('profileCompare','profilePreview');
  $('saveStory').onclick=saveStory;$('saveStory').disabled=false;
  $('saveStory').querySelector('span').textContent='Save';$('saveStory').title='Save current story (Ctrl+S)'
 }
 const api={detach,beforeVisit,afterVisit,flush,getAuthor:()=>editor};
 personal=api;
 window.addEventListener('pagehide',flush);
 try{display(mode)}catch(e){detach();throw e}
}
