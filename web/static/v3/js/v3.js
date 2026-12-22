/* =====================================================================
   Datalization v3 – Scroll-Szenen
   Aus dem Prototyp (Design/Scroll-Relaunch/prototype/index.html) abgeleitet:
   Hash-Router, Ansichten und Scrollposition-Merken entfallen; jede Seite ruft über
   <body data-page="…"> genau ihre Funktion in PAGES auf.
   Szene = hoher Abschnitt mit klebender Bühne; Fortschritt p = 0…1 wird über
   requestAnimationFrame geglättet und an draw(p) gegeben.
   Bild-/Video-/Maskenadressen kommen aus <script id="v3-assets"> (Template-Tag v3_assets),
   damit die Namen mit Hash aus collectstatic stimmen. Texte der Szenen kommen aus
   data-Attributen (übersetzbar im Template).
   ===================================================================== */
(function () {
  'use strict';

  var nav = document.querySelector('.nav');
  var reduce = window.matchMedia('(prefers-reduced-motion: reduce)').matches;

  /* ---------- Werkzeuge ---------- */
  function clamp(v, a, b) { a = a === undefined ? 0 : a; b = b === undefined ? 1 : b; return v < a ? a : v > b ? b : v; }
  function lerp(a, b, t) { return a + (b - a) * t; }
  function easeIO(t) { return t < .5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2; }
  function smooth(t) { return t * t * (3 - 2 * t); }
  function $q(s, r) { return (r || document).querySelector(s); }
  function $a(s, r) { return [].slice.call((r || document).querySelectorAll(s)); }
  function txt(el, s) { if (el && el.textContent !== s) el.textContent = s; }
  function chf(n) { return String(Math.round(n)).replace(/\B(?=(\d{3})+(?!\d))/g, '’'); }
  function fmt(s, n, t) { return String(s || '').replace('{n}', n).replace('{t}', t); }
  function data(el, k, d) { var v = el && el.getAttribute('data-' + k); return v === null || v === undefined ? (d || '') : v; }

  var ASSETS = {};
  try { ASSETS = JSON.parse(document.getElementById('v3-assets').textContent) || {}; } catch (e) { ASSETS = {}; }
  function asset(key) {
    if (ASSETS[key]) return ASSETS[key];
    if (window.console) console.warn('v3: Adresse fehlt für', key);
    return '';
  }

  /* Ebenenbilder der sechs Gegenstandsgruppen: [x, y, Breite, Höhe, Grösse in % der Tischbreite], Rand P je Seite */
  var P = 56;
  var PARTS = {"1a":[142,0,781,603,25.98],"1b":[0,449,296,342,9.85],"1c":[681,39,154,186,5.12],"2a":[454,0,758,631,26.58],"2b":[0,23,454,543,15.92],"3a":[282,0,442,584,11.19],"3b":[733,42,282,436,7.14],"3c":[0,222,268,311,6.79],"4a":[0,0,763,804,21.37],"4b":[694,93,220,690,6.16],"5a":[0,0,698,585,19.6],"5b":[829,122,314,207,8.82],"5c":[824,301,314,186,8.82],"5d":[734,73,36,381,1.01],"6a":[0,0,988,686,31.0],"6b":[244,577,108,115,3.39],"6c":[162,541,119,78,3.73],"7a":[0,0,697,795,11.1]};
  var GROUPS = {"1":[923,791],"2":[1212,631],"3":[1015,584],"4":[914,804],"5":[1143,585],"6":[988,692]};
  var GP = {1:['1b','1a','1c'],2:['2b','2a'],3:['3c','3b','3a'],4:['4b','4a'],5:['5a','5c','5b','5d'],6:['6a','6c','6b']};
  /* Kurze Loops je Leistung: [Videobreite, Videohöhe, Massstab der Gruppe im Video, Versatz x, Versatz y] */
  var VID = {1:[960,720,.7646,127,57],2:[1280,720,.8871,102,80],3:[1280,720,1.0356,114,57],4:[960,720,.7522,136,57],5:[1280,720,.9407,102,85],6:[960,720,.8162,77,77]};

  function mk(name) {
    var p = PARTS[name], el = new Image(); el.alt = ''; el.decoding = 'async'; el.draggable = false;
    el.width = p[2] + 2 * P; el.height = p[3] + 2 * P; el.src = asset('scene/' + name + '.webp');
    return el;
  }
  function sImg(name, w, h, cls) {
    var el = new Image(); el.alt = ''; el.decoding = 'async'; el.draggable = false;
    el.width = w; el.height = h; if (cls) el.className = cls;
    el.src = asset('scene/' + name + '.webp');
    return el;
  }

  /* Gruppe aus Ebenenbildern plus Loop, der nur im bewegten Bereich sichtbar ist (Maske) */
  var canVid = !reduce && !(navigator.connection && navigator.connection.saveData) && !!document.createElement('video').canPlayType;
  function mkGrp(g) {
    var el = document.createElement('div'); el.className = 'grp';
    var G = GROUPS[g], o = { el: el, G: G, i: 0, v: null, want: false };
    GP[g].forEach(function (n) {
      var p = PARTS[n], im = mk(n);
      im.style.left = ((p[0] - P) / G[0] * 100) + '%'; im.style.top = ((p[1] - P) / G[1] * 100) + '%'; im.style.width = ((p[2] + 2 * P) / G[0] * 100) + '%'; im.style.height = 'auto';
      el.appendChild(im);
    });
    if (canVid) {
      var q = VID[g], v = document.createElement('video');
      v.muted = true; v.defaultMuted = true; v.loop = true; v.playsInline = true; v.preload = 'none'; v.tabIndex = -1; v.disablePictureInPicture = true;
      v.setAttribute('muted', ''); v.setAttribute('playsinline', ''); v.setAttribute('disableremoteplayback', ''); v.setAttribute('aria-hidden', 'true');
      v.style.left = (-q[3] / (G[0] * q[2]) * 100) + '%'; v.style.top = (-q[4] / (G[1] * q[2]) * 100) + '%'; v.style.width = (q[0] / (G[0] * q[2]) * 100) + '%';
      /* Das Video zeigt sich nur dort, wo sich im Loop etwas bewegt; alles andere bleiben die scharfen Standbilder darunter. */
      var mask = asset('masks/m' + g + '.webp');
      v.style.webkitMaskImage = v.style.maskImage = 'url(' + mask + ')';
      v.addEventListener('playing', function () { if (o.want) el.classList.add('live'); });
      v.src = asset('loops/v' + g + '.mp4'); el.appendChild(v); o.v = v;
    }
    return o;
  }
  function vidSet(g, on) {
    if (!g.v || g.want === on) return;
    g.want = on;
    if (on) { var pr = g.v.play(); if (pr && pr.catch) pr.catch(function (e) { if (e && e.name === 'NotAllowedError') { g.el.classList.remove('live'); g.v = null; } }); }
    else { g.el.classList.remove('live'); g.v.pause(); try { g.v.currentTime = 0; } catch (e) { /* noop */ } }
  }
  function flowGrp(g, host) {
    var o = mkGrp(g); o.el.style.position = 'relative'; o.el.style.width = '100%'; o.el.style.aspectRatio = GROUPS[g][0] + ' / ' + GROUPS[g][1];
    host.appendChild(o.el); return o;
  }
  function picVid(list) {
    list.forEach(function (g) {
      var r = g.el.getBoundingClientRect(), c = r.top + r.height / 2;
      if (c > vh * .26 && c < vh * .8) vidSet(g, true); else if (c < vh * .1 || c > vh * .96) vidSet(g, false);
    });
  }

  var vw = 0, vh = 0, navH = 64, mobile = false;
  var scenes = [], updaters = [], layouts = [], cupImgs = [];

  /* Fortschritt eines Elements im Fenster: 0, wenn die Oberkante bei a·vh liegt, 1 bei b·vh */
  function prog(el, a, b) { var r = el.getBoundingClientRect(); return clamp((vh * a - r.top) / (vh * (a - b))); }

  function addScene(el, stage, draw, layout) {
    if (reduce) el.classList.add('static');
    var s = { el: el, stage: stage, draw: draw, layout: layout || function () {}, cur: -1, target: 0 };
    scenes.push(s); return s;
  }
  /* Unterseiten-Szene registrieren */
  function subInit(hero, draw, layout) {
    var more = $q('.sp-more', hero), intro = hero.nextElementSibling;
    /* auf dem Handy steht der Einleitungstext unter der Szene */
    if (more && intro && intro.classList.contains('sp-intro') && !intro.children.length) intro.appendChild(more.cloneNode(true));
    return addScene(hero, $q('.sp-stage', hero), draw, layout);
  }
  /* Unterseite unter «IT für KMU»: Szene + bewegter Gegenstand der Leistung im Inhaltsteil */
  function child(g, draw, layout) {
    subInit($q('.sp-hero'), draw, layout);
    var host = $q('.da-pic'), pic = host ? flowGrp(g, host) : null;
    if (pic) updaters.push(function () { picVid([pic]); return false; });
  }
  /* Fotorealistische Gegenstände, die nacheinander vom Tisch fliegen oder an einem Ziel verschwinden.
     M: [Bild, Breite, Höhe, x, y, Drehung, Abgang x, Abgang y] */
  function Fly(vis, M, z) {
    var o = M.map(function (m, i) { var im = sImg(m[0], m[1], m[2]); im.style.zIndex = (z || 2) + i; vis.appendChild(im); return { im: im, m: m, i: i }; });
    return {
      W: 0, H: 0,
      layout: function (f) { var W = this.W = vis.clientWidth, H = this.H = vis.clientHeight, k = f(W, H); o.forEach(function (q) { q.w = q.m[1] * k; q.h = q.m[2] * k; q.im.style.width = q.w + 'px'; q.im.style.height = q.h + 'px'; }); },
      draw: function (p, a, step, dur, to) {
        var W = this.W, H = this.H, n = 0;
        o.forEach(function (q) {
          var s = clamp((p - (a + q.i * step)) / dur), e = easeIO(s), m = q.m, x = W * m[3], y = H * m[4], sc = 1;
          if (to) { x = lerp(x, to[0], e); y = lerp(y, to[1], e); sc = lerp(1, .16, e); q.im.style.opacity = (1 - clamp((s - .6) / .4)).toFixed(3); }
          else { x += m[6] * W * 1.15 * e; y += m[7] * H * 1.15 * e; }
          if (s < .6) n++;
          q.im.style.transform = 'translate3d(' + (x - q.w / 2) + 'px,' + (y - q.h / 2) + 'px,0) rotate(' + (m[5] + e * m[5] * 3) + 'deg) scale(' + sc + ')';
        });
        return n;
      }
    };
  }
  /* Zähler-Etikett der Szene: Texte aus data-full / data-left / data-done (übersetzt im Template) */
  function tally(root) {
    var el = $q('.sp-stage .tally', root || document), span = el && $q('span', el);
    return function (left, total) {
      if (!span) return;
      txt(span, left === total ? data(el, 'full') : left > 0 ? fmt(left === 1 && el.hasAttribute('data-left1') ? data(el, 'left1') : data(el, 'left'), left) : data(el, 'done'));
    };
  }

  /* Tassen im Kontakt-Block drehen sich leicht beim Scrollen */
  function cupsUpdate() {
    if (reduce) return;
    cupImgs.forEach(function (im) {
      var r = im.getBoundingClientRect();
      if (r.bottom > 0 && r.top < vh) im.style.setProperty('--cr', (clamp((vh - r.top) / (vh + r.height)) * 50 - 32).toFixed(2) + 'deg');
    });
  }

  /* =====================================================================
     Seiten
     ===================================================================== */
  var PAGES = {};
  var pointer = null;   /* Startseite: Maus-Parallaxe im Hero */

  /* ---------- Startseite ---------- */
  PAGES.home = function () {
    /* Hero: der Tisch räumt sich auf */
    var hero = $q('.hero'), hStage = $q('.hero-stage', hero), clutter = $q('.clutter', hero);
    var statusEl = $q('.status', hero), statusText = $q('.status span', hero), sloganDot = $q('.slogan .dot', hero);
    /* name, Desktop [x%, y%, Drehung], Mobile [x%, y%, Drehung]; weiter unten = weiter oben im Stapel */
    var LAYOUT = [
      ['7a', [86, 22, -8], [79, 84, -8]], ['2b', [37, 19, 6], [21, 45, -7]], ['5a', [19, 81, -5], [28, 93, 4]], ['4a', [69, 61, 5], [35, 71, -5]],
      ['2a', [60, 22, -4], [69, 31, 5]], ['6a', [84, 83, 0], [62, 96, -4]], ['1a', [15, 30, -8], [31, 16, -8]], ['3a', [45, 57, 7], [60, 57, 8]],
      ['4b', [86, 49, -18], [90, 73, 24]], ['1b', [6, 62, 10], [9, 31, 12]], ['3c', [31, 70, -6], [10, 63, -8]], ['3b', [56, 43, 12], [88, 50, 12]],
      ['5c', [57, 80, -12], [50, 45, -10]], ['5b', [44, 88, 8], [93, 63, 14]], ['1c', [29, 47, -14], [47, 31, -12]], ['5d', [37, 84, 28], [45, 83, 38]],
      ['6c', [74, 37, 20], [87, 41, 20]], ['6b', [66, 91, -15], [12, 80, -15]]
    ];
    var objs = LAYOUT.map(function (l, i) { var el = mk(l[0]); el.style.zIndex = 10 + i; clutter.appendChild(el); return { el: el, name: l[0], d: l[1], m: l[2], i: i }; });
    var N = objs.length;
    pointer = { tx: 0, ty: 0, cx: 0, cy: 0, el: hero };
    var pt = pointer;
    /* Was am Schluss bleibt: [Bild, Breite, Höhe, Grösse, Desktop [x%, y%, Drehung], Mobile]. Liegt von Anfang an unter dem Stapel. */
    /* Pflanze ganz im Bild (Prototyp: Desktop x 100 % = halb abgeschnitten, Mobile x 108 %/y 3 % = fast unsichtbar; Rückmeldung 16.12.) */
    var STAY = [['plate', 517, 518, .1, [72, 14, 8], [40, 81, 6]], ['plant', 608, 578, .165, [89, 47, -12], [80, 64, -12]]];
    var stays = STAY.map(function (t, i) { var el = sImg(t[0], t[1], t[2]); el.style.zIndex = 4 + i; clutter.appendChild(el); return { el: el, t: t }; });
    function heroLayout() {
      var W = hStage.clientWidth, H = hStage.clientHeight;
      var K = mobile ? 2.3 : 1.22, ref = mobile ? Math.min(W, H * .62) : Math.min(W, H * 1.8);
      stays.forEach(function (o) { var t = o.t, c = mobile ? t[5] : t[4], iw = t[3] * K * ref * t[1] / (t[1] - 128), ih = iw * t[2] / t[1]; o.el.style.width = iw + 'px'; o.el.style.height = ih + 'px'; o.w = iw; o.h = ih; o.x = c[0] / 100 * W - iw / 2; o.y = c[1] / 100 * H - ih / 2; o.rot = c[2]; });
      objs.forEach(function (o) {
        var p = PARTS[o.name], c = mobile ? o.m : o.d;
        var ow = p[4] / 100 * K * ref, iw = ow * (p[2] + 2 * P) / p[2], ih = iw * (p[3] + 2 * P) / (p[2] + 2 * P);
        o.el.style.width = iw + 'px'; o.el.style.height = ih + 'px'; o.h = ih;
        o.x = c[0] / 100 * W - iw / 2; o.y = c[1] / 100 * H - ih / 2; o.rot = c[2];
        var ux = c[0] - 50, uy = (c[1] - 50) * (mobile ? .55 : 1.1);
        if (Math.abs(ux) < 7 && Math.abs(uy) < 7) { ux = (o.i % 2 ? 1 : -1) * 10; uy = -3; }
        var mx = Math.max(Math.abs(ux), Math.abs(uy)); ux /= mx; uy /= mx;
        o.ex = ux * (W * .62 + iw); o.ey = uy * (H * .62 + ih); o.rex = (ux >= 0 ? 1 : -1) * (12 + (o.i * 7) % 15);
      });
      placePlant(W, H);
    }
    /* Pflanze ganz im Bild und ohne Überlappung (Rückmeldung 16.12.): rechts in die freie Lücke –
       Desktop zwischen Kaffeetasse und Einleitungstext, Handy zwischen Button und Kaffee/Guetzli.
       Die Grösse passt sich der Lücke an. */
    function placePlant(W, H) {
      var pl = stays[1], t = pl.t, plate = stays[0], cof = objs.filter(function (o) { return o.name === '7a'; })[0];
      var side = $q('.hero-side', hero); if (!side || !cof) return;
      var hr = hStage.getBoundingClientRect(), sr = side.getBoundingClientRect();
      var vis = (t[1] - 128) / t[1];               /* sichtbarer Anteil des Bildes (Rest ist transparenter Rand) */
      var top, bottom;
      if (!mobile) { top = cof.y + cof.h * .9; bottom = sr.top - hr.top - 16; }
      else { top = sr.bottom - hr.top + 4; bottom = Math.min(plate.y + plate.h * .14, cof.y + cof.h * .1); }
      var visH = pl.h * vis, k = clamp((bottom - top) * .96 / visH, .45, 1);
      var iw, ih;
      if (mobile && (bottom - top) < visH * .55) {
        /* sehr kleine Handys: keine Lücke über Kaffee/Guetzli → links neben die Guetzli */
        var plateLeft = plate.x + plate.w * .1, availW = plateLeft - W * .03;
        k = clamp(availW * .96 / (pl.w * vis), .3, 1);
        iw = pl.w * k; ih = pl.h * k;
        pl.x = W * .03 + availW / 2 - iw / 2;
        pl.y = plate.y + plate.h / 2 - ih / 2;
      } else {
        iw = pl.w * k; ih = pl.h * k;
        pl.x = W - iw * (1 + vis) / 2 - W * (mobile ? .05 : .035);
        pl.y = (top + bottom) / 2 - ih / 2;
      }
      pl.el.style.width = iw + 'px'; pl.el.style.height = ih + 'px';
    }
    function heroDraw(p) {
      var left = 1;
      stays.forEach(function (o) { o.el.style.transform = 'translate3d(' + (o.x + pt.cx * 5) + 'px,' + (o.y + pt.cy * 4) + 'px,0) rotate(' + lerp(o.rot, o.rot * .4, smooth(clamp(p / .8))) + 'deg)'; });
      objs.forEach(function (o) {
        if (o.name === '7a') { o.el.style.transform = 'translate3d(' + o.x + 'px,' + o.y + 'px,0) rotate(' + lerp(o.rot, 0, smooth(clamp(p / .8))) + 'deg)'; return; }
        var rank = (N - 1 - o.i) / (N - 2), a = .05 + rank * .47, t = clamp((p - a) / .3), e = easeIO(t);
        if (t < .5) left++;
        var drift = -p * (6 + o.i * 2.4), dep = (o.i + 3) / N;
        o.el.style.transform = 'translate3d(' + (o.x + o.ex * e + pt.cx * dep * 16) + 'px,' + (o.y + o.ey * e + drift + pt.cy * dep * 11) + 'px,0) rotate(' + (o.rot + o.rex * e) + 'deg)';
      });
      txt(statusText, p < .03 ? data(statusEl, 'start') : (left > 1 ? fmt(data(statusEl, 'left'), left) : data(statusEl, 'done')));
      var b = clamp((p - .8) / .14); sloganDot.style.setProperty('--pulse', (1 + .55 * Math.sin(Math.PI * b)).toFixed(3));
    }
    pt.scene = addScene(hero, hStage, heroDraw, heroLayout);
    if (!reduce && window.matchMedia('(hover:hover) and (pointer:fine)').matches) {
      hStage.addEventListener('pointermove', function (e) { var r = hStage.getBoundingClientRect(); pt.tx = (e.clientX - r.left) / r.width * 2 - 1; pt.ty = (e.clientY - r.top) / r.height * 2 - 1; kick(); });
      hStage.addEventListener('pointerleave', function () { pt.tx = 0; pt.ty = 0; kick(); });
    }

    /* Alltag: fünf Fernbedienungen werden eine (Film als Bildfolge, vom Scrollen gesteuert) */
    var film = $q('.film'), fStage = $q('.film-stage', film), fCanvas = $q('canvas', film), fCtx = fCanvas.getContext('2d');
    var fTallyEl = $q('.tally', film), fTally = $q('.tally span', film), STEPS = data(fTallyEl, 'steps').split('|');
    var NF = 53, fImg = [], fStill = {}, fIdx = -1, fShown = null, fAsked = false;
    function fGet(src) { var im = new Image(); im.decoding = 'async'; im.onload = function () { im.ok = true; if (fIdx >= 0) filmPaint(); }; im.src = asset('film/' + src + '.webp'); return im; }
    function fFrame(i) { if (!fImg[i]) fImg[i] = fGet(('00' + i).slice(-3)); }
    function fStillGet(k) { if (!fStill[k]) fStill[k] = fGet(k); }
    function filmLoadAll() { if (fAsked) return; fAsked = true; fStillGet('end'); for (var i = 1; i < NF; i++) fFrame(i); }
    function filmLayout() {
      var px = Math.min(1440, Math.round(fCanvas.clientWidth * Math.min(window.devicePixelRatio || 1, 3)));
      if (px > 0 && fCanvas.width !== px) { fCanvas.width = px; fCanvas.height = px; fShown = null; }
    }
    function filmPick(i) {
      var j;
      if (i === 0 && fStill.start && fStill.start.ok) return fStill.start;
      if (i === NF - 1 && fStill.end && fStill.end.ok) return fStill.end;
      for (j = i; j >= 0; j--) if (fImg[j] && fImg[j].ok) return fImg[j];
      for (j = i + 1; j < NF; j++) if (fImg[j] && fImg[j].ok) return fImg[j];
      return fStill.start && fStill.start.ok ? fStill.start : (fStill.end && fStill.end.ok ? fStill.end : null);
    }
    function filmPaint() { var im = filmPick(fIdx); if (im && im !== fShown) { fCtx.clearRect(0, 0, fCanvas.width, fCanvas.height); fCtx.drawImage(im, 0, 0, fCanvas.width, fCanvas.height); fShown = im; } }
    function filmDraw(p) {
      fIdx = Math.round(clamp((p - .05) / .8) * (NF - 1)); filmPaint();
      var k = fIdx < 11 ? 0 : fIdx < 21 ? 1 : fIdx < 27 ? 2 : fIdx < 33 ? 3 : fIdx < 35 ? 4 : fIdx < 42 ? 5 : 6;
      txt(fTally, STEPS[k] || '');
    }
    if (reduce) { fStillGet('end'); }
    else {
      fStillGet('start'); fFrame(0);
      if ('IntersectionObserver' in window) { var fio = new IntersectionObserver(function (es) { if (es[0].isIntersecting) { filmLoadAll(); fio.disconnect(); } }, { rootMargin: '250% 0px' }); fio.observe(film); }
      else filmLoadAll();
    }
    addScene(film, fStage, filmDraw, filmLayout);

    /* System: fünf Programme werden eines */
    var system = $q('.system'), tablet = $q('.tablet', system);
    var wins = $a('.win:not(.one)', system), one = $q('.win.one', system);
    var SCATTER_D = [[-.22, -.15, -9, 1.42], [0, -.2, 6, 1.38], [.2, -.13, 11, 1.36], [-.2, .2, 7, 1.4], [.12, .25, -8, 1.42]];
    var SCATTER_M = [[-.1, -.1, -9, 1.28], [.02, -.15, 6, 1.26], [.09, -.09, 11, 1.26], [-.05, .2, 7, 1.3], [.05, .28, -8, 1.32]];
    var TW = 0;
    function sysDraw(q) {
      var sc = mobile ? SCATTER_M : SCATTER_D;
      wins.forEach(function (w, i) {
        var t = clamp((q - .08 - i * .07) / .42), e = easeIO(t), k = 1 - e, s = sc[i];
        w.style.transform = 'translate3d(' + (s[0] * TW * k) + 'px,' + (s[1] * TW * k) + 'px,0) rotate(' + (s[2] * k) + 'deg) scale(' + (1 + (s[3] - 1) * k) + ')';
        w.style.setProperty('--t', e.toFixed(3));
        w.style.zIndex = e < 1 ? 5 + i : 1;
      });
      var t6 = easeIO(clamp((q - .66) / .16));
      one.style.transform = 'scale(' + (.7 + .3 * t6) + ')'; one.style.setProperty('--t', t6.toFixed(3));
    }
    addScene(system, $q('.sys-stage', system), sysDraw, function () { TW = tablet.clientWidth; });

    /* Leistungen: Die sechs Stapel liegen um ein Tablet; mit jeder Leistung wandert ein Stapel in den Bildschirm
       und wird dort zur Kachel, bis der Tisch frei ist. Lage je Gruppe: [Mitte x, Mitte y (Anteil der Bühne), Breite (Anteil D), Drehung] */
    var sStage = $q('.svc-stage'), items = $a('.svc-item'), dev = $q('.svc-dev', sStage), scr = $q('.svc-scr', sStage);
    var tiles = $a('.svc-tile', sStage), sLeft = $q('.svc-bar span', sStage);
    var POS_D = [[.2, .2, .3, -9], [.79, .19, .36, 7], [.12, .58, .2, 6], [.88, .57, .26, -7], [.36, .83, .32, 4], [.73, .84, .32, -5]];
    var POS_M = [[.14, .1, .27, -9], [.84, .1, .31, 7], [.07, .52, .18, 6], [.93, .52, .2, -7], [.24, .92, .28, 4], [.82, .92, .27, -5]];
    var grps = [1, 2, 3, 4, 5, 6].map(function (g, i) { var o = mkGrp(g); o.i = i; sStage.appendChild(o.el); return o; });
    var sW = 0, sH = 0, svcF = -9, sLast = '', iOff = [];
    layouts.push(function () {
      sW = sStage.clientWidth; sH = sStage.clientHeight; svcF = -9;
      var D = Math.min(sW, sH * 1.2), dw = D * (mobile ? .64 : .58), pos = mobile ? POS_M : POS_D;
      dev.style.width = dw + 'px'; scr.style.fontSize = (dw * .834 / (mobile ? 16 : 22)) + 'px';
      var sr = sStage.getBoundingClientRect();
      /* Abstand vom Rand des Listenpunkts bis zum Beginn seines Textes (Überschrift) */
      iOff = items.map(function (it) { var k = it.firstElementChild; return k ? k.getBoundingClientRect().top - it.getBoundingClientRect().top : 0; });
      grps.forEach(function (g, i) {
        var q = pos[i], w = D * q[2]; g.w = w; g.h = w * g.G[1] / g.G[0]; g.r = q[3];
        g.el.style.width = w + 'px'; g.el.style.height = g.h + 'px';
        /* Kein Stapel wird am Bühnenrand abgeschnitten (Rückmeldung 20.12.): Die Mitte rückt so weit ein,
           dass die gedrehte Fläche samt Schattenrand ganz in der Bühne liegt. */
        var a = Math.abs(g.r) * Math.PI / 180, bw = (w * Math.cos(a) + g.h * Math.sin(a)) / 2, bh = (w * Math.sin(a) + g.h * Math.cos(a)) / 2;
        var pad = Math.max(6, w * .06);
        var cx = clamp(q[0] * sW, bw + pad, sW - bw - pad), cy = clamp(q[1] * sH, bh + pad, sH - bh - pad);
        g.x0 = cx - w / 2; g.y0 = cy - g.h / 2;
        var tr = tiles[i].getBoundingClientRect();
        g.x1 = tr.left - sr.left + tr.width / 2 - w / 2; g.y1 = tr.top - sr.top + tr.height / 2 - g.h / 2; g.k1 = tr.width * .6 / w;
      });
    });
    updaters.push(function () {
      var sr = sStage.getBoundingClientRect();
      var refY = mobile ? sr.bottom + (vh - sr.bottom) * .45 : (navH + vh) / 2;
      /* Handy: Der Text der aktiven Leistung beginnt immer unterhalb des Verlaufs unter der Bühne (10 % der Fensterhöhe),
         auch auf kleinen Bildschirmen, auf denen der Textblock höher ist als der Platz darunter. */
      var gap = refY - sr.bottom - vh * .1;
      var c = items.map(function (it, i) { var r = it.getBoundingClientRect(), m = r.top + r.height / 2; return mobile ? Math.min(m, r.top + (iOff[i] || 0) + gap) : m; });
      var f = 0, n = c.length;
      /* vor der ersten Leistung läuft f bis −1.5 zurück: dann liegt das ganze Chaos auf dem Tisch, der Bildschirm ist aus */
      if (refY >= c[n - 1]) f = n - 1; else if (refY <= c[0]) f = Math.max(-1.5, (refY - c[0]) / (c[1] - c[0]));
      else { for (var i = 0; i < n - 1; i++) { if (refY < c[i + 1]) { f = i + (refY - c[i]) / (c[i + 1] - c[i]); break; } } }
      var b = Math.floor(f), ff = b + smooth(clamp((f - b - .3) / .4));
      if (reduce) ff = n;                                   /* ohne Bewegung: gleich der aufgeräumte Endzustand */
      svcF = svcF < -5 ? ff : svcF + (ff - svcF) * .2;
      var busy = Math.abs(ff - svcF) > .002; if (!busy) svcF = ff;
      var seen = sr.bottom > navH + 40 && sr.top < vh - 40, left = 0;
      scr.style.setProperty('--off', (1 - clamp((svcF + .95) / .3)).toFixed(3));
      grps.forEach(function (g, i) {
        var t = clamp((svcF - i + .7) / .6), e = easeIO(t), k = lerp(1, g.k1, e);
        /* der nächste Stapel bewegt sich kurz (Loop), bevor er in den Bildschirm wandert */
        var next = t === 0 && svcF > i - 1.6;
        if (seen && next) vidSet(g, true); else vidSet(g, false);
        g.el.style.transform = 'translate3d(' + lerp(g.x0, g.x1, e) + 'px,' + lerp(g.y0, g.y1, e) + 'px,0) rotate(' + (g.r * (1 - e)) + 'deg) scale(' + k + ')';
        g.el.style.opacity = (1 - clamp((t - .7) / .3)).toFixed(3);
        g.el.style.visibility = t >= 1 ? 'hidden' : '';
        g.el.style.zIndex = t > 0 ? 9 : 2;
        var kt = clamp((t - .6) / .4);
        tiles[i].style.setProperty('--k', kt.toFixed(3));
        tiles[i].classList.toggle('on', kt > .9 && Math.abs(svcF - i) < .5);
        if (t < .7) left++;
      });
      var lbl = left ? fmt(data(sLeft, 'left'), left) : data(sLeft, 'done');
      if (lbl !== sLast) { txt(sLeft, lbl); sLast = lbl; }
      items.forEach(function (it, i) { it.style.setProperty('--o', (1 - .62 * clamp(Math.abs(i - svcF) * 1.6)).toFixed(3)); });
      return busy;
    });

    /* Umgesetzte Projekte als Register: Zeigen (Maus, nach 90 ms), Fokus oder Klick wählt ein Projekt.
       Unter 1100 px klappt das Blatt unter dem Titel auf (Tippen/Klick), der Titel bleibt an seiner Stelle.
       Pfeiltasten wechseln; Aufklapp-Muster (aria-expanded), alle Register per Tab erreichbar. Ohne Skript: alles untereinander. */
    (function () {
      var pj = $q('.pj'); if (!pj) return;
      var tabs = $a('.pj-tab', pj), panels = $a('.pj-panel', pj), now = -1, timer = 0;
      var side = window.matchMedia('(min-width:1100px)');
      pj.style.setProperty('--n', tabs.length); pj.classList.add('live');
      function pick(i) {
        if (i === now) return; now = i;
        tabs.forEach(function (t, k) { var on = k === i; t.setAttribute('aria-expanded', on ? 'true' : 'false'); t.classList.toggle('on', on); panels[k].classList.toggle('on', on); });
      }
      tabs.forEach(function (t, i) {
        t.addEventListener('click', function () {
          var y = t.getBoundingClientRect().top; pick(i);
          if (!side.matches) window.scrollBy(0, t.getBoundingClientRect().top - y);
        });
        t.addEventListener('focus', function () { if (side.matches) pick(i); });
        t.addEventListener('pointerenter', function (e) { if (e.pointerType !== 'mouse' || !side.matches) return; clearTimeout(timer); timer = setTimeout(function () { pick(i); }, 90); });
        t.addEventListener('pointerleave', function () { clearTimeout(timer); });
        t.addEventListener('keydown', function (e) {
          var d = e.key === 'ArrowDown' || e.key === 'ArrowRight' ? 1 : e.key === 'ArrowUp' || e.key === 'ArrowLeft' ? -1 : 0;
          if (d) { e.preventDefault(); var n = (i + d + tabs.length) % tabs.length; pick(n); tabs[n].focus(); }
        });
      });
      pick(0);
    })();

    /* Monekey-Mails und Schritte: an die Scrollposition gekoppelt */
    var mkVis = $q('.mk-vis'), mails = $a('.mail');
    var stepsList = $q('.steps-list'), stepLis = stepsList ? $a('li', stepsList) : [];
    updaters.push(function () {
      if (mkVis) {
        /* Startet erst, wenn der Abschnitt gut sichtbar ist (Oberkante bei 60 % der Fensterhöhe),
           fertig, wenn er oben angekommen ist (Prototyp: 92 % → zu früh, Rückmeldung 16.12.) */
        var r = mkVis.getBoundingClientRect(), t = reduce ? 1 : clamp((vh * .6 - r.top) / (vh * .5));
        mails.forEach(function (m, i) { m.style.setProperty('--t', easeIO(clamp((t - .12 - i * .045) / .45)).toFixed(3)); });
      }
      if (stepsList) {
        var r2 = stepsList.getBoundingClientRect();
        /* Auslöselinie bei 42 % der Fensterhöhe (Prototyp: 60 % → zu früh, Rückmeldung 16.12.) */
        var sp = clamp((vh * .42 - r2.top) / r2.height); stepsList.style.setProperty('--sp', sp.toFixed(4));
        var runY = r2.top + 6 + (r2.height - 32) * sp + 10;
        stepLis.forEach(function (li) { li.classList.toggle('on', li.getBoundingClientRect().top <= runY + 4); });
      }
      return false;
    });
  };

  /* ---------- Odoo: sechs Werkzeuge werden ein Sackmesser ---------- */
  PAGES.odoo = function () {
    var hero = $q('.od-hero'), vis = $q('.od-vis', hero), tallyEl = $q('.sp-stage .tally span', hero), cap = $q('.od-cap', vis);
    var tags = data(vis, 'tags').split('|');
    var tFull = data(vis, 'tally-full'), tLeft = data(vis, 'tally-left', '{n}'), tDone = data(vis, 'tally-done');
    /* Bild, Breite, Höhe, Etikett-Index, Drehung */
    var T = [['t2', 424, 553, 0, -12], ['t4', 441, 498, 1, 9], ['t1', 422, 484, 2, -7], ['t3', 394, 449, 3, 11], ['t5', 459, 564, 4, -5], ['t6', 459, 551, 5, 7]];
    var SD = [[.22, .15], [.58, .13], [.23, .48], [.77, .5], [.28, .81], [.73, .83]], SM = [[.17, .27], [.5, .24], [.83, .28], [.18, .74], [.5, .77], [.83, .73]];
    var knife = sImg('knife', 1193, 1007, 'knife'); vis.appendChild(knife);
    var tools = T.map(function (t, i) {
      var im = sImg(t[0], t[1], t[2], 'tool'); vis.appendChild(im);
      var tag = document.createElement('span'); tag.className = 'tag'; tag.textContent = tags[t[3]] || ''; vis.appendChild(tag);
      return { im: im, tag: tag, r: t[4], i: i };
    });
    var W = 0, H = 0, kw = 0, kh = 0, kx = 0, ky = 0, capY = 0;
    function layout() {
      W = vis.clientWidth; H = vis.clientHeight;
      kw = mobile ? Math.min(W * .7, H * .58 * 1193 / 1007) : Math.min(W * .86, H * .5 * 1193 / 1007); kh = kw * 1007 / 1193; kx = W / 2; ky = mobile ? H * .34 : H * .4;
      knife.style.width = kw + 'px'; knife.style.height = kh + 'px';
      var f = (mobile ? Math.min(H * .44, W * .38) : Math.min(W * .5, H * .32)) / 564, sp = mobile ? W * .31 : Math.min(W * .3, 170);
      tools.forEach(function (t) {
        var s = (mobile ? SM : SD)[t.i]; t.w = T[t.i][1] * f; t.h = T[t.i][2] * f; t.im.style.width = t.w + 'px'; t.im.style.height = t.h + 'px'; t.sx = W * s[0]; t.sy = H * s[1];
        t.tx = kx + (t.i % 3 - 1) * sp; t.ty = ky + kh * .5 + (mobile ? 2 : 20) + Math.floor(t.i / 3) * (mobile ? 31 : 40);
      });
      capY = ky + kh * .5 + 112;
    }
    function draw(p) {
      var left = 0;
      tools.forEach(function (t) {
        var s = clamp((p - (.06 + t.i * .1)) / .24), e = easeIO(s);
        if (s < .6) left++;
        t.im.style.transform = 'translate3d(' + (lerp(t.sx, kx, e) - t.w / 2) + 'px,' + (lerp(t.sy, ky, e) - t.h / 2) + 'px,0) rotate(' + (t.r + e * (t.i % 2 ? 80 : -80)) + 'deg) scale(' + lerp(1, .3, e) + ')';
        t.im.style.opacity = (1 - clamp((s - .55) / .4)).toFixed(3);
        var te = easeIO(clamp((p - (.16 + t.i * .1)) / .3));
        t.tag.style.transform = 'translate3d(' + lerp(t.sx, t.tx, te) + 'px,' + lerp(t.sy + t.h * .34, t.ty, te) + 'px,0) translate(-50%,-50%)';
      });
      var q = clamp((p - .12) / .66), ke = easeIO(q);
      knife.style.opacity = clamp(q * 1.5).toFixed(3);
      knife.style.transform = 'translate3d(' + (kx - kw / 2) + 'px,' + (ky - kh / 2) + 'px,0) rotate(' + (-34 * (1 - ke)) + 'deg) scale(' + lerp(.55, 1, ke) + ')';
      cap.style.opacity = clamp((p - .86) / .1).toFixed(3); cap.style.transform = 'translate3d(' + kx + 'px,' + capY + 'px,0) translate(-50%,0)';
      txt(tallyEl, left === 6 ? tFull : left > 0 ? fmt(tLeft, left) : tDone);
    }
    subInit(hero, draw, layout);

    /* Modul-Chips fliegen beim Hereinscrollen an ihren Platz */
    var chips = $q('.chips');
    if (chips) {
      $a('li', chips).forEach(function (li, i) {
        var a = i * 2.399;
        li.style.setProperty('--dx', Math.round(Math.cos(a) * (40 + i * 7)));
        li.style.setProperty('--dy', Math.round(Math.sin(a) * (30 + i * 5) + 70));
        li.style.setProperty('--dr', (i % 2 ? 1 : -1) * (6 + i % 5 * 4));
      });
      updaters.push(function () { chips.style.setProperty('--t', reduce ? 1 : easeIO(prog(chips, 1, .52)).toFixed(3)); return false; });
    }
  };

  /* ---------- IT für KMU: fünf Zettel werden ein Ansprechpartner ---------- */
  PAGES.it = function () {
    var notes = $a('.sp-hero .note'), card = $q('.bcard'), say = tally(), ORDER = [0, 1, 3, 4, 2];
    function draw(p) {
      var left = 0;
      ORDER.forEach(function (n, k) { var s = clamp((p - (.07 + k * .15)) / .2); if (s < .5) left++; notes[n].style.setProperty('--t', easeIO(s).toFixed(3)); });
      card.style.setProperty('--k', easeIO(clamp((p - .16) / .66)).toFixed(3));
      say(left, 5);
    }
    subInit($q('.sp-hero'), draw);
    var rows = $a('.it-pic').map(function (h) { return flowGrp(+h.getAttribute('data-g'), h); });
    updaters.push(function () { picVid(rows); return false; });
  };

  /* ---------- Monekey: aus «RE: AW: WG: AW: RE: Unterlagen» wird «Unterlagen.» ---------- */
  PAGES.mk = function () {
    var vis = $q('.mk-hvis'), say = tally(), subj = $q('.subj', vis), pres = $a('.pre', vis);
    /* [Bild, Breite, Höhe, x, y, Drehung, Abgang x, Abgang y] */
    var M = [['m1', 486, 437, .2, .15, -8, -1, -.7], ['m3', 494, 399, .73, .13, 6, .9, -.8], ['m4', 431, 511, .87, .52, 5, 1.1, .1], ['m2', 463, 386, .3, .86, -4, -.8, .9], ['m5', 456, 527, .11, .6, 7, -1.1, .2], ['m6', 457, 302, .68, .9, -6, .6, 1], ['m8', 437, 517, .52, .28, 3, .2, -1.2], ['m7', 205, 235, .53, .72, 14, .3, 1.1]];
    var objs = M.map(function (m, i) { var im = sImg(m[0], m[1], m[2]); im.style.zIndex = 2 + i; vis.insertBefore(im, subj); return { im: im, m: m, i: i }; });
    var W = 0, H = 0;
    function layout() {
      W = vis.clientWidth; H = vis.clientHeight; var f = (mobile ? Math.min(W * .44, H * .4) : Math.min(W * .54, H * .35)) / 527;
      objs.forEach(function (o) { o.w = o.m[1] * f; o.h = o.m[2] * f; o.im.style.width = o.w + 'px'; o.im.style.height = o.h + 'px'; });
    }
    function draw(p) {
      objs.forEach(function (o) {
        var e = easeIO(clamp((p - (.03 + o.i * .07)) / .24)), m = o.m;
        o.im.style.transform = 'translate3d(' + (W * m[3] - o.w / 2 + m[6] * W * 1.15 * e) + 'px,' + (H * m[4] - o.h / 2 + m[7] * H * 1.15 * e) + 'px,0) rotate(' + (m[5] + e * m[5] * 3) + 'deg)';
      });
      var gone = 0;
      pres.forEach(function (el, i) { var c = easeIO(clamp((p - (.12 + i * .13)) / .11)); if (c > .5) gone++; el.style.setProperty('--c', c.toFixed(3)); });
      subj.style.setProperty('--e', easeIO(clamp((p - .2) / .58)).toFixed(3));
      subj.style.setProperty('--k', easeIO(clamp((p - .8) / .14)).toFixed(3));
      say(5 - gone, 5);
    }
    subInit($q('.sp-hero'), draw, layout);
    var vs = $q('.vs'), olds = vs ? $a('.old li', vs) : [], news = vs ? $a('.new li', vs) : [];
    if (vs) updaters.push(function () {
      var t = reduce ? 1 : prog(vs, .88, .18);
      olds.forEach(function (li, i) { var o = easeIO(clamp((t - i * .17) / .36)).toFixed(3); li.style.setProperty('--o', o); if (news[i]) news[i].style.setProperty('--o', o); });
      return false;
    });
  };

  /* ---------- Daten & Analyse: 150 Zeilen Rechenstreifen werden ein Blick ---------- */
  PAGES.daten = function () {
    var vis = $q('.da-vis'), tape = $q('.tape', vis), dash = $q('.dash', vis), tEl = $q('.sp-stage .tally'), tSpan = $q('span', tEl);
    var calc = sImg('1a', 893, 715, 'calc'); vis.appendChild(calc);
    var LABELS = data(tape, 'labels').split('|'), seed = 7, NL = 150, html = '';
    function rnd() { seed = (seed * 16807) % 2147483647; return seed / 2147483647; }
    function esc(s) { return String(s).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); }
    for (var i = 0; i < NL; i++) {
      var a = 40 + rnd() * rnd() * 9000, neg = rnd() < .3;
      html += '<div' + (i % 17 === 6 ? ' class="hl"' : '') + '><span>' + ('00' + (i + 1)).slice(-3) + ' ' + esc(LABELS[Math.floor(rnd() * LABELS.length)]) + '</span><b>' + (neg ? '– ' : '+ ') + chf(a) + '.' + ('0' + Math.floor(rnd() * 20) * 5).slice(-2) + '</b></div>';
    }
    tape.innerHTML = html + '<div class="sum"><span>' + esc(data(tape, 'total')) + '</span><b>?</b></div>';
    var nums = $a('[data-n]', dash).map(function (el) { return { el: el, n: +el.getAttribute('data-n'), pre: data(el, 'pre'), suf: data(el, 'suf') }; });
    var W = 0, H = 0, TH = 0, cw = 0;
    function layout() { W = vis.clientWidth; H = vis.clientHeight; TH = tape.offsetHeight; cw = mobile ? Math.min(W * .42, H * .52) : Math.min(W * .5, 300); calc.style.width = cw + 'px'; calc.style.height = (cw * 715 / 893) + 'px'; }
    function draw(p) {
      var e = clamp((p - .04) / .62), k = easeIO(clamp((p - .7) / .2));
      tape.style.transform = 'translate3d(0,' + (H * .3 - (TH - H * .45) * e - k * H * .5) + 'px,0)';
      calc.style.transform = 'translate3d(' + (W * .05 - k * cw * .7) + 'px,' + (H * .03 - k * H * .25) + 'px,0) rotate(' + (-6 - k * 10) + 'deg)'; calc.style.opacity = (1 - k).toFixed(3);
      vis.style.setProperty('--k', k.toFixed(3));
      nums.forEach(function (o) { txt(o.el, o.pre + chf(o.n * k) + o.suf); });
      txt(tSpan, k > .5 ? data(tEl, 'done') : e >= 1 ? data(tEl, 'end') : fmt(data(tEl, 'line'), 1 + Math.round(e * (NL - 1)), NL));
    }
    subInit($q('.sp-hero'), draw, layout);
    var host = $q('.da-pic'), pic = host ? flowGrp(4, host) : null;
    if (pic) updaters.push(function () { picVid([pic]); return false; });
  };

  /* ---------- Digitalisierung: sechs Stapel ziehen ins neue System um, nichts geht verloren ---------- */
  PAGES.dig = function () {
    var vis = $q('.dig-vis'), tab = $q('.tab', vis), mig = $q('.mig', vis), say = tally();
    var rows = $a('.mig li', vis).map(function (li) { return { li: li, n: +li.getAttribute('data-n'), out: $q('span', li) }; });
    var fly = Fly(vis, [['m4', 431, 511, .12, .17, -9], ['2b', 566, 655, .88, .86, 8], ['m8', 437, 517, .72, .1, 7], ['m3', 494, 399, .14, .87, -6], ['m5', 456, 527, .06, .52, 5], ['m1', 486, 437, .42, .06, -12]], 6), tx = 0, ty = 0;
    function layout() {
      fly.layout(function (W, H) { return (mobile ? Math.min(W * .3, H * .32) : Math.min(W * .38, H * .26)) / 527; });
      var a = vis.getBoundingClientRect(), b = tab.getBoundingClientRect(); tx = b.left - a.left + b.width / 2; ty = b.top - a.top + b.height / 2;
    }
    function draw(p) {
      var left = fly.draw(p, .06, .12, .2, [tx, ty]), q = clamp((p - .14) / .74);
      rows.forEach(function (r, i) { var f = easeIO(clamp((q - i * .14) / .5)); r.li.style.setProperty('--f', f.toFixed(3)); txt(r.out, chf(r.n * f) + ' / ' + chf(r.n)); });
      mig.style.setProperty('--k', easeIO(clamp((p - .86) / .1)).toFixed(3));
      say(left, 6);
    }
    child(2, draw, layout);
  };

  /* ---------- Softwareentwicklung: aus drei Wünschen auf Zetteln wird Stück für Stück ein Werkzeug ---------- */
  PAGES.sw = function () {
    var notes = $a('.sp-hero .note'), blks = $a('.sp-hero .blk'), say = tally(), st = $q('.app-top span');
    function draw(p) {
      var left = 0;
      notes.forEach(function (n, i) {
        var s = clamp((p - (.08 + i * .24)) / .2), b = easeIO(clamp((p - (.2 + i * .24)) / .16)); if (b < .75) left++;
        n.style.setProperty('--t', easeIO(s).toFixed(3)); if (blks[i]) blks[i].style.setProperty('--b', b.toFixed(3));
      });
      if (st) txt(st, left ? data(st, 'draft') : data(st, 'live'));
      say(left, 3);
    }
    child(3, draw);
  };

  /* ---------- IT-Projektleitung: sechs lose Aufgaben ordnen sich zu einem Plan bis zum Go-live ---------- */
  PAGES.pl = function () {
    var bars = $a('.sp-hero .bar'), plan = $q('.plan'), say = tally();
    function draw(p) {
      var left = 0;
      bars.forEach(function (b, i) { var s = clamp((p - (.08 + i * .11)) / .24); if (s < .7) left++; b.style.setProperty('--t', easeIO(s).toFixed(3)); });
      plan.style.setProperty('--k', easeIO(clamp((p - .12) / .5)).toFixed(3));
      say(left, 6);
    }
    child(5, draw);
  };

  /* ---------- IT-Support: fünf Meldungen werden abgearbeitet, bis alles läuft ---------- */
  PAGES.sup = function () {
    var toasts = $a('.sp-hero .toast'), box = $q('.sup-vis'), say = tally();
    function draw(p) {
      var left = 0;
      toasts.forEach(function (t, i) { var s = clamp((p - (.08 + i * .14)) / .16); if (s < .5) left++; t.style.setProperty('--t', easeIO(s).toFixed(3)); });
      box.style.setProperty('--k', easeIO(clamp((p - .72) / .16)).toFixed(3));
      say(left, 5);
    }
    child(6, draw);
  };

  /* ---------- Über Datalization: ein Jahr im Abreisskalender ---------- */
  PAGES.ueber = function () {
    var hero = $q('.sp-hero'), sheets = $a('.sheet-m', hero), grow = $q('.sprout', hero), tallyEl = $q('.sp-stage .tally span', hero);
    var duo = $q('.duo'), slog = $q('.ab-slogan'), notes = $a('.vnote'), last = sheets.length - 1;
    function draw(p) {
      var top = 0;
      sheets.forEach(function (s, i) { if (i === last) return; var t = clamp((p - (.1 + i * .16)) / .14); if (t > .5) top = i + 1; s.style.setProperty('--t', easeIO(t).toFixed(3)); });
      if (grow) grow.style.setProperty('--g', lerp(.78, 1.14, easeIO(clamp((p - .06) / .84))).toFixed(3));
      txt(tallyEl, data(sheets[top], 'tally'));
    }
    subInit(hero, draw);
    /* Kleine Bewegungen im Inhalt: zwei Ausbildungen rücken zusammen, der Slogan kommt an, die Zettel kleben fest.
       Standardwert der Variablen ist 1 → bei reduzierter Bewegung (oder ohne Skript) ist alles sichtbar. */
    updaters.push(function () {
      if (reduce) return false;
      if (duo) duo.style.setProperty('--d', easeIO(prog(duo, .94, .52)).toFixed(3));
      if (slog) slog.style.setProperty('--k', easeIO(prog(slog, .96, .5)).toFixed(3));
      notes.forEach(function (n, i) { n.style.setProperty('--t', easeIO(clamp(prog(n.parentNode, .98, .6) * 1.3 - i * .14)).toFixed(3)); });
      return false;
    });
  };

  /* =====================================================================
     Scroll-Motor
     ===================================================================== */
  var raf = 0;
  function measure() {
    vw = window.innerWidth; vh = window.innerHeight; mobile = vw <= 760;
    navH = nav ? nav.offsetHeight : 0;
    scenes.forEach(function (s) { s.layout(); s.cur = -1; });
    layouts.forEach(function (l) { l(); });
  }
  function frame() {
    raf = 0; var busy = false;
    var pd = pointer && Math.abs(pointer.tx - pointer.cx) + Math.abs(pointer.ty - pointer.cy) > .002;
    if (pd) { pointer.cx += (pointer.tx - pointer.cx) * .09; pointer.cy += (pointer.ty - pointer.cy) * .09; busy = true; }
    scenes.forEach(function (s) {
      var r = s.el.getBoundingClientRect(), total = r.height - s.stage.offsetHeight;
      s.target = reduce ? 1 : (total > 0 ? clamp((navH - r.top) / total) : 0);
      if (s.cur < 0) { s.cur = s.target; s.draw(s.cur); }
      else {
        var d = s.target - s.cur;
        if (Math.abs(d) > .0005) { s.cur += d * .18; s.draw(s.cur); busy = true; }
        else if (d !== 0) { s.cur = s.target; s.draw(s.cur); }
        else if (pd && pointer.scene === s) { s.draw(s.cur); }
      }
    });
    updaters.forEach(function (u) { if (u()) busy = true; });
    cupsUpdate();
    if (busy) raf = requestAnimationFrame(frame);
  }
  function kick() { if (!raf) raf = requestAnimationFrame(frame); }

  /* ---------- Menü (Handy) ---------- */
  var menuBtn = nav && $q('.menu-btn', nav);
  var menuEl = nav && $q('#menu', nav), menuY = 0;
  /* Höhe = wirklich sichtbare Fläche unter der Leiste (innerHeight folgt den Browser-Leisten, CSS-Einheiten nicht überall) */
  function menuSize() {
    if (!menuEl || !nav.classList.contains('open')) return;
    var vv = window.visualViewport, h = (vv ? vv.height : window.innerHeight) - nav.getBoundingClientRect().bottom;
    menuEl.style.height = Math.max(160, Math.round(h)) + 'px';
  }
  function setMenu(o) {
    if (!nav) return;
    nav.classList.toggle('open', o); document.documentElement.classList.toggle('menu-open', o);
    if (menuBtn) menuBtn.setAttribute('aria-expanded', o ? 'true' : 'false');
    if (menuEl) { if (o) { menuEl.scrollTop = 0; menuSize(); } else menuEl.style.height = ''; }
  }
  function closeMenu() { setMenu(false); }
  if (menuBtn) {
    menuBtn.addEventListener('click', function () { setMenu(!nav.classList.contains('open')); });
    window.addEventListener('resize', function () { if (window.innerWidth > 760) closeMenu(); else menuSize(); });
    if (window.visualViewport) window.visualViewport.addEventListener('resize', menuSize);
    /* Solange das Menü offen ist, scrollt nur das Menü: Wischen daneben und am Listenende bewegt die Seite nicht. */
    document.addEventListener('touchstart', function (e) { menuY = e.touches[0].clientY; }, { passive: true });
    document.addEventListener('touchmove', function (e) {
      if (!nav.classList.contains('open') || e.touches.length > 1) return;
      if (!menuEl.contains(e.target)) { if (!menuBtn.contains(e.target)) e.preventDefault(); return; }
      var dy = e.touches[0].clientY - menuY, top = menuEl.scrollTop <= 0, end = menuEl.scrollTop + menuEl.clientHeight >= menuEl.scrollHeight - 1;
      if ((top && dy > 0) || (end && dy < 0)) e.preventDefault();
    }, { passive: false });
  }
  document.addEventListener('keydown', function (e) { if (e.key === 'Escape') closeMenu(); });

  /* ---------- Scroll-Reveal der v2-Bausteine (Seiten ohne eigenen Entwurf): einmal pro Element ---------- */
  var reveals = $a('.reveal');
  if (reveals.length) {
    if (!reduce && 'IntersectionObserver' in window) {
      var rio = new IntersectionObserver(function (entries) {
        entries.forEach(function (e) { if (e.isIntersecting) { e.target.classList.add('in'); rio.unobserve(e.target); } });
      }, { rootMargin: '0px 0px -10% 0px', threshold: 0.12 });
      reveals.forEach(function (el) { rio.observe(el); });
    } else {
      reveals.forEach(function (el) { el.classList.add('in'); });
    }
  }

  /* ---------- Start ---------- */
  var page = document.body.getAttribute('data-page');
  if (page && PAGES[page]) {
    try { PAGES[page](); } catch (e) { if (window.console) console.error('v3: Szene', page, e); }
  }
  cupImgs = $a('.cup img');
  measure(); frame();
  window.addEventListener('scroll', kick, { passive: true });
  window.addEventListener('resize', function () { measure(); kick(); });
  window.addEventListener('load', function () { measure(); kick(); });
})();
