// A single local 40-second walkthrough. Every frame can be drawn at any time,
// so pause, seeking and reduced-motion views all use the same scientific data.
(() => {
  const root = document.querySelector('#workflow');
  const walk = root.querySelector('.walk');
  const screen = walk.querySelector('.screen');
  const canvas = screen.querySelector('canvas');
  const ctx = canvas.getContext('2d');
  const stages = walk.querySelector('.stages');
  const buttons = [...stages.querySelectorAll('button')];
  const chapters = [...walk.querySelectorAll('.chapters li')];
  const transport = walk.querySelector('.transport');
  const play = transport.querySelector('.play');
  const prev = transport.querySelector('.prev');
  const next = transport.querySelector('.next');
  const scrub = transport.querySelector('.scrub');
  const clock = transport.querySelector('.clock');
  const watch = document.querySelector('.watch');
  const reduce = matchMedia('(prefers-reduced-motion: reduce)');
  const length = Number(scrub.max), step = length / chapters.length;
  const picker = root.querySelector('.entry-picker');
  const entries = [...picker.querySelectorAll('button')];
  const intros = [...chapters[0].querySelectorAll('[data-start]')];
  const batchDescription = 'Slideport converts four local images into four individual HTML stories, keeping the Block A and Block B subfolders.';
  let fromFolder = location.hash === '#workflow-batch';
  const descriptions = [
    'DNA, ECAD and CD45 channels from the same tissue field combine in one HTML story.',
    'A shared folder carries the same story from the imaging core to the partner lab.',
    'Four outlines appear on the field. The third overlaps the first. The fourth has a hole.',
    'Each dot locates a cell. At the example cutoff of 1,500, 2,198 of 10,991 cells are CD45-positive.',
    'CD45-positive cells by region. ROI 1, 75.4%. ROI 2, 3.2%. ROI 3, 47.0%. ROI 4, 44.4%.'
  ];
  const path = 'assets/workflow/';
  const loadImage = file => {
    const img = new Image();
    img.src = path + file;
    return img.decode().then(()=>img);
  };
  const ease = (t,start=0,duration=1) => {
    const p = Math.min(1,Math.max(0,(t-start)/duration));
    return p*p*(3-2*p);
  };
  function layer(w,h,draw) {
    const c = document.createElement('canvas');
    c.width = w; c.height = h;
    draw(c.getContext('2d'));
    return c;
  }
  function artwork(data, tiles, page) {
    const {channels, regions, positive, other, bins, binWidth} = data;
    const white = '#f0f6ff', muted = '#acb9d1', pink = '#ff91bb', ink = '#0a101b';
    const tissue = channels.map(({color},i) => layer(314,393, g=>{
      g.drawImage(tiles[i],0,0);
      g.globalCompositeOperation='multiply';
      g.fillStyle=color;
      g.fillRect(0,0,314,393);
    }));
    // Use the story's channel colors and additive compositing, as in Mosaic Viewer.
    const merged = layer(314,393,g=>{
      g.globalCompositeOperation='lighter';
      tissue.forEach(tile=>g.drawImage(tile,0,0));
    });
    const cellLayer = (points,color,radius) => layer(628,785,g=>{
      g.fillStyle=color;
      for(let i=0;i<points.length;i+=2){
        g.beginPath();
        g.arc(points[i]*628/2511,points[i+1]*785/3139,radius,0,2*Math.PI);
        g.fill();
      }
    });
    const negatives=cellLayer(other,'#90a5cbac',2);
    const positives=cellLayer(positive,'#ff85b3',2.65);
    ctx.setTransform(2,0,0,2,0,0);
    ctx.lineCap='round';ctx.lineJoin='round';
    ctx.imageSmoothingQuality='high';

    function group(alpha,draw) {
      if (alpha<=0) return;
      ctx.save();ctx.globalAlpha*=alpha;draw();ctx.restore();
    }
    function label(text,x,y,color=white,size=19,align='center',weight=670) {
      ctx.fillStyle=color;
      ctx.textAlign=align;
      ctx.font=weight+' '+size+'px Manrope, sans-serif';
      ctx.textBaseline='middle';
      ctx.fillText(text,x,y);
    }
    function box(x,y,w,h,r,fill,border) {
      ctx.beginPath();ctx.roundRect(x,y,w,h,r);
      if (fill){ctx.fillStyle=fill;ctx.fill()}
      if (border){ctx.strokeStyle=border;ctx.lineWidth=1.45;ctx.stroke()}
    }
    function dot(x,y,r,color){
      ctx.beginPath();ctx.arc(x,y,r,0,2*Math.PI);ctx.fillStyle=color;ctx.fill();
    }
    function line(x1,y1,x2,y2,color,w=2){
      ctx.strokeStyle=color;ctx.lineWidth=w;
      ctx.beginPath();ctx.moveTo(x1,y1);ctx.lineTo(x2,y2);ctx.stroke();
    }
    function transfer(x,to,y,progress,color) {
      group(1,()=>{
        ctx.setLineDash([3,7]);
        line(x,y,to,y,'#647896',2);
      });
      line(to-8,y-7,to,y,color);line(to-8,y+7,to,y,color);
      if (progress<=0 || progress>=1) return;
      const center=x+(to-x)*progress;
      dot(center,y,12,color+'25');dot(center,y,7,color+'58');dot(center,y,4.5,color);
    }
    function imageFrame(image,x,y,w,h,edge,round=9) {
      group(1,()=>{
        box(x,y,w,h,round,'#04070b');ctx.clip();
        ctx.drawImage(image,x,y,w,h);
      });
      box(x,y,w,h,round,null,edge);
    }
    // Three grayscale channel tiles become one composite. The moving wipe
    // only changes display channels, never the field of view.
    function slideport(t) {
      const accent='#8dbaff';
      const starts=[0,1.55,3.1];
      label('OMERO',160,31,white,21);
      tissue.forEach((image,i)=>{
        const y=59+i*92, color=channels[i].color;
        group(1,()=>{
          const pulse=Math.sin(Math.PI*ease(t,starts[i],1.55));
          ctx.translate(7*pulse,0);
          box(48,y,194,78,11,'#101928','#30405b');
          imageFrame(image,56,y+6,53,66,color+'8c',6);
          dot(131,y+39,5,color);
          label(channels[i].label,147,y+40,white,19,'left');
          group(1,()=>{
            ctx.translate(-7*pulse,0);
            ctx.beginPath();ctx.moveTo(242+7*pulse,y+39);
            ctx.bezierCurveTo(302,y+39,278,190,325,190);
            ctx.lineWidth=2;ctx.strokeStyle=color+'aa';ctx.stroke();
          });
        });
      });
      label('Mosaic story',485,31,white,21);
      box(366,55,238,270,14,'#111a2b','#394e6c');
      const x=375,y=65,w=220,h=248;
      group(1,()=>{
        box(x,y,w,h,8,'black');ctx.clip();
        const f=198, left=x+(w-f)/2;
        ctx.globalAlpha=.33;ctx.drawImage(merged,left,y,f,h);ctx.globalAlpha=1;
        ctx.globalCompositeOperation='lighter';
        tissue.forEach((im,i)=>{
          const a=ease(t,starts[i]+.55,1.1);
          ctx.globalAlpha=a*.67;ctx.drawImage(im,left,y,f,h);
        });
        ctx.globalCompositeOperation='source-over';ctx.globalAlpha=1;
        const scan=ease(t,4.9,1.55);
        if(scan>0 && scan<1){
          const b=y+h*scan;
          const light=ctx.createLinearGradient(0,b-43,0,b);
          light.addColorStop(0,'#80c5ff00');light.addColorStop(1,'#80c5ff55');
          ctx.fillStyle=light;ctx.fillRect(x,b-43,w,43);line(x,b,x+w,b,accent,2);
        }
      });
      box(524,281,68,31,7,'#1f3859',accent+'a0');
      label('HTML',558,297,'#cce3ff',15);
      transfer(321,357,190,t<4.65?(t%1.55)/1.55:1,accent);
    }

    // The four files in the Slideport 1.5 tutorial. The browser illustrates the
    // folder layout only. No user files are accessed or converted on this page.
    function batch(t) {
      const blue='#99c6ff', mint='#88ebd9';
      const files=['brightfield.svs','markers.ome.tiff','markers.qptiff','overview.png'];
      label('Study',150,29,white,22);
      label('Mosaic stories',484,29,white,22);
      function block(x,y,w,name,color) {
        box(x,y,w,117,12,'#101827','#2e415a');
        box(x+15,y+13,12,7,2,color);
        box(x+15,y+16,22,13,2,color);
        label(name,x+47,y+22,color,18,'left');
        line(x+25,y+44,x+25,y+93,'#465b79',1.6);
      }
      ['Block A','Block B'].forEach((name,i)=>{
        block(30,52+i*129,232,name,blue);
        block(349,52+i*129,268,name,mint);
      });
      let saved=0;
      files.forEach((name,i)=>{
        const y=112+Math.floor(i/2)*129+(i%2)*33;
        const start=.2+1.35*i;
        const progress=ease(t,start,.97);
        const alpha=ease(t,start+.8,.43);
        const active=progress>0 && progress<1;
        line(55,y,66,y,'#465b79',1.6);
        label(name,74,y,active?white:'#c5d4e8',18,'left',active?720:560);
        group(active?1:.5,()=>transfer(274,335,y,progress,blue));
        group(.22+.78*alpha,()=>{
          line(374,y,385,y,'#607491',1.6);
          label(name+'.html',393,y,white,18,'left',580);
        });
        if(progress===1){
          saved++;
          group(alpha,()=>{
            dot(594,y,10,mint);
            line(589,y,593,y+4,ink,2.4);line(593,y+4,599,y-4,ink,2.4);
          });
        }
      });
      box(32,317,186,7,4,'#34425a');
      const fraction=ease(t,.1,5.4);
      if(fraction)box(32,317,186*fraction,7,4,mint);
      label(saved+' saved  ·  0 skipped  ·  0 failed',609,321,saved===4?mint:muted,18,'right');
    }

    function library(t) {
      const color='#bdabff';
      function windowFrame(x,title,show) {
        label(title,x+94,43,white,21);
        box(x,72,188,223,13,'#151e30','#465571');
        [0,1,2].forEach(i=>dot(x+16+11*i,86,3,'#8290ad'));
        box(x+8,99,172,187,7,'#080d17');
        group(.12+.88*show,()=>imageFrame(merged,x+20,100,148,185,'#34405a',6));
        group(show,()=>{
          dot(x+166,273,15,'#122739');
          dot(x+166,273,12,'#86e7cf');
          line(x+161,273,x+165,277,ink,2.8);
          line(x+165,277,x+172,269,ink,2.8);
        });
      }
      windowFrame(24,'Imaging core',1);
      windowFrame(428,'Partner lab',ease(t,3.5,1.4));
      transfer(219,266,187,ease(t,.18,1.75),color);
      transfer(375,421,187,ease(t,2.65,1.7),color);
      const lift=Math.sin(ease(t,1.8,1.45)*Math.PI);
      group(1,()=>{
        ctx.translate(0,-6*lift);
        box(279,149,42,31,6,'#7666c1');
        box(279,158,83,58,7,'#7666c1');
        group(ease(t,1.5,.65),()=>imageFrame(merged,299,160-18*lift,43,54,'#e2d8ff',3));
        box(276,176,89,45,7,'#ac9af2','#d8cbff');
        line(307,189,334,189,'#594d88',3);
      });
      label('Dropbox',320,254,color,19);
      label('Shared folder',320,280,muted,17,'center',560);
    }
    // Keep the outlines and the centroids in the same 2,511 × 3,139 frame.
    const fieldX=30, fieldY=40, fieldW=232, fieldH=290;
    function outline(r,x,y,w,h,drawing,stroke=2.6) {
      if(drawing<=0)return;
      group(1,()=>{
        for(const ring of r.rings) {
          let length=0;
          ctx.beginPath();
          ring.forEach(([u,v],i)=>{
            const px=x+u*w/2511,py=y+v*h/3139;
            if(!i){ctx.moveTo(px,py);return}
            length+=Math.hypot((u-ring[i-1][0])*w/2511,(v-ring[i-1][1])*h/3139);
            ctx.lineTo(px,py);
          });
          ctx.setLineDash(drawing===1?[]:[length*drawing,length+1]);
          ctx.lineWidth=stroke+2;ctx.strokeStyle='#020716ce';ctx.stroke();
          ctx.lineWidth=stroke;ctx.strokeStyle=r.color;ctx.stroke();
        }
      });
    }
    function viewer(t) {
      imageFrame(merged,fieldX,fieldY,fieldW,fieldH,'#424f66');
      regions.forEach((r,i)=>{
        const a=ease(t,.05+i*1.3,1.15);
        outline(r,fieldX,fieldY,fieldW,fieldH,a);
        const ring=r.rings[0], xs=ring.map(p=>p[0]),ys=ring.map(p=>p[1]);
        const x0=Math.min(...xs),x1=Math.max(...xs),y0=Math.min(...ys),y1=Math.max(...ys);
        const w=144,h=110, source=Math.max(x1-x0,(y1-y0)*w/h)*1.24;
        const tx=300+(i%2)*157, ty=31+Math.floor(i/2)*156;
        const scale=w/source;
        const px=tx+w/2-(x1+x0)*scale/2,py=ty+h/2-(y1+y0)*scale/2;
        group(1,()=>{
          box(tx,ty,w,h,8,'#05080c');ctx.clip();
          group(.22+.78*a,()=>ctx.drawImage(merged,px,py,2511*scale,3139*scale));
          outline(r,px,py,2511*scale,3139*scale,a);
        });
        box(tx,ty,w,h,8,null,a>.9?r.color+'ad':'#34405a');
        dot(tx+40,ty+h+20,5,r.color);
        label('ROI '+(i+1),tx+54,ty+h+21,white,18,'left');
      });
    }

    function analysis(t) {
      const reveal=ease(t,.25,1.65), gate=ease(t,2.4,1.3);
      imageFrame(merged,fieldX,fieldY,fieldW,fieldH,'#445471');
      group(reveal,()=>{
        box(fieldX,fieldY,fieldW,fieldH,9,'#040812e8');
        ctx.drawImage(negatives,fieldX,fieldY,fieldW,fieldH);
        group(gate,()=>ctx.drawImage(positives,fieldX,fieldY,fieldW,fieldH));
        group(1-gate,()=>{
          ctx.filter='grayscale(1)';
          ctx.drawImage(positives,fieldX,fieldY,fieldW,fieldH);
        });
      });
      group(reveal,()=>label('Cell centroids',fieldX+fieldW/2,fieldY+25,white,18));
      for(const r of regions)outline(r,fieldX,fieldY,fieldW,fieldH,1,2);
      const x=337, y=189, w=267, h=115, binW=w/bins.length;
      const threshold=1500/binWidth, cut=x+threshold*binW;
      const top=Math.ceil(Math.max(...bins)/500)*500;
      label('Cells by CD45 intensity',458,35,white,21);
      line(x,y-h,x+w,y-h,'#36435c',1);
      label(top.toLocaleString('en-US'),x-8,y-h,muted,15,'right',550);
      label('0',x-8,y,muted,15,'right',550);
      bins.forEach((n,i)=>{
        if(!n)return;
        const ht=n/top*h*ease(t,-.7+i*.045,1.15);
        if(ht>0) box(x+binW*i,y-ht,binW-1,ht,0,i>=threshold && gate>.3?pink:'#889eca');
      });
      line(x,y,x+w,y,'#697693',1);
      label('0',x,y+19,muted,16);label('4,750',x+w-10,y+19,muted,16);
      group(gate,()=>{
        ctx.setLineDash([5,4]);line(cut,y-h-2,cut,y+4,pink,2);
        label('1,500',cut,y+19,pink,17);
        label('CD45+',cut+17,y-h+20,pink,17,'left');
      });
      box(290,240,325,83,10,'#191d31','#43354c');
      label('2,198 of 10,991',452,268,pink,25);
      label('cells pass the gate',452,299,white,18,'center',560);
    }
    function report(t) {
      const enter=ease(t,0,.85);
      group(1,()=>{
        ctx.translate(0,(1-enter)*16);
        for(let i=3;i>0;i--) {
          box(31+6*i,42-6*i,228,295,6,'#afbcd0','#526580');
        }
        imageFrame(page,31,42,228,295,'#d1dcec',6);
        box(178,285,96,40,8,'#ffd19a');
        label('PDF',226,305,'#29170b',20);
      });
      label('CD45-positive cells',456,51,white,22);
      regions.forEach((r,i)=>{
        const y=97+i*61;
        const portion=r.positive/r.total;
        const a=ease(t,.45+i*.67,1.4);
        label('ROI '+(i+1),311,y,white,19,'left');
        group(ease(a,.52,.48),()=>label((portion*100).toFixed(1)+'%',604,y,r.color,21,'right'));
        box(311,y+18,293,10,5,'#273043');
        if(a>0)box(311,y+18,293*portion*a,10,5,r.color);
      });
    }
    const scenes=[t=>fromFolder?batch(t):slideport(t),library,viewer,analysis,report];
    return (i,t)=>{
      ctx.clearRect(0,0,640,360);
      // A short crossfade at each handoff. No implied measurements between views.
      const blend=i===0?1:ease(t,0,.38);
      if(blend<1)group(1-blend,()=>scenes[i-1](step));
      group(blend,()=>scenes[i](t));
    };
  }

  function start(paint) {
    let index=-1, position=0, frame=0, last=0, lastDraw=-1;
    let playing=!reduce.matches, inView=false, still=false;
    const visible=()=>inView && !document.hidden;
    const fmt=n=>'0:'+String(Math.floor(n)).padStart(2,'0');
    function draw(force=false){
      const i=Math.min(chapters.length-1,Math.floor(position/step));
      const seconds=position-i*step;
      if(i!==index){
        index=i;
        buttons.forEach((b,k)=>{
          if(k===i)b.setAttribute('aria-current','step');
          else b.removeAttribute('aria-current');
          chapters[k].setAttribute('aria-hidden',String(k!==i));
          chapters[k].inert=k!==i;
        });
        walk.className='walk ready '+chapters[i].className;
        canvas.setAttribute('aria-label',i===0 && fromFolder ? batchDescription : descriptions[i]);
        prev.disabled=i===0;
        next.disabled=i===chapters.length-1;
        force=true;
      }
      // Leave time to read the completed graphic without redrawing identical frames.
      const time=reduce.matches || still ? step : Math.min(seconds,6.6);
      if(force || time!==lastDraw){
        paint(i,time);
        lastDraw=time;
      }
      scrub.value=position.toFixed(1);
      scrub.style.setProperty('--pos',position/length*100+'%');
      const stamp=fmt(position);
      if(stamp!==clock.textContent || force){
        clock.textContent=stamp;
        scrub.setAttribute('aria-valuetext',buttons[i].getAttribute('aria-label')+', '+Math.floor(position)+' of 40 seconds');
      }
    }
    function tick(now) {
      frame=0;
      if(!playing || !visible())return;
      if(!last)last=now;
      if(now-last>=1000/30){
        position=Math.min(length,position+(now-last)/1000);
        last=now;
        draw();
      }
      if(position>=length){playing=false;sync();return}
      frame=requestAnimationFrame(tick);
    }
    function sync(){
      cancelAnimationFrame(frame);
      frame=0;last=0;
      const mode=playing?'pause':position>=length?'replay':'play';
      play.dataset.mode=mode;
      play.setAttribute('aria-label',mode[0].toUpperCase()+mode.slice(1)+' workflow');
      play.title=play.getAttribute('aria-label');
      if(playing && visible())frame=requestAnimationFrame(tick);
    }
    function seek(t,run=false) {
      still=!run && t%step===0;
      playing=run;
      position=Math.max(0,Math.min(length,t));
      draw(true);sync();
    }
    function select(i) {
      // While paused show the entire selected scene, ready to play from its start.
      position=i*step;
      still=!playing;
      draw(true);sync();
    }
    play.addEventListener('click',()=>{
      if(playing){playing=false;sync();return}
      if(position>=length)position=0;
      seek(position,true);
    });
    scrub.addEventListener('input',()=>seek(Number(scrub.value)));
    prev.addEventListener('click',()=>select(index-1));
    next.addEventListener('click',()=>select(index+1));
    buttons.forEach((b,i)=>{
      b.addEventListener('click',()=>select(i));
      b.addEventListener('keydown',e=>{
        const key={ArrowLeft:(i+4)%5,ArrowRight:(i+1)%5,Home:0,End:4}[e.key];
        if(key===undefined)return;
        e.preventDefault();buttons[key].focus();select(key);
      });
    });
    // Never change the link beneath a reader's focus or pointer.
    for(const link of walk.querySelectorAll('li a')){
      const hold=()=>{playing=false;sync()};
      link.addEventListener('focus',hold);
      link.addEventListener('pointerenter',hold);
    }
    // Only step one differs. Preserve a manual pause when choosing a new source.
    function entry(folder,run){
      fromFolder=folder;
      const key=folder?'batch':'omero';
      root.querySelector('#story-source').textContent=folder?'a folder':'OMERO';
      entries.forEach(b=>b.setAttribute('aria-pressed',b.dataset.entry===key));
      intros.forEach(div=>div.hidden=div.dataset.start!==key);
      index=-1;
      playing=run;
      select(0);
    }
    entries.forEach(b=>b.addEventListener('click',()=>{
      const folder=b.dataset.entry==='batch';
      history.replaceState(null,'',folder?'#workflow-batch':'#workflow');
      entry(folder,playing);
    }));
    function followAnchor(){
      if(location.hash==='#workflow-batch' || location.hash==='#workflow'){
        entry(location.hash==='#workflow-batch',!reduce.matches);
      }
    }
    window.addEventListener('hashchange',followAnchor);
    // Following the current fragment again does not produce a hashchange.
    document.querySelectorAll('a[href="#workflow"],a[href="#workflow-batch"]').forEach(a=>{
      a.addEventListener('click',e=>{
        if(a.hash===location.hash && !e.metaKey && !e.ctrlKey && !e.shiftKey && !e.altKey)followAnchor();
      });
    });
    reduce.addEventListener('change',()=>{
      if(reduce.matches){playing=false;watch.querySelector('span').textContent='View workflow'}
      else watch.querySelector('span').textContent='Watch workflow';
      draw(true);sync();
    });
    document.addEventListener('visibilitychange',sync);
    entry(location.hash==='#workflow-batch',!reduce.matches);
    picker.hidden=false;
    stages.hidden=screen.hidden=transport.hidden=false;
    // Keep playback still when the visitor scrolls on to a different section.
    if('IntersectionObserver' in window){
      const observer=new IntersectionObserver(([entry])=>{
        const bounds=entry.boundingClientRect;
        inView=entry.isIntersecting && entry.intersectionRect.height>=Math.min(innerHeight,bounds.height)*.44;
        sync();
      },{threshold:[0,.15,.25,.35,.45,.6,.85,1]});
      observer.observe(walk);
    } else {
      inView=true;playing=false;
    }
    sync();
    if(document.fonts)document.fonts.ready.then(()=>draw(true));
  }
  async function prepare(){
    // Reserve the size of the player before the network requests resolve.
    walk.className='walk ready pending slideport';
    walk.setAttribute('aria-busy','true');
    chapters.forEach((c,i)=>c.setAttribute('aria-hidden',String(i!==0)));
    stages.hidden=screen.hidden=transport.hidden=false;
    try{
      const response=await fetch(path+'field.json');
      if(!response.ok)throw new Error('Workflow data unavailable');
      const data=await response.json();
      const [page,...tiles]=await Promise.all([loadImage('page.jpg?v=2.5.0'),...data.channels.map(c=>loadImage(c.file))]);
      start(artwork(data,tiles,page));
    } catch {
      // Keep the complete set of instructions and the PDF accessible offline.
      watch.querySelector('span').textContent='View workflow';
      walk.className='walk';
      picker.hidden=true;
      intros.forEach(div=>div.hidden=false);
      stages.hidden=screen.hidden=transport.hidden=true;
      for(const chapter of chapters){
        chapter.removeAttribute('aria-hidden');
        chapter.inert=false;
      }
    } finally {
      walk.removeAttribute('aria-busy');
    }
  }
  if(ctx && ctx.roundRect){
    if(!reduce.matches)watch.querySelector('span').textContent='Watch workflow';
    prepare();
  }
})();
