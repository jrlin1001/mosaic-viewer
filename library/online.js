'use strict';
function storagePicker(caption,name,value){
 const wrap=field(caption,name,value),input=wrap.lastChild;
 input.maxLength=32767;input.required=true;
 const row=node('div','','pathPicker row');
 const browse=button('Browse',async()=>{
  browse.disabled=true;
  try{
   const path=await api('browse',{folder:true});
   if(path){input.value=path;input.dispatchEvent(new Event('input'))}
  }catch(e){$('error').textContent=e.message}finally{browse.disabled=false}
 },'','folder');
 row.append(input,browse);wrap.append(row);
 return wrap;
}
$('settings').onclick=async()=>{
 try{
  const info=await api('settings');
  const files=storagePicker('Downloaded stories','downloads',info.downloads);
  const folder=storagePicker('Catalog folder','folder',info.folder);
  const confirmation=node('label','','compareCopies'),accept=node('input');
  accept.type='checkbox';confirmation.append(accept,'Copy the catalog and switch to the new folder');
  confirmation.hidden=true;
  const note=node('p',info.fixed?'This session uses a catalog selected with --catalog.':
   'Choose an empty folder to copy the catalog. The original database will remain as a backup.','hint');
  const input=folder.querySelector('input');
  if(info.fixed){input.readOnly=true;folder.querySelector('button').hidden=true}
  input.oninput=()=>{confirmation.hidden=input.value===info.folder;accept.checked=false};
  form('Storage settings',[files,node('p','Future downloads go here. Existing files stay where they are.'),
   folder,node('p','Active catalog • '+info.catalog),note,confirmation],'Save settings',async values=>{
    await api('settings',{...values,catalog:info.catalog,confirmCopy:accept.checked});
    notify('Storage settings saved.');
   });
 }catch(e){notify(e.message)}
};
$('fromURL').onclick=()=>{
 const frame=node('iframe');frame.title='Mosaic viewer';frame.hidden=true;
 const ready=new Promise((resolve,reject)=>{
  frame.onload=()=>frame.contentWindow.libraryEngine?resolve(frame.contentWindow.libraryEngine):
   reject(Error('Viewer unavailable. Restart the Library launcher.'));
 });
 frame.src='engine';
 const link=field('Public Minerva story URL','minervaURL');
 const url=link.lastChild;url.type='url';url.required=true;url.maxLength=8192;url.autocomplete='off';
 url.placeholder='https://www.cycif.org/data/…';
 const submit=$('save'),back=$('back'),cancel=$('cancel'),error=$('error');
 const panel=node('div'),review=node('div'),state=node('div','','netStatus');
 const guide=node('p','Paste a public Minerva page, exhibit.json, directory or ZIP link. Include the full link to keep the shared view.');
 const progress=node('progress');progress.max=1;progress.setAttribute('aria-label','Transfer progress');
 const detail=node('p');detail.setAttribute('role','status');
 state.append(progress,detail);state.hidden=true;
 const fallback=button('Use CyCIF source on GitHub',()=>inspect(true),'quiet','link');
 fallback.hidden=true;
 const options=node('fieldset');options.className='netOptions';options.hidden=true;
 panel.append(link,guide,fallback,options,state);
 const title=field('Story title','storyTitle');title.lastChild.required=true;
 const dataset=destinations(nodes.filter(n=>n.kind==='dataset'),byId.get(place)?.kind==='dataset'?place:null,true,'Add to');
 const levels=node('label','Resolution'),level=node('select');level.id='netLevel';levels.append(level);
 const formatLabel=node('label','Save as'),format=node('select');format.id='netFormat';
 for(const [key,name] of [['auto','Auto · HTML or ZIP'],['html','HTML · up to 300 MB'],['zip','ZIP · up to 1 GB of tiles']])format.add(new Option(name,key));
 formatLabel.append(format);
 const columns=node('div','','netColumns');columns.append(dataset,formatLabel);
 const location=node('p','','hint');
 const stream=button('Stream preview',()=>{
  try{
   frame.hidden=false;panel.hidden=true;submit.hidden=true;
   dialog.classList.add('streamPreview');back.textContent='Back to download';
   $('dialogTitle').textContent='Preview · Save to Library uses the original shared view';
   engine.stream();
  }catch(e){exitPreview();error.textContent=e.message}
 },'','open');
 stream.id='netStream';
 options.append(review,title,levels,columns,location,stream);
 options.disabled=true;
 let engine,settings,stage='link',closed=false,writing=false;
 const settingsReady=api('settings');
 // Start loading both local components as soon as the dialog opens.
 const initialized=Promise.all([ready,settingsReady]);
 initialized.catch(e=>{if(!closed)error.textContent=e.message});
 function exitPreview(){
  $('dialogTitle').textContent='Fetch a Minerva story';
  engine?.stopStreaming();frame.hidden=true;panel.hidden=false;submit.hidden=false;
  dialog.classList.remove('streamPreview');back.textContent='Back';
 }
 function close(){
  if(writing)return;
  closed=true;engine?.cancel();frame.remove();
  $('form').onsubmit=null;$('inputs').replaceChildren();
  dialog.classList.remove('online','streamPreview');
  dialog.oncancel=null;
  cancel.hidden=submit.hidden=back.hidden=false;
  back.textContent='Cancel';cancel.onclick=back.onclick=()=>dialog.close();
  dialog.close();
 }
 function busy(text,value,lock=false){
  writing=lock;
  state.hidden=false;detail.textContent=text;
  if(value==null)progress.removeAttribute('value');else progress.value=value;
  submit.disabled=options.disabled=url.disabled=true;
  back.hidden=cancel.hidden=lock;
  back.textContent='Cancel';
 }
 function reset(){
  state.hidden=true;options.disabled=options.hidden=stage==='link';
  url.disabled=stage!=='link';submit.disabled=false;
  writing=false;back.hidden=cancel.hidden=false;
  submit.textContent=stage==='link'?'Fetch story':'Save to Library';
  back.textContent=stage==='link'?'Cancel':'Back';
 }
 function fail(e){
  if(closed)return;
  reset();error.textContent=e.message;
  if(stage==='review')submit.textContent='Retry save';
  if(e.offerSource)fallback.hidden=false;
  error.scrollIntoView({block:'nearest'});
 }
 async function inspect(useSource){
  error.textContent='';fallback.hidden=true;busy('Reading the story…');
  try{
   [engine,settings]=await initialized;
   if(closed)return;
   const data=await engine.inspect(url.value.trim(),useSource);
   if(closed)return;
   title.lastChild.value=data.title;
   review.replaceChildren(node('strong',data.layers+' layers · '+data.steps+(data.steps===1?' waypoint':' waypoints')),
    node('p',data.view),node('p',(data.archive?'Archive from ':'Tiles from ')+data.host));
   if(data.omitted)review.append(node('p','Masks and plots are omitted.'));
   level.replaceChildren();
   for(const [z,item] of data.levels.entries()){
    const o=new Option(item.label,z);o.disabled=item.count>=65000;level.add(o);
   }
   const preferred=data.levels.findIndex(o=>o.count<=500);
   level.selectedIndex=preferred>=0?preferred:[...level.options].findIndex(o=>!o.disabled);
   if(level.selectedIndex<0)throw Error('Too many tiles. Use a smaller published story.');
   location.textContent='Save to '+settings.downloads;
   stage='review';guide.hidden=true;reset();
  }catch(e){fail(e)}
 }
 async function save(){
  error.textContent='';
  const opts={level:Number(level.value),dataset:dataset.lastChild.value,format:format.value,
   downloads:settings.downloads,title:title.lastChild.value.trim()};
  if(!opts.title){error.textContent='Enter a story title.';return}
  busy('Downloading image tiles…');
  try{
   const result=await engine.save(opts,busy);
   if(closed)return;
   writing=false;close();
   place=opts.dataset||'all';resetSelection();picked.add(result.id);anchor=result.id;
   $('search').value='';$('workspace').scrollTop=0;await refresh();
   notify((result.reused?'Existing copy selected.':'Saved to Library.')+
    (result.rebuilt?' Rebuilt '+result.rebuilt+' preview tiles.':''));
  }catch(e){fail(e)}
 }
 $('inputs').replaceChildren(panel,frame);
 $('dialogTitle').textContent='Fetch a Minerva story';error.textContent='';
 $('form').onsubmit=e=>{
  e.preventDefault();
  if(!state.hidden||!frame.hidden)return;
  if(stage==='link')inspect(false);else save();
 };
 url.oninput=()=>{error.textContent='';fallback.hidden=true};
 back.onclick=()=>{
  if(!frame.hidden)return exitPreview();
  if(stage==='link'||!state.hidden)return close();
  stage='link';guide.hidden=false;error.textContent='';reset();url.focus();
 };
 cancel.onclick=close;
 dialog.oncancel=e=>{e.preventDefault();if(frame.hidden)close();else exitPreview()};
 dialog.classList.add('online');reset();dialog.showModal();url.focus();
};
