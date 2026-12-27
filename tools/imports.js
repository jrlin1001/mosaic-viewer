// Local-only imports. The viewer and its exports embed this script and the codec bundle.
const tileName = /(?:^|\/)\d+_\d+_\d+\.(?:jpe?g|png|webp)$/i;
const check = requireThat;
const TIFF_HELP = 'For larger images use tools/mosaic.py to build a tiled ZIP.';
const numberAttr=(el,key,fallback=0)=>el.hasAttribute(key)?Number(el.getAttribute(key)):fallback;
const children=(el,key)=>[...el.children].filter(n=>n.localName===key);
const localNameOf=f=>f.name.replace(/(\.ome)?\.tiff?$/i,'');
const xmlSpacing=(p,axis)=>{
 const key='PhysicalSize'+axis, unit=p.getAttribute(key+'Unit')||'µm';
 return numberAttr(p,key)*({'µm':1,'μm':1,um:1,nm:.001,mm:1000}[unit]||0);
};
function checkPlane(page){
 const dir=page.getFileDirectory(), bits=page.getBitsPerSample();
 check(page.getSamplesPerPixel()===1 && page.getSampleFormat()===1 && [8,16].includes(bits)
   && dir.getValue('PhotometricInterpretation')===1,'Choose 8- or 16-bit unsigned, single-sample MINISBLACK planes.');
 check((dir.getValue('Orientation')??1)===1,'Reorient the source to top-left before importing.');
 check([1,5,8,32946,32773].includes(dir.getValue('Compression')??1),'Use uncompressed, LZW, Deflate or PackBits TIFFs. '+TIFF_HELP);
 check(page.getTileWidth()*page.getTileHeight()<=32e6,'A source tile or strip is too large. '+TIFF_HELP);
 return bits;
}
async function readOME(file){
 const tif=await MosaicCodecs.fromBlob(file);
 const first=await tif.getImage(0), bits=checkPlane(first);
 const text=await first.getFileDirectory().loadValue('ImageDescription');
 check(typeof text==='string' && text.length<16e6 && !/<!DOCTYPE/i.test(text),'Missing or unsupported OME-XML metadata.');
 const xml=new DOMParser().parseFromString(text.replace(/\0+$/,''),'application/xml');
 const root=xml.documentElement;
 check(root.localName==='OME','Select an OME-TIFF containing OME-XML metadata.');
 const image=children(root,'Image')[0], pixels=image&&children(image,'Pixels')[0];
 check(pixels,'Missing OME Pixels metadata.');
 const w=numberAttr(pixels,'SizeX'), h=numberAttr(pixels,'SizeY'), n=numberAttr(pixels,'SizeC');
 check(w===first.getWidth() && h===first.getHeight() && Number.isInteger(n)&&n>0&&n<=2048,'OME dimensions do not match the TIFF.');
 check(numberAttr(pixels,'SizeT',1)===1&&numberAttr(pixels,'SizeZ',1)===1,'Export a single time point and Z plane before importing.');
 const cs=children(pixels,'Channel'), mapping=new Map(), used=new Set();
 check(cs.every(c=>numberAttr(c,'SamplesPerPixel',1)===1),'Interleaved color channels are unsupported.');
 const xmlType=pixels.getAttribute('Type');
 check(!xmlType||xmlType==='uint'+bits,'OME pixel type and TIFF storage disagree.');
 for(const block of children(pixels,'TiffData')){
  const uuid=children(block,'UUID')[0];
  check(!uuid||(root.getAttribute('UUID')===uuid.textContent.trim()||(!root.hasAttribute('UUID')&&uuid.getAttribute('FileName')===file.name)),'Multi-file OME datasets require conversion to a single TIFF first.');
  const start=numberAttr(block,'FirstC'),offset=numberAttr(block,'IFD');
  const count=numberAttr(block,'PlaneCount',block.hasAttribute('IFD')?1:n);
  check([start,offset,count].every(a=>Number.isInteger(a)&&a>=0)&&start+count<=n&&offset+count<=100000 &&
    !numberAttr(block,'FirstT')&&!numberAttr(block,'FirstZ'),'Invalid TIFF plane mapping.');
  for(let j=0;j<count;j++){
   check(!mapping.has(start+j)&&!used.has(offset+j),'Conflicting TIFF plane mapping.');
   mapping.set(start+j,offset+j);used.add(offset+j);
  }
 }
 check(!children(pixels,'TiffData').length||mapping.size===n,'Not all channels are present in this TIFF.');
 const names=new Set();
 const planes=Array.from({length:n},(_,i)=>{
  const c=cs[i],name=c?.getAttribute('Name')?.trim()||'Channel '+(i+1);
  let label=name;
  while(names.has(label))label+=' ('+(i+1)+')';
  names.add(label);
  const rgba=c?.getAttribute('Color'),rgb=rgba==null?0:(Number(rgba)>>>8);
  const color=rgb&&rgb!==0xffffff?rgb.toString(16).padStart(6,'0'):palette[i%palette.length];
  return {id:i,marker:c?.getAttribute('Name')?.trim(),ifd:mapping.get(i)??i,label,color};
 });
 const x=xmlSpacing(pixels,'X'),y=xmlSpacing(pixels,'Y');
 const mpp=x>0&&Math.abs(x-y)<=x*.001?x:0;
 return {tif,bits,w,h,planes,mpp,name:localNameOf(file),multiple:children(root,'Image').length>1};
}

// Minerva Author stores zero-based channel IDs and normalized intensity windows.
// An individual source plane may be rendered with different windows in different groups.
function authorPlan(project,source){
 const sample=project.sample_info||project.image||{}, groups=[],jobs=[],byKey=new Map(),labels=new Set(),titles=new Set();
 check(Array.isArray(project.groups)&&project.groups.length,'Select a Minerva Author .story.json project with groups.');
 const rotation=Number(sample.rotation??project.rotation??0);
 check(Number.isFinite(rotation),'Invalid image rotation.');
 for(const g of project.groups){
  const title=String(g.label||'').trim();
  check(title&&!titles.has(title)&&g.channels?.length,'Each group must have a unique name and at least one channel.');
  check(!g.render?.length||g.render.length===g.channels.length,'Unsupported RGB project or inconsistent Minerva render list.');
  titles.add(title);
  const names=[],colors=[],info=[];
  for(const [i,c] of g.channels.entries()){
   const r=g.render?.[i]||c, id=Number(r.id??c.id), plane=source.planes[id];
   check(plane&&Number.isInteger(id)&&r.id!==null&&String(r.id??c.id).trim(),'Channel '+c.label+' is missing from this TIFF.');
   const low=Number(r.min??0),high=Number(r.max??1);
   check(low>=0&&low<high&&high<=1,'Invalid Minerva display range for '+c.label+'.');
   const name=String(c.label||'Channel '+(id+1)),key=JSON.stringify([id,name,low,high]);
   if(!byKey.has(key)){
    let label=name,k=2;while(labels.has(label))label=name+' ('+(k++)+')';
    labels.add(label);byKey.set(key,label);
    jobs.push({...plane,label,window:[low,high].map(t=>t*(2**source.bits-1))});
   }
   names.push(byKey.get(key));colors.push(hex(c.color,id).slice(1));info.push(String(c.info||''));
  }
  groups.push({Name:title,Channels:names,Colors:colors,Descriptions:info});
 }
 const first=project.first_group||project.default_group||groups[0].Name;
 const waypoints=(project.waypoints||[]).map(w=>{
  const g=w.group||first;
  check(titles.has(g),'Unknown Minerva group '+g);
  return {Name:w.name||'',Description:w.text||'',Group:g,Pan:w.pan,Zoom:w.zoom,
   Arrows:(w.arrows||[]).map(a=>({Point:a.position,Angle:a.angle===''?60:Number(a.angle??60),Text:a.text||'',HideArrow:!!a.hide})),
   Overlays:(w.overlays||[]).map(([x,y,width,height])=>({x,y,width,height}))};
 });
 const ppm=Number(sample.pixels_per_micron);
 const stored=String(project.in_file||'').split(/[\\/]/).pop().replace(/(\.ome)?\.tiff?$/i,'');
 const mismatch=stored&&stored.toLowerCase()!==source.name.toLowerCase();
 return {jobs,groups,waypoints,mismatch,rotation,title:sample.name||sample.description||project.out_name||source.name,
  header:sample.text||project.header||'',first,viewport:project.first_viewport,mpp:ppm>0?1/ppm:source.mpp};
}

function half(src,w,h){
 const ow=Math.ceil(w/2),dst=new Uint8Array(ow*Math.ceil(h/2));
 for(let y=0;y<h;y+=2){
  const a=y*w,b=Math.min(y+1,h-1)*w;
  for(let x=0;x<w;x+=2){
   const j=Math.min(x+1,w-1);
   dst[(y/2)*ow+x/2]=(src[a+x]+src[a+j]+src[b+x]+src[b+j]+2)>>2;
  }
 }
 return dst;
}
async function pyramid(raw,window,w,h,levels,dir,map,tick,gamma=1){
 const plane=document.createElement('canvas'),buffer=plane.getContext('2d',{alpha:false});
 const lut=displayLUT(raw.BYTES_PER_ELEMENT*8,window,gamma);
 let values=new Uint8Array(raw.length);
 for(let i=0;i<values.length;i++)values[i]=lut[raw[i]];
 for(let z=0;z<=levels;z++){
  for(let y=0;y<h;y+=512)for(let x=0;x<w;x+=512){
   tick();
   const cw=plane.width=Math.min(512,w-x),ch=plane.height=Math.min(512,h-y);
   const tile=buffer.createImageData(cw,ch),pixels=tile.data;
   let pos=0;
   for(let row=0;row<ch;row++){
    const start=(row+y)*w+x;
    for(let j=0;j<cw;j++){
     const v=values[start+j];
     pixels[pos++]=v;pixels[pos++]=v;pixels[pos++]=v;pixels[pos++]=255;
    }
   }
   buffer.putImageData(tile,0,0);
   const blob=await new Promise(resolve=>plane.toBlob(resolve,'image/jpeg',.94));
   check(blob,'Could not encode a tile. '+TIFF_HELP);
   map.set('images/'+dir+'/'+z+'_'+x/512+'_'+y/512+'.jpg',blob);
  }
  if(z<levels){values=half(values,w,h);w=Math.ceil(w/2);h=Math.ceil(h/2)}
 }
}
async function readPlaneWindow(page,x,y,w,h){
  const tilesX=Math.ceil((x+w)/page.getTileWidth())-Math.floor(x/page.getTileWidth());
  const tilesY=Math.ceil((y+h)/page.getTileHeight())-Math.floor(y/page.getTileHeight());
  check(tilesX*tilesY*page.getTileWidth()*page.getTileHeight()<=64e6,'The TIFF strips for this region are too large. '+TIFF_HELP);
  const raw=await page.readRasters({window:[x,y,x+w,y+h],samples:[0],interleave:true});
  check(raw.length===w*h,'Incomplete TIFF plane.');
  return raw;
}
// Average source blocks before contrast scaling. Read windows aligned to the
// output pixel grid so odd borders and partial final blocks retain all pixels.
async function reducedPlane(page,source,factor,tick){
 const {bits,w,h}=source,stride=Math.ceil(w/factor);
 const values=new (bits===8?Uint8Array:Uint16Array)(stride*Math.ceil(h/factor));
 const bw=Math.min(w,Math.max(2048,Math.ceil(page.getTileWidth()/factor)*factor));
 const bh=Math.max(factor,Math.floor(8e6/bw/factor)*factor);
 for(let y=0;y<h;y+=bh)for(let x=0;x<w;x+=bw){
  tick();
  const rw=Math.min(w-x,bw),rh=Math.min(h-y,bh),raw=await readPlaneWindow(page,x,y,rw,rh);
  for(let v=0;v<rh;v+=factor)for(let u=0;u<rw;u+=factor){
   const rows=Math.min(factor,rh-v),cols=Math.min(factor,rw-u);
   let sum=0;
   for(let j=v;j<v+rows;j++)for(let i=j*rw+u,last=i+cols;i<last;i++)sum+=raw[i];
   values[(y+v)/factor*stride+(x+u)/factor]=Math.round(sum/(rows*cols))
  }
 }
 return values
}
async function convertOME(source,plan,region,limits,title,mpp,progress,factor=1){
 const {x,y,w,h}=region, levels=Math.max(0,Math.ceil(Math.log2(Math.max(w,h)/512)));
 checkOMERegion(plan,region);
 const map=new Map(),cs=[];
 const tissue=plan.scanned?null:await contrastMask(source,plan,region,factor,()=>progress(0,'Tissue reference'));
 for(const [i,job] of plan.jobs.entries()){
  const raw=await contrastPlane(source,job,region,factor,()=>progress(i,job.label));
  const fixed=plan.settings?.get(job.label);
  check(!plan.shared||fixed,'Missing pooled range for '+job.label+'. Rescan the cohort.');
  check(!fixed||fixed.bits===source.bits,'Incompatible bit depth for '+job.label+'.');
  const win=job.window||fixed?.window||histogramWindow(countIntensities(raw,source.bits,tissue),limits);
  const gamma=fixed?.gamma??1,dest='c'+i;
  await pyramid(raw,win,w,h,levels,dest,map,()=>progress(i,job.label),gamma);
  cs.push({Name:job.label,Path:dest,Rendered:false,DisplayWindow:win,SourceChannel:job.id+1,
   DisplayGamma:gamma,DisplayMethod:job.window?'author':fixed?.manual?'manual':plan.shared?'pooled':'percentile',
   DisplayImages:fixed?.slides??1});
 }
 progress(plan.jobs.length,'Done');
 const d={Title:title,MosaicFlipH:plan.MosaicFlipH,MosaicFlipV:plan.MosaicFlipV,Rotation:plan.rotation??0,Header:plan.header||'',PixelsPerMicron:mpp>0?1/mpp:0,Images:[{Name:'i0',Path:'images',
  Width:w,Height:h,MaxLevel:levels,TileSize:[512,512]}],Channels:cs,Groups:plan.groups,
  FirstGroup:plan.first,FirstViewport:plan.viewport,Stories:[{Name:title,Waypoints:plan.waypoints||[]}],MosaicRegion:{x,y,w,h}};
 if(!plan.jobs[0].window)d.MosaicContrast={InputBits:source.bits,Percentiles:limits,
  Scope:plan.shared?'pooled':'image',Tissue:plan.scanned?.tissue||tissue?.info||null};
 if(factor>1){
  d.MosaicRegion={x:0,y:0,w:source.w,h:source.h};
  d.MosaicDownsample=factor;
 }
 return {d,map}
}
async function buildOME(...args){
 const {d,map}=await convertOME(...args);
 if(!start(d,map)){$('dlg').close();return}
 changed=true;say('Story ready. Save waypoints, then export HTML or ZIP.');
}

function initialFlips(){return {MosaicFlipH:$('initialFlipH').checked,MosaicFlipV:$('initialFlipV').checked}}
const initialRotationField='<label>Rotation (° clockwise)<input type="number" step="any" id="initialRotation" value="0" required></label><div class="row"><label><input type="checkbox" id="initialFlipH"> Flip horizontally</label><label><input type="checkbox" id="initialFlipV"> Flip vertically</label></div>';
function showSetup(source,project){
 const plan=project?authorPlan(project,source):null;
 const common='<label>Story title<input type="text" id="storyName"></label><div class="row"><label class="grow">Pixel size (µm)<input type="number" min="0" step="any" id="spacing" placeholder="Uncalibrated"></label><div id="sizeSummary" class="muted"></div></div>';
 const channelForm=initialRotationField+'<div class="row spread"><strong>Channels</strong><div class="row"><button id="allPlanes">All</button><button id="noPlanes">None</button></div></div><div id="planes"></div>'+
  '<details id="limits"><summary>Region and contrast</summary><p class="muted">Enter a pixel region relative to the upper left of the full image. Contrast uses per-channel percentiles.</p><div class="numbers">'+
  ['X','Y','Width','Height','Low %','High %'].map((t,i)=>'<label>'+t+'<input type="number" id="value'+i+'" step="any" min="0"></label>').join('')+'</div></details>'+
  '<div id="ceSetup"><select id="tissueReference" aria-label="Contrast reference"><option value="">All pixels</option></select>'+
  '<button id="previewContrast">Preview histogram</button></div><div class="contrastEditor" id="contrastPanel"></div>';
 modal(project?'Convert Minerva project':'Build from OME-TIFF',common+
  (plan?'<p id="projectSummary"></p><p class="muted">Check that the TIFF matches this project. Channels are mapped by index. Masks, linked plots and audio are omitted.</p>':channelForm)+
  '<p id="omeHint" class="muted"></p><progress hidden id="conversion"></progress><div class="row spread"><button id="cancelImport">Cancel</button><button class="primary" id="buildStory">'+(plan?'Convert story':'Create story')+'</button></div>');
 $('storyName').value=plan?.title||source.name;
 $('spacing').value=(plan?.mpp??source.mpp)||'';
 put('sizeSummary',source.w.toLocaleString()+' × '+source.h.toLocaleString()+' px · '+source.bits+' bit');
 const controls=[],edits=new Map();
 let validatePreview;
 function invalidate(){
  if(!validatePreview)return;
  validatePreview=null;edits.clear();$('contrastPanel').replaceChildren();
  put('omeHint','Inputs changed. Preview again to adjust marker ranges.')
 }
 if(plan){
  put('projectSummary',(plan.mismatch?'Warning • The selected filename differs from the one saved in the project. Verify the slide before converting.\n':'')+plan.groups.length+' groups · '+plan.waypoints.length+' waypoints\n'+plan.jobs.map(j=>(j.id+1)+' → '+j.label).join('  ·  '));
 }else{
  for(const plane of source.planes){
   const row=document.createElement('div');row.className='plane';
   row.innerHTML='<input type="checkbox" checked><small></small><input type="text"><input type="color">';
   const [on,id,name,color]=row.children;
   id.textContent=plane.id+1;on.setAttribute('aria-label','Include channel '+id.textContent);
   name.value=plane.label;name.setAttribute('aria-label','Channel '+id.textContent+' label');
   color.value='#'+plane.color;color.title='Channel '+id.textContent+' color';
   color.style.setProperty('--color',color.value);color.oninput=()=>color.style.setProperty('--color',color.value);
   $('planes').append(row);controls.push({on,name,color,plane})
  }
  const ref=$('tissueReference'),nuclear=nuclearReference(source.planes);
  for(const p of source.planes)ref.add(new Option('Tissue · '+p.label,p.label));
  if(nuclear)ref.insertBefore([...ref.options].find(o=>o.value===nuclear.label),ref.options[1]);
  ref.value='';
  for(const input of $$('#planes input:not([type=color]),#limits input,#tissueReference'))input.oninput=invalidate;
  $('allPlanes').onclick=()=>{invalidate();controls.forEach(c=>c.on.checked=true)};
  $('noPlanes').onclick=()=>{invalidate();controls.forEach(c=>c.on.checked=false)};
  [0,0,source.w,source.h,1,99.9].forEach((v,i)=>$('value'+i).value=v);
  $('limits').open=source.w*source.h>32e6||source.w*source.h*controls.length>128e6;
 }
 put('omeHint',(source.multiple?'Using the first OME image. ':'')+(plan?'':'Groups start with up to four channels each. ')+'Only rendered display tiles are exported. '+TIFF_HELP);
 const btn=$('buildStory'),meter=$('conversion'),hint=$('omeHint');
 $('cancelImport').onclick=()=>$('dlg').close();
 if(!plan)$('previewContrast').onclick=()=>run(true);
 btn.onclick=()=>run(false);
 async function run(preview){
  const disable=$$('#content input,#content select,#content button:not(#cancelImport)').filter(el=>!el.disabled);

  try{
   put('error','');
   const title=$('storyName').value.trim(),mpp=Number($('spacing').value);
   check(title&&Number.isFinite(mpp)&&mpp>=0&&$('spacing').validity.valid,'Check title and pixel size.');
   let details=plan,region={x:0,y:0,w:source.w,h:source.h},limits=[1,99.9];
   if(!plan){
    const jobs=controls.filter(c=>c.on.checked).map(c=>({...c.plane,label:c.name.value.trim(),color:c.color.value.slice(1)}));
    check(jobs.length&&jobs.every(j=>j.label)&&new Set(jobs.map(j=>j.label)).size===jobs.length,'Choose channels with unique, non-empty labels.');
    const [x,y,w,h,lo,hi]=Array.from({length:6},(_,i)=>$('value'+i).valueAsNumber);
    check([x,y,w,h].every(Number.isSafeInteger)&&x>=0&&y>=0&&w>0&&h>0&&x+w<=source.w&&y+h<=source.h,'Choose a region inside the image using whole pixels.');
    check(lo>=0&&hi<=100&&hi>lo,'Percentiles must satisfy 0 ≤ low < high ≤ 100.');
    const rotation=$('initialRotation').valueAsNumber;
    check(Number.isFinite(rotation),'Enter a rotation in degrees.');
    region={x,y,w,h};limits=[lo,hi];
    if(!preview)validatePreview?.();
    details={jobs,groups:[],...initialFlips(),rotation,reference:$('tissueReference').value,
     settings:new Map([...edits].map(([key,value])=>[key,{...value,manual:true,bits:source.bits}]))};
    for(let k=0;k<jobs.length;k+=4){
     const panel=jobs.slice(k,k+4);
     details.groups.push({Name:'Panel '+(k/4+1),Channels:panel.map(j=>j.label),Colors:panel.map(j=>j.color)})
    }
   }
   meter.hidden=false;meter.removeAttribute('value');meter.max=details.jobs.length;
   disable.forEach(e=>e.disabled=true);
   if(preview){
    const pool=new Map();
    await scanContrast(source,details,region,1,pool,(i,label)=>{
     check(btn.isConnected&&$('dlg').open,'Preview canceled');
     meter.value=i;hint.textContent='Reading '+label
    });
    const host=$('contrastPanel');
    validatePreview=contrastEditor(host,pool,limits,edits);
    host.scrollIntoView({block:'nearest'});
    hint.textContent='Adjust each marker before generating tiles. Gamma above 1 brightens midtones.';
    return
   }
   await buildOME(source,details,region,limits,title,mpp,(i,label)=>{
    if(!$('dlg').open||!btn.isConnected)throw new Error('Import canceled');
    if(meter.value!==i||!meter.hasAttribute('value')){
     meter.value=i;hint.textContent='Converting '+Math.min(i+1,meter.max)+' of '+meter.max+' · '+label;
    }
   });
  }catch(e){
   if(btn.isConnected&&$('dlg').open){
    hint.textContent='';problem(e)
   }
  }finally{
   meter.hidden=true;disable.forEach(e=>e.disabled=false)
  }
 }
}
async function loadSource(file,jsonFile){
 modal('Reading metadata','<p id="pending">Inspecting the selected image…</p>');
 const pending=$('pending');
 try{
  check(!jsonFile||jsonFile.size<=16e6,'Project JSON is too large.');
  const source=await readOME(file);
  const project=jsonFile?JSON.parse((await jsonFile.text()).replace(/^\uFEFF/,'')):null;
  if(pending.isConnected&&$('dlg').open)showSetup(source,project);
 }catch(e){if(pending.isConnected&&$('dlg').open)problem(e)}
}
function published(d,assets,hash){
 const opening=hash?minervaOpening(d,hash):null;
 const p=parse(d),dirs=new Set(p.cc.map(c=>c.p)),map=new Map(),keys=new Set();
 for(const [name,blob] of assets){
  const dir=name.slice(0,name.lastIndexOf('/'));
  if(!dirs.has(dir))continue;
  const stem=name.slice(0,name.lastIndexOf('.'));
  check(!keys.has(stem),'Duplicate tile '+stem);
  keys.add(stem);map.set(name,blob);
 }
 let expected=0;
 for(let z=0;z<=p.m;z++)expected+=Math.ceil(p.w/(p.u*2**z))*Math.ceil(p.h/(p.v*2**z))*dirs.size;
 check(map.size,'No matching image tiles. Select the complete local exhibit with its tile folders.');
 const parts=[p.cc.length+' layers',p.sets.length+' groups',p.wps.length+' waypoints'];
 let warnings=[];
 if(opening)warnings.push(openingSummary(opening,p));
 if(map.size!==expected)warnings.push('Found '+map.size+' tiles for '+expected+' expected positions. Sparse or incomplete levels may show blank regions.');
 if(d.Masks?.length||p.wps.some(w=>Object.keys(w).some(k=>k.startsWith('Vis'))))warnings.push('Masks and plots are omitted.');
 if(d.Stories?.length>1)warnings.push('Stories will play as one sequence.');
 modal('Import Minerva story','<label>Story title<input type="text" id="importTitle"></label><p id="importCount"></p><p class="muted" id="importDetails"></p><p id="warnings"></p><button class="primary" id="importNow">Open in Mosaic</button>');
 $('importTitle').value=d.Title||d.Name||d.Stories?.[0]?.Name||p.image.Description||'Imported story';
 put('importCount',parts.join(' · ')+'\n'+p.w+' × '+p.h+' px');
 put('importDetails',p.sets.map(g=>g.name).join(' · ')+'\n\nEdit the story, then export as HTML or ZIP.');put('warnings',warnings.join('\n'));
 $('importNow').onclick=()=>{try{d.Title=$('importTitle').value.trim()||'Imported story';start(d,map,false,null,false,opening)}catch(e){problem(e)}};
}
const jsonPath=/(^|\/)exhibit\.json$/i;
async function openPublished(entries,signal,hash,consume=published){
 const exhibits=[...entries.keys()].filter(k=>jsonPath.test(k)&&!k.startsWith('__MACOSX/'));
 check(exhibits.length===1,'Choose one published folder or ZIP with exactly one exhibit.json and its image tiles.');
 const f=entries.get(exhibits[0]),prefix=exhibits[0].slice(0,-12);
 check(f.size<=16e6,'Exhibit JSON is too large.');
 const map=new Map();
 for(const [name,v] of entries)if(name.startsWith(prefix)&&tileName.test(name))map.set(name.slice(prefix.length),v);
 const d=JSON.parse((await f.text()).replace(/^\uFEFF/,''));
 if(!signal?.aborted)return consume(d,map,hash);
}
// The 1 GB budget counts image data. Leave space for the viewer, manifest
// and directory so a package right at the limit can be opened again.
const ZIP_LIMIT=1_000_000_000,ZIP_CONTAINER_LIMIT=ZIP_LIMIT+40_000_000;
async function readZip(file,signal,hash,progress,consume){
 check(file.size<=ZIP_CONTAINER_LIMIT,'Large archive. Extract the ZIP and choose Minerva folder.');
 const entries=new Map(),accepted=new Set();
 let expanded=0,tiles=0,manifests=0;
 const archive=new MosaicCodecs.Unzip(entry=>{
  const name=entry.name.replace(/^(\.\/)+/,'');
  const json=jsonPath.test(name);
  if(name.startsWith('__MACOSX/')||(!json&&!tileName.test(name)))return;
  check(!name.startsWith('/')&&clean(name)===name&&!accepted.has(name),'Invalid or duplicate ZIP path.');
  check(json?++manifests===1:++tiles<65000,'Choose one exhibit with fewer than 65,000 tiles.');
  const max=json?16e6:32e6;
  check(entry.originalSize==null||entry.originalSize<=max,'Archive entry is too large. Extract the ZIP and choose Minerva folder.');
  accepted.add(name);
  const parts=[];
  let size=0;
  entry.ondata=(error,data,final)=>{
   if(error)throw error;
   size+=data.length;
   check(size<=max,'Archive entry is too large. Extract the ZIP and choose Minerva folder.');
   if(!json)check((expanded+=data.length)<=ZIP_LIMIT,'ZIP exceeds 1 GB of tiles. Extract it and choose Minerva folder.');
   parts.push(data);
   if(final){
    check(entry.originalSize==null||size===entry.originalSize,'Incomplete archive entry.');
    const ext=name.split('.').pop().toLowerCase().replace(/^jpg$/,'jpeg');
    entries.set(name,new Blob(parts,{type:json?'application/json':'image/'+ext}));
   }
  };
  entry.start();
 });
 archive.register(MosaicCodecs.UnzipInflate);
 // Bound input buffers and check actual decompressed lengths as data arrives.
 const batch=4*1024*1024,chunk=32768;
 for(let start=0;start<file.size;start+=batch){
  const bytes=new Uint8Array(await file.slice(start,start+batch).arrayBuffer());
  if(signal?.aborted)return;
  for(let i=0;i<bytes.length;i+=chunk)
   archive.push(bytes.subarray(i,i+chunk),start+i+chunk>=file.size);
  if(progress)progress.value=(start+bytes.length)/file.size;
 }
 check(entries.size===accepted.size,'Incomplete ZIP archive.');
 return openPublished(entries,signal,hash,consume);
}
function bindSources(){
 $('pick').onclick=()=>$('folder').click();
 $('pickImages').onclick=()=>$('images').click();
 $('pickOME').onclick=()=>$('tiff').click();
 $('pickZip').onclick=()=>$('archive').click();
 $('pickAuthor').onclick=()=>{
  modal('Minerva Author project','<p>Choose the project and the exact TIFF used to create it. They can be in different folders.</p><label>Story configuration<input type="file" id="authorJSON" accept=".json"></label><label>Original OME-TIFF<input type="file" id="authorTIFF" accept=".tif,.tiff"></label><button class="primary" id="pair">Review project</button>');
  $('pair').onclick=()=>{
   const project=$('authorJSON').files[0],tiff=$('authorTIFF').files[0];
   if(!project||!tiff)return put('error','Select both files. A JSON project does not contain the image data.');
   loadSource(tiff,project);
  }
 }
};
$('tiff').onchange=e=>{const f=e.target.files[0];e.target.value='';if(f)loadSource(f)};
$('archive').onchange=async e=>{
 const f=e.target.files[0];e.target.value='';if(!f)return;
 modal('Reading ZIP','<progress id="zipProgress" max="1" value="0"></progress><p>Checking the story and image tiles…</p>');
 const job=newJob();
 try{await readZip(f,job.signal,'',$('zipProgress'))}
 catch(e){if(!job.signal.aborted)problem(e)}
 finally{if(requestJob===job)requestJob=null}
};
$('folder').onchange=async e=>{
 const fs=[...e.target.files];e.target.value='';
 try{await openPublished(new Map(fs.map(f=>[f.webkitRelativePath,f])))}catch(e){problem(e)}
};
