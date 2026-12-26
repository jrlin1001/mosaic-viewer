'use strict';
// A single engine converts one file at a time. Only completed stories are
// posted to the local server, using the same checks as Minerva downloads.
$('batchOME').onclick=()=>{
 const root=node('div');root.id='omeBatch';
 const panel=node('fieldset'),pick=node('div','','row'),columns=node('div','','netColumns');
 const files=node('input'),folder=node('input');
 for(const el of [files,folder]){el.type='file';el.multiple=true;el.hidden=true}
 files.id='omeFiles';files.accept='.tif,.tiff';folder.id='omeFolder';folder.setAttribute('webkitdirectory','');
 const current=selection().filter(p=>p.kind==='OME-TIFF'&&p.status==='Available');
 pick.append(button('Choose files',()=>files.click(),'','plus'),button('Choose folder',()=>folder.click(),'','folder'),files,folder);
 if(current.length)pick.append(button('Use selected ('+current.length+')',()=>choose(current,false,true)));
 const chosen=node('p','Folders include .ome.tif and .ome.tiff files in all subfolders.');chosen.id='omeCount';
 const dataset=destinations(nodes.filter(n=>n.kind==='dataset'),byId.get(place)?.kind==='dataset'?place:null,true,'Add to');
 function select(title,id,options){
  const wrap=node('label',title),el=node('select');el.id=id;
  for(const [value,label] of options)el.add(new Option(label,value));
  wrap.append(el);columns.append(wrap);return el
 }
 columns.append(dataset);
 const format=select('Story format','omeFormat',[['html','Standalone HTML'],['zip','Tiled ZIP']]);
 const resolution=select('Resolution','omeResolution',[[1,'Auto · prefer full'],[0,'Full only · skip oversized'],...[2,4,8,16].map(n=>[n,'Auto · at most 1/'+n])]);
 const group=select('Channels per waypoint','omePanel',[4,1,2,3,5,6,8,12,16].map(n=>[n,n+' per group']));
 const markers=field('Markers in display order (optional)','omeMarkers');
 markers.lastChild.maxLength=5000;markers.lastChild.placeholder='All channels, or exact names such as DNA, CD3, CD45';
 const note=node('p','Auto averages pixels in powers of two to fit 32 MP per plane and 128 MP total. The first series is used. Keep the original TIFFs for analysis.');
 const location=node('p');location.id='omePath';
 panel.append(pick,chosen,columns,markers,note,location);
 const report=node('div'),progress=node('progress'),status=node('p'),summary=node('strong');
 report.id='omeReport';status.id='omeStatus';summary.id='omeSummary';summary.setAttribute('role','status');
 progress.hidden=true;progress.setAttribute('aria-label','Batch progress');
 const frame=node('iframe');frame.hidden=true;frame.title='Local OME conversion';
 const stop=button('Stop batch',()=>{
  stopping=true;stop.disabled=true;status.textContent=writing?'Finishing the current save…':'Stopping…';
  if(!writing)engine.cancel()
 });
 stop.hidden=true;stop.id='omeStop';
 const submit=$('save'),back=$('back'),cancel=$('cancel'),error=$('error');
 let queue=[],engine,settings,stopping=false,writing=false;
 function ready(){submit.disabled=!(queue.length&&engine&&settings)}
 function choose(input,recursive,linked=false){
  const list=Array.from(input);
  queue=list.map(f=>({name:linked?f.path.split(/[\\/]/).pop():f.webkitRelativePath||f.name,file:f,linked}))
   .filter(r=>(recursive?/\.ome\.tiff?$/i:/\.tiff?$/i).test(r.name)).sort((a,b)=>a.name.localeCompare(b.name));
  chosen.textContent=queue.length+' TIFFs · '+(list.length-queue.length)+' ignored'+(queue.length?' · '+queue[0].name+(queue.length>1?' …':''):'');
  files.value=folder.value='';ready()
 }
 files.onchange=()=>choose(files.files,false);folder.onchange=()=>choose(folder.files,true);
 frame.onload=()=>{
  engine=frame.contentWindow.libraryEngine;
  if(!engine?.generate){engine=null;error.textContent='Restart with the bundled Viewer 2.4.0.'}
  ready()
 };
 frame.src='engine';
 root.append(node('p','Create one offline story per OME-TIFF, with a waypoint for each channel group.'),panel,summary,progress,status,stop,report,frame);
 form('Batch OME-TIFF',[root],'Generate stories',()=>{});
 ready();
 api('settings').then(s=>{
  if(!root.isConnected)return;
  settings=s;location.textContent='Save to '+s.downloads;ready()
 }).catch(e=>{if(root.isConnected)error.textContent=e.message});
 dialog.addEventListener('close',()=>{frame.remove();back.textContent='Cancel';dialog.oncancel=null},{once:true});
 $('form').onsubmit=async e=>{
  e.preventDefault();
  if(submit.disabled)return;
  const opts={dataset:dataset.lastChild.value,format:format.value,downloads:settings.downloads,
   factor:Number(resolution.value),panel:Number(group.value),rotation:0,
   markers:[...new Set(markers.lastChild.value.split(',').map(n=>n.trim()).filter(Boolean))]};
  stopping=false;error.textContent='';report.replaceChildren();summary.textContent='';
  dialog.oncancel=e=>e.preventDefault();
  panel.disabled=back.disabled=cancel.disabled=submit.disabled=true;
  progress.hidden=stop.hidden=stop.disabled=false;progress.value=0;progress.max=queue.length;
  let saved=0,reused=0,failed=0,done=0;
  const previews=[];
  try{
   for(const item of queue){
    if(stopping)break;
    const prefix=(done+1)+' / '+queue.length+' · '+item.name+' · ';
    writing=false;status.textContent=prefix+'Reading OME metadata…';
    const row=node('div');
    try{
     let file=item.file;
     if(item.linked){
      if(file.bytes>512e6)throw Error('For files over 512 MB use Choose files for direct disk access.');
      const response=await fetch('view/'+file.id+'/source');
      if(!response.ok)throw Error(await response.text());
      file=new File([await response.blob()],item.name)
     }
     if(stopping)break;
     const result=await engine.generate(file,opts,(msg,fraction,saving=false)=>{
      writing=saving;
      if(stopping&&!saving)throw Error('Stopped');
      status.textContent=prefix+msg;
      if(fraction!=null)progress.value=done+fraction
     });
     if(result.reused)reused++;else saved++;
     if(opts.format==='html'&&!result.reused)previews.push({id:result.id,ok:true});
     row.textContent=(result.reused?'Reused':'Created')+' · '+item.name+' · '+result.summary
    }catch(err){
     if(stopping&&!writing)break;
     failed++;row.className='omeFailure';row.textContent='Failed · '+item.name+' · '+err.message
    }
    report.append(row);report.scrollTop=report.scrollHeight;progress.value=++done
   }
   summary.textContent=saved+' created · '+reused+' reused · '+failed+' failed · '+(queue.length-done)+' unprocessed';
   if(saved||reused){place=opts.dataset||'all';resetSelection();$('search').value='';await refresh()}
   if(previews.length)refreshPreviews({results:previews})
  }catch(err){error.textContent=err.message}
  finally{
   status.textContent=stopping?'Batch stopped. Completed stories were kept.':'';
   stop.hidden=progress.hidden=true;back.textContent='Close';
   dialog.oncancel=null;panel.disabled=back.disabled=cancel.disabled=submit.disabled=false
  }
 };
};
