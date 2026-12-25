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
   const info={format,title:d.Title,dataset:opts.dataset,source:url,downloads:opts.downloads};
   const response=await fetch('save-story',{method:'POST',headers:{'Content-Type':'application/octet-stream',
    'X-Mosaic-Story':encodeURIComponent(JSON.stringify(info))},body:blob,signal:job.signal});
   if(!response.ok)throw Error(await response.text());
   return {...await response.json(),rebuilt:d.MosaicReducedTiles||0};
  }catch(e){
   job.abort();throw e;
  }
 }
 return {inspect,stream,save,cancel:stopJob,stopStreaming:()=>{pausePlayback();retireStream()}};
})();
