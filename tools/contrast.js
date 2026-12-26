// Statistics use the same unwindowed crop and reduction grid as the tile writer.
function checkOMERegion({jobs},{w,h}){
 check(jobs.length&&jobs.length<=512,'Select between 1 and 512 channels.');
 check(w*h<=32e6&&w*h*jobs.length<=128e6,'Select fewer channels or a smaller region (32 MP per plane, 128 MP total). '+TIFF_HELP)
}
async function contrastPlane(source,job,{x,y,w,h},factor,tick){
 tick();
 const page=await source.tif.getImage(job.ifd);
 check(checkPlane(page)===source.bits&&page.getWidth()===source.w&&page.getHeight()===source.h,'Mismatched TIFF plane for '+job.label);
 const raw=factor===1?await readPlaneWindow(page,x,y,w,h):await reducedPlane(page,source,factor,tick);
 tick();return raw
}
function nuclearReference(planes){
 return planes.find(p=>/^(dapi|hoechst|dna)(?:$|[\s_.(\d-])/i.test(p.label))
}
// Otsu split on local means. Include entire bright blocks so nearby cytoplasm
// contributes to the display range even when only nuclei carry the reference.
function tissueBlocks(raw,w,h,bits,label){
 const side=Math.max(1,Math.min(16,Math.floor(Math.min(w,h)/8)));
 const cols=Math.ceil(w/side),rows=Math.ceil(h/side);
 const means=new Uint16Array(cols*rows),counts=new Uint32Array(2**bits);
 let sum=0;
 for(let y=0,k=0;y<h;y+=side)for(let x=0;x<w;x+=side,k++){
  const endX=Math.min(x+side,w),endY=Math.min(y+side,h);
  let block=0;
  for(let r=y;r<endY;r++)for(let i=r*w+x,end=r*w+endX;i<end;i++)block+=raw[i];
  const v=Math.round(block/((endX-x)*(endY-y)));
  means[k]=v;sum+=v;counts[v]++
 }
 let n=0,left=0,best=0,threshold=-1;
 for(let i=0;i<counts.length;i++){
  if(!counts[i])continue;
  n+=counts[i];left+=i*counts[i];
  const right=means.length-n;
  if(!right)break;
  const score=n*right*(left/n-(sum-left)/right)**2;
  if(score>best){threshold=i;best=score}
 }
 check(threshold>=0,'No variation in '+label+' reference blocks. Choose another reference or All pixels.');
 const mask=new Uint8Array(w*h);
 let included=0;
 for(let y=0;y<h;y++){
  const base=Math.floor(y/side)*cols;
  for(let x=0;x<w;x+=side){
   if(means[base+x/side]<=threshold)continue;
   const end=Math.min(w,x+side);
   mask.fill(1,y*w+x,y*w+end);included+=end-x
  }
 }
 check(included>=Math.min(64,Math.ceil(w*h/10)),'Too few tissue pixels. Check the reference or choose All pixels.');
 return {mask,info:{Reference:label,BlockSize:side,Threshold:threshold,Included:included,Total:w*h}}
}
async function contrastMask(source,plan,region,factor,tick){
 if(!plan.reference)return null;
 const ref=source.planes.find(p=>p.label===plan.reference);
 check(ref,'Missing tissue reference '+plan.reference+'.');
 const raw=await contrastPlane(source,ref,region,factor,tick);
 return tissueBlocks(raw,region.w,region.h,source.bits,ref.label)
}
function countIntensities(raw,bits,tissue){
 const bins=new Float64Array(2**bits);
 if(tissue){
  for(let i=0;i<raw.length;i++)if(tissue.mask[i])bins[raw[i]]++
 }else for(const v of raw)bins[v]++;
 return {bins,n:tissue?.info.Included??raw.length,total:raw.length,bits,slides:1}
}
function histogramWindow({bins,n},limits){
 function at(p){
  const rank=(n-1)*p/100;
  let sum=0;
  for(let i=0;i<bins.length;i++){sum+=bins[i];if(sum>rank)return i}
  return bins.length-1
 }
 let [a,b]=limits.map(at);
 if(a===b){a=at(0);b=at(100)}
 return b>a?[a,b]:[0,bins.length-1]
}
function displayLUT(bits,[lo,hi],gamma){
 check(Number.isFinite(lo)&&lo>=0&&hi>lo&&hi<2**bits&&gamma>=.1&&gamma<=5,'Check the intensity range and gamma.');
 const lut=new Uint8Array(2**bits),scale=255/(hi-lo);
 for(let i=0;i<lut.length;i++){
  const v=clamp((i-lo)*scale,0,255);
  lut[i]=i>=hi?255:gamma===1?v:255*(v/255)**(1/gamma)
 }
 return lut
}
function contrastThumbnail(raw,{w,h},tissue){
 const scale=Math.min(1,220/Math.max(w,h));
 const width=Math.max(1,Math.round(w*scale)),height=Math.max(1,Math.round(h*scale));
 const pixels=new Uint16Array(width*height),mask=tissue?new Uint8Array(pixels.length):null;
 for(let y=0,k=0;y<height;y++)for(let x=0;x<width;x++,k++){
  const i=Math.floor((y+.5)*h/height)*w+Math.floor((x+.5)*w/width);
  pixels[k]=raw[i];if(mask)mask[k]=tissue.mask[i]
 }
 return {pixels,mask,width,height}
}
// Merge only after every requested channel in this image has decoded. A failed
// file must never affect the other slides' windows.
async function scanContrast(source,plan,region,factor,pool,progress){
 checkOMERegion(plan,region);
 const incoming=new Map(),bits=source.bits;
 const names=new Set([...pool.keys(),...plan.jobs.map(j=>j.label)]);
 check(names.size<=256,'Preview and pooling support up to 256 distinct markers. Choose fewer markers.');
 for(const job of plan.jobs){
  const prev=pool.get(job.label);
  check(!prev||prev.bits===bits,'Incompatible bit depth for '+job.label+'. Group files by bit depth.')
 }
 const tissue=await contrastMask(source,plan,region,factor,()=>progress(0,'Tissue reference'));
 for(const [i,job] of plan.jobs.entries()){
  const raw=await contrastPlane(source,job,region,factor,()=>progress(i,job.label));
  const stat=countIntensities(raw,bits,tissue);
  if(!pool.has(job.label)){
   stat.thumb=contrastThumbnail(raw,region,tissue);
   stat.example=source.name;stat.reference=tissue?.info.Reference
  }
  incoming.set(job.label,stat)
 }
 progress(plan.jobs.length,'Measured');
 for(const [name,stat] of incoming){
  const prev=pool.get(name);
  if(!prev){pool.set(name,stat);continue}
  for(let i=0;i<stat.bins.length;i++)prev.bins[i]+=stat.bins[i];
  prev.n+=stat.n;prev.total+=stat.total;prev.slides++
 }
 return tissue?.info
}
function contrastSettings(pool,limits,edits,shared){
 const settings=new Map();
 for(const [name,stat] of pool){
  const manual=edits.get(name);
  if(!manual&&!shared)continue;
  settings.set(name,{bits:stat.bits,window:manual?.window||histogramWindow(stat,limits),
   gamma:manual?.gamma??1,manual:!!manual,slides:stat.slides})
 }
 return settings
}

// Shared by the standalone import dialog and the Library's same-origin engine.
// Only static markup is inserted. Marker names and filenames are plain text.
function contrastEditor(host,pool,limits,edits){
 host.innerHTML='<div class="ceTop"><select id="ceMarker" aria-label="Preview marker"></select><button type="button" id="ceReset">Auto range</button></div>'+
 '<div class="cePlot"><canvas id="cePhoto" aria-label="Rendered grayscale preview"></canvas><canvas id="ceHist" width="600" height="240" aria-label="Log pixel counts with display limits and gamma curve"></canvas></div>'+
 '<div class="ceLine"><span id="ceCoverage"></span><button type="button" id="ceScale">Full axis</button><button type="button" id="ceMask" aria-pressed="false">Show mask</button></div>'+
 '<div class="ceValues">'+['Min','Max','Gamma'].map(t=>'<label>'+t+'<input id="ce'+t+'" type="number" required><input type="range" id="ceSlide'+t+'" aria-label="Adjust '+t+'"></label>').join('')+'</div>'+
 '<div id="ceMessage" role="status"></div><small id="ceExample"></small>';
 const get=id=>host.querySelector('#ce'+id),sel=get('Marker'),photo=get('Photo'),hist=get('Hist'),maskButton=get('Mask');
 for(const name of pool.keys())sel.add(new Option(name,name));
 const fields=['Min','Max','Gamma'];
 let stat,rangeEnd,showMask=false,full=false;
 function axis(hi){
  const max=stat.bins.length-1;
  rangeEnd=full?max:Math.min(max,Math.ceil(hi*1.2));
  get('Scale').textContent=full?'Fit axis':'Full axis';
  for(const t of ['Min','Max']){
   get('Slide'+t).max=rangeEnd;
   get('Slide'+t).value=get(t).value
  }
 }
 function draw(){
  const [lo,hi,gamma]=fields.map(t=>get(t).valueAsNumber);
  const valid=fields.every(t=>get(t).validity.valid)&&lo<hi;
  sel.disabled=!valid;
  if(!valid)get('Reset').disabled=false;
  if(valid&&hi>rangeEnd)axis(hi);
  const error=host.ownerDocument.getElementById('error');
  if(valid&&error?.textContent==='Correct the contrast limits before continuing.')error.textContent='';
  get('Message').textContent=valid?'':'Enter whole-number limits with Min < Max and gamma from 0.1 to 5.';
  if(!valid)return false;
  const {bins,n,thumb,bits}=stat,lut=displayLUT(bits,[lo,hi],gamma);
  const {pixels,mask,width,height}=thumb;
  const ctx=photo.getContext('2d'),im=ctx.createImageData(width,height);
  for(let i=0;i<pixels.length;i++){
   const v=lut[pixels[i]],dim=showMask&&mask&&!mask[i];
   im.data[4*i]=dim?60+v*.4:v;im.data[4*i+1]=dim?24+v*.3:v;
   im.data[4*i+2]=dim?100+v*.4:v;im.data[4*i+3]=255
  }
  ctx.putImageData(im,0,0);
  const g=hist.getContext('2d'),w=hist.width,h=hist.height,base=h-38;
  g.fillStyle='#151625';g.fillRect(0,0,w,h);
  let below=0,above=0;
  const binsOnScreen=new Float64Array(w/3);
  for(let i=0;i<bins.length;i++){
   if(i<lo)below+=bins[i];if(i>hi)above+=bins[i];
   if(i<=rangeEnd)binsOnScreen[Math.min(binsOnScreen.length-1,Math.floor(i*binsOnScreen.length/(rangeEnd+1)))]+=bins[i]
  }
  const peak=Math.log1p(Math.max(1,...binsOnScreen));
  g.fillStyle='#a99afa';
  binsOnScreen.forEach((v,i)=>g.fillRect(3*i,base,3,-(base-14)*Math.log1p(v)/peak));
  g.fillStyle='#0b0c18a0';g.fillRect(0,0,w*lo/rangeEnd,base);g.fillRect(w*hi/rangeEnd,0,w,base);
  g.strokeStyle='#88e8dc';g.lineWidth=3;g.beginPath();
  for(let x=0;x<w;x++)g.lineTo(x,base-(base-12)*lut[Math.round(x*rangeEnd/(w-1))]/255);
  g.stroke();g.fillStyle='#fff';
  for(const t of [lo,hi])g.fillRect(clamp(t*w/rangeEnd,0,w-3),0,3,base);
  g.font='23px sans-serif';g.textAlign='left';g.fillText('0',8,h-9);
  g.textAlign='center';g.fillText('Log count',w/2,h-9);g.textAlign='right';g.fillText(String(rangeEnd),w-8,h-9);
  get('Message').textContent=(below*100/n).toFixed(2)+'% below min · '+(above*100/n).toFixed(2)+'% above max';
  return true
 }
 function load(){
  stat=pool.get(sel.value);
  const manual=edits.get(sel.value);
  const [lo,hi]=manual?.window||histogramWindow(stat,limits);
  const max=2**stat.bits-1;

  const values=[lo,hi,manual?.gamma??1];
  fields.forEach((t,i)=>{
   for(const el of [get(t),get('Slide'+t)]){
    el.min=i===2 ? .1 : 0;el.max=i===2?5:max;el.step=i===2 ? .01 : 1;
    el.value=values[i];
    el.oninput=()=>{
     if(el.type==='range'){
      if(t==='Min'&&el.valueAsNumber>=get('Max').valueAsNumber)el.value=get('Max').valueAsNumber-1;
      if(t==='Max'&&el.valueAsNumber<=get('Min').valueAsNumber)el.value=get('Min').valueAsNumber+1;
      get(t).value=el.value
     }
     if(!draw())return;
     const [a,b,gamma]=fields.map(f=>get(f).valueAsNumber);
     get('Slide'+t).value=el.value;
     edits.set(sel.value,{window:[a,b],gamma});
     get('Reset').disabled=false
    }
   }
  });
  axis(hi);get('Reset').disabled=!manual;
  const {thumb,n,total,slides,example}=stat;
  photo.width=thumb.width;photo.height=thumb.height;
  maskButton.hidden=!thumb.mask;
  get('Coverage').textContent=slides+' image'+(slides===1?'':'s')+' · '+stat.bits+' bit · '+
    (thumb.mask?(100*n/total).toFixed(1)+'% tissue':'All pixels');
  get('Example').textContent='Preview from '+example+(thumb.mask?' · Purple overlay marks excluded background.':'');
  draw()
 }
 get('Scale').onclick=()=>{if(draw()){full=!full;axis(get('Max').valueAsNumber);draw()}};
 get('Reset').onclick=()=>{edits.delete(sel.value);load()};
 maskButton.onclick=()=>{
  showMask=!showMask;maskButton.textContent=showMask?'Hide mask':'Show mask';
  maskButton.setAttribute('aria-pressed',showMask);draw()
 };
 sel.onchange=load;
 load();
 return ()=>check(draw(),'Correct the contrast limits before continuing.')
}
