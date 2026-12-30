// A small, local illustration of Mosaic Data's Fit / Full regression test.
// Only the plot window moves. The two gate boundaries never depend on that window.
(() => {
  const card = document.querySelector('.gate-card');
  const canvas = card.querySelector('canvas');
  const ctx = canvas.getContext('2d');
  if (!ctx) return;
  const controls = card.querySelector('.ranges');
  const shown = card.querySelector('#count-shown');
  const outside = card.querySelector('#count-out');
  const reduced = window.matchMedia('(prefers-reduced-motion: reduce)');
  const format = new Intl.NumberFormat('en-US');

  function setup(data) {
    const {xGate,yGate,fitMin,coordinates,divisor} = data;
    const total = coordinates.length / 2;
    const points = [[],[],[]];
    let minimum = Infinity;
    for (let i = 0; i < coordinates.length; i += 2) {
      const x = coordinates[i] / divisor;
      const y = coordinates[i + 1] / divisor;
      minimum = Math.min(y,minimum);
      const series = y < fitMin ? 2 : x > xGate && y > yGate ? 1 : 0;
      points[series].push(x,y);
    }
    if (total !== 10991 || points[1].length !== 7934 || points[2].length !== 72) return;
    const groups = ['rgba(136,165,230,.49)','rgba(111,243,219,.66)','#ffb957'];
    const bottom = {fit:fitMin, full:minimum - .04};
    let y0 = fitMin;
    let width, height, frame;
    const margin = {left:45,top:14,bottom:39,right:13};
    const x0 = 5.43, x1 = 8.49, y1 = 9.43;

    function render() {
      const left = margin.left, top = margin.top;
      const right = width - margin.right, base = height - margin.bottom;
      const px = x => left + (x - x0) * (right - left) / (x1 - x0);
      const py = y => base - (y - y0) * (base - top) / (y1 - y0);
      ctx.clearRect(0,0,width,height);
      ctx.fillStyle = 'rgba(95,235,204,.047)';
      ctx.fillRect(px(xGate),top,right-px(xGate),py(yGate)-top);
      ctx.lineWidth = 1;
      ctx.font = '11px Manrope, sans-serif';
      ctx.fillStyle = '#aebaca';
      ctx.strokeStyle = '#26313e';
      ctx.beginPath();
      ctx.textAlign = 'right';
      for (let n = Math.ceil(y0); n < y1; ++n) {
        ctx.moveTo(left,py(n)); ctx.lineTo(right,py(n));
        ctx.fillText(n,left-8,py(n)+4);
      }
      ctx.textAlign = 'center';
      for (let n = 5.5; n < x1; n+=.5) {
        ctx.moveTo(px(n),top); ctx.lineTo(px(n),base);
        ctx.fillText(n,px(n),base+15);
      }
      ctx.stroke();
      ctx.font = '670 12px Manrope, sans-serif';
      ctx.fillStyle = '#c7cfdf';
      ctx.fillText('CD45',(left+right)/2,height-3);
      ctx.save();
      ctx.translate(13,(top+base)/2);ctx.rotate(-Math.PI/2);
      ctx.fillText('FOXP3',0,0);
      ctx.restore();
      ctx.save();
      ctx.beginPath(); ctx.rect(left,top,right-left,base-top); ctx.clip();
      let visible = 0;
      for (let g=0; g<points.length; g++) {
        const cells=points[g], size=g===2?3.2:1.85;
        ctx.fillStyle=groups[g];
        for (let i=0; i<cells.length; i+=2) {
          if (cells[i+1]<y0) continue;
          ctx.fillRect(px(cells[i])-size/2,py(cells[i+1])-size/2,size,size);
          visible++;
        }
      }
      ctx.setLineDash([4,4]);
      ctx.strokeStyle = '#eff7ffcc';
      ctx.beginPath();
      ctx.moveTo(px(xGate),top); ctx.lineTo(px(xGate),base);
      ctx.moveTo(left,py(yGate)); ctx.lineTo(right,py(yGate));
      ctx.stroke();ctx.restore();
      return visible;
    }
    function resize() {
      const scale = Math.min(window.devicePixelRatio || 1, 2);
      width = canvas.clientWidth;
      height = canvas.clientHeight;
      canvas.width = Math.round(width*scale);
      canvas.height = Math.round(height*scale);
      ctx.setTransform(scale,0,0,scale,0,0);
      render();
    }
    function updateTotals() {
      const n = render();
      shown.textContent = format.format(n);
      outside.textContent = format.format(total - n);
      canvas.setAttribute('aria-label',
        'CD45 by FOXP3. '+format.format(n)+' of 10,991 cells plotted. 3,967 cells pass both gates.');
    }
    const buttons = [...controls.querySelectorAll('button')];
    buttons.forEach(button => button.addEventListener('click', () => {
      cancelAnimationFrame(frame);
      const from = y0, to = bottom[button.dataset.range], start = performance.now();
      buttons.forEach(b=>b.setAttribute('aria-pressed',b===button));
      const run = now => {
        const t = reduced.matches || to === from ? 1 : Math.max(0, Math.min((now - start)/560, 1));
        y0 = from + (to-from) * (t*t*(3-2*t));
        if (t < 1) {
          render();
          frame = requestAnimationFrame(run);
        } else {
          y0 = to;
          updateTotals();
        }
      };
      run(start);
    }));
    card.querySelector('.static-plot').hidden = true;
    controls.hidden = false;
    card.querySelector('.gate-summary').hidden = false;
    canvas.hidden = false;
    resize();
    updateTotals();
    if ('ResizeObserver' in window) new ResizeObserver(resize).observe(canvas);
    else window.addEventListener('resize',resize);
    if (document.fonts) document.fonts.ready.then(resize);
  }
  async function load() {
    try {
      const response = await fetch('assets/exemplar-gates.json');
      if (response.ok) setup(await response.json());
    } catch {
      // The original tutorial plots remain usable without fetch or a server.
    }
  }
  if ('IntersectionObserver' in window) {
    const watcher = new IntersectionObserver(entries=>{
      if (!entries.some(e=>e.isIntersecting)) return;
      watcher.disconnect();
      load();
    },{rootMargin:'600px'});
    watcher.observe(card);
  } else load();
})();
