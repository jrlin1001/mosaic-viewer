// Loaded only from the local session, after Mosaic serializes its reusable shell.
(async function () {
  document.currentScript.remove();
  const endpoint = location.href;
  const initial = seq;
  let previous = '';
  function snapshot() {
    if (initial !== seq) throw Error('Story changed. Start a new API session.');
    if (drag || draft) throw Error('Finish drawing before sending a command.');
    const value = clone(ex);
    const current = clone(steps);
    Object.assign(current[index], capture());
    const counts = value.Stories.map(s => s.Waypoints.length);
    if (counts.reduce((a,b)=>a+b,0) === current.length) {
      for (const s of value.Stories) s.Waypoints = current.splice(0, s.Waypoints.length);
    } else value.Stories = [{Name: ex.Title, Waypoints: current}];
    value.MosaicPlayback = playbackSettings();
    value.MosaicStart = index;
    return JSON.stringify(value);
  }
  put('status', 'API connected');
  $('status').title = 'Click to copy the private session URL';
  $('status').onclick = () => navigator.clipboard.writeText(endpoint).then(() => say('Private URL copied.'));
  const post = (route, data) => fetch(endpoint + route, {
    method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(data)
  });
  try {
    for (;;) {
      const response = await post('poll', {});
      if (!response.ok) break;
      const task = await response.json();
      if (!task.id) continue;
      let reply;
      try {
        const now = snapshot();
        if (task.apply) {
          if (now !== previous) throw Error('View changed during command. Retry.');
          applyView(task.apply, null);
          if (index !== task.apply.MosaicStart) visit(task.apply.MosaicStart);
          changed = true;
        }
        previous = snapshot();
        reply = {id:task.id, data:JSON.parse(previous)};
      } catch (err) { reply = {id:task.id, error:err.message}; }
      await post('reply', reply);
    }
  } catch { /* Owner closed the session. */ }
  put('status', 'API offline');
})();
