// Each tool has a permanent fragment link. Without JavaScript all five articles stay visible.
const find = (selector, scope = document) => scope.querySelector(selector);
const all = (selector, scope = document) => Array.from(scope.querySelectorAll(selector));
const tools = find('#tools');
const tabs = all('.switch');
const menus = all('.menu');
const nav = find('#nav');
const mobile = find('.mobile');
const isPhone = window.matchMedia('(max-width: 560px)');
const reduce = window.matchMedia('(prefers-reduced-motion: reduce)');

function showTool(tab) {
  for (const t of tabs) {
    const selected = t === tab;
    t.tabIndex = selected ? 0 : -1;
    t.setAttribute('aria-selected', selected);
    document.getElementById(t.dataset.key).hidden = !selected;
  }
}
function route(scroll) {
  const tab = tabs.find(t => t.hash === location.hash);
  if (!tab) return;
  showTool(tab);
  if (scroll) {
    const destination = isPhone.matches ? document.getElementById(tab.dataset.key) : tools;
    destination.scrollIntoView({behavior: reduce.matches ? 'instant' : 'smooth'});
  }
}
find('.switches').setAttribute('role', 'tablist');
find('.switches').setAttribute('aria-label', 'Choose a tool');
tabs.forEach((t, i) => {
  const panel = document.getElementById(t.dataset.key);
  const version = document.createElement('span');
  version.className = 'tool-version';
  version.textContent = find('.meta span', panel).textContent;
  find('.toolicon', t).append(version);
  panel.setAttribute('role','tabpanel');
  panel.setAttribute('aria-labelledby', t.id);
  panel.tabIndex = 0;
  t.setAttribute('aria-controls', panel.id);
  t.setAttribute('role', 'tab');
  t.addEventListener('keydown', e => {
    const next = {ArrowRight:(i+1)%tabs.length, ArrowLeft:(i+tabs.length-1)%tabs.length, Home:0, End:tabs.length-1}[e.key];
    if (next !== undefined) {
      e.preventDefault();
      tabs[next].focus();
      showTool(tabs[next]);
      history.replaceState(null, '', tabs[next].hash);
    }
    if (e.key === ' ') {e.preventDefault(); t.click();}
  });
});
showTool(tabs.find(t => t.hash === location.hash) || tabs[0]);
window.addEventListener('hashchange', () => route(true));

function toggleMobile(open) {
  nav.classList.toggle('visible', open);
  mobile.setAttribute('aria-expanded', open);
}
mobile.addEventListener('click', () => toggleMobile(!nav.classList.contains('visible')));
document.addEventListener('click', event => {
  const link = event.target.closest('a');
  const menu = event.target.closest('.menu');
  for (const m of menus) if (menu !== m || link) m.open = false;
  if (link || (!nav.contains(event.target) && !mobile.contains(event.target))) toggleMobile(false);
  if (!link || event.ctrlKey || event.metaKey || event.altKey || event.shiftKey) return;
  const tab = tabs.find(t => t.hash === link.getAttribute('href'));
  if (tab) {
    event.preventDefault();
    if (location.hash !== tab.hash) history.pushState(null, '', tab.hash);
    route(true);
    const focusTarget = isPhone.matches ? document.getElementById(tab.dataset.key) : tab;
    focusTarget.focus({preventScroll:true});
  }
});
document.addEventListener('keydown', event => {
  if (event.key !== 'Escape') return;
  const open = menus.find(m => m.open);
  if (open) {
    open.open = false;
    find('summary',open).focus();
  } else if (nav.classList.contains('visible')) {
    toggleMobile(false);
    mobile.focus();
  }
});
document.addEventListener('focusin', event => {
  for (const m of menus) if (!m.contains(event.target)) m.open = false;
  if (!find('header').contains(event.target)) toggleMobile(false);
});

// Change only the fluorescence view. Both sides have the same geometry and crop.
const stains = find('#stains');
const divider = find('#divider');
const field = find('.compare-field');
let fluorescence = find('.fluorescence');
const channelButtons = all('.channel-controls button');
const statusLine = find('.compare-note [role="status"]');
function splitImage() {
  const amount = Number(divider.value);
  field.style.setProperty('--split', amount + '%');
  divider.setAttribute('aria-valuetext', amount + '% fluorescence and ' + (100-amount) + '% H&E');
  find('.stain-label').hidden = amount < 22;
  find('.right-label').hidden = amount > 78;
}
divider.addEventListener('input', splitImage);
splitImage();
let selection = 0;
for (const button of channelButtons) button.addEventListener('click', async () => {
  const request = ++selection;
  const group = button.dataset.group;
  const name = group === 'cycif' ? 'CyCIF' : button.textContent;
  const next = group === 'cycif' ? 'cycif' : 'crc01-' + group;
  // Never label pixels with the next marker while its file is in transit.
  const image = new Image();
  image.className = 'fluorescence';
  image.alt = name + ' fluorescence, colorectal carcinoma';
  image.src = 'assets/' + next + '.webp';
  field.setAttribute('aria-busy', 'true');
  statusLine.textContent = 'Loading ' + name + '…';
  try {
    await image.decode();
  } catch {
    if (request === selection) {
      field.removeAttribute('aria-busy');
      statusLine.textContent = 'Could not load ' + name + '. Try again or open the guide.';
    }
    return;
  }
  if (request !== selection) return;
  fluorescence.replaceWith(image);
  fluorescence = image;
  find('.stain-label').textContent = name;
  for (const b of channelButtons) b.setAttribute('aria-pressed', b === button);
  field.removeAttribute('aria-busy');
  statusLine.textContent = find('.histology').naturalWidth
    ? 'Drag the divider or use the arrow keys.' : 'Waiting for H&E…';
  if (+divider.value < 10) {divider.value = 52; splitImage();}
});
for (const img of all('.compare-field img')) {
  img.addEventListener('error', () => {statusLine.textContent = 'Image unavailable. Try the Viewer guide.';});
  img.addEventListener('load', () => {
    if (!field.hasAttribute('aria-busy') && all('.compare-field img').every(i => i.naturalWidth)) statusLine.textContent='Drag the divider or use the arrow keys.';
  });
}
find('#compare').addEventListener('click', event => {
  if (!stains.showModal || event.metaKey || event.ctrlKey) return;
  event.preventDefault();
  for (const img of all('.compare-field img')) if (!img.hasAttribute('src')) img.src=img.dataset.src;
  stains.showModal();
});
// Without scripting both images and their captions are readable.
all('.preview-picker').forEach(picker => {
  const choices = all('button', picker);
  function choose(button) {
    for (const option of choices) {
      const active = option === button;
      document.getElementById(option.getAttribute('aria-controls')).setAttribute('aria-hidden', String(!active));
      option.setAttribute('aria-pressed', String(active));
    }
  }
  for (const button of choices) button.addEventListener('click', () => choose(button));
  choose(choices[0]);
  picker.hidden = false;
});
const zoom = find('#zoom');
all('.enlarge').forEach(a => a.addEventListener('click', event => {
  if (!zoom.showModal || event.ctrlKey || event.metaKey) return;
  event.preventDefault();
  find('img',zoom).src = a.href;
  find('img',zoom).alt = find('img',a).alt;
  find('#zoom-title').textContent = find('h2',a.closest('article')).textContent;
  zoom.showModal();
}));
all('dialog').forEach(dialog => {
  find('.close',dialog).addEventListener('click',()=>dialog.close());
  dialog.addEventListener('click',event => {
    if (event.target !== dialog) return;
    const b=dialog.getBoundingClientRect();
    if (event.clientX < b.left || event.clientX > b.right || event.clientY < b.top || event.clientY > b.bottom) dialog.close();
  });
});

// Draw the project timeline once, as the reader reaches it.
if (!reduce.matches && 'IntersectionObserver' in window) {
  const historySection = find('.history');
  const arrival = new IntersectionObserver(entries => {
    if (!entries.some(entry => entry.isIntersecting)) return;
    historySection.classList.add('arrive');
    arrival.disconnect();
  }, {threshold:0.12});
  arrival.observe(historySection);
}
