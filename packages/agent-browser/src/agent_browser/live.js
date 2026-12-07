(() => {
  const base = location.pathname.replace(/\/$/, '');
  const api = base.replace(/\/profiles\/[^/]+\/live$/, '');
  const name = decodeURIComponent(base.split('/').slice(-2)[0]);
  const $ = (id) => document.getElementById(id);
  const screen = $('screen'), ctx = screen.getContext('2d');
  let size = { w: 1280, h: 720 }, stream = null;
  const post = (path, body, headers = {}) => fetch(base + path, {
    method: 'POST', credentials: 'same-origin',
    headers: { 'content-type': 'application/json', ...headers },
    body: JSON.stringify(body || {}),
  });
  const until = (ms) => { $('until').textContent = new Date(ms).toLocaleTimeString(); };
  const end = () => {
    if (stream) stream.close();
    screen.style.display = 'none';
    $('ended').style.display = 'block';
  };
  const watch = () => {
    $('gate').hidden = true;
    $('controls').hidden = false;
    screen.hidden = false;
    stream = new EventSource(base + '/frames', { withCredentials: true });
    stream.addEventListener('frame', (e) => {
      const f = JSON.parse(e.data), img = new Image();
      img.onload = () => {
        size = { w: f.w || img.width, h: f.h || img.height };
        screen.width = img.width; screen.height = img.height;
        ctx.drawImage(img, 0, 0);
      };
      img.src = 'data:image/jpeg;base64,' + f.jpeg;
    });
    stream.addEventListener('state', (e) => until(JSON.parse(e.data).until));
    stream.addEventListener('end', end);
  };
  const wanted = () => new URLSearchParams(location.search).get('url');
  const open = async () => {
    const pw = $('password').value, headers = pw ? { 'x-crew-reauth': pw } : {};
    const url = wanted();
    // A cold browser can take seconds to start: no word from the last try meanwhile.
    $('refused').hidden = true;
    $('open').disabled = true;
    try {
      const r = await post('', url ? { url } : {}, headers);
      $('password').value = '';
      $('refused').hidden = r.ok;
      if (r.ok) { until((await r.json()).until); watch(); }
    } finally { $('open').disabled = false; }
  };
  const at = (e) => {
    const box = screen.getBoundingClientRect();
    const clamp = (n) => Math.min(1, Math.max(0, n));
    return { x: clamp((e.clientX - box.left) / box.width), y: clamp((e.clientY - box.top) / box.height) };
  };
  const mods = (e) => (e.altKey ? 1 : 0) | (e.ctrlKey ? 2 : 0) | (e.metaKey ? 4 : 0) | (e.shiftKey ? 8 : 0);
  const button = (e) => ['left', 'middle', 'right'][e.button] || 'left';
  const send = (body) => post('/input', body);
  let moved = 0;
  screen.addEventListener('pointerdown', (e) => { screen.focus(); send({ kind: 'mouse', type: 'down', button: button(e), modifiers: mods(e), ...at(e) }); });
  screen.addEventListener('pointerup', (e) => send({ kind: 'mouse', type: 'up', button: button(e), modifiers: mods(e), ...at(e) }));
  screen.addEventListener('pointermove', (e) => { const now = Date.now(); if (now - moved > 80) { moved = now; send({ kind: 'mouse', type: 'move', ...at(e) }); } });
  screen.addEventListener('contextmenu', (e) => e.preventDefault());
  screen.addEventListener('wheel', (e) => { e.preventDefault(); send({ kind: 'wheel', dx: e.deltaX, dy: e.deltaY, ...at(e) }); }, { passive: false });
  screen.addEventListener('keydown', (e) => {
    e.preventDefault();
    const typed = e.key.length === 1 && !e.ctrlKey && !e.metaKey && !e.altKey;
    send(typed ? { kind: 'text', text: e.key } : { kind: 'key', key: e.key, code: e.code, modifiers: mods(e) });
  });
  $('send').addEventListener('click', () => { const t = $('text').value; if (t) send({ kind: 'text', text: t }); $('text').value = ''; });
  $('text').addEventListener('keydown', (e) => { if (e.key === 'Enter') $('send').click(); });
  $('open').addEventListener('click', open);
  $('password').addEventListener('keydown', (e) => { if (e.key === 'Enter') open(); });
  $('done').addEventListener('click', async () => { await post('/done'); end(); });
  $('extend').addEventListener('click', async () => { const r = await post('/extend'); if (r.ok) until((await r.json()).until); });
  fetch(api + '/held', { credentials: 'same-origin' }).then((r) => r.json()).then((d) => {
    // A link naming a page goes through Open: only it sends the view there.
    if (!wanted() && (d.held || []).some((h) => h.profile === name)) watch();
  }).catch(() => {});
})();
