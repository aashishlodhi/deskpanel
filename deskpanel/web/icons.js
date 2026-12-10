/* DeskPanel icon set: small hand-drawn 24x24 stroke icons (MIT, same as the project).
   A shortcut's "icon" field can be one of these names, or 1-3 letters / an emoji. */
(function (g) {
  'use strict';
  var STROKE = {
    'home': ['M3 11l9-8 9 8', 'M5 10v10h14V10', 'M10 20v-6h4v6'],
    'activity': ['M3 12h4l3-8 4 16 3-8h4'],
    'list': ['M8 6h13M8 12h13M8 18h13', 'M3 6h.01M3 12h.01M3 18h.01'],
    'grid': ['M4 4h7v7H4zM13 4h7v7h-7zM4 13h7v7H4zM13 13h7v7h-7z'],
    'music': ['M9 18V5l11-2v13', 'M9 18a3 3 0 11-6 0 3 3 0 016 0z', 'M20 16a3 3 0 11-6 0 3 3 0 016 0z'],
    'timer': ['M12 21a8 8 0 100-16 8 8 0 000 16z', 'M12 9v4l2 2', 'M9 2h6'],
    'globe': ['M12 21a9 9 0 100-18 9 9 0 000 18z', 'M3 12h18', 'M12 3c3 3 3 15 0 18M12 3c-3 3-3 15 0 18'],
    'sun': ['M12 16a4 4 0 100-8 4 4 0 000 8z', 'M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4'],
    'expand': ['M4 9V4h5M20 9V4h-5M4 15v5h5M20 15v5h-5'],
    'terminal': ['M5 4h14a1 1 0 011 1v14a1 1 0 01-1 1H5a1 1 0 01-1-1V5a1 1 0 011-1z', 'M7.5 9.5l3 2.5-3 2.5M12.5 15h4'],
    'folder': ['M3 6a1 1 0 011-1h5l2 2h9a1 1 0 011 1v10a1 1 0 01-1 1H4a1 1 0 01-1-1V6z'],
    'code': ['M8 7l-5 5 5 5M16 7l5 5-5 5M14 4l-4 16'],
    'note': ['M6 3h9l4 4v14H6z', 'M15 3v4h4', 'M9 12h7M9 16h7'],
    'spark': ['M12 3v5M12 16v5M3 12h5M16 12h5M6 6l3 3M15 15l3 3M18 6l-3 3M9 15l-3 3'],
    'chat': ['M4 5h16v11H9l-5 4V5z'],
    'mail': ['M3 6h18v12H3z', 'M3 7l9 7 9-7'],
    'calendar': ['M4 6h16v14H4z', 'M4 10h16M8 3v4M16 3v4'],
    'calc': ['M6 3h12v18H6z', 'M9 7h6M9 12h.01M12 12h.01M15 12h.01M9 16h.01M12 16h.01M15 16h.01'],
    'gear': ['M12 15a3 3 0 100-6 3 3 0 000 6z', 'M12 2v3M12 19v3M2 12h3M19 12h3M4.9 4.9L7 7M17 17l2.1 2.1M4.9 19.1L7 17M17 7l2.1-2.1'],
    'camera': ['M4 8h3l2-3h6l2 3h3v11H4z', 'M12 17a3.5 3.5 0 100-7 3.5 3.5 0 000 7z'],
    'volume-off': ['M4 9h4l5-4v14l-5-4H4z', 'M17 9l5 6M22 9l-5 6'],
    'volume-up': ['M4 9h4l5-4v14l-5-4H4z', 'M16 9a4 4 0 010 6M18.5 6.5a8 8 0 010 11'],
    'volume-down': ['M4 9h4l5-4v14l-5-4H4z', 'M16 9a4 4 0 010 6'],
    'moon': ['M20 14.5A8 8 0 019.5 4 8 8 0 1020 14.5z'],
    'lock': ['M5 11h14v10H5z', 'M8 11V7a4 4 0 018 0v4'],
    'power': ['M12 3v9', 'M6.3 6.3a8 8 0 1011.4 0'],
    'link': ['M10 14a4 4 0 005.7 0l3-3a4 4 0 00-5.7-5.7l-1 1', 'M14 10a4 4 0 00-5.7 0l-3 3a4 4 0 005.7 5.7l1-1'],
    'display': ['M3 5h18v11H3z', 'M8 20h8M12 16v4'],
    'star': ['M12 3l2.7 5.6 6.1.9-4.4 4.3 1 6.1L12 17l-5.4 2.9 1-6.1L3.2 9.5l6.1-.9z'],
    'bolt': ['M13 2L4 14h7l-1 8 9-12h-7z'],
    'book': ['M4 5a2 2 0 012-2h13v16H6a2 2 0 00-2 2V5z', 'M19 19v2H6'],
    'plus': ['M12 5v14M5 12h14'],
    'arrow-up': ['M12 19V5M6 11l6-6 6 6'],
    'arrow-down': ['M12 5v14M6 13l6 6 6-6'],
    'x': ['M6 6l12 12M18 6L6 18']
  };
  var FILL = {
    'play': ['M7 4l13 8-13 8z'],
    'pause': ['M7 4h3.5v16H7zM13.5 4H17v16h-3.5z'],
    'next': ['M5 4l10 8-10 8zM17.5 4H20v16h-2.5z'],
    'prev': ['M19 4L9 12l10 8zM6.5 4H4v16h2.5z'],
    'dot': ['M12 15a3 3 0 100-6 3 3 0 000 6z']
  };
  var NS = 'http://www.w3.org/2000/svg';

  function icon(name, size) {
    var paths = STROKE[name] || FILL[name];
    if (!paths) return null;
    var svg = document.createElementNS(NS, 'svg');
    svg.setAttribute('viewBox', '0 0 24 24');
    svg.setAttribute('width', size || 20);
    svg.setAttribute('height', size || 20);
    svg.setAttribute('class', 'i');
    svg.setAttribute('aria-hidden', 'true');
    if (STROKE[name]) {
      svg.setAttribute('fill', 'none');
      svg.setAttribute('stroke', 'currentColor');
      svg.setAttribute('stroke-width', '1.7');
      svg.setAttribute('stroke-linecap', 'round');
      svg.setAttribute('stroke-linejoin', 'round');
    } else {
      svg.setAttribute('fill', 'currentColor');
    }
    paths.forEach(function (d) {
      var p = document.createElementNS(NS, 'path');
      p.setAttribute('d', d);
      svg.appendChild(p);
    });
    return svg;
  }

  /* A built-in icon, or a text badge (letters / emoji) for anything else. */
  function glyph(value, size) {
    var n = icon(value, size);
    if (n) return n;
    var s = document.createElement('span');
    var text = String(value || '');
    var isEmoji = /[^\u0000-ÿ]/.test(text) && !/[A-Za-z0-9]/.test(text);
    s.className = 'glyph ' + (isEmoji ? 'emoji' : text.length >= 3 ? 'g3' : text.length === 2 ? 'g2' : '');
    s.textContent = text;
    return s;
  }

  g.DPIcons = { icon: icon, glyph: glyph, names: Object.keys(STROKE).concat(Object.keys(FILL)) };
})(window);
