/* DeskPanel editor: runs only on the computer itself (the server refuses other devices). */
(function () {
  'use strict';
  var $ = function (id) { return document.getElementById(id); };
  var KEY = new URLSearchParams(location.search).get('k') || '';
  var data = null, rows = [];
  var TYPES = ['app', 'url', 'cmd', 'sys', 'osa'];
  var FIELD = { app: 'app', url: 'url', cmd: 'cmd', osa: 'osa', sys: 'sys' };
  var PH = { app: 'App name, e.g. Notes', url: 'https://…', cmd: 'command and arguments', osa: 'AppleScript (macOS only)', sys: 'mute, volup, voldown, lock, screen_off, sleep, screenshot' };

  function q(p) { return p + '?k=' + encodeURIComponent(KEY); }
  function el(t, c, x) { var e = document.createElement(t); if (c) e.className = c; if (x != null) e.textContent = x; return e; }
  function status(m) { $('status').textContent = m; }

  function load() {
    fetch(q('/api/admin/config')).then(function (r) { return r.json(); }).then(function (d) {
      data = d; rows = d.shortcuts.slice(); $('ver').textContent = 'v' + d.app_version + (d.demo ? ' demo' : '');
      var s = d.settings;
      $('s-theme').value = s.theme; $('s-accent').value = s.accent; $('s-browser').value = s.browser || '';
      $('s-24').checked = !!s.clock_24h; $('s-idle').value = s.idle_home_s; $('s-focus').value = s.focus_min;
      $('s-short').value = s.short_min; $('s-long').value = s.long_min;
      $('world').value = d.world.map(function (w) { return w[0] + ', ' + w[1]; }).join('\n');
      var u = $('urls'); u.textContent = '';
      d.phone_urls.forEach(function (url) {
        var r = el('div', 'url'); r.appendChild(el('span', 'mono', url));
        var b = el('button', 'btn sm', 'Copy'); b.onclick = function () { navigator.clipboard.writeText(url).then(function () { b.textContent = 'Copied'; setTimeout(function () { b.textContent = 'Copy'; }, 1200); }); };
        r.appendChild(b); u.appendChild(r);
      });
      var dl = $('icons'); DPIcons.names.forEach(function (n) { var o = el('option'); o.value = n; dl.appendChild(o); });
      draw();
    }).catch(function () { status('could not load (open this page on the computer)'); });
  }

  function draw() {
    var host = $('rows'); host.textContent = '';
    rows.forEach(function (s, i) {
      var r = el('div', 'row'), pv = el('div', 'pv'); pv.appendChild(DPIcons.glyph(s.icon, 16)); r.appendChild(pv);
      function inp(key, ph, cls) {
        var e = el('input', cls); e.value = s[key] || ''; e.placeholder = ph;
        e.oninput = function () { s[key] = e.value; if (key === 'icon') { pv.textContent = ''; pv.appendChild(DPIcons.glyph(s.icon, 16)); } };
        return e;
      }
      r.appendChild(inp('label', 'Label'));
      var ty = el('select'); TYPES.forEach(function (t) { var o = el('option', '', t); o.value = t; ty.appendChild(o); });
      ty.value = s.type; ty.onchange = function () { s.type = ty.value; draw(); }; r.appendChild(ty);
      var ic = inp('icon', 'Icon'); ic.setAttribute('list', 'icons'); r.appendChild(ic);
      r.appendChild(inp('group', 'Group'));
      r.appendChild(inp(FIELD[s.type], PH[s.type]));
      var col = el('input'); col.type = 'color'; col.value = /^#[0-9a-f]{6}$/i.test(s.color || '') ? s.color : '#8a9099';
      col.oninput = function () { s.color = col.value; }; r.appendChild(col);
      var cl = el('label', 'cf'), cb = el('input'); cb.type = 'checkbox'; cb.checked = !!s.confirm; cb.onchange = function () { s.confirm = cb.checked; };
      cl.appendChild(cb); cl.appendChild(document.createTextNode('ask')); r.appendChild(cl);
      var x = el('button', 'x', '×'); x.title = 'Delete'; x.onclick = function () { rows.splice(i, 1); draw(); }; r.appendChild(x);
      host.appendChild(r);
    });
  }

  $('add').onclick = function () { rows.push({ label: '', type: 'url', icon: 'link', group: 'Custom', url: 'https://' }); draw(); };
  $('addstarter').onclick = function () {
    var have = {}; rows.forEach(function (s) { have[s.label.toLowerCase()] = 1; });
    var n = 0; data.starter.forEach(function (s) { if (!have[s.label.toLowerCase()]) { rows.push(JSON.parse(JSON.stringify(s))); n++; } });
    draw(); status(n ? 'added ' + n + ' starter keys (not saved yet)' : 'all starter keys already there');
  };
  $('save').onclick = function () {
    var world = $('world').value.split('\n').map(function (l) { return l.trim(); }).filter(Boolean).map(function (l) {
      var i = l.lastIndexOf(','); return [l.slice(0, i).trim(), l.slice(i + 1).trim()];
    });
    var body = {
      version: 2, shortcuts: rows, world: world,
      settings: { theme: $('s-theme').value, accent: $('s-accent').value, browser: $('s-browser').value.trim(), clock_24h: $('s-24').checked,
                  idle_home_s: +$('s-idle').value || 0, focus_min: +$('s-focus').value || 25, short_min: +$('s-short').value || 5, long_min: +$('s-long').value || 15 }
    };
    fetch(q('/api/admin/config'), { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) })
      .then(function (r) { return r.json(); }).then(function (j) {
        if (j.ok) { $('errors').textContent = ''; status('saved. The phone updates in a few seconds.'); }
        else { $('errors').textContent = (j.errors || [j.err || 'could not save']).join('\n'); status('not saved'); }
      }).catch(function () { status('save failed'); });
  };
  load();
})();
