'use strict';
let liveInfo={}, liveTicket=0;
function syncCount(n,one,many=one+'s'){
 return n+' '+(n===1?one:many);
}
function describeSync(info){
 if(info.busy)return 'Syncing…';
 if(info.error)return info.error;
 if(!info.role)return 'Not connected';
 const last=info.checked?new Date(info.checked).toLocaleTimeString():'Pending';
 return 'Revision '+info.revision+' · '+syncCount(info.count||0,'story','stories')+' · '+last+
  (info.skipped?' · '+syncCount(info.skipped,'unsupported file')+' skipped':'');
}
async function switchLibrary(shared){
 sharedMode=shared;
 document.body.classList.toggle('replica',shared);
 $('liveBar').hidden=!shared;
 $('liveLibrary').classList.toggle('selected',shared);
 closeMenu();resetSelection();place='all';$('search').value='';
 await refresh();
}
async function pollLive(first=false){
 const ticket=++liveTicket;
 try{
  const next=await api('live');
  if(ticket!==liveTicket)return;
  const changed=next.library!==liveInfo.library||next.revision!==liveInfo.revision||next.error!==liveInfo.error;
  const firstComplete=liveInfo.role==='follow'&&!liveInfo.revision&&next.revision;
  liveInfo=next;
  document.body.classList.toggle('collaborator',next.collaborator);
  const status=$('liveStatus');
  status.hidden=!next.role;
  status.textContent=next.busy?'Syncing…':next.error?'Check sync':(next.role==='publish'?'Publishing':'Following')+' · r'+next.revision;
  status.title=describeSync(next);status.classList.toggle('syncError',!!next.error);
  $('liveCaption').textContent=describeSync(next);
  $('liveAccess').textContent=next.editable?'Shared editing':'Read only';
  $('syncNow').disabled=next.busy;
  if(!next.role&&sharedMode)return switchLibrary(false);
  if((first||firstComplete)&&next.role==='follow'&&next.revision&&!dialog.open)return switchLibrary(true);
  if(changed&&sharedMode&&!dialog.open)await refresh();
 }catch(e){$('liveCaption').textContent=e.message}
}
async function liveAction(args){
 const save=$('save');
 $('cancel').disabled=$('back').disabled=true;
 dialog.oncancel=e=>e.preventDefault();
 const label=save.textContent;
 save.textContent='Syncing…';
 try{
  await api('live',args);
  return async()=>{
   await pollLive();
   await switchLibrary(args.action!=='stop'&&!!liveInfo.revision);
   if(args.action==='stop')notify('Sync stopped. Published files stay in the shared folder.');
  };
 }catch(e){
  await pollLive();
  if(args.action==='follow'&&liveInfo.role==='follow'&&!liveInfo.revision){
   return ()=>notify(e.message+' Mosaic will retry automatically.');
  }
  throw e;
 }finally{
  $('cancel').disabled=$('back').disabled=false;dialog.oncancel=null;
  save.textContent=label;
 }
}
async function liveSettings(){
 try{
  const [info,current]=await Promise.all([api('settings'),api('live')]);
  if(dialog.open)return;
  if(!info.dropbox)return connectShare(info,liveSettings);
  const panel=node('div','','sharePanel');
  panel.append(node('strong',current.role==='publish'?'Publishing automatically':current.role==='follow'?'Following automatically':'Shared folder'),
   node('p',info.dropbox),node('p',current.role?describeSync(current):'One publisher · Read-only collaborators'));
  const fields=[panel];
  if(current.role){
   fields.push(button('Stop sync',()=>{
    dialog.close();
    confirmAction('Stop sync','Remove this computer’s shared view and stop automatic updates? Your local records and all published files will stay in place.','Stop sync',()=>liveAction({action:'stop'}));
   },'remove'));
  }
  if(!info.publish||info.collaborator||current.role==='follow'){
   fields.push(node('p','Follow the publisher’s projects, folders, datasets and metadata. Mosaic checks every 30 seconds while the launcher runs. Your personal catalog stays separate.'));
   if(!info.collaborator&&!current.role)fields.push(button('Enable publishing in Dropbox…',()=>{dialog.close();connectShare(info,liveSettings)},'quiet'));
   form('Shared library',fields,current.role?'Sync now':'Follow library',()=>liveAction({action:current.role?'sync':'follow',path:info.dropbox}));
   return;
  }
  const state=await api('state');
  if(dialog.open)return;
  const projects=state.nodes.filter(n=>n.kind==='project');
  if(!projects.length){
   fields.push(node('p','Create a local project and add standalone Mosaic HTML stories to a dataset first.'));
   return form('Shared library',fields,'Done',()=>{});
  }
  const choices=node('div','','syncProjects');
  const all=shareOption('shareAll','Select all current projects');
  const options=projects.map(p=>{
   const option=shareOption('share-'+p.id,p.name,current.projects?.includes(p.id)||false);
   option.firstChild.value=p.id;choices.append(option);return option.firstChild;
  });
  const selected=()=>options.filter(o=>o.checked).map(o=>o.value);
  const report=node('p','','hint');
  function update(){
   const active=new Set(selected());
   const allInput=all.firstChild;
   allInput.checked=active.size===options.length;
   allInput.indeterminate=active.size>0&&!allInput.checked;
   const parent=new Map(state.nodes.map(n=>[n.id,n.parent]));
   const inside=id=>{while(parent.get(id))id=parent.get(id);return active.has(id)};
   const linked=state.images.filter(im=>im.datasets.some(inside));
   const stories=linked.filter(im=>im.kind==='Mosaic HTML'&&im.bytes<=300e6);
   report.textContent=syncCount(active.size,'project')+' · '+syncCount(stories.length,'HTML story','HTML stories')+' · '+syncCount(linked.length-stories.length,'unsupported file')+' skipped. New projects require selection.';
  }
  all.onchange=()=>{for(const o of options)o.checked=all.firstChild.checked;update()};
  choices.onchange=update;update();
  const tags=shareOption('liveTags','Include tags',current.tags);
  const notes=shareOption('liveNotes','Include notes and saved source URLs',current.notes);
  const consent=shareOption('liveConsent','Automatically share current and future HTML stories in the selected projects.');
  const edit=shareOption('liveEdit','Allow contributors to update master settings',current.editable);
  fields.push(all,choices,report,tags,notes,edit,
   node('p','Shared editing requires Library 0.9 on every computer. Upgrade older HTML first. A master in Stories becomes the shared original. Edit it from Shared library. Later changes to personal originals stay private. Turning editing off keeps these masters and blocks new shared edits.'),
   node('p','Every 30 seconds Mosaic shares names, dataset links, titles, image details, previews and complete stories. Anyone with folder access may receive them. Removing a link leaves previously shared files in Dropbox.'),consent);
  form('Shared library',fields,current.role?'Update sharing':'Start publishing',()=>{
   if(!selected().length||!consent.firstChild.checked)throw Error('Choose projects and confirm automatic sharing.');
   return liveAction({action:'publish',path:info.dropbox,projects:selected(),editable:edit.firstChild.checked,tags:tags.firstChild.checked,notes:notes.firstChild.checked,confirm:true});
  });
 }catch(e){notify(e.message)}
}
$('liveLibrary').onclick=async()=>{
 await pollLive();
 if(!liveInfo.role||!liveInfo.revision||sharedMode)return liveSettings();
 await switchLibrary(true);
};
$('myLibrary').onclick=()=>switchLibrary(false);
$('manageLive').onclick=$('liveStatus').onclick=liveSettings;
$('syncNow').onclick=async()=>{
 $('syncNow').disabled=true;$('liveCaption').textContent='Syncing…';
 try{await api('live',{action:'sync'})}catch(e){notify(e.message)}
 finally{await pollLive();if(sharedMode)await refresh()}
};
pollLive(true);
setInterval(()=>{if(!document.hidden&&!dialog.open)pollLive()},4000);
