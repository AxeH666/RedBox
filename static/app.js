'use strict';
const $ = (id) => document.getElementById(id);
const kinds = {
  phone: ['Phone detected', 'Phone', 'smartphone'],
  pair: ['Facing each other', 'Facing pair', 'users-round'],
  turn: ['Sustained head turn', 'Head turn', 'move-horizontal'],
  device: ['Possible device', 'Device', 'smartphone'],
  peek: ['Possible peeking', 'Peeking', 'eye'],
  show: ['Sheet shown', 'Sheet shown', 'flag'],
  pass: ['Possible exchange', 'Exchange', 'users-round'],
  notes: ['Possible notes', 'Notes', 'flag'],
  signal: ['Possible signal', 'Signal', 'users-round'],
  mouth: ['Repeated mouth movement', 'Possible talking', 'activity'],
  ear: ['Repeated ear adjustments', 'Ear movement', 'activity'],
  look: ['Repeated or sustained turn', 'Head turn', 'move-horizontal'],
  lap: ['Repeated checks below desk', 'Below desk', 'eye'],
  swap: ['Possible paper swap', 'Paper swap', 'flag'],
};
// A rolling upgrade may introduce a new category before the next page load.
const cueLabel = (kind) =>
  Object.hasOwn(kinds, kind) ? kinds[kind] : ['Review requested', 'Review', 'flag'];
const modes = {
  demo: 'Demo mode',
  file: 'Recording',
  rtsp: 'RTSP camera',
  usb: 'Local webcam',
};
const states = {
  open: 'Pending',
  dismissed: 'Dismissed',
  flagged: 'For follow-up',
};
const escapeText = (v) =>
  String(v).replace(
    /[&<>"']/g,
    (c) =>
      ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[
        c
      ],
  );
const icon = (name) =>
  '<i aria-hidden="true" style="--svg:url(/static/icons/' +
  name +
  '.svg)"></i>';
document
  .querySelectorAll('[data-i]')
  .forEach((i) => (i.outerHTML = icon(i.dataset.i)));
const stamp = (t) =>
  [Math.floor(t / 3600), Math.floor(t / 60) % 60, Math.floor(t) % 60]
    .map((v) => String(v).padStart(2, '0'))
    .join(':');
const short = (t) => stamp(t).slice(t >= 3600 ? 0 : 3);
const key = (kind) => '<b class="key ' + kind + '"></b>';
const evidence = (e, i = 2) => '/evidence/' + e.id + '/' + i;
const empty = (msg) => '<div class="empty">' + icon('inbox') + msg + '</div>';
const modal = $('modal');
let desktop = false;
let s,
  seenSeq = -1,
  shown = '',
  done = false,
  overlays = true,
  context,
  timer,
  viewKey = '',
  imageRatio = 16 / 9;
$('legend').innerHTML = ['phone', 'pair', 'turn']
  .map((k) => '<span class="row">' + key(k) + kinds[k][1] + '</span>')
  .join('');
function toast(text) {
  clearTimeout(timer);
  $('toast').textContent = text;
  $('toast').hidden = false;
  timer = setTimeout(() => ($('toast').hidden = true), 3300);
}
async function request(url, body) {
  const res = await fetch(
    url,
    body === undefined
      ? {}
      : {
          method: 'POST',
          headers: {
            'X-Redbox': '1',
            'Content-Type':
              body instanceof File
                ? 'application/octet-stream'
                : 'application/json',
          },
          body: body instanceof File ? body : JSON.stringify(body),
        },
  );
  if (!res.ok) {
    const result = await res.json().catch(() => ({}));
    throw new Error(
      typeof result.detail === 'string'
        ? result.detail
        : 'Could not complete this action. Check the input.',
    );
  }
  return res.json();
}
let lastChime = -Infinity;
function notify(e) {
  if (desktop && window.Notification?.permission === 'granted') {
    try {
      const notice = new Notification('Redbox · Review requested', {
        body: 'A visual cue is ready in the review queue.',
        tag: 'redbox-review',
      });
      notice.onclick = () => {
        window.focus();
        location.hash = '#monitor';
        notice.close();
      };
    } catch {
      desktop = false;
    }
  }
  if (context && context.state === 'running' && performance.now() - lastChime >= 5000) {
    lastChime = performance.now();
    const tone = context.createOscillator(),
      gain = context.createGain();
    tone.frequency.value = 740;
    gain.gain.value = 0.08;
    tone.connect(gain);
    gain.connect(context.destination);
    tone.start();
    gain.gain.exponentialRampToValueAtTime(0.0001, context.currentTime + 0.38);
    tone.stop(context.currentTime + 0.4);
  }
  toast(cueLabel(e.kind)[0] + ' · ' + e.room + ' · ' + stamp(e.t));
}
$('sound').onclick = async () => {
  if (context) {
    await context.close();
    context = null;
  } else {
    context = new AudioContext();
    await context.resume();
  }
  $('sound').innerHTML = icon(context ? 'volume-2' : 'volume-x');
  $('sound').title = context ? 'Mute sound' : 'Enable sound';
  $('sound').setAttribute('aria-label', $('sound').title);
  toast(context ? 'Alert sound enabled' : 'Alert sound muted');
};
function route() {
  const log = location.hash === '#log';
  $('monitor').hidden = log;
  $('log').hidden = !log;
  $('monLink').classList.toggle('active', !log);
  $('logLink').classList.toggle('active', log);
  if (s) renderLists(true);
}
onhashchange = route;
route();
function frameSize() {
  const screen = $('screen'),
    w = Math.min(screen.clientWidth, screen.clientHeight * imageRatio);
  $('imageWrap').style.width = w + 'px';
}
new ResizeObserver(frameSize).observe($('screen'));
function rectangle(c) {
  let [x, y, w, h] = c.box;
  const dx = c.live ? 0 : Math.min(w * 0.25, 0.018),
    dy = c.live ? 0 : Math.min(h * 0.3, 0.032);
  const l = Math.max(0, x - dx),
    t = Math.max(0, y - dy);
  return (
    '<div class="rect ' +
    c.kind + (c.live ? ' liveBox' : '') +
    '" style="left:' +
    100 * l +
    '%;top:' +
    100 * t +
    '%;width:' +
    100 * (Math.min(1, x + w + dx) - l) +
    '%;height:' +
    100 * (Math.min(1, y + h + dy) - t) +
    '%"><span style="' +
    (t < 0.1 ? 'bottom:auto;top:0;' : '') +
    (l + w / 2 > 0.7 ? 'left:auto;right:-2px' : '') +
    '">' +
    icon(cueLabel(c.kind)[2]) +
    cueLabel(c.kind)[1] +
    '</span></div>'
  );
}
$('boxes').onclick = () => {
  overlays = !overlays;
  $('annotations').hidden = !overlays;
  $('boxes').title = overlays ? 'Hide overlays' : 'Show overlays';
  $('boxes').setAttribute('aria-label', $('boxes').title);
  $('boxes').innerHTML = icon(overlays ? 'scan' : 'eye-off');
};
$('full').onclick = () =>
  document.fullscreenElement
    ? document.exitFullscreen()
    : $('screen').requestFullscreen();
function thumb(canvas, e) {
  const im = new Image();
  im.onload = () => {
    const [x, y, w, h] = e.box,
      W = im.width,
      H = im.height;
    const cropW = Math.min(W, H * 1.2, Math.max(w * W * 1.23, h * H * 1.96)),
      cropH = cropW / 1.2;
    const left = Math.max(0, Math.min(W - cropW, (x + w / 2) * W - cropW / 2));
    const top = Math.max(0, Math.min(H - cropH, (y + h / 2) * H - cropH / 2));
    canvas
      .getContext('2d')
      .drawImage(im, left, top, cropW, cropH, 0, 0, 192, 160);
  };
  im.src = evidence(e);
}
function entry(e, log) {
  return (
    '<button class="entry" data-event="' +
    e.id +
    '"><canvas class="thumb" width="192" height="160"></canvas><span><span class="title">' +
    key(e.kind) +
    cueLabel(e.kind)[0] +
    '</span><span class="meta">' +
    stamp(e.t) +
    ' · ' +
    (e.state === 'open' ? e.model ? (e.model === 'Local tracking' ? 'Motion' : 'Qwen') + ' · ' + escapeText(e.zone) : e.duration + 's observed' : states[e.state]) +
    '</span></span>' +
    (log
      ? '<span>' +
        escapeText(e.room) +
        ' · ' +
        modes[e.mode] +
        '<br>' +
        new Date(e.created).toLocaleString() +
        '</span><span class="pill ' +
        e.state +
        '">' +
        states[e.state] +
        '</span>'
      : '') +
    icon('chevron-right') +
    '</button>'
  );
}
function renderLists(force = false) {
  const signature = JSON.stringify([
    s.session,
    s.events,
    done,
    $('filter').value,
    $('log').hidden,
  ]);
  if (!force && signature === shown) return;
  shown = signature;
  const events = s.events.filter((e) => e.session === s.session),
    pending = events.filter((e) => e.state === 'open').length;
  $('count').textContent = pending;
  $('openTab').classList.toggle('selected', !done);
  $('doneTab').classList.toggle('selected', done);
  const list = events.filter((e) => (e.state !== 'open') === done);
  $('items').innerHTML =
    list.map((e) => entry(e, false)).join('') ||
    empty(done ? 'No reviewed alerts yet' : 'No pending alerts');
  if (!$('log').hidden) {
    $('records').innerHTML =
      s.events
        .filter((e) => !$('filter').value || e.state === $('filter').value)
        .map((e) => entry(e, true))
        .join('') || empty('No matching events');
  }
  document
    .querySelectorAll((!$('log').hidden ? '#records' : '#items') + ' canvas')
    .forEach((c) =>
      thumb(
        c,
        s.events.find((e) => e.id === c.parentNode.dataset.event),
      ),
    );
  document.title =
    (pending ? '(' + pending + ') ' : '') + 'Redbox · Exam monitor';
}
function timeline() {
  const limit = s.mode === 'demo' ? 8 : Math.max(8, Math.ceil(s.t / 8) * 8);
  const steps = innerWidth < 650 ? 4 : 8;
  let str = '<div class="ruler"></div>';
  for (let i = 0; i <= steps; i++)
    str +=
      '<span class="tick" style="left:' +
      (100 * i) / steps +
      '%">' +
      short((limit * i) / steps) +
      '</span>';
  s.events
    .filter((e) => e.session === s.session)
    .forEach((e) => {
      const title = cueLabel(e.kind)[0] + ' at ' + stamp(e.t);
      str +=
        '<button aria-label="' +
        title +
        '" title="' +
        title +
        '" class="marker ' +
        e.kind +
        '" style="left:' +
        (100 * e.t) / limit +
        '%" data-event="' +
        e.id +
        '"></button>';
    });
  if (viewKey !== str) {
    $('timeline').innerHTML = str;
    viewKey = str;
  }
}
$('filter').onchange = () => renderLists(true);
$('openTab').onclick = () => {
  done = false;
  renderLists();
};
$('doneTab').onclick = () => {
  done = true;
  renderLists();
};
function render() {
  const demo = s.mode === 'demo',
    active = ['Connecting', 'Live', 'Playing', 'Finishing'].includes(s.status),
    ai = s.live,
    warning = ai && ['Unavailable', 'Unclear view', 'Insufficient frames'].includes(ai.status),
    label = ai && active ? ai.status : s.status;
  $('health').innerHTML = '<b class="dot"></b>' + (ai ? 'Qwen · ' + escapeText(label) : 'Local vision');
  $('health').classList.toggle('warning', !!warning || s.status === 'Offline');
  $('boxes').hidden = false;
  $('visionStats').hidden = !ai;
  if (ai) {
    $('rate').textContent = (active ? ai.fps || 0 : 0) + ' fps';
    $('motionRate').textContent = (active ? ai.motion_fps || 0 : 0) + ' fps';
    $('batch').textContent = (ai.views || '—') + ' frames';
    $('cameraState').textContent = active ? ai.camera || 'Starting' : 'Idle';
    $('lipState').textContent = !active ? 'Idle' : ai.face_error ? 'Unavailable' :
      ai.mouths ? 'Visible' + (ai.cycles ? ' · ' + Math.min(3, ai.cycles) + '/3' : '') : 'Limited view';
    $('lipState').classList.toggle('limited', active && !ai.mouths);
    $('trackingIssue').hidden = !(active && (ai.face_error || ai.phone_error));
  }
  $('legend').hidden = !!ai;
  $('replay').innerHTML = icon('rotate-ccw') + (s.live_available ? 'Qwen demo' : 'Replay demo');
  $('room').textContent = s.room;
  $('mode').textContent = modes[s.mode];
  $('replay').hidden = active;
  $('stop').hidden = !active;
  $('faces').textContent = ai
    ? 'Qwen · ' + label
    : s.faces + ' face' + (s.faces === 1 ? '' : 's') + ' detected';
  $('resolution').textContent = s.size ? s.size.join(' × ') : '';
  $('playState').innerHTML =
    (active
      ? '<b class="dot"></b>'
      : icon(s.status === 'Offline' ? 'triangle-alert' : 'check-check')) +
    (s.status === 'Finished'
      ? demo
        ? 'Demo complete'
        : 'End of video'
      : s.status);
  $('clock').textContent = stamp(s.t);
  $('caption').classList.toggle('warning', !!warning);
  $('caption').textContent = ai
    ? (demo ? 'Synthetic demo · ' : '') + 'Qwen · ' + ai.checks + ' checks' +
      (ai.latency != null ? ' · Last check ' + stamp(ai.through) + ' · ' + ai.latency + 's response' : '') +
      (warning ? ' · ' + ai.status + (active && ai.status === 'Unavailable' ? ' · Retrying' : '') : '') +
      (active ? ' · Silent samples go to your GPU until you press Stop.' : ' · Sampling ended.')
    : demo
    ? 'Synthetic demo · Three stills over 8 seconds. Replay resets demo alerts.'
    : 'Local processing · Only the last 100 alerts are kept in memory across sessions.';
  $('placeholder').hidden = !!s.seq;
  $('image').hidden = !s.seq;
  if (!s.seq) {
    $('placeholder').textContent = s.error || s.status;
    $('annotations').innerHTML = '';
    $('image').removeAttribute('src');
    seenSeq = -1;
  }
  renderLists();
  timeline();
}
// Frame bytes and overlays travel together, independently of the review queue.
let streaming = false;
async function streamPreview() {
  streaming = true;
  const id = s.session;
  let url;
  try {
    while (s?.session === id && s.seq && s.live) {
      if (s.seq === seenSeq && ['Finished', 'Finishing'].includes(s.status)) break;
      const frame = await fetch('/frame?after=' + seenSeq);
      if (frame.status === 204) continue;
      if (!frame.ok || frame.headers.get('X-Session') !== id) break;
      const next = URL.createObjectURL(await frame.blob());
      const im = new Image();
      im.src = next;
      try {
        await im.decode();
        if (s.session !== id || !s.seq) break;
        const ratio = im.width / im.height;
        if (imageRatio !== ratio || seenSeq < 0) {
          imageRatio = ratio;
          frameSize();
        }
        const cues = JSON.parse(frame.headers.get('X-Cues') || '[]');
        $('image').src = next;
        $('annotations').innerHTML = cues.map(rectangle).join('');
        seenSeq = Number(frame.headers.get('X-Sequence'));
        if (url) URL.revokeObjectURL(url);
        url = next;
      } finally {
        if (url !== next) URL.revokeObjectURL(next);
      }
      await new Promise(requestAnimationFrame);
    }
  } catch {
    // The regular status poll retries after a disconnect or source change.
  } finally {
    if (url) URL.revokeObjectURL(url);
    streaming = false;
  }
}
let epoch = 0;
async function refresh() {
  const n = ++epoch,
    next = await request('/state');
  if (n !== epoch) return;
  if (s && s.session !== next.session) {
    done = false;
    seenSeq = -1;
    $('annotations').innerHTML = '';
  }
  if (
    modal.open &&
    modal.className === 'review' &&
    !next.events.some((e) => e.id === modal.dataset.reviewId)
  ) {
    modal.close();
    toast('Alert expired');
  }
  // Commit the new state before any alert side effects. A failed notification
  // or a replaced session must never replay an old alert on every poll.
  const previous = s;
  s = next;
  render();
  const newest = next.events[0];
  if (previous && previous.session === next.session && newest?.session === next.session &&
      newest.state === 'open' && !previous.events.some((item) => item.id === newest.id)) {
    try {
      notify(newest);
    } catch {
      toast('New alert in the review queue');
    }
  }
  if (s.seq && s.live?.fps != null) {
    if (!streaming) streamPreview();
  } else if (s.seq && s.seq !== seenSeq) {
    const frame = await fetch('/frame');
    if (n !== epoch || Number(frame.headers.get('X-Sequence')) !== s.seq)
      return;
    const url = URL.createObjectURL(await frame.blob());
    const tmp = new Image();
    tmp.src = url;
    try {
      await tmp.decode();
      if (n !== epoch) return;
      imageRatio = tmp.width / tmp.height;
      frameSize();
      $('image').src = url;
      $('annotations').innerHTML = s.cues.map(rectangle).join('');
      seenSeq = s.seq;
    } finally {
      setTimeout(() => URL.revokeObjectURL(url), 3000);
    }
  }
}
async function poll() {
  try {
    await refresh();
    $('offline').hidden = true;
    $('health').hidden = false;
  } catch (err) {
    $('offline').hidden = false;
    $('health').hidden = true;
    $('image').hidden = true;
    $('annotations').innerHTML = '';
    seenSeq = -1;
    $('placeholder').hidden = false;
    $('placeholder').textContent = 'Server disconnected';
    $('playState').textContent = 'Offline';
  }
  setTimeout(
    poll,
    s && ['Playing', 'Live', 'Connecting', 'Finishing'].includes(s.status) ? 220 : 950,
  );
}
poll();
function dialog(title, content, large = false) {
  modal.className = large ? 'review' : '';
  $('body').innerHTML =
    '<div class="bar row"><h2 class="row" id="dialogTitle">' +
    title +
    '</h2><button id="close" class="icon" aria-label="Close">' +
    icon('x') +
    '</button></div>' +
    content +
    '<p id="error" role="alert"></p>';
  $('close').onclick = () => modal.close();
  modal.setAttribute('aria-labelledby', 'dialogTitle');
  modal.showModal();
}
modal.addEventListener('close', () => {
  if (!modal.open) $('body').replaceChildren();
});
async function action(url, data, msg) {
  try {
    await request(url, data);
    modal.close();
    await refresh();
    if (msg) toast(msg);
  } catch (err) {
    if (modal.open) $('error').textContent = err.message;
    else toast(err.message);
  }
}
$('connect').onclick = () => {
  dialog(
    'Connect source',
    '<form id="sourceForm"><label for="source">Source</label><select id="source"><option value="usb">Local webcam</option><option value="rtsp">Android or CCTV · RTSP / RTSPS</option><option value="file">Upload recording</option><option value="demo">Synthetic demo</option></select><label for="name">Room name</label><input id="name" maxlength="45" required value="' +
      escapeText(s.room) +
      '"><div id="options"></div>' +
      (s.live_available ? '<label for="analysisMode">Review mode</label><select id="analysisMode"><option value="live">Live Qwen</option><option value="local">Local detectors</option></select><p id="notice">Live Qwen sends silent full-frame samples to your GPU over SSH. Use only approved footage.</p>' : '') +
      '<p>Starting replaces the current feed. Use only authorized sources. Processing continues if this tab closes.</p><div class="buttons"><button class="primary" id="start">Start monitoring</button></div></form>',
  );
  if ($('analysisMode')) $('analysisMode').onchange = () => {
    $('notice').hidden = $('analysisMode').value !== 'live';
  };
  const opts = {
    rtsp: '<label for="url">RTSP or RTSPS address</label><input type="password" id="url" placeholder="rtsps://phone:8554/live" autocomplete="off"><p>In Android IP Camera, enable RTSP and paste the full stream address here. Use a trusted network. Leave blank to use REDBOX_RTSP.</p>',
    usb: '<label for="device">Camera index on this PC</label><input type="number" min="0" max="9" id="device" value="0" required><p>Try 0 for the built-in webcam. Frame your face, hands and desk together.</p>',
    file: '<label for="file">Recording · up to 250 MB</label><input type="file" id="file" accept=".mp4,.mov,.webm" required><p>Use a trusted recording. The temporary copy is removed after processing.</p>',
    demo: '<p>Plays three synthetic stills. Previous demo alerts are replaced.</p>',
  };
  $('source').onchange = () => {
    $('options').innerHTML = opts[$('source').value];
  };
  $('source').onchange();
  $('sourceForm').onsubmit = async (ev) => {
    ev.preventDefault();
    const mode = $('source').value,
      room = $('name').value,
      live = $('analysisMode')?.value === 'live',
      btn = $('start');
    btn.disabled = true;
    if (mode === 'file')
      await action(
        '/recording?room=' + encodeURIComponent(room) + '&live=' + live,
        $('file').files[0],
      );
    else
      await action('/source', {
        mode,
        live,
        room,
        url: $('url')?.value,
        device: Number($('device')?.value || 0),
      });
    btn.disabled = false;
  };
};
$('replay').onclick = () =>
  action('/source', {
    mode: 'demo',
    live: !!s.live_available,
    room: s.mode === 'demo' ? s.room : 'Exam Hall A',
  });
$('stop').onclick = () => action('/source', { mode: 'stop' });
$('settings').onclick = () => {
  dialog(
    'Monitor settings',
    '<h3>Desktop alerts</h3><p>Show a generic notification for new alerts while this tab is open. No images or names are shown.</p><button id="desktop">' +
      icon('bell') +
      (desktop ? 'Disable desktop alerts' : 'Enable desktop alerts') +
      '</button><br><br><h3>Local vision</h3><p>YOLOX detects phones. OpenVINO estimates head angles. Alerts require repeated observations over 1 second for phones, 2 seconds for facing pairs and 3 seconds for head turns.</p><h3>Optional vision review</h3><p>' +
      (s.live_available
        ? 'Qwen checks up to 33 sampled views at a time. Local tracking measures lip movement, head turns and phones. Red squares show approximate locations. Repeated mouth movement can also be silent reading or chewing. No audio is sent. Keep the camera steady and start in your normal writing position. Choose Local detectors to keep automatic analysis on this PC.'
        : s.self_hosted
        ? escapeText(s.model) + ' runs on your model server. Three crops are sent only after confirmation. A tunnel can route them to your GPU host.'
        : s.cloud
        ? escapeText(s.model) +
          ' is available on request. Three evidence crops are sent to OpenAI only after confirmation.'
        : 'Off. Detection runs on this PC. Set REDBOX_SELF_HOSTED=1 at launch to use your own model server for manual descriptions.') +
      '</p><h3>Session data</h3><p>Stopping a source keeps its alerts. Clearing removes all evidence and decisions from this process. Exported files remain on disk.</p><div class="buttons"><button id="purge">' +
      icon('trash-2') +
      'Stop and clear data</button></div>',
  );
  $('desktop').onclick = async () => {
    if (desktop) desktop = false;
    else {
      try {
        desktop =
          'Notification' in window &&
          (await Notification.requestPermission()) === 'granted';
      } catch {
        desktop = false;
      }
      if (!desktop) {
        $('error').textContent =
          'Desktop notifications are unavailable or blocked in this browser.';
        return;
      }
    }
    $('desktop').innerHTML =
      icon('bell') +
      (desktop ? 'Disable desktop alerts' : 'Enable desktop alerts');
  };
  $('purge').onclick = () => {
    if (confirm('Stop monitoring and permanently clear all alerts and notes?'))
      action('/clear', {}, 'Session data cleared');
  };
};
document.addEventListener('click', (ev) => {
  const el = ev.target.closest('[data-event]');
  if (el) review(s.events.find((e) => e.id === el.dataset.event));
});
function review(e) {
  if (!e) return;
  modal.dataset.reviewId = e.id;
  dialog(
    key(e.kind) + cueLabel(e.kind)[0],
    '<div id="photo" class="evidence"><img id="sample" alt="Evidence frame"><div class="overlay" id="highlight"></div></div><div class="row steps">' +
      e.times
        .map(
          (time, i) =>
            '<button data-step="' +
            i +
            '">' +
            (e.model ? ['First', 'Middle', 'Last'] : ['Earlier', 'Onset', 'Alert'])[i] +
            ' · ' +
            short(time) +
            '</button>',
        )
        .join('') +
      '</div><h3>' +
      escapeText(e.room) +
      ' · ' +
      modes[e.mode] +
      ' · ' +
      states[e.state] +
      '</h3><p>' +
      (e.model ? (e.model === 'Local tracking' ? 'Motion' : 'Qwen') + ' · ' + escapeText(e.zone) + ' · ' : '') +
      escapeText(e.detail) +
      (e.model ? ' Window of ' : ' Observed for ') +
      e.duration +
      's across ' +
      e.samples +
      ' samples.</p>' +
      (!e.model && (s.self_hosted || s.cloud)
        ? '<button id="cloud">Describe with ' +
          escapeText(s.model) +
          '</button><p id="description"></p>'
        : '') +
      '<label for="note">Reviewer note (optional)</label><textarea id="note" maxlength="500" rows="2" placeholder="Record relevant context…">' +
      escapeText(e.note) +
      '</textarea><div class="buttons">' +
      (e.state !== 'open' ? '<button data-save="open">Reopen</button>' : '') +
      '<button data-save="dismissed">' +
      icon('check') +
      'Dismiss</button><button class="primary" data-save="flagged">' +
      icon('flag') +
      'Mark for follow-up</button></div>',
    true,
  );
  const steps = [...document.querySelectorAll('[data-step]')];
  steps.forEach(
    (b, i) =>
      (b.onclick = () => {
        steps.forEach((c) => c.classList.toggle('selected', c === b));
        $('sample').src = evidence(e, i);
        const box = e.boxes?.[i] || (i === 2 && (!e.model || e.located) ? e.box : null);
        $('highlight').innerHTML = box ? rectangle({kind:e.kind, box, live: !!e.model}) : '';
      }),
  );
  $('sample').onload = () => {
    $('photo').style.maxWidth =
      (innerHeight * 0.42 * $('sample').naturalWidth) /
        $('sample').naturalHeight +
      'px';
  };
  steps[2].click();
  document
    .querySelectorAll('[data-save]')
    .forEach(
      (b) =>
        (b.onclick = () =>
          action(
            '/review/' + e.id,
            { state: b.dataset.save, note: $('note').value },
            states[b.dataset.save],
          )),
    );
  if ($('cloud'))
    $('cloud').onclick = async (ev) => {
      if (
        !confirm(
          s.self_hosted
            ? 'Send three crops, which may include faces, to your model server on port 8000? If you use a tunnel, the images will reach your remote GPU.'
            : 'Send three crops, which may include faces, to OpenAI for a description? This may incur charges. Only proceed with approval.',
        )
      )
        return;
      const target = $('description'),
        btn = ev.currentTarget;
      btn.disabled = true;
      target.textContent = 'Reviewing images…';
      try {
        target.textContent = (await request('/describe/' + e.id, {})).text;
      } catch (err) {
        target.textContent = err.message;
      } finally {
        btn.disabled = false;
      }
    };
}
$('export').onclick = () => {
  const a = document.createElement('a');
  a.download = 'redbox-events-' + Date.now() + '.json';
  a.href = URL.createObjectURL(
    new Blob([JSON.stringify(s.events, null, 2)], { type: 'application/json' }),
  );
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
};
