/* =====================================================================
   Datalization v3 – Scroll-Szenen
   Aus dem Prototyp (Design/Scroll-Relaunch/prototype/index.html) abgeleitet:
   Hash-Router, Ansichten und Scrollposition-Merken entfallen; jede Seite ruft über
   <body data-page="…"> genau ihre Funktion in PAGES auf.
   Szene = hoher Abschnitt mit klebender Bühne; Fortschritt p = 0…1 wird über
   requestAnimationFrame geglättet und an draw(p) gegeben.
   Bild-/Videoadressen kommen aus <script id="v3-assets"> (Template-Tag v3_assets),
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
  function $q(s, r) { return (r || document).querySelector(s); }
  function $a(s, r) { return [].slice.call((r || document).querySelectorAll(s)); }
  function txt(el, s) { if (el && el.textContent !== s) el.textContent = s; }

  var ASSETS = {};
  try { ASSETS = JSON.parse(document.getElementById('v3-assets').textContent) || {}; } catch (e) { ASSETS = {}; }
  function asset(key) {
    if (ASSETS[key]) return ASSETS[key];
    if (window.console) console.warn('v3: Adresse fehlt für', key);
    return '';
  }
  function sImg(name, w, h, cls) {
    var el = new Image(); el.alt = ''; el.decoding = 'async'; el.draggable = false;
    el.width = w; el.height = h; if (cls) el.className = cls;
    el.src = asset('scene/' + name + '.webp');
    return el;
  }

  var vw = 0, vh = 0, navH = 64, mobile = false;
  var scenes = [], updaters = [], cupImgs = [];

  /* Fortschritt eines Elements im Fenster: 0, wenn die Oberkante bei a·vh liegt, 1 bei b·vh */
  function prog(el, a, b) { var r = el.getBoundingClientRect(); return clamp((vh * a - r.top) / (vh * (a - b))); }

  /* Unterseiten-Szene registrieren */
  function subInit(hero, draw, layout) {
    var more = $q('.sp-more', hero), intro = hero.nextElementSibling;
    /* auf dem Handy steht der Einleitungstext unter der Szene */
    if (more && intro && intro.classList.contains('sp-intro') && !intro.children.length) intro.appendChild(more.cloneNode(true));
    if (reduce) hero.classList.add('static');
    scenes.push({ el: hero, stage: $q('.sp-stage', hero), draw: draw, layout: layout, cur: -1, target: 0 });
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

  /* ---------- Odoo: sechs Werkzeuge werden ein Sackmesser ---------- */
  PAGES.odoo = function () {
    var hero = $q('.od-hero'), vis = $q('.od-vis', hero), tallyEl = $q('.sp-stage .tally span', hero), cap = $q('.od-cap', vis);
    var tags = (vis.getAttribute('data-tags') || '').split('|');
    var tFull = vis.getAttribute('data-tally-full') || '', tLeft = vis.getAttribute('data-tally-left') || '{n}', tDone = vis.getAttribute('data-tally-done') || '';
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
      txt(tallyEl, left === 6 ? tFull : left > 0 ? tLeft.replace('{n}', left) : tDone);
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

  /* =====================================================================
     Scroll-Motor
     ===================================================================== */
  var raf = 0;
  function measure() {
    vw = window.innerWidth; vh = window.innerHeight; mobile = vw <= 760;
    navH = nav ? nav.offsetHeight : 0;
    scenes.forEach(function (s) { s.layout(); s.cur = -1; });
  }
  function frame() {
    raf = 0; var busy = false;
    scenes.forEach(function (s) {
      var r = s.el.getBoundingClientRect(), total = r.height - s.stage.offsetHeight;
      s.target = reduce ? 1 : (total > 0 ? clamp((navH - r.top) / total) : 0);
      if (s.cur < 0) { s.cur = s.target; s.draw(s.cur); }
      else {
        var d = s.target - s.cur;
        if (Math.abs(d) > .0005) { s.cur += d * .18; s.draw(s.cur); busy = true; }
        else if (d !== 0) { s.cur = s.target; s.draw(s.cur); }
      }
    });
    updaters.forEach(function (u) { if (u()) busy = true; });
    cupsUpdate();
    if (busy) raf = requestAnimationFrame(frame);
  }
  function kick() { if (!raf) raf = requestAnimationFrame(frame); }

  /* ---------- Menü (Handy) ---------- */
  var menuBtn = nav && $q('.menu-btn', nav);
  function closeMenu() { if (!nav) return; nav.classList.remove('open'); if (menuBtn) menuBtn.setAttribute('aria-expanded', 'false'); }
  if (menuBtn) {
    menuBtn.addEventListener('click', function () {
      var o = !nav.classList.contains('open');
      nav.classList.toggle('open', o); menuBtn.setAttribute('aria-expanded', o ? 'true' : 'false');
    });
  }
  document.addEventListener('keydown', function (e) { if (e.key === 'Escape') closeMenu(); });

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
