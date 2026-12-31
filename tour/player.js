// Shared by the Viewer and Library tutorials. Load the MP4 only on play.
(() => {
  const root = document.getElementById('tour');
  const library = root.dataset.tour === 'library';
  const media = new URL(library ? '../library/tour/' : '.', document.currentScript.src);
  const name = library ? 'Library' : 'Viewer';
  const file = library ? 'mosaic-library' : 'mosaic-viewer';
  const description = library ? 'Organize projects and share XT344 via Dropbox'
                              : 'Explore channels, compare tissue, annotate and share';
  const chapters = library ? [
    [5, 'Start locally'],
    [12, 'Organize projects'],
    [29, 'Add and find stories'],
    [53, 'Publish a project'],
    [83, 'Invite via Dropbox'],
    [100, 'Join the library'],
    [125, 'Review privately'],
    [142, 'Sync dataset links']
  ] : [
    [5, 'Navigate a story'],
    [25, 'Adjust channels'],
    [47, 'Compare IF and H&E'],
    [66, 'Draw and count'],
    [90, 'Measure and flip'],
    [106, 'Save a waypoint'],
    [117, 'Share and present']
  ];
  const clock = s => Math.floor(s / 60) + ':' + String(s % 60).padStart(2, '0');
  const panel = root.attachShadow({mode:'open'});
  panel.innerHTML = `
    <style>
      :host{display:block;margin:0 0 20px;scroll-margin:14px;font:16px/1.5 system-ui,sans-serif}
      *{box-sizing:border-box}
      details{background:#171824;color:#f6f6ff;border:1px solid #3c3d56;border-radius:13px}
      summary{list-style:none;display:flex;gap:15px;align-items:center;padding:12px 17px;cursor:pointer}
      summary::-webkit-details-marker{display:none}
      summary:hover{background:#222337;border-radius:12px}
      summary svg{background:#c3afff;border-radius:50%;color:#19152d;padding:10px;width:40px;height:40px;flex:none}
      strong{font-size:18px;letter-spacing:-.02em}
      small{font-size:14px;color:#c7c9dd}
      .time{margin-left:auto;color:#7ce2cd;font-variant-numeric:tabular-nums;font-size:15px;font-weight:650;white-space:nowrap}
      .time:after{content:'⌄';display:inline-block;margin-left:16px;color:#ded9fa;font-size:20px}
      [open] .time:after{transform:rotate(180deg)}
      section{display:grid;grid-template-columns:minmax(0,1fr) minmax(225px,23%);align-items:center;gap:20px;padding:4px 18px 18px}
      video{width:100%;display:block;aspect-ratio:16/9;background:black;border-radius:9px}
      .list{display:grid;gap:4px}
      button{display:flex;align-items:center;gap:12px;text-align:left;border:1px solid transparent;border-radius:7px;background:none;color:#eeeef9;cursor:pointer;font:500 15px/1.3 system-ui;padding:10px}
      button time{font-variant-numeric:tabular-nums;color:#b8b3d5}
      button:hover,button[aria-current=true]{background:#2b2945;border-color:#555178}
      button[aria-current=true] time{color:#7ce2cd}
      .label{margin:0 0 5px 10px;font-size:12px;text-transform:uppercase;font-weight:700;letter-spacing:.11em;color:#7ce2cd}
      footer{display:flex;flex-wrap:wrap;align-items:center;gap:10px 20px;padding:13px 18px 15px;border-top:1px solid #383950}
      a{color:#d1c2ff;font-weight:600;font-size:14px;text-underline-offset:3px}
      a:focus-visible,summary:focus-visible,button:focus-visible,video:focus-visible{outline:3px solid #7ce2cd;outline-offset:2px}
      [role=status]:empty{display:none}
      [role=status]{padding:10px 20px}
      @media(max-width:990px){
        section{grid-template-columns:minmax(0,1fr);gap:12px}
        .list{grid-template-columns:repeat(2,minmax(0,1fr))}
        button{padding:8px;gap:8px}
        .label{grid-column:1/-1;margin-bottom:0}
        summary small{display:none}
      }
      @media(max-width:640px){
        summary{padding:10px;gap:9px}
        summary svg{width:32px;height:32px;padding:8px}
        strong{font-size:16px}
        .time{font-size:14px}.time:after{margin-left:6px}
        section{padding:2px 8px 10px}
        footer{padding:12px;gap:8px 16px}
        footer small{width:100%}
        button{font-size:14px;padding:8px 5px}
      }
      @media(max-width:490px){.list{grid-template-columns:1fr}button{padding-left:10px}}
    </style>
    <details>
      <summary><svg aria-hidden="true" viewBox="0 0 20 20"><path fill="currentColor" d="M4 1 19 10 4 19Z"/></svg>
        <strong>Watch the ${name} tour</strong><small>${description}</small>
        <span class="time">${library ? '2:54' : '2:22'}</span>
      </summary>
      <section>
        <video controls playsinline preload="none" aria-label="Mosaic ${name} walkthrough with on-screen instructions" width="1920" style="height:auto" poster="${media}${file}.jpg" src="${media}${file}.mp4"></video>
        <div class="list" role="group" aria-label="Play from a chapter">
          <div class="label">Chapters</div>
          ${chapters.map(([at,label]) => `<button type="button" data-at="${at}"><time>${clock(at)}</time>${label}</button>`).join('')}
        </div>
      </section>
      <div role="status"></div>
      <footer>
        <small>1080p · On-screen instructions · No audio</small>
        <a href="${media}${file}.mp4" download>Download MP4 ↓</a>
        <a href="${media}steps.txt" target="_blank" rel="noopener">Read the steps ↗</a>
        ${library ? `<small>Dropbox transfer simulated locally</small>
        <a href="#publisher">Publisher steps</a>
        <a href="#collaborator">Collaborator steps</a>` : `
        <a href="https://jrlin1001.github.io/mosaic-viewer/guide/#navigate">Colorectal exercise</a>
        <a href="https://jrlin1001.github.io/mosaic-viewer/#practice">XT344 exercise</a>`}
      </footer>
    </details>`;
  if (media.protocol === 'file:') {
    const link = panel.querySelector('a[download]');
    link.removeAttribute('download');
    link.target = '_blank';
    link.rel = 'noopener';
    link.textContent = 'Open local MP4 ↗';
  }
  const details = panel.querySelector('details');
  const video = panel.querySelector('video');
  const buttons = [...panel.querySelectorAll('button')];
  const status = panel.querySelector('[role=status]');
  const onError = () => { status.textContent = 'Playback unavailable. Download the MP4 or read the steps below.'; };
  video.addEventListener('error', onError);
  video.addEventListener('timeupdate', () => {
    const now = video.currentTime;
    buttons.forEach((button,i) => button.setAttribute('aria-current',
      String(now >= chapters[i][0] && now < (chapters[i+1]?.[0] ?? (library ? 168 : 137)))));
  });
  buttons.forEach(button => button.addEventListener('click', async () => {
    status.textContent = '';
    try {
      video.currentTime = Number(button.dataset.at);
      await video.play();
      if (video.getBoundingClientRect().top < 0) video.scrollIntoView({block:'start'});
    } catch (e) { if (e.name !== 'AbortError') onError(); }
  }));
  details.addEventListener('toggle', () => { if (!details.open) video.pause(); });
  function followHash() {
    if (location.hash === '#tour') {
      details.open = true;
      root.scrollIntoView();
    } else if (location.hash) {
      details.open = false;
    }
  }
  window.addEventListener('hashchange', followHash);
  followHash();
})();
