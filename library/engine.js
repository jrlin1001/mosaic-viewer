// Loaded only in the Library's same-origin viewer, after the export shell
// is captured. Remote pages are parsed as inert data by the viewer.
window.libraryEngine=(()=>{
 let current=null;
 const verified=new Map();
 async function inspect(value,useSource){
  const job=newJob();
  current=null;verified.clear();
  const url=storyURL(value),hash=new URL(value).hash;
  check(url.protocol==='https:','Use a public HTTPS Minerva address.');
  const fallback=cycifSource(url);
  let d,archive=null;
  if(/\.zip$/i.test(url.pathname)){
   const blob=await getBytes(url,job.signal,ZIP_CONTAINER_LIMIT,'ZIP archive');
   await readZip(blob,job.signal,hash,null,(config,entries)=>{d=config;archive=entries});
  }else{
   try{
    ({d}=await fetchExhibit(useSource?fallback:url,job.signal));
   }catch(err){
    if(fallback&&!useSource&&!job.signal.aborted)err.offerSource=true;
    throw err;
   }
  }
  job.signal.throwIfAborted();
  prepareRemote(d,url);
  const opening=minervaOpening(d,hash);
  const source=archive?null:remoteManifest(d,url),p=source?source.p:parse(d);
  const title=String(d.Title||d.Name||d.Stories?.[0]?.Name||p.image.Description||'Minerva story').trim().slice(0,160);
  const levels=[];
  if(archive){
   const dirs=new Set(p.cc.map(c=>c.p));
   for(const key of archive.keys())if(!dirs.has(key.slice(0,key.lastIndexOf('/'))))archive.delete(key);
   check(archive.size===tileCount(p),'Incomplete Minerva ZIP. Use Add images to review the archive locally.');
  }
  for(let z=0;z<=(archive?0:p.m);z++){
   const w=Math.ceil(p.w/2**z),h=Math.ceil(p.h/2**z),count=tileCount(p,z);
   levels.push({label:w.toLocaleString()+' × '+h.toLocaleString()+' px  ·  '+count.toLocaleString()+' tiles',count});
  }
  current={d,p,source,archive,opening,url:resourceName(url)};
  return {title,levels,host:source?.base.origin||url.origin,archive:!!archive,
   layers:p.cc.length,steps:p.wps.length,view:openingSummary(opening,p),
   omitted:!!d.Masks?.length||p.wps.some(w=>Object.keys(w).some(k=>k.startsWith('Vis')))};
 }
 function stream(){
  const {d,source,archive,opening}=current;
  start(clone(d),archive,false,source,true,opening);
 }
 async function save(opts,progress){
  const job=newJob();
  const {source,archive,opening,p,url}=current;
  try{
   let d=clone(current.d),entries=archive;
   if(source){
    ({d,entries}=await downloadPyramid(source,d,opts.level,verified,job.signal,
     (done,count,total)=>progress('Downloading '+done+' of '+count+' tiles · '+(total/1e6).toFixed(1)+' MB',done/count)));
   }
   job.signal.throwIfAborted();
   const steps=clone(p.wps);
   if(opening){
    Object.assign(steps[opening.index],opening.view);
    d.MosaicStart=opening.index;
   }
   d.Title=opts.title;d.Stories=[{Name:d.Title,Waypoints:steps}];
   return await storeStory(d,entries,opts,progress,job,url);
  }catch(e){
   job.abort();throw e;
  }
 }
 async function storeStory(d,entries,opts,progress,job,url){
   // Keep output deterministic when network requests finish in a different order.
   const rows=[...entries.keys()].sort().map(key=>[key,{key,value:entries.get(key)}]);
   const bytes=rows.reduce((sum,[,f])=>sum+f.value.size,0);
   let format=opts.format;
   if(format==='auto')format=bytes<222e6?'html':'zip';
   let blob;
   if(format==='html'){
    check(bytes<=225e6,'Too large for Library HTML. Select ZIP or reduce the resolution.');
    progress('Preparing portable HTML…');
    blob=await embeddedHTML(d,rows,bytes);
    if(blob.size>300e6){
     check(opts.format==='auto','HTML exceeds the 300 MB Library limit. Choose ZIP or a smaller resolution.');
     format='zip';
    }
   }
   job.signal.throwIfAborted();
   if(format==='zip'){
    progress('Preparing the story ZIP…');
    d.MosaicExtensions={};
    const parts=rows.map(([key,f])=>{
     const ext=key.split('.').pop();
     if(ext!=='jpg')d.MosaicExtensions[key.slice(0,-ext.length-1)]=ext;
     return [key,f.value];
    });
    parts.push(['exhibit.json',new Blob([JSON.stringify(d)])],['index.html',new Blob([build({exhibit:d,linked:true})])]);
    blob=await zip(parts);
   }
   job.signal.throwIfAborted();
   progress('Saving '+(blob.size/1e6).toFixed(1)+' MB to the library…',null,true);
   const info={format,title:d.Title,dataset:opts.dataset,...(url?{source:url}:{kind:'ome'}),downloads:opts.downloads};
   const response=await fetch('save-story',{method:'POST',headers:{'Content-Type':'application/octet-stream',
    'X-Mosaic-Story':encodeURIComponent(JSON.stringify(info))},body:blob,signal:job.signal});
   if(!response.ok)throw Error(await response.text());
   return {...await response.json(),rebuilt:d.MosaicReducedTiles||0};
 }
 async function prepareOME(file,opts){
   const src=await readOME(file);
   const jobs=opts.markers.length?opts.markers.map(name=>{
    const p=src.planes.find(p=>p.label===name);
    check(p,'Missing marker '+name+'. Check spelling and case.');return p
   }):src.planes;
   check(jobs.length>0&&jobs.length<=512,'Choose 1 to 512 channels.');
   if(opts.shared||opts.settings?.size){
    for(const p of jobs){
     if(!opts.shared&&!opts.settings.has(p.label))continue;
     check(p.marker&&p.marker===p.label&&src.planes.filter(v=>v.marker===p.marker).length===1,
      'Shared ranges need unique OME marker names. Check '+p.label+'.')
    }
   }
   const groups=[];
   for(let i=0;i<jobs.length;i+=opts.panel){
    const panel=jobs.slice(i,i+opts.panel);
    groups.push({Name:'Panel '+(groups.length+1),Channels:panel.map(p=>p.label),Colors:panel.map(p=>p.color)})
   }
   let factor=opts.factor||1;
   const pixels=()=>Math.ceil(src.w/factor)*Math.ceil(src.h/factor);
   while(pixels()>32e6||pixels()*jobs.length>128e6){
    check(opts.factor!==0,'Full resolution exceeds 32 MP/plane or 128 MP total. Use Auto or fewer markers.');
    factor*=2;check(factor<=2048,'Image too large for browser conversion.');
   }
   const region={x:0,y:0,w:Math.ceil(src.w/factor),h:Math.ceil(src.h/factor)};
   const summary=region.w+' × '+region.h+' px · '+jobs.length+' channels · '+(factor===1?'full resolution':'1/'+factor+' resolution')+
    (src.multiple?' · first series only':'')+(src.mpp?'':' · uncalibrated');
   const plan={jobs,groups,rotation:opts.rotation,first:groups[0].Name,
    waypoints:groups.map(g=>({Name:g.Name,Description:g.Channels.join(' · '),Group:g.Name,MosaicFit:true}))};
   const title=src.name.trim().slice(0,160)||'OME story';
   plan.reference=opts.tissue?(opts.reference||nuclearReference(src.planes)?.label):'';
   if(opts.tissue){
    check(plan.reference,'No DAPI, Hoechst or DNA marker. Specify a tissue reference.');
    check(src.planes.filter(p=>p.marker===plan.reference).length===1,'Missing or ambiguous tissue reference '+plan.reference+'.')
   }
   return {src,plan,region,factor,title,summary}
 }
 async function measure(file,opts,pool,progress){
  const job=newJob();
  const {src,plan,region,factor}=await prepareOME(file,opts);
  const tissue=await scanContrast(src,plan,region,factor,pool,(i,name)=>{
   job.signal.throwIfAborted();progress('Measuring '+name,i/plan.jobs.length)
  });
  return {tissue}
 }
 async function generate(file,opts,progress){
  const job=newJob();
  try{
   const {src,plan,region,factor,title,summary}=await prepareOME(file,opts);
   plan.shared=opts.shared;plan.scanned=opts.scanned;plan.settings=opts.settings;
   const {d,map}=await convertOME(src,plan,region,opts.limits,title,src.mpp*factor,(i,name)=>{
    job.signal.throwIfAborted();
    progress(summary+' · '+name,i/plan.jobs.length)
   },factor);
   job.signal.throwIfAborted();
   const result=await storeStory(d,map,opts,progress,job);
   const t=d.MosaicContrast.Tissue;
   const coverage=t?' · '+(100*t.Included/t.Total).toFixed(1)+'% tissue ('+t.Reference+')':'';
   const ranges=d.Channels.map(c=>c.Name+' · '+c.DisplayWindow.join('–')+' · γ '+c.DisplayGamma+
    ' · '+c.DisplayMethod+(plan.shared?' ('+c.DisplayImages+' images)':''));
   return {...result,ranges,summary:summary+coverage+(plan.shared?' · shared ranges':'')}
  }catch(e){job.abort();throw e}
 }
 return {inspect,stream,save,generate,measure,contrastEditor,contrastSettings,cancel:stopJob,stopStreaming:()=>{pausePlayback();retireStream()}};
})();
