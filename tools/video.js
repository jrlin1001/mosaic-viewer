// The clean video uses a separate canvas, so the player and recorder controls
// never cover the specimen. The image, overlays and scale come from one paint.
const videoButton=$('record');
let movie=null,clip=null;

function videoText(c,text,width,size,minSize,maxHeight,bold=false){
 // Fit the narrative first, then ellipsize if even the smallest font overflows.
 let lines,leading;
 for(;size>=minSize;size--){
  c.font=(bold?'bold ':'')+size+'px Arial, sans-serif';
  leading=Math.round(size*1.26);lines=[];
  for(const paragraph of text.slice(0,5000).split(/\n/)){
   let line='';
   for(const word of paragraph.trim().split(/\s+/)){
    const next=line?line+' '+word:word;
    if(line&&c.measureText(next).width>width){lines.push(line);line=word}
    else line=next;
   }
   lines.push(line);
  }
  if(leading*lines.length<=maxHeight)break;
 }
 const n=Math.floor(maxHeight/leading);
 if(lines.length>n||text.length>5000){
  lines=lines.slice(0,n);lines[lines.length-1]+='…';
 }
 return {lines,leading};
}

function videoFrame(c){
 const left=1344,right=1872,col=right-left;
 const text=(s,x,y,size,color='#f5f5fa',bold=false,w=col)=>{
  c.font=(bold?'bold ':'')+size+'px Arial, sans-serif';
  c.fillStyle=color;c.fillText(s,x,y,w);
 };
 const box=(x,y,w,h,color)=>{c.fillStyle=color;c.fillRect(x,y,w,h)};
 const block=(s,y,size,minSize,h,bold,color)=>{
  const {lines,leading}=videoText(c,s,col,size,minSize,h,bold);
  c.fillStyle=color;
  for(const line of lines){c.fillText(line,left,y,col);y+=leading}
  return y;
 };
 const mint='#6be6d0',lavender='#bfafff',muted='#bfc2d6';
 c.textBaseline='top';
 box(0,0,1920,1080,'#080910');
 box(1296,0,624,1080,'#181922');
 // Preserve the canvas aspect ratio and physical calibration under resizing.
 const labelHeight=comparison?44:0;
 const k=Math.min(1296/canvas.width,(980-labelHeight)/canvas.height);
 const w=canvas.width*k,h=canvas.height*k;
 const imageX=(1296-w)/2,imageY=100+(980-h+labelHeight)/2;
 c.drawImage(canvas,imageX,imageY,w,h);
 if(comparison){
  box(imageX,imageY-labelHeight,w,labelHeight,'#181922');
  text('A   '+groups[group].name,imageX+10,imageY-34,22,lavender,true,w/2-18);
  text('B   '+comparison.Group,658,imageY-34,22,mint,true,w/2-18);
 }
 text(ex.Title,40,32,32,'#f6f5fe',true,1216);
 box(40,96,1216,2,'#363846');
 const bar=$('scale'),length=parseFloat(bar.firstElementChild.style.width)*w/W;
 const line=Math.max(172,length+40);
 box(1256-line,963,line,80,'rgba(6,7,14,.86)');
 text(bar.textContent,1276-line,976,23,'white',false,line-40);
 box(1276-line,1016,length,4,'white');
 box(1276-line,1008,3,12,'white');box(1273-line+length,1008,3,12,'white');

 text('MOSAIC',left,45,23,mint,true);
 text('WAYPOINT   '+pad(index+1)+' / '+pad(steps.length),right-215,45,21,muted,true,215);
 box(left,94,col,5,'#404153');box(left,94,col*(index+1)/steps.length,5,lavender);
 const y=block($('storyTitle').textContent,137,43,30,116,true,'#fafaff')+22;
 const legend=(g,mix)=>[...g.ids,...mix.map((_,i)=>i).filter(i=>!g.ids.includes(i))]
  .filter(i=>mix[i].on&&mix[i].gain>0);
 const ids=legend(groups[group],layers);
 const other=comparison?legend(groups.find(g=>g.name===comparison.Group),comparison.MosaicLayers):[];
 const rows=Math.max(1,Math.min(5,comparison?Math.max(ids.length,other.length):Math.ceil(ids.length/2)));
 const base=1036-rows*46-77;
 block($('desc').textContent,y,29,18,base-y-14,false,'#d4d6e2');
 box(left,base,col,2,'#424453');
 function key(title,x,color,list,mix){
  const limit=comparison?5:10;
  text(title,x,base+22,26,color,true,comparison?252:col);
  if(!list.length)text('Channels off',x,base+76,24,muted);
  list.slice(0,limit).forEach((id,j)=>{
   const start=x+(comparison?0:j%2*272),top=base+76+(comparison?j:Math.floor(j/2))*46;
   if(j===limit-1&&list.length>limit)return text('+'+(list.length-j)+' more',start,top,24,muted);
   box(start,top+2,22,22,channels[id].rgb?'#ddd':mix[id].color);
   text(channels[id].name,start+35,top,24,'#f5f5fa',false,222);
  });
 }
 key((comparison?'A   ':'')+groups[group].name,left,lavender,ids,layers);
 if(comparison)key('B   '+comparison.Group,left+272,mint,other,comparison.MosaicLayers);
}

function videoEncoder(stream){
 const audio=stream.getAudioTracks().length>0;
 const types=[audio?'video/mp4;codecs=avc1,mp4a.40.2':'video/mp4;codecs=avc1',
  audio?'video/webm;codecs=vp8,opus':'video/webm;codecs=vp8','video/webm','video/mp4'];
 for(const mimeType of types){
  if(!MediaRecorder.isTypeSupported(mimeType))continue;
  try{return new MediaRecorder(stream,{mimeType,videoBitsPerSecond:6000000})}
  catch(e){if(e.name!=='NotSupportedError')throw e}
 }
 throw Error('No compatible MP4 or WebM encoder. Try another browser or turn off audio.');
}

function videoLabel(label,iconName='video'){
 videoButton.innerHTML=icon(iconName)+'<span></span>';
 videoButton.lastChild.textContent=label;
 videoButton.title=videoButton.ariaLabel=label;
 videoButton.classList.toggle('recording',!!movie);
}
function videoResult(){
 modal('Recording ready','<p id="videoInfo"></p><p class="muted">Save before leaving this page. Closing this dialog keeps the clip under Video.</p>'+
  '<div class="row"><button id="discardVideo" class="danger">Discard</button><div class="grow"></div><button id="saveVideo" class="primary"></button></div>');
 put('videoInfo',clip.note+' '+clip.ext.toUpperCase()+' · '+(clip.file.size/1e6).toFixed(2)+' MB');
 put('saveVideo','Save '+clip.ext.toUpperCase());
 $('saveVideo').onclick=()=>saveFile(clip.file,clip.name+'.'+clip.ext);
 $('discardVideo').onclick=()=>{clip=null;videoLabel('Record video');$('dlg').close()};
}

function finishVideo(note=''){
 const m=movie;
 if(!m||m.stopping)return;
 m.stopping=true;m.note=note;
 if(m.tour)pausePlayback();
 clearInterval(m.tick);
 if(m.recorder?.state==='recording')m.recorder.stop();
 m.stream?.getTracks().forEach(t=>t.stop());
 if(!m.started){
  movie=null;videoLabel('Record video');
  if(note)say(note);
 }else videoLabel('Finishing…','stop');
}

function beginVideo(m){
 const recorder=m.recorder=videoEncoder(m.stream);
 const chunks=[];
 let size=0;
 recorder.ondataavailable=e=>{
  if(!e.data.size)return;
  chunks.push(e.data);size+=e.data.size;
  if(size>=500_000_000)finishVideo('Stopped at the video size limit.');
 };
 recorder.onerror=()=>{m.failed=true;finishVideo('The browser stopped encoding.')};
 recorder.onstop=()=>{
  finishVideo();movie=null;
  if(!size||m.failed){
   videoLabel('Record video');say('No video saved. Try another browser or turn off audio.');return;
  }
  const type=(chunks[0].type||recorder.mimeType).split(';')[0];
  clip={name:m.name,ext:type==='video/mp4'?'mp4':'webm',file:new Blob(chunks,{type}),note:m.note};
  videoLabel('Save video','export');
  if(!$('dlg').open&&!document.hidden)videoResult();
  else say('Recording ready. Choose Save video.');
 };
 m.stream.getVideoTracks()[0].onended=()=>finishVideo('Sharing stopped.');
 recorder.start(1000);
 m.started=performance.now();
 videoLabel('Stop 00:00','stop');
 if(m.tour)setPlaying(true);
}

function updateVideo(m){
 if(m!==movie||m.stopping)return;
 try{
  if(m.context){
   if(missing)return finishVideo('Stopped because image tiles are missing.');
   if(!waiting&&!dirty&&drawID!==m.lastDraw){
    videoFrame(m.context);m.lastDraw=drawID;
   }
   // Retain the last complete frame during tile loading. Redraw a background
   // pixel to keep stationary frames flowing to the encoder between paints.
   if(!m.lastDraw)return;
   m.context.fillStyle='#080910';m.context.fillRect(0,0,1,1);
  }
  if(!m.started)beginVideo(m);
  const seconds=Math.floor((performance.now()-m.started)/1000);
  if(seconds!==m.elapsed){
   m.elapsed=seconds;
   videoLabel('Stop '+pad(Math.floor(seconds/60))+':'+pad(seconds%60),'stop');
  }
 }catch(e){finishVideo(e.name==='SecurityError'?'Reopen the image folder via Open or choose browser tab capture.':e.message)}
}

async function startVideo(){
 const tab=$('videoSource').value==='tab',audio=$('videoAudio').checked;
 const m=movie={tour:$('videoTour').checked,name:stem().slice(0,90)+'-'+Date.now()};
 $('dlg').close();
 videoLabel('Cancel recording','stop');
 try{
  if(tab){
   const stream=await navigator.mediaDevices.getDisplayMedia({
    video:{displaySurface:'browser',frameRate:{ideal:30}},audio,preferCurrentTab:true,
    selfBrowserSurface:'include',surfaceSwitching:'exclude',monitorTypeSurfaces:'exclude',systemAudio:'exclude'
   });
   if(movie!==m){stream.getTracks().forEach(t=>t.stop());return}
   m.stream=stream;
   const [video]=stream.getVideoTracks();
   requireThat(video?.getSettings().displaySurface==='browser','Choose the Mosaic browser tab. Screens and windows are disabled.');
   if(window.CropTarget&&video.cropTo)await video.cropTo(await CropTarget.fromElement(document.body));
   if(movie!==m)return;
   requireThat(video.readyState==='live','Tab sharing ended.');
   say(stream.getAudioTracks().length?'Recording with tab audio.':'Recording without audio.');
  }else{
   // Verify origin cleanliness before changing waypoints or requesting a stream.
   ctx.getImageData(0,0,1,1);
   const output=document.createElement('canvas');output.width=1920;output.height=1080;
   m.context=output.getContext('2d',{alpha:false});
   m.stream=output.captureStream(15);
  }
  if(m.tour)visit(0);
  m.tick=setInterval(()=>updateVideo(m),100);
  updateVideo(m);
 }catch(e){
  if(movie!==m)return;
  const message=e.name==='NotAllowedError'?'Tab sharing canceled or denied.':e.name==='SecurityError'?
   'Open the extracted folder through Open before recording, or choose browser tab capture.':e.message;
  finishVideo(message);
 }
}

function videoOptions(){
 if(movie)return finishVideo('Stopped manually.');
 if(clip)return videoResult();
 const tab=!!navigator.mediaDevices?.getDisplayMedia;
 modal('Record video','<label>Video source<select id="videoSource"><option value="story">Story video · 1080p</option>'+
  '<option value="tab" '+(tab?'':'disabled')+'>Browser tab · includes controls</option></select></label>'+
  '<p id="videoHint"></p><label id="videoSound" hidden><input id="videoAudio" type="checkbox"> Include tab audio if shared</label>'+
  '<label><input type="checkbox" id="videoTour" '+(steps.length>1?'checked':'disabled')+'> Play all saved waypoints once</label>'+
  '<p id="videoTiming" class="muted"></p><p class="muted">Saved locally as MP4 or WebM, depending on your browser. Recording stops at about 500 MB.</p>'+
  '<div class="row"><div class="grow"></div><button id="startVideo" class="primary">Start recording</button></div>');
 $('videoSource').onchange=()=>{
  const useTab=$('videoSource').value==='tab';
  $('videoSound').hidden=!useTab;
  put('videoHint',useTab?'Choose this Mosaic tab only. Everything visible in the shared tab may appear in the video.':
   'Record the image, visible marks, scale, waypoint text and channel legend without controls or audio. Works offline.');
 };
 $('videoTour').onchange=()=>put('videoTiming',$('videoTour').checked?
  'Starts at the first saved view, replacing unsaved adjustments. Uses the Autoplay interval of '+playbackSettings().seconds+' seconds and stops after the last view.':
  'Explore the current view freely, then select Stop to finish.');
 $('videoSource').onchange();$('videoTour').onchange();
 if(!window.MediaRecorder?.isTypeSupported||(!canvas.captureStream&&!tab)){
  $('startVideo').disabled=true;put('error','Recording is unavailable in this browser.');
 }else{
  if(!canvas.captureStream){$('videoSource').options[0].disabled=true;$('videoSource').value='tab';$('videoSource').onchange()}
  $('startVideo').onclick=startVideo;
 }
}
videoButton.onclick=videoOptions;
window.addEventListener('pagehide',()=>finishVideo('Page closed.'));
document.addEventListener('visibilitychange',()=>{if(document.hidden&&movie?.started)finishVideo('Stopped when Mosaic was hidden.')});
