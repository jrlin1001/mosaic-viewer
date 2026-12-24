// Remote mode is opt-in. No URLs from project metadata are fetched on startup.
let remote=null,requestJob=null;
const networkHint='Check the URL and network. The server must allow cross-origin browser reads (CORS). If it does not, open a local Minerva folder or ZIP.';
function stopJob(){
 if(requestJob)requestJob.abort();
 requestJob=null;
}
function newJob(){
 stopJob();
 requestJob=new AbortController();
 return requestJob;
}
function publicURL(value){
 let u;
 try{u=new URL(value)}catch{throw Error('Enter a complete HTTPS address.')}
 const dev=u.protocol==='http:'&&['localhost','127.0.0.1'].includes(u.hostname);
 check((u.protocol==='https:'||dev)&&!u.username&&!u.password,'Use a public HTTPS URL without a username or password.');
 u.hash='';
 return u;
}
function storyURL(value){
 let u=publicURL(value.trim());
 const explicit=u.searchParams.get('exhibit');
 if(explicit){
  const resolved=publicURL(new URL(explicit,u).href);
  check(resolved.origin===u.origin,'Paste the full exhibit.json address from the other host directly.');
  return resolved;
 }
 if(!/\.(?:json|zip)$/i.test(u.pathname)){
  if(/\.html?$/i.test(u.pathname))u.pathname=u.pathname.slice(0,u.pathname.lastIndexOf('/')+1);
  if(!u.pathname.endsWith('/'))u.pathname+='/';
  u=new URL('exhibit.json',u);
 }
 return u;
}
async function getBytes(url,signal,limit,description){
 const ctl=new AbortController();
 const abort=()=>ctl.abort();
 if(signal.aborted)abort();
 signal.addEventListener('abort',abort,{once:true});
 const timer=setTimeout(abort,limit>32e6?120000:30000);
 try{
  const response=await fetch(url,{signal:ctl.signal,mode:'cors',credentials:'omit',referrerPolicy:'no-referrer',redirect:'error'});
  check(response.ok,description+' returned HTTP '+response.status+'. '+(response.status===404?'Check the file location.':'Use a public, directly readable URL.'));
  check(+(response.headers.get('Content-Length')||0)<=limit,description+' exceeds the '+limit/1e6+' MB limit. Open a local folder instead.');
  const reader=response.body.getReader(),parts=[];
  let size=0;
  while(true){
   const {done,value}=await reader.read();
   if(done)break;
   size+=value.byteLength;
   if(size>limit){ctl.abort();throw Error(description+' is too large. Use a local copy.')}
   parts.push(value);
  }
  return new Blob(parts);
 }catch(e){
  if(signal.aborted)throw new DOMException('Canceled','AbortError');
  if(e.name==='AbortError')throw Error(description+' timed out. Try a smaller download or use a local copy.');
  if(e instanceof TypeError)throw Error('Could not read '+description+'. '+networkHint+' Use the final URL without redirects.');
  throw e;
 }finally{
  clearTimeout(timer);signal.removeEventListener('abort',abort);
 }
}
function remoteManifest(d,url){
 check(d?.Images?.length===1,'Expected a published single-image Minerva exhibit. Use a .story.json file with its TIFF under Open.');
 const image=d.Images[0],base=new URL(image.Path||'.',url);
 publicURL(base.href);
 check(url.protocol!=='https:'||base.protocol==='https:', 'HTTPS stories need an HTTPS tile host.');
 check(!base.search&&!base.hash,'Use a direct, public tile directory without a query or fragment.');
 if(!base.pathname.endsWith('/'))base.pathname+='/';
 // Keep the hosting address out of the embedded image path and offline packages.
 image.Path='images';
 const formats=new Map();
 for(const layer of [...(d.Channels||[]),...(d.Groups||[])]){
  if(!layer.Path)continue;
  const folder=String(layer.Path).replace(/^\.\//,'').replace(/\/$/,'');
  check(folder&&!folder.startsWith('/')&&clean(folder)===folder,'Use an exhibit with relative layer directories.');
  const format=String(layer.Format||image.Format||'jpg').toLowerCase().replace(/^\./,'');
  check(['jpg','jpeg','png','webp'].includes(format),'Unsupported image format '+format);
  formats.set('images/'+folder,format);
 }
 const p=parse(d);
 check(p.u<=8192&&p.v<=8192&&p.w<=1e8&&p.h<=1e8&&p.cc.length<=1024,'Unsupported image or channel dimensions.');
 check(p.cc.every(c=>formats.has(c.p)),'Each remote layer needs a tile directory.');
 const overview=tileCount(p,0,p.m);
 check(overview<=4096&&overview*p.u*p.v<=1e9,'The image pyramid is missing overview levels. Open this story as a local folder.');
 return {p,base,formats};
}
function tileCount(p,from=0,only=null){
 let n=0;
 for(let z=only??from;z<=(only??p.m);z++)
  n+=Math.ceil(p.w/(p.u*2**z))*Math.ceil(p.h/(p.v*2**z));
 return n*p.cc.length;
}
function tileAddress(source,key){
 const folder=key.slice(0,key.lastIndexOf('/'));
 const ext=source.formats.get(folder);
 check(ext&&key.startsWith('images/'),'Unknown tile path.');
 const rel=key.slice(7).split('/').map(encodeURIComponent).join('/')+'.'+ext;
 return new URL(rel,source.base);
}
async function getRaster(source,key,signal){
 const blob=await getBytes(tileAddress(source,key),signal,32e6,'Image tile');
 const bytes=new Uint8Array(await blob.slice(0,12).arrayBuffer());
 const type=bytes[0]===255&&bytes[1]===216?'jpeg':bytes[0]===137&&bytes[1]===80?'png':
  String.fromCharCode(...bytes.slice(0,4))==='RIFF'&&String.fromCharCode(...bytes.slice(8))==='WEBP'?'webp':null;
 check(type,'The image server did not return a JPEG, PNG or WebP tile.');
 return blob.slice(0,blob.size,'image/'+type);
}
function retireStream(){
 if(!remote)return;
 remote.controller.abort();remote.queue=[];remote=null;
}
function streamTile(key,rec,render){
 const source=remote;
 source.queue.push({key,rec,render});
 function next(){
  if(source!==remote||source.active>=6)return;
  while(source.queue.length){
   const job=source.queue.shift();
   if(job.rec.frame!==drawID||cache.get(job.key)!==job.rec){
    if(cache.get(job.key)===job.rec)cache.delete(job.key);
    continue;
   }
   source.active++;
   getRaster(source,job.key,source.controller.signal).then(blob=>{
    if(remote===source&&cache.get(job.key)===job.rec)job.render(URL.createObjectURL(blob));
   }).catch(error=>{
    if(remote!==source)return;
    job.rec.state=-1;
    source.error=error.message;
    redraw();
   }).finally(()=>{source.active--;next()});
   break;
  }
 }
 next();
}
function urlInput(){
 return '<form id="fetchForm"><label for="storyURL">Public Minerva story URL</label><div class="row"><input type="url" required id="storyURL" autocomplete="off" placeholder="https://example.org/story/" class="grow"><button class="primary" id="inspectURL">'+icon('link')+'Fetch story</button></div></form>'+
 '<p class="muted">Paste a story directory, index.html, exhibit.json or ZIP URL. The host must allow browser access. Only public content is supported.</p>'+
 '<div id="remoteReview" aria-live="polite"></div>';
}
function wireURL(){
 const form=$('fetchForm'),input=$('storyURL'),review=$('remoteReview'),btn=$('inspectURL');
 input.oninput=()=>{stopJob();review.replaceChildren();btn.disabled=false;put('error','')};
 form.onsubmit=async event=>{
  event.preventDefault();put('error','');review.replaceChildren();
  const job=newJob();
  try{
   const url=storyURL(input.value),archive=/\.zip$/i.test(url.pathname);
   btn.disabled=true;
   review.innerHTML='<div class="row pending"><progress class="grow"></progress><button id="stopFetch">Cancel</button></div>';
   $('stopFetch').onclick=()=>{stopJob();review.replaceChildren();btn.disabled=false};
   const blob=await getBytes(url,job.signal,archive?256e6:16e6,archive?'ZIP archive':'story manifest');
   if(job.signal.aborted)return;
   if(archive){
    await readZip(blob,job.signal);return;
   }
   let d;
   try{d=JSON.parse(await blob.text())}catch{throw Error('Expected exhibit.json. Paste its direct URL or use a published ZIP.')}
   if(job.signal.aborted)return;
   const src=remoteManifest(d,url),p=src.p;
   review.innerHTML='<div class="review"><div class="eyebrow">Story found</div><h3 id="remoteTitle"></h3><p id="remoteStats"></p><p id="host" class="muted"></p><div id="remoteWarnings"></div><div class="row actions"><button class="primary" id="streamStory">'+icon('eye')+'Stream story</button><button id="offlineStory">'+icon('export')+'Make offline copy</button></div></div>';
   put('remoteTitle',String(d.Title||d.Stories?.[0]?.Name||p.image.Description||'Minerva story'));
   put('remoteStats',p.w.toLocaleString()+' × '+p.h.toLocaleString()+' px · '+p.cc.length+' layers · '+p.wps.length+' waypoints');
   put('host','Tiles from '+src.base.origin+' · '+tileCount(p).toLocaleString()+' files at full resolution');
   const warnings=[];
   if(src.base.origin!==url.origin)warnings.push('The tiles are served by a different host. Check the address before loading.');
   if(d.Masks?.length||p.wps.some(w=>w.Lensing||Object.keys(w).some(k=>k.startsWith('Vis'))))warnings.push('Masks, lenses and plots are omitted.');
   put('remoteWarnings',warnings.join(' '));
   $('streamStory').onclick=()=>{try{start(d,null,false,src)}catch(e){problem(e)}};
   $('offlineStory').onclick=()=>offlinePanel(src,d,false);
  }catch(error){
   if(!job.signal.aborted){review.replaceChildren();problem(error)}
  }finally{
   if(requestJob===job){requestJob=null;btn.disabled=false}
  }
 };
}
function offlinePanel(source,manifestData,exportAfter){
 const p=source.p;
 modal('Make offline copy','<p>Choose a resolution to download every layer and waypoint. Smaller images keep the same field of view.</p>'+
  '<label>Highest resolution<select id="resolution"></select></label><p class="muted" id="downloadFrom"></p>'+
  '<progress id="transfer" hidden></progress><p id="transferText" role="status"></p><div class="row spread"><button id="cancelCopy">Cancel</button><button class="primary" id="downloadTiles">Download tiles</button></div>');
 const picker=$('resolution'),btn=$('downloadTiles'),bar=$('transfer');
 for(let z=0;z<=p.m;z++){
  const count=tileCount(p,z),factor=2**z;
  const opt=new Option(Math.ceil(p.w/factor).toLocaleString()+' × '+Math.ceil(p.h/factor).toLocaleString()+' px  ·  '+count.toLocaleString()+' tiles',z);
  opt.disabled=count>=65000;picker.add(opt)
 }
 picker.selectedIndex=[...picker.options].findIndex(o=>!o.disabled);
 btn.disabled=picker.selectedIndex<0;
 put('downloadFrom','Tile host • '+source.base.origin+'\nChoose a smaller resolution if you exceed 100 MB for HTML or 700 MB for ZIP. Missing or blocked tiles stop the transfer.');
 $('cancelCopy').onclick=()=>$('dlg').close();
 btn.onclick=async()=>{
  const job=newJob(),from=Number(picker.value),count=tileCount(p,from);
  btn.disabled=picker.disabled=true;bar.hidden=false;bar.value=0;bar.max=count;
  put('transferText','Downloading…');put('error','');
  let done=0,total=0;
  try{
   const entries=new Map(),d=clone(manifestData),image=d.Images[0],factor=2**from;
   image.Width=Math.ceil(p.w/factor);image.Height=Math.ceil(p.h/factor);image.MaxLevel=p.m-from;
   if(d.PixelsPerMicron>0)d.PixelsPerMicron/=factor;
   delete d.MosaicExtensions;
   function* keys(){
    for(let z=p.m;z>=from;z--)for(const c of p.cc){
     const nx=Math.ceil(p.w/(p.u*2**z)),ny=Math.ceil(p.h/(p.v*2**z));
     for(let y=0;y<ny;y++)for(let x=0;x<nx;x++)
      yield [c.p+'/'+z+'_'+x+'_'+y,c.p+'/'+(z-from)+'_'+x+'_'+y+'.'+source.formats.get(c.p)];
    }
   }
   const tasks=keys();
   async function worker(){
    for(const [key,dest] of tasks){
     if(job.signal.aborted)return;
     const value=await getRaster(source,key,job.signal);
     if(job.signal.aborted)return;
     const bitmap=await createImageBitmap(value).catch(()=>{throw Error('A tile could not be decoded. Check the source images.')});
     const valid=bitmap.width<=p.u&&bitmap.height<=p.v;
     bitmap.close();
     check(valid,'A tile is larger than the dimensions specified by the exhibit.');
     if(job.signal.aborted)return;
     total+=value.size;
     check(total<700e6,'Download exceeded 700 MB. Select a lower resolution.');
     entries.set(dest,value);bar.value=++done;
     put('transferText',done.toLocaleString()+' of '+count.toLocaleString()+' tiles · '+(total/1e6).toFixed(1)+' MB');
    }
   }
   await Promise.all(Array.from({length:4},worker));
   if(job.signal.aborted)return;
   check(entries.size===count,'Incomplete download. Select a smaller resolution or use a local exhibit.');
   requestJob=null;
   const selected=exportAfter?index:0;
   if(!start(d,entries,false,null,exportAfter)){$('dlg').close();return}
   if(selected)visit(selected);
   changed=true;
   if(exportAfter)$('export').click();
   else say('Offline copy ready. Use Export story to save it.');
  }catch(e){
   if(job.signal.aborted)return;
   stopJob();problem(e);bar.hidden=true;btn.disabled=picker.disabled=false;
   put('transferText','Download stopped. Your previous story is unchanged.');
  }
 };
}
