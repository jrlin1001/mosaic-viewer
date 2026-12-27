// The reserved prefix ends immediately before ,"tiles":. Offsets are UTF-8 bytes.
const encodeUTF8=new TextEncoder(), MiB=1024*1024;
const storyTag='<script id="pay'+'load" type="application/json">',endTag='</scr'+'ipt>';
const tileTag='<script type="application/octet-stream" class="mosaic-block">';
const saveJSON=value=>JSON.stringify(value).replaceAll('<','\\u003c');
const revisionID=()=>Array.from(crypto.getRandomValues(new Uint8Array(16)),n=>n.toString(16).padStart(2,'0')).join('');
const settingsBytes=(exhibit,info)=>encodeUTF8.encode(saveJSON({mosaicSave:info,exhibit}).slice(0,-1));
let librarySave=null,localHandle=null;
function portablePayload(exhibit,tiles,blockSize){
 const info={version:1,id:revisionID(),revision:revisionID(),room:MiB};
 while(settingsBytes(exhibit,info).length>info.room){
  info.room*=2;
  requireThat(info.room<=8*MiB,'Large story settings. Reduce annotations or use ZIP.')
 }
 const start=settingsBytes(exhibit,info);
 const table=encodeUTF8.encode(',"tiles":'+saveJSON(tiles)+',"blockSize":'+blockSize+'}');
 requireThat(info.room+table.length<=16000000-128,'The tile index and settings are too large. Use ZIP.');
 return new Blob([start,' '.repeat(info.room-start.length),table])
}
async function readEmbedded(file){
 let text='',a=-1,b=-1;
 // Read only the bounded header, even for a large standalone story.
 for(let size=2*MiB;size<=32*MiB;size*=2){
  text=await file.slice(0,Math.min(size,17000000)).text();
  a=text.indexOf(storyTag);
  requireThat(a>=0&&a<512*1024,'Select a self-contained Mosaic HTML file.');
  a+=storyTag.length;b=text.indexOf(endTag,a);
  if(b>=0||size>=file.size)break
 }
 requireThat(b>a&&b-a<=16000000,'Incomplete or oversized story settings.');
 const raw=text.slice(a,b),data=JSON.parse(raw);
 requireThat(!data.linked&&data.exhibit&&Array.isArray(data.tiles)&&data.tiles.length&&
  Number.isSafeInteger(data.blockSize)&&data.blockSize>0,'Only embedded Mosaic HTML stories can be updated.');
 const start=encodeUTF8.encode(text.slice(0,a)).length;
 const bytes=encodeUTF8.encode(raw);
 requireThat((await file.slice(start,start+1).text())===raw[0],'Unsupported HTML encoding. Use Save as.');
 return {data,bytes,start,end:start+bytes.length}
}
async function upgradeFile(file){
 const {data,end}=await readEmbedded(file);
 // Existing 2.2 files can also be repackaged with the new standalone viewer.
 parse(migrateSlideport(data.exhibit));
 const [before,after]=shell.split('__'+'PAYLOAD__');
 const parts=[before,portablePayload(data.exhibit,data.tiles,data.blockSize)];
 // Never copy executable markup from the selected document.
 let offset=end;
 const separator=endTag+tileTag;
 for(const [name,size] of data.tiles){
  requireThat(typeof name==='string'&&Number.isSafeInteger(size)&&size>0&&size<=32e6,'Invalid tile index.');
  for(let i=0;i<size;i+=data.blockSize){
   const n=Math.min(size-i,data.blockSize),length=Math.ceil(n/3)*4;
   const part=await file.slice(offset,offset+separator.length+length+48).text();
   const head=part.slice(separator.length).match(/^data:image\/(?:jpeg|png|webp);base64,/);
   requireThat(part.startsWith(separator)&&head,'Missing tile block.');
   const a=separator.length+head[0].length,b=a+length,value=part.slice(a,b);
   requireThat(part.startsWith(endTag,b)&&/^[a-zA-Z0-9+/]+={0,2}$/.test(value)&&
    length/4*3-(value.endsWith('==')?2:value.endsWith('=')?1:0)===n,'Truncated image tile.');
   parts.push(file.slice(offset,offset+b));offset+=b;
  }
 }
 parts.push(after);
 return new Blob(parts,{type:'text/html'})
}
function chooseUpgrade(){
 const input=document.createElement('input');input.type='file';input.accept='.html,.htm';
 input.onchange=async()=>{
  const file=input.files[0];if(!file)return;
  modal('Upgrade Mosaic HTML','<p id="upgradeMessage">Checking embedded tiles…</p>');
  try{
   const result=await upgradeFile(file);
   saveFile(result,file.name.replace(/\.html?$/i,'')+'-upgraded.html');
   put('upgradeMessage','Open the downloaded copy to use Save. Your original file is unchanged.')
  }catch(e){problem(e)}
 };
 input.click()
}
function verifyStory(data,bytes){
 const info=data.mosaicSave;
 requireThat(info?.version===1&&info.id===writableStory.id&&info.revision===writableStory.revision&&
  info.room===writableStory.room&&[1,2,4,8].includes(info.room/MiB)&&
  JSON.stringify(data.tiles)===initialTileIndex,'Different story or newer revision. Reopen the correct file before saving.');
 requireThat(new TextDecoder().decode(bytes.slice(info.room,info.room+9))===',"tiles":','Invalid settings boundary. Use Save as.')
}
async function writeLocal(exhibit){
 // Browser-managed writes can use a temporary full copy internally.
 if(!localHandle){
  const [handle]=await window.showOpenFilePicker({multiple:false,types:[{description:'Mosaic HTML',accept:{'text/html':['.html','.htm']}}]});
  localHandle=handle
 }
 const handle=localHandle;
 try{
  const file=await handle.getFile(),{start,bytes,data}=await readEmbedded(file);
  verifyStory(data,bytes);
  const info={...data.mosaicSave,revision:revisionID()};
  const change=settingsBytes(exhibit,info);
  requireThat(change.length<=info.room,'Settings area full. Choose Save as to create a larger story.');
  let used=info.room;
  while(used>0&&bytes[used-1]===32)used--;
  const patch=new Uint8Array(Math.max(change.length,used)).fill(32);patch.set(change);
  const writer=await handle.createWritable({keepExistingData:true,mode:'exclusive'});
  try{
   const latest=await handle.getFile();
   requireThat(latest.size===file.size&&latest.lastModified===file.lastModified,'File changed. Reopen it before saving.');
   const live=await readEmbedded(latest);verifyStory(live.data,live.bytes);
   requireThat(start===live.start,'File layout changed. Reopen it before saving.');
   await writer.write({type:'write',position:start,data:patch});
   await writer.close()
  }catch(e){await writer.abort().catch(()=>{});throw e}
  const saved=await handle.getFile();
  const checkBytes=new Uint8Array(await saved.slice(start,start+patch.length).arrayBuffer());
  requireThat(saved.size===file.size&&checkBytes.length===patch.length&&checkBytes.every((n,i)=>n===patch[i]),'Could not verify the saved file. Reopen it.');
  writableStory=info;
  return patch.length
 }catch(e){localHandle=null;throw e}
}
function saveStory(){
 if(!im||drag)return;
 pausePlayback();
 const local=seq===1&&writableStory&&location.protocol==='file:'&&typeof window.showOpenFilePicker==='function';
 const catalog=seq===1&&librarySave;
 if(!catalog&&!local){
  modal('Save a copy','<p>Direct saving requires a writable Library story or a local, upgraded HTML in a browser with file access. Use Save as to keep your changes in a new file.</p><button class="primary" id="saveCopy">Save as…</button>');
  $('saveCopy').onclick=()=>studio('outputs');return
 }
 const upgrade=catalog&&!writableStory;
 modal(upgrade?'Upgrade and save':'Save settings','<div id="partialForm"><p id="saveNote"></p><label><input type="checkbox" id="saveCurrent" checked> Update this waypoint with the current view</label><label><input type="checkbox" id="startCurrent" checked> Open at this waypoint</label><div class="row"><button id="saveCopy">Save as…</button><button class="primary grow" id="writeSettings"></button></div></div>');
 put('saveNote',upgrade?'This first save rebuilds the HTML with the current viewer and backs up the original. Future saves update only the settings area.':
  catalog?'Update this local HTML and keep a settings backup. Published projects sync automatically.':
  'Choose this same HTML file when prompted. The browser may copy it internally. Use Save as first if you need a backup.');
 put('writeSettings',upgrade?'Upgrade and save':'Save settings');
 $('saveCopy').onclick=()=>studio('outputs');
 $('writeSettings').onclick=async()=>{
  const openHere=$('startCurrent').checked,current=$('saveCurrent').checked;
  const story=savedStory(current,ex.Title,openHere);
  const dialog=$('dlg');
  $('writeSettings').disabled=$('saveCopy').disabled=$('close').disabled=true;
  dialog.oncancel=e=>e.preventDefault();
  try{
   const count=catalog?await librarySave(story,upgrade):await writeLocal(story);
   steps=clone(story.Stories[0].Waypoints);openAtCurrent=openHere;changed=false;
   dialog.close();storyUI();say(upgrade?'Upgraded and saved. Original backed up.':'Settings saved · '+count.toLocaleString()+' bytes written')
  }catch(e){put('error',e.name==='AbortError'?'Save cancelled.':e.message+' You can also use Save as.')}
  finally{dialog.oncancel=null;$('writeSettings').disabled=$('saveCopy').disabled=$('close').disabled=false}
 }
}
$('saveStory').onclick=saveStory;
