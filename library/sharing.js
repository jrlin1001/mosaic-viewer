'use strict';

let checkNumber=0;
async function checkShare(){
 const badge=$('shareCount'),ticket=++checkNumber;
 try{
  const state=await api('sharing',{action:'discover'});
  if(ticket===checkNumber){
   badge.textContent=state.path?(state.unlinked?state.unlinked+' unlinked':state.errors?'Check':'Ready'):'';
   $('dropbox').title=state.path||'Choose a synced folder';
  }
  return state;
 }catch(e){
  if(ticket===checkNumber){badge.textContent='Unavailable';$('dropbox').title=e.message}
  return {error:e.message};
 }
}
checkShare();
setInterval(()=>{if(!document.hidden&&!dialog.open)checkShare()},60000);

function shareOption(id,caption,selected=false){
 const label=node('label','','compareCopies'),input=node('input');
 input.id=id;input.type='checkbox';input.checked=selected;
 label.append(input,caption);return label;
}

function connectShare(info,next){
 const folder=storagePicker('Synced folder','dropboxPath',info.dropbox);
 const input=folder.querySelector('input');
 const permission=shareOption('allowPublish','Enable publishing from Mosaic on this computer',info.publish);
 input.oninput=()=>permission.firstChild.checked=false;
 if(info.collaborator)permission.hidden=true;
 const fields=[
  node('p','Choose an existing project folder synced by Dropbox desktop. Make its stories available offline before importing.'),
  folder,permission,
  node('p','Your catalog stays local. Changing folders or publishing permissions stops automatic sync. Dropbox manages folder access.','hint')
 ];
 if(info.dropbox)fields.push(button('Disconnect folder',()=>{
  dialog.close();
  confirmAction('Disconnect Dropbox','Stop checking this folder. Existing files and catalog links will stay in place.','Disconnect',async()=>{
   await api('sharing',{action:'connect',previous:info.dropbox,path:''});
   await checkShare();notify('Dropbox disconnected.');
  });
 },'remove'));
 form('Dropbox folder',fields,'Save folder',async data=>{
  if(!data.dropboxPath.trim())throw Error('Choose a folder.');
  await api('sharing',{action:'connect',previous:info.dropbox,path:data.dropboxPath,publish:permission.firstChild.checked});
  checkShare();
  if(next)return next;
  notify('Folder saved. Open Shared library to sync, or Dropbox for snapshots.');
 });
}

$('dropbox').onclick=async()=>{
 try{
  const info=await api('settings');
  if(dialog.open)return;
  if(!info.dropbox)return connectShare(info);
  const panel=node('div','','sharePanel'),status=node('p','Checking local folder…');
  status.setAttribute('role','status');
  const edit=button(info.collaborator?'Change folder':'Change folder or permissions',()=>{dialog.close();connectShare(info)},'quiet','sliders');
  panel.append(node('strong',info.publish?'Publishing enabled':'Read-only access in Mosaic'),node('p',info.dropbox),status,edit);
  const fields=[panel,button('Set up Shared library',()=>{dialog.close();liveSettings()},'','project'),node('p','Review standalone HTML files and skip duplicates before adding them to your local catalog. Dropbox may download online-only files during the scan.')];
  if(info.publish&&nodes.length){
   const choice=destinations(nodes,byId.has(place)?place:nodes[0].id,false,'Publish a project, folder or dataset','shareCollection');
   const review=button('Review publication',async()=>{
    review.disabled=true;
    try{
     const args={path:info.dropbox,id:choice.lastChild.value};
     const plan=await api('sharing',{...args,action:'review'});
     if(!review.isConnected)return;
     dialog.close();reviewShare(args,plan);
    }catch(e){$('error').textContent=e.message}finally{review.disabled=false}
   },'','cloud');
   fields.push(choice,review);
  }
  form('Dropbox',fields,'Import from folder',()=>{});
  $('save').disabled=true;
  $('form').onsubmit=e=>{
   e.preventDefault();dialog.close();importFolder(info.dropbox);
  };
  const result=await checkShare();
  if(!panel.isConnected||!dialog.open)return;
  status.textContent=result.error||(
   result.path!==info.dropbox?'Folder changed. Reopen Dropbox.':
   result.count+' HTML files · '+result.unlinked+' unlinked'+(result.errors?' · '+result.errors+' unreadable paths':''));
  $('save').disabled=result.path!==info.dropbox;
 }catch(e){notify(e.message)}
};

function reviewShare(args,plan){
 const list=node('div','','shareList');
 for(const [title,collection] of plan.items){
  const row=node('div','','reportRow');
  row.append(node('strong',title),node('span',collection));list.append(row);
 }
 for(const [title,reason] of plan.skipped){
  const row=node('div','','reportRow');
  row.append(node('strong',title),node('span','Skipped · '+reason));list.append(row);
 }
 const tags=shareOption('shareTags','Include catalog tags');
 const notes=shareOption('shareNotes','Include catalog notes, including saved source URLs');
 const progress=node('p','','hint');progress.setAttribute('role','status');
 const fields=[node('p',plan.title+' · '+plan.items.length+' HTML copies · '+size(plan.size)+' · '+plan.skipped.length+' skipped'),
  list,node('p','New snapshot under '+args.path,'sharePath')];
 if(!plan.items.length){
  fields.push(node('p','No available Mosaic HTML stories. Export standalone HTML from the viewer and add it to the collection first.'));
  return form('Review publication',fields,'Done',()=>{});
 }
 fields.push(node('p','Share only trusted HTML. Everyone with folder access may receive complete stories, titles, collection names and available previews. Each dataset link creates a copy.'),
  tags,notes,progress);
 form('Review publication',fields,'Publish copies',async()=>{
  $('cancel').disabled=$('back').disabled=true;dialog.oncancel=e=>e.preventDefault();
  tags.firstChild.disabled=notes.firstChild.disabled=true;
  progress.textContent='Checking copies and creating the search page. Temporary file locks retry automatically. Keep this window open…';
  try{
   const done=await api('sharing',{...args,action:'publish',token:plan.token,tags:tags.firstChild.checked,notes:notes.firstChild.checked});
   checkShare();
   setTimeout(()=>form('Snapshot created',[
    node('p',done.count+' stories saved to the local Dropbox folder.'),
    node('p',done.path,'sharePath'),
    node('p','Wait for Dropbox to finish syncing. Recipients can sync or download the whole folder and open index.html locally.')
   ],'Done',()=>{}),0);
  }finally{
   $('cancel').disabled=$('back').disabled=false;dialog.oncancel=null;
   tags.firstChild.disabled=notes.firstChild.disabled=false;progress.textContent='';
  }
 });
}
