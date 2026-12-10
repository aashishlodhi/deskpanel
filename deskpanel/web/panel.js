/* DeskPanel phone UI. Vanilla JS, no build step. */
(function () {
  'use strict';
  var $ = function (id) { return document.getElementById(id); };
  var KEY = new URLSearchParams(location.search).get('k') || '';
  var PAGES = [
    ['home', 'Home', 'home'], ['system', 'System', 'activity'], ['procs', 'Processes', 'list'],
    ['keys', 'Shortcuts', 'grid'], ['music', 'Music', 'music'], ['focus', 'Focus', 'timer'], ['world', 'World', 'globe']
  ];
  var cfg = null, cfgv = -1, stats = null, cur = 0, lastTouch = Date.now();
  var settings = { theme: 'dark', accent: '#7aa2ff', clock_24h: false, idle_home_s: 0, focus_min: 25, short_min: 5, long_min: 15 };

  function api(path, opts) {
    opts = opts || {};
    var sep = path.indexOf('?') < 0 ? '?' : '&';
    return fetch(path + sep + 'k=' + encodeURIComponent(KEY), opts).then(function (r) {
      return r.json().catch(function () { return {}; }).then(function (j) { j._status = r.status; return j; });
    });
  }
  function post(path) { return api(path, { method: 'POST' }); }
  function el(tag, cls, text) { var e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; }
  function pad(n) { return (n < 10 ? '0' : '') + n; }
  var toastT;
  function toast(msg) {
    var t = $('toast'); t.textContent = msg; t.style.display = 'block';
    clearTimeout(toastT); toastT = setTimeout(function () { t.style.display = 'none'; }, 1800);
  }

  /* ---- navigation ---- */
  function buildRail() {
    var r = $('rail'); r.textContent = '';
    PAGES.forEach(function (p, i) {
      var b = el('button'); b.setAttribute('aria-label', p[1]); b.dataset.i = i;
      b.appendChild(DPIcons.icon(p[2], 20));
      b.onclick = function () { go(i, true); };
      r.appendChild(b);
    });
    r.appendChild(el('span', 'sp'));
    var aw = el('button', 'tool'); aw.id = 'awake'; aw.setAttribute('aria-label', 'Keep screen on');
    aw.appendChild(DPIcons.icon('sun', 20)); aw.onclick = toggleAwake; r.appendChild(aw);
    var fs = el('button', 'tool'); fs.setAttribute('aria-label', 'Fullscreen');
    fs.appendChild(DPIcons.icon('expand', 20)); fs.onclick = fullscreen; r.appendChild(fs);
  }
  function mark() {
    var bs = $('rail').querySelectorAll('button[data-i]');
    for (var i = 0; i < bs.length; i++) bs[i].classList.toggle('on', i === cur);
    $('ptitle').textContent = PAGES[cur][1];
  }
  function go(i, smooth) {
    var pg = $('pages');
    pg.scrollTo({ left: i * pg.clientWidth, behavior: smooth ? 'smooth' : 'auto' });
    cur = i; mark();
  }
  $('pages').addEventListener('scroll', function () {
    var pg = $('pages'), i = Math.round(pg.scrollLeft / Math.max(1, pg.clientWidth));
    if (i !== cur) { cur = i; mark(); }
  }, { passive: true });
  ['touchstart', 'pointerdown', 'keydown'].forEach(function (ev) {
    document.addEventListener(ev, function () { lastTouch = Date.now(); }, { passive: true });
  });

  /* ---- screen awake + fullscreen ---- */
  var wl = null, awakeOn = false, vid = null;
  function setAwakeUI() { $('awake').classList.toggle('on', awakeOn); }
  function acquire() {
    if (!awakeOn) return;
    if ('wakeLock' in navigator) {
      navigator.wakeLock.request('screen').then(function (l) { wl = l; l.addEventListener('release', function () { wl = null; }); })
        .catch(function () { silentVideo(); });
    } else silentVideo();
  }
  function silentVideo() {
    if (vid) return;
    vid = document.createElement('video');
    vid.src = '/static/nosleep.webm?k=' + encodeURIComponent(KEY);
    vid.loop = true; vid.muted = true; vid.setAttribute('playsinline', '');
    vid.style.cssText = 'position:fixed;width:1px;height:1px;opacity:.01;pointer-events:none';
    document.body.appendChild(vid);
    vid.play().catch(function () {});
  }
  function toggleAwake() {
    awakeOn = !awakeOn;
    try { localStorage.setItem('dp.awake', awakeOn ? '1' : '0'); } catch (e) {}
    if (awakeOn) { acquire(); toast('Screen stays on'); }
    else {
      if (wl) { wl.release(); wl = null; }
      if (vid) { vid.pause(); vid.remove(); vid = null; }
      toast('Screen may sleep');
    }
    setAwakeUI();
  }
  document.addEventListener('visibilitychange', function () { if (!document.hidden) acquire(); });
  function fullscreen() {
    var d = document.documentElement;
    if (document.fullscreenElement) document.exitFullscreen();
    else if (d.requestFullscreen) d.requestFullscreen().catch(function () { toast('Fullscreen not available'); });
    else toast('Use Add to Home screen for fullscreen');
  }

  /* ---- sparkline ---- */
  function spark(id, data) {
    var box = $(id); if (!box) return;
    if (!data || data.length < 2) { box.textContent = ''; return; }
    var w = 100, h = 30, n = data.length, pts = [];
    for (var i = 0; i < n; i++) pts.push([(i / (n - 1)) * w, h - 2 - (Math.min(100, Math.max(0, data[i])) / 100) * (h - 4)]);
    var line = pts.map(function (p, i) { return (i ? 'L' : 'M') + p[0].toFixed(1) + ' ' + p[1].toFixed(1); }).join('');
    box.innerHTML = '<svg viewBox="0 0 100 30" preserveAspectRatio="none"><path class="area" d="' + line + 'L100 30L0 30Z"/><path class="line" d="' + line + '"/></svg>';
  }
  function level(el, pct, invert) {
    var bad = invert ? pct < 15 : pct > 90, warn = invert ? pct < 30 : pct > 75;
    el.style.width = Math.max(0, Math.min(100, pct)) + '%';
    el.style.background = bad ? 'var(--bad)' : warn ? 'var(--warn)' : 'var(--ok)';
  }
  function fmtUp(s) {
    if (s == null) return 'up --';
    var d = Math.floor(s / 86400), h = Math.floor(s % 86400 / 3600), m = Math.floor(s % 3600 / 60);
    return 'up ' + (d ? d + 'd ' : '') + h + 'h ' + m + 'm';
  }
  function pct(v) { return v == null ? '--' : Math.round(v) + '%'; }
  function set(id, t) { var e = $(id); if (e && e.textContent !== t) e.textContent = t; }

  /* ---- stats render ---- */
  function renderStats(s) {
    stats = s;
    set('host', s.host || 'mac');
    set('h-cpu', pct(s.cpu)); set('h-ram', pct(s.ram));
    spark('h-cpu-s', s.hist.cpu); spark('h-ram-s', s.hist.ram);
    var bat = s.battery == null ? '--' : Math.round(s.battery) + '%' + (s.charging ? ' ⚡' : '');
    set('h-bat', bat); set('bat-mini', s.battery == null ? '' : bat);
    if (s.battery != null) level($('h-bat-b'), s.battery, true);
    set('t-up', fmtUp(s.uptime_s));
    set('t-load', 'load ' + (s.load ? s.load.map(function (x) { return x.toFixed(2); }).join(' ') : '--'));
    /* system page */
    set('s-cpu', pct(s.cpu)); set('s-ram', pct(s.ram));
    set('s-load', s.load ? 'load ' + s.load[0].toFixed(2) : '');
    set('s-ramsub', s.ram_total_gb ? s.ram_used_gb + ' / ' + s.ram_total_gb + ' GB' : '');
    spark('s-cpu-s', s.hist.cpu); spark('s-ram-s', s.hist.ram);
    set('s-disk', pct(s.disk)); set('s-disksub', s.disk_free_gb != null ? Math.round(s.disk_free_gb) + ' GB free' : '');
    if (s.disk != null) level($('s-disk-b'), s.disk);
    set('s-bat', bat); set('s-batsub', s.charging ? 'charging' : s.battery == null ? 'no battery' : 'on battery');
    if (s.battery != null) level($('s-bat-b'), s.battery, true);
    renderProcs(s.procs || []);
    renderMusic(s.music);
    if (s.cfgv !== cfgv) loadConfig();
  }
  function renderProcs(list) {
    var t = $('ptable'), max = 1;
    var useCpu = !cfg || !cfg.caps || cfg.caps.process_cpu !== false;
    list.forEach(function (p) { var v = useCpu ? p.cpu : p.mem; if (v > max) max = v; });
    t.textContent = '';
    var h = el('div', 'trow h'); ['Process', useCpu ? 'CPU' : '', 'Mem'].forEach(function (x, i) { h.appendChild(el('span', i ? (i === 1 ? 'c' : 'm') : 'n', x)); });
    t.appendChild(h);
    if (!list.length) { t.appendChild(el('div', 'empty', 'No process data yet')); return; }
    list.forEach(function (p) {
      var r = el('div', 'trow'); r.style.setProperty('--w', Math.min(100, (useCpu ? p.cpu : p.mem) / max * 100) + '%');
      r.appendChild(el('span', 'n', p.name));
      r.appendChild(el('span', 'c' + (p.cpu > 50 ? ' hot' : ''), p.cpu == null ? '' : p.cpu.toFixed(1) + '%'));
      r.appendChild(el('span', 'm', p.mem != null ? p.mem.toFixed(1) + '%' : '--'));
      t.appendChild(r);
    });
  }
  function renderMusic(m) {
    var on = !!(m && m.title), playing = on && m.state === 'playing';
    $('m-art').className = 'art' + (on ? ' on' : '');
    $('m-art').textContent = ''; $('m-art').appendChild(DPIcons.icon('music', 40));
    set('m-app', m && m.app ? m.app : 'Music');
    set('m-t', on ? m.title : 'Nothing playing');
    set('m-a', on ? (m.artist || '') : (cfg && cfg.caps && cfg.caps.os === 'windows' ? 'Buttons control whatever is playing' : 'Start a music player on your computer'));
    var pp = $('m-pp'); pp.textContent = ''; pp.appendChild(DPIcons.icon(playing ? 'pause' : 'play', 20));
    $('np').className = 'np' + (on ? ' on' : '');
    var ni = $('np-i'); ni.textContent = ''; ni.appendChild(DPIcons.icon('music', 14));
    set('np-t', on ? m.title + (m.artist ? ' · ' + m.artist : '') : 'Nothing playing');
  }
  function bindMusic() {
    document.querySelectorAll('[data-icon]').forEach(function (b) { b.appendChild(DPIcons.icon(b.dataset.icon, 18)); });
    document.querySelectorAll('[data-m]').forEach(function (b) {
      b.onclick = function () { post('/api/music/' + b.dataset.m).then(function (r) { if (!r.ok) toast(r.err || 'Failed'); }); };
    });
    document.querySelectorAll('[data-s]').forEach(function (b) {
      b.onclick = function () { post('/api/sys/' + b.dataset.s).then(function (r) { if (!r.ok) toast(r.err || 'Failed'); }); };
    });
  }

  /* ---- config: shortcuts, world, settings ---- */
  function applySettings(s) {
    for (var k in s) settings[k] = s[k];
    document.documentElement.setAttribute('data-theme', settings.theme || 'dark');
    document.documentElement.style.setProperty('--accent', settings.accent || '#7aa2ff');
    var bg = getComputedStyle(document.documentElement).getPropertyValue('--bg').trim();
    var m = document.querySelector('meta[name=theme-color]'); if (m && bg) m.content = bg;
  }
  function loadConfig() {
    api('/api/config').then(function (c) {
      if (!c.shortcuts) return;
      cfg = c; cfgv = c.version; applySettings(c.settings || {});
      renderKeys(); renderWorld(); if (!timer.running) resetTimer();
    });
  }
  function renderKeys() {
    var host = $('keys'); host.textContent = '';
    var groups = [], map = {};
    cfg.shortcuts.forEach(function (s) {
      var g = s.group || 'Other';
      if (!map[g]) { map[g] = []; groups.push(g); }
      map[g].push(s);
    });
    if (!groups.length) { host.appendChild(el('div', 'empty', 'No shortcuts yet. Open the editor on your computer.')); return; }
    groups.forEach(function (g) {
      var sec = el('div', 'grp'), k = el('div', 'k'); k.appendChild(el('span', '', '//')); k.appendChild(document.createTextNode(g));
      sec.appendChild(k);
      var grid = el('div', 'grid');
      map[g].forEach(function (s) { grid.appendChild(keyButton(s)); });
      sec.appendChild(grid); host.appendChild(sec);
    });
  }
  function keyButton(s) {
    var b = el('button', 'key'), ic = el('span', 'ic');
    if (s.color) b.style.setProperty('--c', s.color);
    ic.appendChild(DPIcons.glyph(s.icon, 20)); b.appendChild(ic); b.appendChild(el('span', 't', s.label));
    var armed = 0, tm;
    b.onclick = function () {
      if (s.confirm && !armed) {
        armed = 1; b.classList.add('arm'); var t = b.querySelector('.t'); t.textContent = 'Tap again';
        tm = setTimeout(function () { armed = 0; b.classList.remove('arm'); t.textContent = s.label; }, 2500);
        return;
      }
      clearTimeout(tm); armed = 0; b.classList.remove('arm'); b.querySelector('.t').textContent = s.label;
      post('/api/run/' + encodeURIComponent(s.id)).then(function (r) {
        if (r.ok) { b.classList.add('ok'); setTimeout(function () { b.classList.remove('ok'); }, 700); }
        else toast(r.err || 'Failed');
      }).catch(function () { toast('No connection'); });
    };
    return b;
  }
  function renderWorld() {
    var host = $('world'); host.textContent = '';
    (cfg.world || []).forEach(function (w) { host.appendChild(worldRow(w[0], w[1])); });
  }
  function worldRow(name, tz) {
    var r = el('div', 'panel wrow'), city = el('div', 'city'), dot = el('i');
    city.appendChild(dot); city.appendChild(el('span', '', name));
    r.appendChild(city); r.appendChild(el('div', 'meta mono')); r.appendChild(el('div', 'tm mono'));
    r.dataset.tz = tz; r._dot = dot; return r;
  }
  function tzParts(tz, now) {
    try {
      var f = new Intl.DateTimeFormat('en-GB', { timeZone: tz, hour: '2-digit', minute: '2-digit', hourCycle: 'h23', weekday: 'short' }).formatToParts(now);
      var o = {}; f.forEach(function (p) { o[p.type] = p.value; }); return o;
    } catch (e) { return null; }
  }
  function fmtTime(h, m) {
    if (settings.clock_24h) return pad(h) + ':' + pad(m);
    return ((h % 12) || 12) + ':' + pad(m) + (h < 12 ? ' AM' : ' PM');
  }
  function tickWorld(now) {
    document.querySelectorAll('.wrow').forEach(function (r) {
      var p = tzParts(r.dataset.tz, now); if (!p) { r.children[2].textContent = '--'; return; }
      var h = +p.hour, m = +p.minute;
      r.children[2].textContent = fmtTime(h, m);
      var local = tzParts(Intl.DateTimeFormat().resolvedOptions().timeZone, now);
      var off = Math.round(tzOffsetMin(r.dataset.tz, now) - tzOffsetMin(Intl.DateTimeFormat().resolvedOptions().timeZone, now)) / 60;
      var d = local && p.weekday !== local.weekday ? ' · ' + p.weekday : '';
      r.children[1].textContent = (off === 0 ? 'same as you' : (off > 0 ? '+' : '') + off + 'h') + d;
      r._dot.className = h >= 7 && h < 19 ? 'day' : '';
    });
  }
  function tzOffsetMin(tz, now) {
    var f = new Intl.DateTimeFormat('en-US', { timeZone: tz, hourCycle: 'h23', year: 'numeric', month: 'numeric', day: 'numeric', hour: 'numeric', minute: 'numeric', second: 'numeric' });
    var o = {}; f.formatToParts(now).forEach(function (p) { o[p.type] = +p.value; });
    return (Date.UTC(o.year, o.month - 1, o.day, o.hour, o.minute, o.second) - Math.floor(now.getTime() / 1000) * 1000) / 60000;
  }

  /* ---- clock ---- */
  var DAYS = ['Sunday', 'Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday'];
  var MONTHS = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'];
  function tickClock() {
    var n = new Date(), h = n.getHours();
    set('hh', settings.clock_24h ? pad(h) + ':' + pad(n.getMinutes()) : ((h % 12) || 12) + ':' + pad(n.getMinutes()));
    set('ss', ':' + pad(n.getSeconds()));
    set('date', DAYS[n.getDay()] + ', ' + n.getDate() + ' ' + MONTHS[n.getMonth()]);
    tickWorld(n);
    if (settings.idle_home_s > 0 && cur !== 0 && !(cur === 5 && timer.running) && Date.now() - lastTouch > settings.idle_home_s * 1000) go(0, true);
  }

  /* ---- focus timer ---- */
  var C = 2 * Math.PI * 54, timer = { mode: 'focus', total: 1500, left: 1500, running: false, end: 0, done: 0 };
  function modeSecs(m) { return 60 * (m === 'focus' ? settings.focus_min : m === 'short' ? settings.short_min : settings.long_min); }
  function resetTimer() { timer.running = false; timer.total = timer.left = modeSecs(timer.mode); drawTimer(); }
  function drawTimer() {
    set('f-time', pad(Math.floor(timer.left / 60)) + ':' + pad(timer.left % 60));
    $('ring').style.strokeDashoffset = String(C * (1 - (timer.total ? timer.left / timer.total : 0)));
    set('f-start', timer.running ? 'Pause' : 'Start');
    set('f-count', timer.done ? timer.done + ' focus session' + (timer.done > 1 ? 's' : '') + ' done' : '');
    document.querySelectorAll('#seg button').forEach(function (b) { b.classList.toggle('on', b.dataset.mode === timer.mode); });
  }
  var actx = null;
  function chime() {
    try {
      actx = actx || new (window.AudioContext || window.webkitAudioContext)();
      [660, 880, 1100].forEach(function (f, i) {
        var o = actx.createOscillator(), g = actx.createGain(), t = actx.currentTime + i * 0.22;
        o.type = 'sine'; o.frequency.value = f; o.connect(g); g.connect(actx.destination);
        g.gain.setValueAtTime(0.0001, t); g.gain.exponentialRampToValueAtTime(0.25, t + 0.03); g.gain.exponentialRampToValueAtTime(0.0001, t + 0.35);
        o.start(t); o.stop(t + 0.4);
      });
    } catch (e) {}
  }
  function timerTick() {
    if (!timer.running) return;
    timer.left = Math.max(0, Math.round((timer.end - Date.now()) / 1000));
    if (timer.left === 0) {
      timer.running = false;
      if (timer.mode === 'focus') timer.done++;
      if (navigator.vibrate) navigator.vibrate([200, 100, 200]);
      chime();
      toast(timer.mode === 'focus' ? 'Focus session done' : 'Break over');
      timer.mode = timer.mode === 'focus' ? 'short' : 'focus'; timer.total = timer.left = modeSecs(timer.mode);
    }
    drawTimer();
  }
  function bindFocus() {
    $('f-start').onclick = function () {
      try { actx = actx || new (window.AudioContext || window.webkitAudioContext)(); if (actx.resume) actx.resume(); } catch (e) {}
      if (timer.running) { timer.running = false; } else { timer.end = Date.now() + timer.left * 1000; timer.running = true; }
      drawTimer();
    };
    $('f-reset').onclick = resetTimer;
    document.querySelectorAll('#seg button').forEach(function (b) {
      b.onclick = function () { timer.mode = b.dataset.mode; resetTimer(); };
    });
  }

  /* ---- polling ---- */
  var failures = 0;
  function poll() {
    api('/api/stats').then(function (s) {
      if (s._status === 401 || s._status === 403) { set('host', 'bad key'); $('dot').className = 'dot bad'; return; }
      if (s._status === 429) { $('dot').className = 'dot bad'; return; }
      failures = 0; $('dot').className = 'dot ok'; renderStats(s);
    }).catch(function () {
      if (++failures > 1) { $('dot').className = 'dot bad'; set('host', 'offline'); }
    });
  }

  function init() {
    buildRail(); mark(); bindMusic(); bindFocus();
    try { if (localStorage.getItem('dp.awake') === '1') { awakeOn = true; } } catch (e) {}
    setAwakeUI();
    /* browsers need a gesture before wake lock / video: arm on first touch */
    if (awakeOn) document.addEventListener('pointerdown', function once() { acquire(); document.removeEventListener('pointerdown', once); });
    if ('serviceWorker' in navigator) navigator.serviceWorker.register('/sw.js').catch(function () {});
    loadConfig(); poll(); tickClock();
    setInterval(poll, 2000); setInterval(tickClock, 1000); setInterval(timerTick, 250);
    window.addEventListener('resize', function () { go(cur, false); });
  }
  init();
})();
