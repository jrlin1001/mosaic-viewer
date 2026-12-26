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
 const basis=select('Contrast pixels','omeBasis',[['all','All pixels'],['tissue','Tissue only']]);
 const scope=select('Rendering ranges','omeScope',[['image','Per image'],['shared','Shared by marker']]);
 const reference=field('Tissue reference (optional)','omeReference');
 reference.lastChild.placeholder='Auto-detect DAPI, Hoechst or DNA';reference.hidden=true;
 const advanced=node('details'),percent=node('div','','netColumns');
 advanced.append(node('summary','Contrast percentiles'),percent);
 const limits=['Low %','High %'].map((label,i)=>{
  const wrap=field(label,'omePercent'+i,i?'99.9':'1'),input=wrap.lastChild;
  input.type='number';input.min=0;input.max=100;input.step='any';input.required=true;
  percent.append(wrap);return input
 });
 const histogram=node('div','','contrastEditor'),description=node('p');
 const preview=button('Preview histogram',()=>run(true));preview.id='omePreview';
 let measured=null,validatePreview;
 const edits=new Map();
 function invalidate(){
  const lost=edits.size>0;
  measured=null;validatePreview=null;edits.clear();histogram.replaceChildren();
  if(root.isConnected){summary.textContent='';report.replaceChildren();status.textContent='';error.textContent=''}
  reference.hidden=basis.value!=='tissue';
  description.textContent=(lost?'Inputs changed. Manual ranges cleared. ':'')+(scope.value==='shared'?
   'Pool pixels from all eligible slides by exact marker name. Preview scans the batch before writing any stories.':
   'Preview uses the first eligible image. Manual edits apply to matching markers across the batch. Other markers use their own image.');
 }
 for(const input of [basis,scope,resolution,markers.lastChild,reference.lastChild,...limits])input.oninput=invalidate;
 invalidate();
 const note=node('p','Auto averages pixels in powers of two to fit 32 MP per plane and 128 MP total. The first series is used. Keep the original TIFFs for analysis.');
 const location=node('p');location.id='omePath';
 panel.append(pick,chosen,columns,reference,markers,advanced,description,preview,histogram,note,location);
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
 function ready(){preview.disabled=submit.disabled=!(queue.length&&engine&&settings)}
 function choose(input,recursive,linked=false){
  invalidate();
  const list=Array.from(input);
  queue=list.map(f=>({name:linked?f.path.split(/[\\/]/).pop():f.webkitRelativePath||f.name,file:f,linked}))
   .filter(r=>(recursive?/\.ome\.tiff?$/i:/\.tiff?$/i).test(r.name)).sort((a,b)=>a.name.localeCompare(b.name));
  chosen.textContent=queue.length+' TIFFs · '+(list.length-queue.length)+' ignored'+(queue.length?' · '+queue[0].name+(queue.length>1?' …':''):'');
  files.value=folder.value='';ready()
 }
 files.onchange=()=>choose(files.files,false);folder.onchange=()=>choose(folder.files,true);
 frame.onload=()=>{
  engine=frame.contentWindow.libraryEngine;
  if(!engine?.measure){engine=null;error.textContent='Restart with the bundled Viewer 2.5.0.'}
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
 dialog.addEventListener('close',()=>{measured=null;validatePreview=null;histogram.replaceChildren();queue=[];frame.remove();back.textContent='Cancel';dialog.oncancel=null},{once:true});
 async function inputFile(item){
  if(!item.linked)return item.file;
  if(item.file.bytes>512e6)throw Error('For files over 512 MB use Choose files for direct disk access.');
  const response=await fetch('view/'+item.file.id+'/source');
  if(!response.ok)throw Error(await response.text());
  return new File([await response.blob()],item.name)
 }
 $('form').onsubmit=e=>{e.preventDefault();run(false)};
 async function run(review){
  if(submit.disabled)return;
  const [lo,hi]=limits.map(el=>el.valueAsNumber);
  if(!(lo>=0&&hi<=100&&lo<hi)){
   advanced.open=true;error.textContent='Enter percentiles with 0 ≤ low < high ≤ 100.';return
  }
  try{validatePreview?.()}catch(err){error.textContent=err.message;return}
  const opts={dataset:dataset.lastChild.value,format:format.value,downloads:settings.downloads,
   tissue:basis.value==='tissue',shared:scope.value==='shared',limits:[lo,hi],
   reference:reference.lastChild.value.trim(),factor:Number(resolution.value),panel:Number(group.value),rotation:0,
   markers:[...new Set(markers.lastChild.value.split(',').map(n=>n.trim()).filter(Boolean))]};
  stopping=false;error.textContent='';report.replaceChildren();summary.textContent='';
  dialog.oncancel=e=>e.preventDefault();
  panel.disabled=back.disabled=cancel.disabled=submit.disabled=true;
  progress.hidden=stop.hidden=stop.disabled=false;progress.value=0;progress.max=queue.length;
  let saved=0,reused=0,failed=0,done=0;
  const previews=[];
  try{
   if(review||(opts.shared&&!measured)){
    const pool=new Map(),records=new Map(),failures=new Map();
    for(const [i,item] of queue.entries()){
     writing=false;
     if(stopping)break;
     const prefix=(i+1)+' / '+queue.length+' · '+item.name+' · ';
     status.textContent=prefix+'Reading metadata…';
     try{
      const file=await inputFile(item);
      if(stopping)break;
      const result=await engine.measure(file,opts,pool,(msg,fraction)=>{
       if(stopping)throw Error('Stopped');
       status.textContent=prefix+msg;progress.value=i+fraction
      });
      records.set(item,result);
      if(!opts.shared)break
     }catch(err){
      if(stopping)break;
      failures.set(item,err.message);
      if(review)report.append(node('div','Excluded · '+item.name+' · '+err.message,'omeFailure'))
     }
    }
    if(stopping)return;
    measured={pool,records,failures};
    if(review){
     if(!pool.size){
      histogram.replaceChildren();validatePreview=null;edits.clear();measured=null;
      throw Error('No eligible images. Check the report and contrast settings.')
     }
     validatePreview=engine.contrastEditor(histogram,pool,opts.limits,edits);
     summary.textContent=records.size+' measured · '+failures.size+' excluded';
     histogram.scrollIntoView({block:'nearest'});return
    }
    progress.value=0
   }
   opts.settings=engine.contrastSettings(measured?.pool||new Map(),opts.limits,edits,opts.shared);
   for(const item of queue){
    if(stopping)break;
    const prefix=(done+1)+' / '+queue.length+' · '+item.name+' · ';
    writing=false;status.textContent=prefix+'Reading OME metadata…';
    const row=node('div');
    try{
     if(opts.shared&&measured.failures.has(item))throw Error(measured.failures.get(item));
     opts.scanned=opts.shared?measured.records.get(item):null;
     const file=await inputFile(item);
     if(stopping)break;
     const result=await engine.generate(file,opts,(msg,fraction,saving=false)=>{
      writing=saving;
      if(stopping&&!saving)throw Error('Stopped');
      status.textContent=prefix+msg;
      if(fraction!=null)progress.value=done+fraction
     });
     if(result.reused)reused++;else saved++;
     if(opts.format==='html'&&!result.reused)previews.push({id:result.id,ok:true});
     row.textContent=(result.reused?'Reused':'Created')+' · '+item.name+' · '+result.summary;
     const detail=node('details');
     detail.append(node('summary','Display ranges'),node('p',result.ranges.join('\n')));
     row.append(detail)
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
   writing=false;status.textContent=stopping?'Batch stopped. Completed stories were kept.':'';
   stop.hidden=progress.hidden=true;back.textContent='Close';
   dialog.oncancel=null;panel.disabled=back.disabled=cancel.disabled=submit.disabled=false
  }
 };
};
