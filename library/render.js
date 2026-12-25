'use strict';
// The server holds the source mix for this launcher session, including across tabs.
function renderCall(action, args={}){return api('render',{action,...args})}
function renderStep(label, action, cls=''){
 return button(label,async()=>{
  try{await action()}catch(e){if(dialog.open)$('error').textContent=e.message;else notify(e.message)}
 },cls)
}
function renderForm(title,fields,submit,handler){
 const body=node('div','','renderBody');body.append(...fields);
 form(title,[body],submit,handler);
}
function renderSelect(title,id,items,value){
 const label=node('label',title),select=node('select');
 select.id=id;
 for(const [key,text] of items)select.add(new Option(text,key));
 if(value!=null)select.value=value;
 label.append(select);return label
}
function sourceLabel(info){
 const block=node('div','','sharePanel');
 block.append(node('strong',info.title),node('p',info.groups.length+' groups · '+(info.live?'Viewer mix':'Opening group')+' · '+info.current));
 return block
}
async function copyRendering(pic){
 try{
  const info=await renderCall('select',{id:pic.id});
  notify('Copied settings from '+info.title+'. Select destinations and choose Apply rendering.')
 }catch(e){notify(e.message)}
}
async function renderTools(pics,choose=false){
 try{
  const state=await renderCall('status');
  if(state.running)return renderProgress(state);
  const source=await renderCall('source');
  if(dialog.open)return;
  const sources=images.filter(p=>p.kind==='Mosaic HTML'&&p.status==='Available');
  const fields=[];
  if(source)fields.push(sourceLabel(source));
  const picker=renderSelect('Copy saved groups from','renderSource',sources.map(p=>[p.id,p.title+' · '+p.path]),pics.length===1?pics[0].id:source?.id);
  if(sources.length)fields.push(picker);
  if(choose&&pics.some(p=>p.id===picker.lastChild.value)){
   const alternative=sources.find(s=>!pics.some(p=>p.id===s.id));
   if(alternative)picker.lastChild.value=alternative.id
  }
  fields.push(node('p','Use the image menu to copy saved settings, or choose Copy to Library in the viewer to include live adjustments. Select one or more destinations, then choose Apply rendering.'));
  if(!choose){
   if(pics.length)fields.push(renderStep('Upgrade HTML…',async()=>{
    const ids=pics.map(p=>p.id),review=await renderCall('upgradePreview',{ids});
    dialog.close();renderReview(pics,{title:'Viewer 2.2'},{upgrade:true,options:{}},review)
   }));
   if(source&&pics.length)fields.push(renderStep('Apply to selection…',()=>{dialog.close();renderOptions(pics)},'primary'));
   fields.push(renderStep('Restore a rendering backup…',renderHistory));
   if(liveInfo.role==='publish')fields.push(renderStep('Review obsolete shared files…',reviewRetired));
   if(state.results)fields.push(renderStep('Last batch report',()=>{dialog.close();renderReport(state)}));
  }
  renderForm('Rendering',fields,sources.length?'Copy settings':'Done',async()=>{
   if(!sources.length)return;
   const info=await renderCall('select',{id:picker.lastChild.value});
   return ()=>choose?renderOptions(pics):notify('Copied settings from '+info.title+'. Select destinations and choose Apply rendering.')
  })
 }catch(e){notify(e.message)}
}
$('renderTools').onclick=()=>renderTools(selection());
async function renderOptions(pics,previous={}){
 try{
  const state=await renderCall('status');
  if(state.running)return renderProgress(state);
  const source=await renderCall('source');
  if(!source)return renderTools(pics,true);
  if(dialog.open)return;
  const options=previous.options||{};
  const scope=renderSelect('Channel groups','renderScope',[['','All groups'],...source.groups.map(n=>[n,n])],options.only??(source.live?source.current:''));
  const policy=renderSelect('Existing groups','renderPolicy',[['merge','Merge matching groups'],['append','Append new groups only'],['replace','Replace all groups']],options.policy);
  const output=renderSelect('HTML files','renderOutput',[['original','Update original HTML with backup'],['copy','Create local copies in the same datasets']],options.copy?'copy':'original');
  const flags=node('div','','renderFlags');
  const check=(name,label,first=false)=>flags.append(shareOption('render-'+name,label,options[name]??first));
  check('membership','Group membership and order',true);
  check('colors','Channel colors',true);
  check('gains','Brightness',true);
  if(source.hasMix)check('mix',source.live?'Use current visibility and mix':'Use opening waypoint mix',source.live);
  check('waypoints','Update matching waypoint mixes');
  if(source.hasView)check('view','Copy lens or comparison to opening view');
  const tip=node('p','Saved waypoint mixes take priority over group defaults. Select Update matching waypoint mixes to change them. Story text, annotations, rotation and pixels stay intact.','hint');
  const columns=node('div','','renderColumns');columns.append(scope,policy);
  const summary=sourceLabel(source);
  summary.append(renderStep('Change source',()=>{dialog.close();renderTools(pics,true)},'quiet'));
  renderForm('Apply rendering', [summary,columns,flags,tip,output,node('p',pics.length+' selected · The source is always excluded. Shared assets require local copies.')],
   'Preview compatibility',async()=>{
    const settings={only:scope.lastChild.value,policy:policy.lastChild.value,copy:output.lastChild.value==='copy'};
    for(const input of flags.querySelectorAll('input'))settings[input.id.slice(7)]=input.checked;
    const args={source:source.id,ids:pics.map(p=>p.id),options:settings,manual:{}};
    const review=await renderCall('preview',args);
    return ()=>renderReview(pics,source,args,review)
   })
 }catch(e){notify(e.message)}
}
function renderReview(pics,source,args,review){
 const rows=node('div','','renderList'),counts=node('p','','hint');
 const eligible=[],pending=new Map();
 const ready=review.results.filter(r=>r.status==='Ready').length;
 const partial=review.results.filter(r=>r.status==='Partial').length;
 counts.textContent=ready+' ready · '+partial+' partial · '+(pics.length-ready-partial)+' skipped · '+size(review.size)+' of input files';
 const selected=()=>eligible.filter(i=>i.checked).map(i=>i.value);
 function update(){
  $('save').textContent=pending.size?'Recheck matches':(args.upgrade?'Upgrade':args.options.copy?'Create copies':'Update HTML')+' ('+selected().length+')';
 }
 for(const row of review.results){
  const block=node('div','','renderItem');
  const title=node('div','','row');
  if(row.status!=='Skipped'){
   const input=node('input');input.type='checkbox';input.value=row.id;input.checked=row.status==='Ready';
   input.setAttribute('aria-label','Include '+row.title);input.onchange=update;eligible.push(input);title.append(input)
  }
  title.append(node('strong',row.title),node('span',row.status,'renderBadge '+row.status));
  block.append(title,node('p',pics.find(p=>p.id===row.id)?.path||'','renderPath'));
  if(row.groups&&!args.options.copy)block.append(node('p',row.partialSave?'Settings only':'Legacy HTML · full file rewrite'));
  if(row.reason)block.append(node('p',row.reason));
  if(row.groups){
   block.append(node('p',row.groups.join(' · ')+'  /  '+row.matched+' matched markers · '+row.adjusted+(row.adjusted===1?' saved mix updated':' saved mixes updated')));
   if(row.preserved)block.append(node('p',row.preserved+' custom waypoint mixes take priority. Enable waypoint updates to change them.','renderWarning'));
   if(row.skipped.length)block.append(node('p','Skipped groups: '+row.skipped.join(', ')));
   const mapped=Object.entries(row.mapped).map(([a,b])=>a+' → '+b);
   if(mapped.length)block.append(node('p',mapped.join(' · ')));
  }
  for(const [name,issue] of Object.entries(row.missing||{})){
   const label=renderSelect(name+' ('+issue+')','match-'+pending.size+'-'+row.id+'-'+block.children.length,
       [['','Skip marker'],...row.markers.map(n=>[n,n])]);
   label.lastChild.onchange=()=>{
    pending.set(label,{id:row.id,name,value:label.lastChild.value});update()
   };
   block.append(label)
  }
  rows.append(block)
 }
 const warning=node('p',(partial?'Partial matches start unchecked. Map missing markers or explicitly include only the matched channels. ':'')+
  (review.publishing?'Stories in published projects sync to Dropbox automatically. ':'')+
  (args.upgrade?'This one-time conversion backs up and replaces each original. Future saves update only settings.':
   args.options.copy?'Copies inherit all dataset links, tags and notes.':'Local backups are kept under Rendering backups.'));
 const confirm=shareOption('renderConfirm',args.options.copy?'Create the selected copies':'Back up and update the selected files');
 const back=renderStep('Change settings',()=>{dialog.close();renderOptions(pics,args)},'quiet');
 renderForm(args.upgrade?'Upgrade HTML stories':'Review rendering',[node('strong','Source · '+source.title),counts,rows,warning,confirm,...(args.upgrade?[]:[back])],'Apply',async()=>{
  if(pending.size){
   for(const {id,name,value} of pending.values()){
    const map=args.manual[id]??=Object.create(null);
    if(value)map[name]=value;else delete map[name]
   }
   const plan=await renderCall('preview',args);
   return ()=>renderReview(pics,source,args,plan)
  }
  const ids=selected();
  if(!ids.length||!confirm.firstChild.checked)throw Error('Select compatible stories and confirm the update.');
  const state=await renderCall('apply',{ids,token:review.token,confirm:true});
  return ()=>renderProgress(state)
 });
 update()
}
function renderProgress(state){
 if(!state.running){refreshPreviews(state);return renderReport(state)}
 if(dialog.open)return;
 const bar=node('progress');bar.max=state.total;
 const message=node('p');message.setAttribute('role','status');
 const cancel=renderStep('Stop after this file',async()=>{
  await renderCall('cancel');cancel.disabled=true;cancel.textContent='Stopping…'
 });
 renderForm('Applying rendering',[bar,message,cancel,node('p','Keep the launcher running. Reopen Rendering to see progress.')],'Run in background',()=>{});
 async function poll(){
  bar.value=state.results.length;
  message.textContent=bar.value+' of '+state.total+' completed · '+state.current;
  if(!state.running){
   refreshPreviews(state);
   if(message.isConnected&&dialog.open){dialog.close();renderReport(state)}
   else{refresh();notify('Rendering completed. See Rendering → Last batch report.')}
   return
  }
  try{state=await renderCall('status');setTimeout(poll,450)}
  catch(e){$('error').textContent=e.message}
 }
 poll()
}
function renderReport(state){
 const good=state.results.filter(r=>r.ok).length;
 const rows=node('div','','renderList');
 for(const r of state.results){
  const row=node('div','','renderItem');
  row.append(node('strong',(r.ok?'Saved · ':'Error · ')+r.title),node('p',r.detail));rows.append(row)
 }
 const summary=good+' saved · '+(state.results.length-good)+' failed · '+(state.total-state.results.length)+' not processed';
 const download=button('Download report',()=>{
  const a=node('a');a.href=URL.createObjectURL(new Blob([[summary,state.publication,...state.results.map(r=>r.title+' — '+r.detail)].join('\n')],{type:'text/plain'}));
  a.download='Mosaic-rendering-report.txt';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),5000)
 });
 renderForm('Batch report',[node('p',summary,'hint'),rows,node('p',state.publication||'Previews refresh while this tab is open.'),download],'Done',()=>{});
 refresh();pollLive()
}
async function renderHistory(){
 const history=await renderCall('history');
 if(!history.length)throw Error('No original files have been updated yet.');
 const list=renderSelect('Most recent backup for each original','restoreFile',history.map(r=>[r.id,r.title+' · '+r.saved.replace('T',' ')]));
 const path=node('p');list.lastChild.onchange=()=>path.textContent=history[list.lastChild.selectedIndex].source;list.lastChild.onchange();
 const confirm=shareOption('restoreConfirm','Restore this file and back up the current version');
 dialog.close();
 renderForm('Restore rendering',[list,path,node('p','Changes to published stories sync automatically. Later external edits block restoration.'),confirm],'Restore file',async()=>{
  if(!confirm.firstChild.checked)throw Error('Confirm restoration.');
  const title=await renderCall('restore',{id:+list.lastChild.value,confirm:true});
  const img=history[list.lastChild.selectedIndex];
  const restored=images.find(p=>p.path===img.source);
  if(restored)refreshPreviews({results:[{id:restored.id,ok:true}]});
  await refresh();notify('Restored '+title)
 })
}
async function reviewRetired(){
 const plan=await renderCall('reviewCleanup');
 if(!plan.files.length)throw Error('No obsolete shared assets are available for cleanup.');
 const list=node('div','','renderList');
 for(const [name,bytes] of plan.files)list.append(node('p',name+' · '+size(bytes)));
 const confirm=shareOption('retireConfirm','Move these files out of Dropbox');
 dialog.close();
 renderForm('Review obsolete files',[node('p',plan.files.length+' files · '+size(plan.size),'hint'),list,
  node('p','Wait until all collaborators have synced. Older offline revisions or direct links may still use these files. Mosaic retains recovery copies on this computer.'),confirm],
  'Move to local recovery',async()=>{
   if(!confirm.firstChild.checked)throw Error('Confirm removal from the shared folder.');
   const result=await renderCall('cleanup',{token:plan.token,confirm:true});
   return ()=>form('Cleanup complete',[node('p','Local recovery folder · '+result.folder)],'Done',()=>{})
  })
}

// Render one story at a time using the trusted Library viewer, never imported scripts.
const thumbnailQueue=new Set();
let buildingPreviews=false;
async function refreshPreviews(state){
 for(const row of state.results)if(row.ok)thumbnailQueue.add(row.id);
 if(buildingPreviews)return;
 buildingPreviews=true;
 try{
  for(const id of thumbnailQueue){
   await new Promise(resolve=>{
    const frame=node('iframe','','renderFrame');
    frame.title='Updating preview';frame.tabIndex=-1;frame.setAttribute('aria-hidden','true');
    function finish(){
     clearTimeout(timer);window.removeEventListener('message',done);frame.remove();resolve()
    }
    function done(e){
     if(e.source===frame.contentWindow&&e.origin===location.origin&&e.data?.preview===id)finish()
    }
    const timer=setTimeout(finish,45000);
    window.addEventListener('message',done);
    frame.src='view/'+id+'/preview-frame';document.body.append(frame)
   });
   thumbnailQueue.delete(id)
  }
  await refresh()
 }finally{buildingPreviews=false}
}
