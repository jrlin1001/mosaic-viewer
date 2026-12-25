// Loaded after Mosaic serializes its export template. No catalog paths in exports.
(async function (item) {
 const imageId=location.pathname.split('/').at(-2);
 const previewFrame=location.pathname.endsWith('/preview-frame');
 function previewDone(ok){
  if(previewFrame)parent.postMessage({preview:imageId,ok},location.origin)
 }
 const note=message=>modal('Mosaic Library','<p id="catalogNote"></p>')||put('catalogNote',message);
 // A small display preview, never the original image or an executable story.
 async function preview(){
  if(seq!==1||!im||missing)return previewDone(false);
  if(waiting||dirty){setTimeout(preview,400);return}
  const thumb=document.createElement('canvas');
  thumb.width=480;thumb.height=300;
  const c=thumb.getContext('2d'),k=Math.max(480/canvas.width,300/canvas.height);
  c.drawImage(canvas,(480-canvas.width*k)/2,(300-canvas.height*k)/2,canvas.width*k,canvas.height*k);
  const details=width+' × '+height+' px · '+channels.length+' layers\n'+channels.map(ch=>ch.name).join(', ');
  const response=await fetch('../../preview',{method:'POST',headers:{'Content-Type':'application/json'},
   body:JSON.stringify({id:imageId,stamp:item.stamp,details,data:thumb.toDataURL('image/jpeg',.82).split(',')[1]})});
  previewDone(response.ok)
 }
 // A personal mix must never become a catalog thumbnail or shared preview.
 function masterPreview(){
  if(previewFrame||imageId.startsWith('shared-'))return;
  const frame=document.createElement('iframe');
  frame.style.cssText='position:fixed;left:0;top:0;width:1080px;height:580px;opacity:0;pointer-events:none;z-index:-1';
  frame.tabIndex=-1;frame.title='Updating master preview';
  function finish(){
   window.removeEventListener('message',done);clearTimeout(timer);frame.remove()
  }
  function done(e){
   if(e.source===frame.contentWindow&&e.origin===location.origin&&e.data?.preview===imageId)finish()
  }
  const timer=setTimeout(finish,45000);
  window.addEventListener('message',done);
  frame.src='preview-frame';document.body.append(frame)
 }
 const watcher=imageId.startsWith('shared-')?null:setInterval(()=>{
  if(seq){clearInterval(watcher);if(previewFrame||item.kind!=='Mosaic HTML')preview().catch(()=>previewDone(false))}
 },450);
 if(item.kind==='Exhibit')return;
 try{
  if(item.kind==='OME-TIFF'&&item.size>512e6){
   note('This file is over 512 MB. Choose the original TIFF in the browser for direct access, then select channels or a crop.');
   const b=document.createElement('button');b.textContent='Select TIFF';b.className='primary';
   b.onclick=()=>$('tiff').click();
   $('tiff').onchange=e=>{
    const file=e.target.files[0];e.target.value='';
    if(file&&file.name===item.name&&file.size===item.size)loadSource(file);
    else put('error','Please select '+item.name);
   };
   $('content').append(b);return;
  }
  check(item.kind!=='ZIP'||item.size<=ZIP_CONTAINER_LIMIT,'Extract this ZIP and link its exhibit.json.');
  check(item.kind!=='Mosaic HTML'||item.size<=300e6,'Library opens embedded Mosaic HTML up to 300 MB. Open larger stories directly.');
  note('Reading '+item.name+'…');
  const response=await fetch('source');
  check(response.ok,'Source is unavailable. Return to Library to relink it.');
  if(item.kind==='Mosaic HTML'){
   // Extract only the JSON and base64 payload, never run imported markup or scripts.
   const text=await response.text(),tag='<script id="payload" type="application/json">',end='</'+'script>';
   const a=text.indexOf(tag),b=text.indexOf(end,a);
   check(a>=0&&b>a&&b-a<=16e6,'Choose a self-contained Mosaic HTML story.');
   const data=JSON.parse(text.slice(a+tag.length,b));
   check(Array.isArray(data.tiles)&&data.blockSize>0&&!data.linked,'Link the original exhibit.json or a self-contained Mosaic story.');
   const marker='<script type="application/octet-stream" class="mosaic-block">';
   const map=new Map();let pos=b;
   for(const [name,size] of data.tiles){
    check(typeof name==='string'&&Number.isSafeInteger(size)&&size>0&&size<=32e6,'Unsupported image tile.');
    const blocks=[];
    for(let j=0;j<Math.ceil(size/data.blockSize);j++){
     const i=text.indexOf(marker,pos);pos=text.indexOf(end,i);
     check(i>=0&&pos>i,'Incomplete embedded tile.');
     const value=text.slice(i+marker.length,pos);
     check(/^data:image\/(png|jpeg|webp);base64,[A-Za-z0-9+/=]+$/.test(value),'Invalid tile data.');
     blocks.push(value);
    }
    map.set(name,{size,blocks});
   }
   const profiles=async(action,args)=>{
    const response=await fetch('../../profiles',{method:'POST',headers:{'Content-Type':'application/json'},
     body:JSON.stringify({action,id:imageId,story:writableStory.id,...args})});
    if(!response.ok)throw Error(await response.text());
    const r=await response.json();
    if(r.stamp)item.stamp=r.stamp;
    if(action==='update'&&!r.conflict)masterPreview();
    return r
   };
   start(data.exhibit,map);
   if(!item.hasPreview&&!previewFrame&&!imageId.startsWith('shared-')){
    // Capture only the unmodified master before restoring private settings.
    const deadline=performance.now()+5000;
    document.querySelector('main').inert=true;
    try{
     while((dirty||waiting)&&performance.now()<deadline)await new Promise(r=>setTimeout(r,40));
     if(!dirty&&!waiting)await preview().catch(()=>{});
     else masterPreview()
    }finally{document.querySelector('main').inert=false}
   }
   if(data.mosaicSave&&!previewFrame){
    writableStory=data.mosaicSave;
    await enableProfiles(profiles,true)
   }
   if(item.rendering&&!previewFrame){
    writableStory=data.mosaicSave||null;
    librarySave=async(exhibit,upgrade)=>{
     const response=await fetch('../../render',{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({action:'save',id:imageId,stamp:item.stamp,revision:writableStory?.revision||null,upgrade,exhibit})});
     if(!response.ok)throw Error(await response.text());
     const result=await response.json();
     item.stamp=result.stamp;writableStory=result.info;
     if(upgrade)await enableProfiles(profiles,true);
     masterPreview();
     return result.bytesWritten
    };
    // Added after the export shell was captured. No catalog API in exported HTML.
    const copy=document.createElement('button');
    copy.textContent='Copy to Library';copy.title='Copy live rendering settings for use on other stories';
    copy.id='copyRendering';copy.className='libraryCopy';copy.style.cssText='width:100%;margin:10px 0;font-size:13px';
    $('channelPanel').append(copy);
    copy.onclick=async()=>{
     if(seq!==1)return say('Reopen the original Library story first.');
     const mix={Group:groups[group].name,MosaicLayers:layers,MosaicComparison:comparison,Lensing:lens};
     try{
      const result=await fetch('../../render',{method:'POST',headers:{'Content-Type':'application/json'},
       body:JSON.stringify({action:'select',id:imageId,stamp:item.stamp,mix})});
      if(!result.ok)throw Error(await result.text());
      say('Settings copied. Select destinations in Library and choose Apply rendering.')
     }catch(e){say(e.message)}
    }
   }
  }else{
   const f=new File([await response.blob()],item.name);
   if(item.kind==='ZIP')await readZip(f);
   else await loadSource(f);
  }
 }catch(e){previewDone(false);problem(e)}
})(/*RECORD*/);
