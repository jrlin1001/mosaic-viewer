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
 if(!/\.(?:html?|json|zip)$/i.test(u.pathname)){
  if(!u.pathname.endsWith('/'))u.pathname+='/';
  u=new URL('exhibit.json',u);
 }
 return u;
}
// Treat external HTML as text. No script execution, DOM insertion, or asset loading.
function embeddedExhibit(html){
 const tag=/<script\b[^>]*>/ig,end=/<\/script\s*>/ig;
 const field=/(?:\bexhibit\b|["']exhibit["'])\s*[:=]\s*(?=\{)/ig;
 const isExhibit=d=>Array.isArray(d?.Images)&&Array.isArray(d?.Groups);
 let open,found=null;
 function consider(json){
  let data;
  try{data=JSON.parse(json)}catch{return}
  if(!isExhibit(data))data=data?.exhibit;
  if(!isExhibit(data))return;
  check(!found,'Multiple embedded exhibits found. Paste a direct JSON address for one story.');
  found=data;
 }
 while((open=tag.exec(html))){
  end.lastIndex=tag.lastIndex;
  const close=end.exec(html);
  if(!close)break;
  const body=html.slice(tag.lastIndex,close.index).trim();
  tag.lastIndex=end.lastIndex;
  if(!body)continue;
  if(body.startsWith('{')&&body.endsWith('}')){
   consider(body);
   continue;
  }
  field.lastIndex=0;
  while(field.exec(body)){
   // Isolate one JSON object, skipping quoted braces and escaped quotes.
   const begin=field.lastIndex;
   let quoted=false,depth=0,i=begin;
   for(;i<body.length;i++){
    const c=body[i];
    if(quoted&&c==='\\'){i++;continue}
    if(c==='"')quoted=!quoted;
    if(quoted)continue;
    if(c==='{')depth++;
    if(c==='}'&&--depth===0){consider(body.slice(begin,i+1));break}
   }
   field.lastIndex=i+1;
  }
 }
 return found;
}

// Minerva numbers nonempty stories from 1 after its generated introduction.
// Apply the URL as a temporary view, leaving the authored waypoint untouched.
function minervaOpening(d,hash){
 const params=new URLSearchParams(hash.slice(1).replace(/#|%23/gi,'&'));
 if(!['s','w','g','v','a','o','m','p','r'].some(k=>params.has(k)))return null;
 const ignored=[],view={};
 const integer=(key,fallback)=>{
  if(!params.has(key))return fallback;
  const value=params.get(key);
  return /^\d+$/.test(value)?Number(value):NaN;
 };
 const stories=(d.Stories||[]).filter(s=>s.Waypoints?.length);
 const s=integer('s',1),w=integer('w',0),g=integer('g',-1);
 let index=0;
 if(s===0){
  if(w!==0)ignored.push('waypoint');
  if(stories.length){
   const group=[d.FirstGroup,d.DefaultGroup].find(n=>n&&d.Groups.some(c=>c.Name===n))||d.Groups[0]?.Name;
   const intro={Name:'Introduction',Description:d.Header,Group:group,Arrows:d.FirstArrows,Lensing:d.Lensing,
    Zoom:d.FirstViewport?.Zoom,Pan:d.FirstViewport?.Pan};
   d.Title=d.Title||d.Name||stories[0].Name||d.Images[0].Description||'Minerva story';
   d.Stories=[{Name:'Introduction',Waypoints:[intro]},...d.Stories];
  }
 }else if(stories[s-1]?.Waypoints[w]){
  index=stories.slice(0,s-1).reduce((n,t)=>n+t.Waypoints.length,0)+w;
 }else if(params.has('s')||params.has('w'))ignored.push('story or waypoint');
 const lens=(d.Stories||[]).flatMap(s=>s.Waypoints||[])[index]?.Lensing;
 if(lens?.Group&&params.has('r')){
  const rad=integer('r',0);
  if(rad>=60&&rad<=600)view.Lensing={...lens,Rad:rad};
  else ignored.push('lens radius');
 }
 if(params.has('g')){
  if(d.Groups?.[g]){view.Group=d.Groups[g].Name;view.MosaicLayers=null}
  else ignored.push('channel group');
 }
 const numbers=(key,n)=>{
  const parts=params.get(key).split('_');
  if(parts.length===n&&parts.every(x=>/^[+-]?(?:\d+\.?\d*|\.\d+)(?:e[+-]?\d+)?$/i.test(x)&&Number.isFinite(+x)))return parts.map(Number);
  return [];
 };
 if(params.has('v')){
  const [zoom,x,y]=numbers('v',3),image=d.Images[0];
  if(zoom>0&&zoom<=1e8&&x>=0&&x<=image.Width/image.Height+.0001&&y>=0&&y<=1.0001){
   view.Zoom=zoom;view.Pan=[x,y];view.MosaicFit=false;
  }else ignored.push('viewport');
 }
 if(params.has('a')){
  const [x,y]=numbers('a',2);
  if(x>=0&&y>=0)view.Arrows=[{Point:[x,y]}];
  else if(x!==-100||y!==-100)ignored.push('arrow');
 }
 if(params.has('o')){
  const [x,y,width,height]=numbers('o',4);
  if(x>=0&&y>=0&&width>0&&height>0)view.Overlays=[{x,y,width,height}];
  else if(x!==-100||y!==-100)ignored.push('rectangle');
 }
 if(params.has('m')&&params.get('m')!=='-1')ignored.push('masks');
 if(params.has('p')&&params.get('p')!=='Q')ignored.push('polygon');
 return {index,view,ignored};
}

function cycifSource(url){
 if(!['https://www.cycif.org','https://cycif.org'].includes(url.origin))return null;
 const match=/^\/data\/([\w-]+)\/([\w-]+)\.html?$/.exec(url.pathname);
 if(!match)return null;
 return new URL('https://raw.githubusercontent.com/labsyspharm/cycif.org/master/_data/config-'+match[1]+'/'+match[2]+'.json');
}

async function fetchExhibit(url,signal,file){
 if(file){
  check(file.size<=16e6,'Saved configuration exceeds 16 MB.');
  const text=(await file.text()).trim();
  const d=text.startsWith('{')?JSON.parse(text):embeddedExhibit(text);
  check(d,'No embedded Minerva configuration found. Choose the original HTML source or JSON file.');
  return {d,kind:'Saved Minerva configuration'};
 }
 const read=async(target,label)=>(await getBytes(target,signal,16e6,label)).text();
 if(/\.html?$/i.test(url.pathname)){
  let html='';
  try{
   html=await read(url,'Minerva page');
  }catch(error){
   if(signal.aborted||cycifSource(url))throw error;
  }
  const d=embeddedExhibit(html);
  if(d)return {d,kind:'Embedded Minerva story'};
  check(!cycifSource(url),'No embedded exhibit found on this CyCIF page.');
  url=new URL('exhibit.json',url);
 }
 const json=await read(url,'story manifest');
 try{return {d:JSON.parse(json),kind:'Story manifest'}}
 catch{throw Error('Expected a Minerva exhibit. Paste an HTML page with embedded JSON, a direct JSON URL or a ZIP.')}
}

async function getBytes(url,signal,limit,description){
 const ctl=new AbortController();
 const abort=()=>ctl.abort();
 if(signal.aborted)abort();
 signal.addEventListener('abort',abort,{once:true});
 let timer=setTimeout(abort,limit>32e6?120000:30000);
 try{
  const response=await fetch(url,{signal:ctl.signal,mode:'cors',credentials:'omit',referrerPolicy:'no-referrer',redirect:'error'});
  if(!response.ok){
   const error=Error(description+' returned HTTP '+response.status+'. '+(response.status===404?'Check the file location.':'Use a public, directly readable URL.'));
   error.retryable=[408,429,500,502,503,504].includes(response.status);
   throw error;
  }
  check(+(response.headers.get('Content-Length')||0)<=limit,description+' exceeds the '+limit/1e6+' MB limit. Open a local folder instead.');
  const reader=response.body.getReader(),parts=[];
  let size=0,batch=0;const blobs=[];
  while(true){
   const {done,value}=await reader.read();
   if(done)break;
   size+=value.byteLength;
   if(size>limit){ctl.abort();throw Error(description+' is too large. Use a local copy.')}
   parts.push(value);batch+=value.byteLength;
   if(batch>=4*1024*1024){
    blobs.push(new Blob(parts));parts.length=0;batch=0;
    if(limit>32e6){clearTimeout(timer);timer=setTimeout(abort,120000)}
   }
  }
  return new Blob([...blobs,...parts]);
 }catch(e){
  if(signal.aborted)throw new DOMException('Canceled','AbortError');
  if(e.name==='AbortError'||e instanceof TypeError){
   const error=Error(e.name==='AbortError'?description+' timed out. Try a smaller download or use a local copy.':
    'Could not read '+description+'. '+networkHint+' Use the final URL without redirects.');
   error.retryable=true;
   throw error;
  }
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
 return '<form id="fetchForm"><label for="storyURL">Public Minerva story URL</label><div class="row"><input type="url" required id="storyURL" autocomplete="off" placeholder="https://example.org/story.html#s=1#w=0" class="grow"><button class="primary" id="inspectURL">'+icon('link')+'Fetch story</button></div></form>'+
 '<p class="muted">Paste a Minerva page, directory, JSON or ZIP link. Include the full link to restore the shared view.</p>'+
 '<details><summary>Page blocked? Read a saved HTML or JSON file</summary><p class="muted">Keep the original link above for its view and tile location. The file stays on this device.</p><input type="file" id="localConfig" accept=".html,.htm,.json"></details>'+
 '<div id="remoteReview" aria-live="polite"></div>';
}
function openingSummary(opening,p){
 if(!opening)return '';
 const w={...p.wps[opening.index],...opening.view};
 return 'Opens at '+(w.Name||'waypoint '+(opening.index+1))+' · '+w.Group+
  (opening.view.Zoom?' · zoom '+opening.view.Zoom:'')+
  (w.Lensing?.Group&&w.Group!==w.Lensing.Group?' · '+w.Lensing.Group+' lens':'')+
  (opening.ignored.length?'. Ignored link settings — '+opening.ignored.join(', ')+'.':'');
}
function wireURL(){
 const form=$('fetchForm'),input=$('storyURL'),review=$('remoteReview'),btn=$('inspectURL');
 input.oninput=()=>{stopJob();review.replaceChildren();btn.disabled=false;put('error','')};
 form.onsubmit=event=>{event.preventDefault();inspect(false)};
 $('localConfig').onchange=event=>{
  const file=event.target.files[0];
  event.target.value='';
  if(!input.value.trim())return put('error','Paste the original story URL first, then choose the saved configuration.');
  if(file)inspect(false,file);
 };
 async function inspect(useSource,file){
  put('error','');
  const job=newJob();
  let fallback;
  try{
   const url=storyURL(input.value),hash=new URL(input.value).hash;
   fallback=cycifSource(url);
   btn.disabled=true;
   review.innerHTML='<div class="row pending"><progress class="grow"></progress><button id="stopFetch">Cancel</button></div>';
   $('stopFetch').onclick=()=>{stopJob();review.replaceChildren();btn.disabled=false};
   if(!file&&/\.zip$/i.test(url.pathname)){
    const blob=await getBytes(url,job.signal,ZIP_CONTAINER_LIMIT,'ZIP archive');
    if(!job.signal.aborted)await readZip(blob,job.signal,hash,review.querySelector("progress"));
    return;
   }
   const {d,kind}=await fetchExhibit(useSource?fallback:url,job.signal,file);
   if(job.signal.aborted)return;
   check(d?.Images?.length&&d?.Groups?.length,'Expected a Minerva story with images and groups.');
   const opening=minervaOpening(d,hash);
   const src=remoteManifest(d,url),p=src.p;
   review.innerHTML='<div class="review"><div class="eyebrow" id="sourceKind"></div><h3 id="remoteTitle"></h3><p id="remoteStats"></p><p id="openingView"></p><p id="host" class="muted"></p><div id="remoteWarnings"></div><div class="row actions"><button class="primary" id="streamStory">'+icon('eye')+'Stream story</button><button id="offlineStory">'+icon('export')+'Make offline copy</button></div></div>';
   put('sourceKind',useSource?'CyCIF source · GitHub':kind);
   put('remoteTitle',String(d.Title||d.Name||d.Stories?.[0]?.Name||p.image.Description||'Minerva story'));
   put('remoteStats',p.w.toLocaleString()+' × '+p.h.toLocaleString()+' px'+(p.d.Rotation?' · '+p.d.Rotation+'°':'')+' · '+p.cc.length+' layers · '+p.wps.length+' waypoints');
   put('openingView',openingSummary(opening,p));
   put('host','Tiles from '+src.base.origin+' · '+tileCount(p).toLocaleString()+' files at full resolution');
   const warnings=[];
   if(src.base.origin!==url.origin)warnings.push('The tiles are served by a different host. Check the address before loading.');
   if(d.Masks?.length||p.wps.some(w=>Object.keys(w).some(k=>k.startsWith('Vis'))))warnings.push('Masks and plots are omitted.');
   put('remoteWarnings',warnings.join(' '));
   $('streamStory').onclick=()=>{try{start(d,null,false,src,false,opening)}catch(e){problem(e)}};
   $('offlineStory').onclick=()=>offlinePanel(src,d,false,opening);
  }catch(error){
   if(job.signal.aborted)return;
   review.replaceChildren();problem(error);
   if(fallback&&!useSource&&!file){
    review.innerHTML='<p>Try the corresponding public configuration on GitHub. Only the study and slide names are sent. Your view stays local.</p><button id="cycifSource">Use CyCIF source on GitHub</button>';
    $('cycifSource').onclick=()=>inspect(true);
   }
  }finally{
   if(requestJob===job){requestJob=null;btn.disabled=false}
  }
 }
}
// A single transient failure should not discard a multi-thousand-tile copy.
async function downloadRaster(source,key,signal){
 for(let attempt=0;;attempt++){
  signal.throwIfAborted();
  try{return await getRaster(source,key,signal)}
  catch(error){
   if(!error.retryable||attempt>=2||signal.aborted)throw error;
   await new Promise(resolve=>setTimeout(resolve,500*2**attempt));
  }
 }
}
function offlinePanel(source,manifestData,exportAfter,opening=null){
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
 put('downloadFrom','Tile host • '+source.base.origin+'\nChoose a smaller resolution if you exceed 500 MB for HTML or 1 GB for ZIP. Mosaic will open the story when all tiles are ready.');
 // Keep verified tiles only while this download panel is active. Use source
 // keys so a retry at a lower resolution can reuse the complete overview.
 const verified=new Map();
 let approved=exportAfter||!changed;
 $('dlg').addEventListener('close',()=>verified.clear(),{once:true});
 $('cancelCopy').onclick=()=>{stopJob();$('dlg').close()};
 btn.onclick=async()=>{
  if(!approved){
   approved=confirm('Open the new story and discard unexported edits once the download succeeds?');
   if(!approved)return;
  }
  const job=newJob(),from=Number(picker.value),count=tileCount(p,from);
  for(const [key,tile] of verified)if(tile.level<from)verified.delete(key);
  btn.disabled=picker.disabled=true;bar.hidden=false;bar.value=0;bar.max=count;
  put('transferText','Downloading…');put('error','');
  let done=0,total=0,failedKey='';
  try{
   const entries=new Map(),d=clone(manifestData),image=d.Images[0],factor=2**from;
   d.MosaicDownsample=(d.MosaicDownsample||1)*factor;
   image.Width=Math.ceil(p.w/factor);image.Height=Math.ceil(p.h/factor);image.MaxLevel=p.m-from;
   if(d.PixelsPerMicron>0)d.PixelsPerMicron/=factor;
   delete d.MosaicExtensions;
   function* keys(){
    for(let z=p.m;z>=from;z--)for(const c of p.cc){
     const nx=Math.ceil(p.w/(p.u*2**z)),ny=Math.ceil(p.h/(p.v*2**z));
     for(let y=0;y<ny;y++)for(let x=0;x<nx;x++)
      yield [c.p+'/'+z+'_'+x+'_'+y,c.p+'/'+(z-from)+'_'+x+'_'+y+'.'+source.formats.get(c.p),z];
    }
   }
   const tasks=keys();
   async function worker(){
    for(const [key,dest,level] of tasks){
     if(job.signal.aborted)return;
     let value=verified.get(key)?.value;
     if(!value){
      try{
       value=await downloadRaster(source,key,job.signal);
       if(job.signal.aborted)return;
       const bitmap=await createImageBitmap(value).catch(()=>{throw Error('A tile could not be decoded. Check the source images.')});
       const valid=bitmap.width<=p.u&&bitmap.height<=p.v;
       bitmap.close();
       check(valid,'A tile is larger than the dimensions specified by the exhibit.');
      }catch(e){failedKey=key;throw e}
     }
     if(job.signal.aborted)return;
     total+=value.size;
     check(total<=ZIP_LIMIT,'Download exceeded 1 GB. Select a lower resolution.');
     verified.set(key,{value,level});
     entries.set(dest,value);bar.value=++done;
     put('transferText',done.toLocaleString()+' of '+count.toLocaleString()+' tiles · '+(total/1e6).toFixed(1)+' MB');
    }
   }
   await Promise.all(Array.from({length:4},worker));
   if(job.signal.aborted)return;
   check(entries.size===count,'Incomplete download. Select a smaller resolution or use a local exhibit.');
   requestJob=null;
   const selected=exportAfter?index:null;
   start(d,entries,false,null,approved,opening);
   if(selected!==null&&index!==selected)visit(selected);
   changed=true;
   if(exportAfter)$('export').click();
   else say('Offline copy ready. Use Export story to save it.');
  }catch(e){
   if(job.signal.aborted)return;
   stopJob();problem(e);bar.hidden=true;btn.disabled=picker.disabled=false;
   btn.textContent='Retry download';
   put('transferText','Your previous story is unchanged. '+verified.size.toLocaleString()+' tiles saved for retry in this dialog. Retry or select a lower resolution.'+(failedKey?' Failed tile: '+failedKey:''));
  }
 };
}
