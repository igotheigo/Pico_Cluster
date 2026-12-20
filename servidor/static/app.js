/* PicoCluster - interface. Segue PICOCLUSTER_CHECKLIST.md e APPLE.md (vidro, molas, reduzir transparencia/movimento). */
(function () {
  'use strict';
  var $ = function (s, e) { return (e || document).querySelector(s); };
  var $$ = function (s, e) { return Array.prototype.slice.call((e || document).querySelectorAll(s)); };
  var esc = function (s) { return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]; }); };
  var S = { user: null, prefs: {}, games: [], colls: [], filt: {}, qs: {}, setup: false, signup: false, mode: 'login', lobby: null, sheetId: null };
  var THEMES = [['branco', 'Branco'], ['preto', 'Preto'], ['picocluster', 'PicoCluster'], ['candy', 'Candy'], ['sun', 'Sun'], ['aurora', 'Aurora'], ['1996', '1996']];
  var ICONS = {
    lobby: '<path d="M4 11l8-7 8 7v9a1 1 0 0 1-1 1h-5v-6h-4v6H5a1 1 0 0 1-1-1z"/>',
    biblioteca: '<rect x="4" y="4" width="7" height="7" rx="1.5"/><rect x="13" y="4" width="7" height="7" rx="1.5"/><rect x="4" y="13" width="7" height="7" rx="1.5"/><rect x="13" y="13" width="7" height="7" rx="1.5"/>',
    busca: '<circle cx="10.5" cy="10.5" r="6"/><path d="M15 15l5 5"/>',
    favoritos: '<path d="M12 3.8l2.5 5.2 5.6.7-4.1 3.9 1 5.6L12 16.5 7 19.2l1-5.6-4.1-3.9 5.6-.7z"/>',
    admin: '<circle cx="12" cy="8" r="3.6"/><path d="M5 20c.8-3.8 3.6-5.6 7-5.6s6.2 1.8 7 5.6"/>',
    ajustes: '<circle cx="12" cy="12" r="3"/><path d="M12 2.8v2.6M12 18.6v2.6M2.8 12h2.6M18.6 12h2.6M5.5 5.5l1.8 1.8M16.7 16.7l1.8 1.8M5.5 18.5l1.8-1.8M16.7 7.3l1.8-1.8"/>'
  };
  var STATUS = [['jogando', 'Jogando'], ['concluido', 'Concluído'], ['quero_jogar', 'Quero jogar']];

  function api(path, o) {
    o = o || {};
    var init = { method: o.method || 'GET', headers: { 'X-PC': '1' }, credentials: 'same-origin' };
    if (o.body !== undefined) { init.headers['Content-Type'] = 'application/json'; init.body = JSON.stringify(o.body); }
    return fetch(path, init).then(function (r) {
      return r.json().catch(function () { return null; }).then(function (j) {
        if (!r.ok) { var e = new Error((j && j.error) || ('Erro ' + r.status)); e.status = r.status; e.data = j; throw e; }
        return j;
      });
    });
  }
  var toastT;
  function toast(m) { var t = $('#toast'); t.textContent = m; t.classList.add('on'); clearTimeout(toastT); toastT = setTimeout(function () { t.classList.remove('on'); }, 3200); }
  function fmtTime(s) { s = Math.round(s || 0); if (s < 60) return s + ' s'; var m = Math.floor(s / 60); if (m < 60) return m + ' min'; return Math.floor(m / 60) + ' h ' + ('0' + (m % 60)).slice(-2) + ' min'; }
  function fmtDate(ts) { return new Date(ts * 1000).toLocaleString('pt-BR', { dateStyle: 'short', timeStyle: 'short' }); }

  /* ---------- tema, preferencias da conta ---------- */
  function applyPrefs() {
    var p = S.prefs || {}, h = document.documentElement;
    h.dataset.theme = p.theme || 'preto';
    h.classList.toggle('rt', !!p.reduce_transparency);
    h.classList.toggle('rm', !!p.reduce_motion);
    var m = document.querySelector('meta[name=theme-color]'); if (m) m.content = { branco: '#eef1f7', preto: '#000000', picocluster: '#03040a', candy: '#ffe6f0', sun: '#120a2a', aurora: '#000000', '1996': '#008080' }[h.dataset.theme] || '#000';
    try { localStorage.setItem('pc.prefs', JSON.stringify(p)); } catch (e) { /* ok */ }
    stars.sync(); scene.sync();
  }
  function savePref(k, v) {
    var b = {}; b[k] = v; S.prefs[k] = v; applyPrefs();
    return api('/api/me/prefs', { method: 'PUT', body: b }).catch(function (e) { toast(e.message); });
  }
  (function early() { try { S.prefs = JSON.parse(localStorage.getItem('pc.prefs') || '{}') || {}; } catch (e) { S.prefs = {}; } })();

  /* ---------- estrelas do tema PicoCluster (pausam no jogo, com movimento reduzido e com a aba oculta) ---------- */
  var stars = (function () {
    /* Tema PicoCluster: estrelas azuis e vermelhas que brilham e descem devagar, e de vez em quando uma luz cruza o ceu.
       Pedido do Igor: poucas estrelas e TODAS se movendo de forma visivel. Quem decide parar e o ajuste "Reduzir movimento"
       do PicoCluster (nao o do sistema, que deixava as estrelas paradas sem ele querer); com ele ligado ficam paradas (APPLE.md, secao 14).
       Pausa durante o jogo e com a aba escondida, para nao gastar GPU. */
    var cv = $('#stars'), cx = cv.getContext('2d'), pts = [], lights = [], raf = 0, w = 0, h = 0, t0 = 0, next = 0;
    var COL = ['41,173,255', '255,0,77', '120,200,255', '255,90,130'];
    function size() { var d = Math.min(window.devicePixelRatio || 1, 2); w = innerWidth; h = innerHeight; cv.width = Math.round(w * d); cv.height = Math.round(h * d); cx.setTransform(d, 0, 0, d, 0, 0); }
    function seed() {
      pts = []; var n = Math.round(Math.max(22, Math.min(55, w * h / 24000)));
      for (var i = 0; i < n; i++) pts.push({ x: Math.random() * w, y: Math.random() * h, r: Math.random() * 1.4 + 1, v: Math.random() * .5 + .45,
        c: COL[i % 4], a: Math.random() * .4 + .55, tw: Math.random() * 6.3, ts: Math.random() * .002 + .0008 });
    }
    function dot(x, y, r, c, a) {
      var g = cx.createRadialGradient(x, y, 0, x, y, r * 4);
      g.addColorStop(0, 'rgba(' + c + ',' + a + ')'); g.addColorStop(.25, 'rgba(' + c + ',' + (a * .55) + ')'); g.addColorStop(1, 'rgba(' + c + ',0)');
      cx.fillStyle = g; cx.beginPath(); cx.arc(x, y, r * 4, 0, 6.3); cx.fill();
      cx.fillStyle = 'rgba(255,255,255,' + (a * .85) + ')'; cx.beginPath(); cx.arc(x, y, r * .45, 0, 6.3); cx.fill();
    }
    function draw(t, moving, k) {   // k = quantos quadros de 60/s se passaram: a velocidade nao cai em aparelho lento
      k = k || 1;
      cx.clearRect(0, 0, w, h);
      pts.forEach(function (s) {
        if (moving) { s.y += s.v * k; s.x += s.v * .35 * k; if (s.y > h + 8) { s.y = -8; s.x = Math.random() * w; } if (s.x > w + 8) s.x = -8; }
        var a = moving ? s.a * (.65 + .35 * Math.sin(s.tw + t * s.ts)) : s.a;
        dot(s.x, s.y, s.r, s.c, a);
      });
      if (!moving) return;
      if (t > next) { // uma "luz passando": risco que cruza na diagonal
        var red = Math.random() < .5;
        lights.push({ x: Math.random() * w * .8, y: -20, vx: 3 + Math.random() * 2, vy: 2 + Math.random() * 1.5, life: 1, c: red ? '255,0,77' : '41,173,255' });
        next = t + 2500 + Math.random() * 4000;
      }
      lights = lights.filter(function (L) {
        L.x += L.vx * k; L.y += L.vy * k; L.life -= .007 * k;
        var g = cx.createLinearGradient(L.x, L.y, L.x - L.vx * 22, L.y - L.vy * 22);
        g.addColorStop(0, 'rgba(' + L.c + ',' + (.9 * L.life) + ')'); g.addColorStop(1, 'rgba(' + L.c + ',0)');
        cx.strokeStyle = g; cx.lineWidth = 2; cx.lineCap = 'round';
        cx.beginPath(); cx.moveTo(L.x, L.y); cx.lineTo(L.x - L.vx * 22, L.y - L.vy * 22); cx.stroke();
        dot(L.x, L.y, 1.2, L.c, L.life);
        return L.life > 0 && L.x < w + 80 && L.y < h + 80;
      });
    }
    var lastT = 0;
    function loop(t) { var k = lastT ? Math.min(4, (t - lastT) / (1000 / 60)) : 1; lastT = t; draw(t - t0, true, k); raf = requestAnimationFrame(loop); }
    function sync() {
      var el = document.documentElement;
      cancelAnimationFrame(raf); raf = 0;
      if (el.dataset.theme !== 'picocluster' || el.classList.contains('playing') || document.visibilityState !== 'visible') return;
      var still = el.classList.contains('rm');
      size(); if (!pts.length) seed();
      if (still) { lights = []; draw(0, false); } else { t0 = performance.now(); lastT = 0; next = 800; raf = requestAnimationFrame(loop); }
    }
    addEventListener('resize', function () { pts = []; sync(); });
    document.addEventListener('visibilitychange', sync);
    return { sync: sync, state: function () { return { animando: !!raf, estrelas: pts.length }; }, pos: function () { return pts.map(function (q) { return [q.x, q.y]; }); } };
  })();
  window.__stars = stars;

  /* ---------- cenas dos temas Candy (coracoes caindo) e Sun (sol se pondo entre nuvens que passam na frente) ----------
     Desenhadas num <canvas> fixo atras do app. Como as estrelas: param no jogo e com a aba escondida; com "Reduzir movimento"
     ficam paradas e visiveis (APPLE.md). Cada coracao/nuvem e desenhado uma vez numa imagem e so copiado a cada quadro (leve). */
  var scene = (function () {
    var cv = $('#scene'), cx = cv.getContext('2d'), w = 0, h = 0, raf = 0, kind = '', items = [], sun = null, last = 0, dpr = 1;
    function size() { dpr = Math.min(window.devicePixelRatio || 1, 2); w = innerWidth; h = innerHeight; cv.width = Math.round(w * dpr); cv.height = Math.round(h * dpr); cx.setTransform(dpr, 0, 0, dpr, 0, 0); }
    function sprite(sw, sh, fn) { var c = document.createElement('canvas'); c.width = Math.ceil(sw * dpr); c.height = Math.ceil(sh * dpr); var g = c.getContext('2d'); g.scale(dpr, dpr); fn(g); return c; }
    /* ---- Candy ---- */
    var HEART = ['#ff4f93', '#ff7fb2', '#ffb3d1', '#f0367f', '#ffd0e3'];
    function heartPath(g, s) { // coracao de lado s, com a ponta para baixo (com margem para a borda branca)
      g.save(); g.translate(s * .06, s * .06); s = s * .88;
      g.beginPath(); g.moveTo(s / 2, s * .92);
      g.bezierCurveTo(s * .08, s * .62, -s * .02, s * .3, s * .2, s * .14);
      g.bezierCurveTo(s * .36, s * .02, s * .5, s * .12, s / 2, s * .26);
      g.bezierCurveTo(s * .5, s * .12, s * .64, s * .02, s * .8, s * .14);
      g.bezierCurveTo(s * 1.02, s * .3, s * .92, s * .62, s / 2, s * .92); g.closePath(); g.restore();
    }
    function heartSprite(col) {
      return sprite(64, 64, function (g) {
        heartPath(g, 64);
        var gr = g.createLinearGradient(0, 0, 64, 64); gr.addColorStop(0, '#fff'); gr.addColorStop(.18, col); gr.addColorStop(1, col);
        g.fillStyle = gr; g.shadowColor = 'rgba(200,30,100,.3)'; g.shadowBlur = 5; g.fill(); g.shadowBlur = 0;
        g.lineWidth = 3; g.strokeStyle = 'rgba(255,255,255,.9)'; g.stroke();                                   // borda branca de bala
        g.fillStyle = 'rgba(255,255,255,.75)'; g.beginPath(); g.ellipse(19, 21, 6, 3.4, -.7, 0, 6.3); g.fill();   // brilho de bala
      });
    }
    function seedCandy() {
      var spr = HEART.map(heartSprite), n = Math.round(Math.max(18, Math.min(36, w * h / 24000)));
      items = [];
      for (var i = 0; i < n; i++) items.push({ img: spr[i % spr.length], x: Math.random() * w, y: Math.random() * h, s: 20 + Math.random() * 26,
        v: .35 + Math.random() * .6, sw: Math.random() * 6.3, sws: .008 + Math.random() * .012, r: (Math.random() - .5) * .6, rv: (Math.random() - .5) * .01, a: .55 + Math.random() * .4 });
    }
    function drawCandy(dt, moving) {
      cx.clearRect(0, 0, w, h);
      items.forEach(function (q) {
        if (moving) { q.y += q.v * dt; q.sw += q.sws * dt; q.r += q.rv * dt; if (q.y > h + 30) { q.y = -30; q.x = Math.random() * w; } }
        var x = q.x + Math.sin(q.sw) * 14;
        cx.save(); cx.globalAlpha = q.a; cx.translate(x, q.y); cx.rotate(q.r + Math.sin(q.sw) * .15); cx.drawImage(q.img, -q.s / 2, -q.s / 2, q.s, q.s); cx.restore();
      });
    }
    /* ---- Sun ---- */
    function cloudSprite(cw, ch) {
      // nuvem fofa: muitos "rolos" redondos de borda macia (gradiente radial), mais altos no meio, base achatada e esfumada
      var pad = 24, W = cw + pad * 2, H = ch + pad * 2;
      var mask = sprite(W, H, function (g) {
        var n = 16 + Math.floor(Math.random() * 10), base = pad + ch * .78;
        for (var i = 0; i < n; i++) {
          var t = Math.random(), bump = Math.sin(t * Math.PI), r = ch * (.16 + .26 * bump) * (.75 + Math.random() * .4);
          var x = pad + cw * (.08 + .84 * t), y = base - r * (.35 + Math.random() * .5) - bump * ch * .12;
          var gr = g.createRadialGradient(x, y, r * .2, x, y, r);
          gr.addColorStop(0, 'rgba(0,0,0,1)'); gr.addColorStop(.72, 'rgba(0,0,0,.95)'); gr.addColorStop(1, 'rgba(0,0,0,0)');
          g.fillStyle = gr; g.beginPath(); g.arc(x, y, r, 0, 6.3); g.fill();
        }
        var bg = g.createRadialGradient(W / 2, base, 4, W / 2, base, cw * .48);      // base achatada
        bg.addColorStop(0, 'rgba(0,0,0,.9)'); bg.addColorStop(.8, 'rgba(0,0,0,.55)'); bg.addColorStop(1, 'rgba(0,0,0,0)');
        g.save(); g.translate(0, base); g.scale(1, .16); g.translate(0, -base); g.fillStyle = bg; g.beginPath(); g.arc(W / 2, base, cw * .48, 0, 6.3); g.fill(); g.restore();
        g.globalCompositeOperation = 'source-in';        // cor: topo lilas na sombra, base iluminada de laranja pelo sol que se poe
        var gr2 = g.createLinearGradient(0, pad, 0, base + 6);
        gr2.addColorStop(0, 'rgb(150,92,150)'); gr2.addColorStop(.45, 'rgb(196,104,140)'); gr2.addColorStop(.8, 'rgb(246,140,118)'); gr2.addColorStop(1, 'rgb(255,190,128)');
        g.fillStyle = gr2; g.fillRect(0, 0, W, H);
      });
      return mask;
    }
    function seedSun() {
      var r = Math.max(42, Math.min(120, Math.min(w, h) * .11));
      sun = { x: w * .62, y: h * .74, r: r };
      sun.glow = sprite(r * 9, r * 9, function (g) {
        var c = r * 4.5, gr = g.createRadialGradient(c, c, r * .6, c, c, c);
        gr.addColorStop(0, 'rgba(255,214,130,.75)'); gr.addColorStop(.3, 'rgba(255,170,90,.32)'); gr.addColorStop(1, 'rgba(255,140,80,0)');
        g.fillStyle = gr; g.fillRect(0, 0, c * 2, c * 2);
      });
      sun.disc = sprite(r * 2 + 4, r * 2 + 4, function (g) {
        var gr = g.createRadialGradient(r + 2 - r * .25, r + 2 - r * .3, r * .1, r + 2, r + 2, r);
        gr.addColorStop(0, '#fffbe6'); gr.addColorStop(.55, '#ffe08a'); gr.addColorStop(1, '#ffa24a');
        g.fillStyle = gr; g.beginPath(); g.arc(r + 2, r + 2, r, 0, 6.3); g.fill();
      });
      items = [];
      var n = Math.round(Math.max(6, Math.min(11, w / 150)));
      for (var i = 0; i < n; i++) {
        var front = i % 3 !== 0, cw = (front ? 240 : 160) + Math.random() * (front ? 280 : 140), ch = cw * (.36 + Math.random() * .12);
        // faixa de altura ao redor do sol (para passarem na frente dele) e algumas mais altas no ceu
        var y = i % 2 ? sun.y - ch * .55 + (Math.random() - .5) * sun.r * 2.2 : h * (.18 + Math.random() * .4);
        items.push({ img: cloudSprite(cw, ch), x: Math.random() * (w + cw) - cw, y: y, cw: cw + 48, ch: ch + 48,
          v: (front ? .22 : .1) + Math.random() * (front ? .3 : .12), a: front ? .92 : .6, front: front });
      }
      items.sort(function (a, b) { return a.v - b.v; });   // as mais lentas (longe) desenhadas primeiro
    }
    function drawSun(dt, moving) {
      cx.clearRect(0, 0, w, h);
      cx.drawImage(sun.glow, sun.x - sun.r * 4.5, sun.y - sun.r * 4.5, sun.r * 9, sun.r * 9);
      cx.drawImage(sun.disc, sun.x - sun.r - 2, sun.y - sun.r - 2, sun.r * 2 + 4, sun.r * 2 + 4);
      items.forEach(function (q) {
        if (moving) { q.x += q.v * dt; if (q.x > w + 20) q.x = -q.cw - Math.random() * 120; }
        cx.globalAlpha = q.a; cx.drawImage(q.img, q.x, q.y, q.cw, q.ch);
      });
      cx.globalAlpha = 1;
    }
    /* ---- Aurora: faixas de luz (laranja, rosa, roxo, azul, ciano) cortadas por ondas pretas, correndo na horizontal ----
       A luz e desenhada UMA vez, pequena e desfocada, numa tira que se repete (periodo P); as ondas pretas, nitidas, em outra
       tira. A cada quadro so as duas tiras sao copiadas deslocadas, em velocidades diferentes (profundidade). */
    var AUR1 = ['#ff8a3d', '#ffb07a', '#ff5fa2', '#b05cff', '#6a5cff', '#2f8cff', '#2fd2ff', '#8a5cff', '#ff6f91', '#ff8a3d'];
    var AUR2 = ['#36e0ff', '#2f8cff', '#7a5cff', '#c15cff', '#ff6fa8', '#5b6cff', '#36e0ff'];
    var aur = null;
    function strip(n, pal) { // gradiente que fecha em si mesmo (a ultima cor = a primeira): vira um padrao que se repete sem emenda
      var c = document.createElement('canvas'); c.width = n; c.height = 1; var g = c.getContext('2d'), gr = g.createLinearGradient(0, 0, n, 0);
      pal.forEach(function (col, i) { gr.addColorStop(i / (pal.length - 1), col); }); g.fillStyle = gr; g.fillRect(0, 0, n, 1); return c;
    }
    function waveY(x, P, base, parts) { var y = base; parts.forEach(function (q) { y += q[0] * Math.sin(6.2832 * q[1] * x / P + q[2]); }); return y; }
    function seedAurora() {
      var P = Math.ceil(Math.max(w, 640) * 1.8), H = h, k = Math.min(1, 480 / Math.max(w, h)) * .5;   // luz em ~1/4 do tamanho (fica macia ao ampliar)
      var gw = Math.max(64, Math.ceil(P * k)), gh = Math.max(48, Math.ceil(H * k)), sx = gw / P, sy = gh / H;
      // desenha 3 periodos lado a lado e fica com o do meio: o desfoque nas pontas nao deixa emenda ao repetir
      var wide = document.createElement('canvas'); wide.width = gw * 3; wide.height = gh;
      var g = wide.getContext('2d'), blur = 'filter' in g; g.translate(gw, 0);
      function ribbon(pal, top, bot, alpha, bl) {   // faixa entre duas ondas, pintada com o gradiente que se repete
        g.save(); g.globalAlpha = alpha; if (blur) g.filter = 'blur(' + Math.round(bl * sy) + 'px)';
        g.fillStyle = g.createPattern(strip(gw, pal), 'repeat');
        g.beginPath();
        for (var x = -gw; x <= gw * 2; x += 2) g.lineTo(x, waveY(x / sx, P, top[0], top[1]) * sy);
        for (x = gw * 2; x >= -gw; x -= 2) g.lineTo(x, waveY(x / sx, P, bot[0], bot[1]) * sy);
        g.closePath(); g.fill(); g.restore();
      }
      function crest(line, width, alpha, bl) {     // brilho mais claro na crista (onde a luz "bate")
        g.save(); g.globalCompositeOperation = 'lighter'; g.globalAlpha = alpha; if (blur) g.filter = 'blur(' + Math.round(bl * sy) + 'px)';
        g.strokeStyle = '#fff4ec'; g.lineWidth = width * sy; g.beginPath();
        for (var x = -gw; x <= gw * 2; x += 2) g.lineTo(x, waveY(x / sx, P, line[0], line[1]) * sy);
        g.stroke(); g.restore();
      }
      var A = [[H * .07, 1, .4], [H * .03, 2, 1.3]], B = [[H * .05, 1, 2.2], [H * .025, 3, .3]];
      ribbon(AUR1, [H * .2, B], [H * .6, A], .95, H * .06);                 // faixa de cima: grande, laranja/rosa/roxo/azul
      crest([H * .47, A], H * .06, .22, H * .05);
      ribbon(AUR2, [H * .6, A], [H * .84, B], .95, H * .05);                // faixa de baixo: ciano/azul/roxo
      crest([H * .66, A], H * .04, .18, H * .04);
      var glow = document.createElement('canvas'); glow.width = gw; glow.height = gh;
      var gg = glow.getContext('2d'); gg.fillStyle = '#000'; gg.fillRect(0, 0, gw, gh); gg.drawImage(wide, -gw, 0);   // opaca: a emenda de 1 px entre as copias nao acende
      // ondas pretas nitidas: uma faixa atravessando o meio e o chao embaixo
      var front = document.createElement('canvas'); front.width = Math.ceil(P * dpr); front.height = Math.ceil(H * dpr);
      var f = front.getContext('2d'); f.scale(dpr, dpr); f.fillStyle = '#000';
      var T = [[H * .06, 1, 1.1], [H * .022, 2, 2.6]], U = [[H * .045, 1, 2.0], [H * .02, 3, .7]], L = [[H * .05, 1, 3.4], [H * .02, 2, .2]];
      f.beginPath();
      for (var x = 0; x <= P; x += 3) f.lineTo(x, waveY(x, P, H * .53, T));
      for (x = P; x >= 0; x -= 3) f.lineTo(x, waveY(x, P, H * .63, U));
      f.closePath(); f.fill();
      f.beginPath(); f.moveTo(0, H);
      for (x = 0; x <= P; x += 3) f.lineTo(x, waveY(x, P, H * .85, L));
      f.lineTo(P, H); f.closePath(); f.fill();
      aur = { P: P, glow: glow, front: front, xg: Math.random() * P, xf: Math.random() * P, t: 0,
        stars: [[.86, .5, 9], [.12, .79, 8], [.62, .17, 6]].map(function (q) { return { x: q[0] * w, y: q[1] * h, r: Math.max(5, q[2] * Math.min(w, h) / 420) }; }) };
      items = [aur];
    }
    function sparkle(x, y, r, a) {   // estrelinha de 4 pontas, como a do cartaz
      cx.save(); cx.globalAlpha = a; cx.translate(x, y); cx.fillStyle = '#fff'; cx.shadowColor = 'rgba(255,255,255,.9)'; cx.shadowBlur = r * 1.6;
      cx.beginPath(); cx.moveTo(0, -r * 1.6);
      cx.quadraticCurveTo(r * .18, -r * .18, r * 1.6, 0); cx.quadraticCurveTo(r * .18, r * .18, 0, r * 1.6);
      cx.quadraticCurveTo(-r * .18, r * .18, -r * 1.6, 0); cx.quadraticCurveTo(-r * .18, -r * .18, 0, -r * 1.6);
      cx.fill(); cx.restore();
    }
    function drawAurora(dt, moving) {
      var A = aur, P = A.P, x;
      if (moving) { A.xg = (A.xg + .3 * dt) % P; A.xf = (A.xf + .55 * dt) % P; A.t += dt; }
      cx.fillStyle = '#000'; cx.fillRect(0, 0, w, h);
      cx.imageSmoothingEnabled = true; cx.imageSmoothingQuality = 'high';
      for (x = A.xg - P; x < w; x += P) cx.drawImage(A.glow, x, 0, P + 1, h);   // luz (mais lenta, ao fundo)
      for (x = A.xf - P; x < w; x += P) cx.drawImage(A.front, x, 0, P + 1, h);  // ondas pretas (mais rapidas, na frente)
      A.stars.forEach(function (q, i) { sparkle(q.x, q.y, q.r, moving ? .65 + .35 * Math.sin(A.t * .02 + i * 2.1) : .9); });
    }
    function draw(dt, moving) { (kind === 'candy' ? drawCandy : kind === 'sun' ? drawSun : drawAurora)(dt, moving); }
    function frame(t) {
      var dt = last ? Math.min(3, (t - last) / 16.67) : 1; last = t;
      draw(dt, true);
      raf = requestAnimationFrame(frame);
    }
    function sync() {
      var el = document.documentElement, k = el.dataset.theme;
      cancelAnimationFrame(raf); raf = 0; last = 0;
      if ((k !== 'candy' && k !== 'sun' && k !== 'aurora') || el.classList.contains('playing') || document.visibilityState !== 'visible') return;
      if (k !== kind || !items.length || cv.width !== Math.round(innerWidth * Math.min(window.devicePixelRatio || 1, 2))) { kind = k; size(); if (k === 'candy') seedCandy(); else if (k === 'sun') seedSun(); else seedAurora(); }
      if (el.classList.contains('rm')) draw(0, false);
      else raf = requestAnimationFrame(frame);
    }
    addEventListener('resize', function () { items = []; sync(); });
    document.addEventListener('visibilitychange', sync);
    return { sync: sync, state: function () { return { tema: kind, animando: !!raf, itens: items.length, sol: sun && kind === 'sun' ? [sun.x, sun.y, sun.r] : null }; },
             seek: function (x) { if (aur && kind === 'aurora') { aur.xg = aur.xf = x; draw(0, false); } },   // testes: poe a emenda num lugar conhecido
             pos: function () { return kind === 'aurora' && aur ? [[aur.xg, 0, aur.P, h], [aur.xf, 0, aur.P, h]] : items.map(function (q) { return [q.x, q.y, q.cw || q.s, q.ch || q.s]; }); } };
  })();
  window.__scene = scene;
  window.addEventListener('pc-games', function () { if (window.onpcgames) window.onpcgames(); });

  /* parte cheia dos controles deslizantes (--p), porque o trilho e desenhado pelo CSS */
  function rangeFill(el) { var a = +el.min || 0, b = +el.max || 100, v = +el.value; el.style.setProperty('--p', ((v - a) / (b - a || 1) * 100) + '%'); }
  document.addEventListener('input', function (e) { if (e.target.matches && e.target.matches('input[type=range]')) rangeFill(e.target); }, true);

  /* ---------- roteamento ---------- */
  function route() { var h = (location.hash || '#/lobby').replace(/^#\/?/, '').split('/'); return { name: h[0] || 'lobby', arg: h[1] }; }
  function go(h) { if (location.hash === h) onRoute(); else location.hash = h; }
  window.addEventListener('hashchange', onRoute);

  function onRoute() {
    if (!S.user) return renderAuth();
    var r = route();
    if (r.name === 'jogar') { if (S.games.length) return startPlay(r.arg); return; }
    if (window.PicoPlayer.on) window.PicoPlayer.stop(false);
    if (r.name === 'jogo') { if (!$('.nav')) renderShell('biblioteca'); return openSheet(r.arg); }
    closeSheet(true);
    renderShell(r.name);
  }

  /* ---------- login / primeiro acesso ---------- */
  function renderAuth() {
    var setup = S.setup, signup = S.signup && S.mode === 'signup';
    var title = setup ? 'Bem-vindo ao PicoCluster' : (signup ? 'Criar conta' : 'Entrar');
    var sub = setup ? 'Este é o primeiro acesso. A conta que você criar agora será a administradora.' : (signup ? 'Escolha um usuário e uma senha.' : 'Seus jogos e saves, em qualquer aparelho.');
    $('#app').innerHTML = '<div class="center-wrap"><form class="login-card glass glass-thick" id="auth" autocomplete="on">' +
      '<div class="logo"><div class="logo-mark"><i></i><i></i><i></i><i></i></div><h1 style="font-size:1.7rem">PicoCluster</h1></div>' +
      '<h2>' + title + '</h2><p class="muted" style="margin:.3rem 0 1.1rem">' + sub + '</p>' +
      '<div class="field"><label for="u">Usuário</label><input id="u" type="text" name="username" autocomplete="username" autocapitalize="none" spellcheck="false" required></div>' +
      '<div class="field"><label for="p">Senha</label><input id="p" type="password" name="password" autocomplete="' + (setup || signup ? 'new-password' : 'current-password') + '" required></div>' +
      (setup || signup ? '<div class="field"><label for="p2">Repita a senha</label><input id="p2" type="password" autocomplete="new-password" required></div>' : '') +
      '<div class="err" id="err" role="alert"></div>' +
      '<button class="btn primary" style="width:100%" type="submit">' + (setup ? 'Criar administrador' : (signup ? 'Criar conta' : 'Entrar')) + '</button>' +
      (!setup && S.signup ? '<p style="text-align:center;margin:1rem 0 0"><button type="button" class="btn ghost sm" id="swm">' + (signup ? 'Já tenho conta' : 'Criar uma conta') + '</button></p>' : '') +
      '</form></div>';
    var f = $('#auth'); $('#u').focus();
    var sw = $('#swm'); if (sw) sw.onclick = function () { S.mode = signup ? 'login' : 'signup'; renderAuth(); };
    f.onsubmit = function (e) {
      e.preventDefault(); var err = $('#err'); err.textContent = '';
      var u = $('#u').value, p = $('#p').value;
      if ((setup || signup) && p !== $('#p2').value) { err.textContent = 'As senhas não são iguais.'; return; }
      api(setup ? '/api/setup' : (signup ? '/api/signup' : '/api/login'), { method: 'POST', body: { username: u, password: p } })
        .then(boot).catch(function (x) { err.textContent = x.message; });
    };
  }

  /* ---------- casca (navegacao de vidro) ---------- */
  function renderShell(view) {
    var tabs = [['lobby', 'Lobby'], ['biblioteca', 'Jogos'], ['busca', 'Busca'], ['favoritos', 'Favoritos']];
    if (S.user.is_admin) tabs.push(['admin', 'Admin']);
    tabs.push(['ajustes', 'Ajustes']);
    if (!$('.nav')) {
      $('#app').innerHTML = '<nav class="nav glass" aria-label="Principal"><div class="brand"><div class="logo-mark"><i></i><i></i><i></i><i></i></div>PicoCluster</div><div class="tabs" id="tabs"></div></nav><main class="page" id="page"></main><div id="layer"></div>';
    }
    $('#tabs').innerHTML = tabs.map(function (t) { return '<button class="tab" data-go="' + t[0] + '"' + (t[0] === view ? ' aria-current="page"' : '') + '><svg class="ti" viewBox="0 0 24 24" aria-hidden="true">' + ICONS[t[0]] + '</svg><span>' + t[1] + '</span>' + (t[0] === 'busca' && S.updCount ? updBadgeHtml() : '') + '</button>'; }).join('');
    var page = $('#page'); page.dataset.view = view;
    var fn = { lobby: viewLobby, biblioteca: function (p) { viewLibrary(p, 'all'); }, busca: function (p) { viewLibrary(p, 'search'); }, favoritos: function (p) { viewLibrary(p, 'fav'); }, admin: viewAdmin, ajustes: viewSettings }[view] || viewLobby;
    fn(page);
  }

  /* selo na aba Busca: quantos jogos tem atualizacao na Loja (a procura roda sozinha todo dia as 3h, no servidor) */
  function updBadgeHtml() { return '<b class="tbadge" aria-label="' + S.updCount + ' atualização(ões) na Loja">' + (S.updCount > 99 ? '99+' : S.updCount) + '</b>'; }
  function setUpdBadge(n) {
    S.updCount = n || 0;
    var tab = document.querySelector('.tab[data-go=busca]'); if (!tab) return;
    var b = tab.querySelector('.tbadge'); if (b) b.remove();
    if (S.updCount) tab.insertAdjacentHTML('beforeend', updBadgeHtml());
  }
  function peekUpd() {
    if (!S.user || !S.user.can_store) return;
    api('/api/store/updates?peek=1').then(function (r) { setUpdBadge(r.items.length); }).catch(function () {});
  }
  var topRetry = 0;
  function loadGames() {
    return Promise.all([api('/api/games'), api('/api/collections')]).then(function (r) {
      S.games = r[0].games; S.colls = r[1].collections; S.top = r[0].top || {};
      window.PicoOffline.applyPending(S.games);   // trocas feitas sem internet que ainda nao subiram
      offUpgrade();
      // o ranking "Melhores" da Lexaloffle esta sendo buscado no servidor: pega de novo daqui a pouco e redesenha a biblioteca
      if (S.top.running && !topRetry) topRetry = setTimeout(function () { topRetry = 0; loadGames().then(function () { window.dispatchEvent(new Event('pc-games')); }); }, 4000);
    });
  }
  function loadColls() { return api('/api/collections').then(function (r) { S.colls = r.collections; }); }
  var TAGS = { mouse: 'Mouse', '2p': '2 jogadores', save: 'Save' };
  var COMPAT = { perfeito: ['😄', 'Perfeito'], falhas: ['😕', 'Funciona com falhas'], nao_funciona: ['😵', 'Não funciona'], nao_testado: ['🤔', 'Não testado'] };
  var CORE_LIST = [['nativo', 'PICO-8'], ['fake08', 'FAKE-08'], ['retro8', 'Retro8']], CORE_NAME = { nativo: 'PICO-8 nativo', fake08: 'FAKE-08', retro8: 'Retro8' };
  function setPico8Version(v) {   // "PICO-8 0.2.5g": a versao instalada na VM aparece no nome do emulador
    var nome = 'PICO-8' + (v ? ' ' + v : '');
    CORE_LIST[0][1] = nome; CORE_NAME.nativo = nome + ' (oficial)';
    CORE_NOTE.nativo = 'PICO-8 oficial' + (v ? ', versão ' + v : '') + '. Sem save state.';
  }
  var CORE_NOTE = { nativo: 'PICO-8 oficial. Sem save state.', fake08: 'FAKE-08 (código aberto). Tem save state no menu Home; alguns jogos podem rodar diferente.',
    retro8: 'Retro8 (código aberto, parado desde 2020): só roda jogos mais antigos; nos novos aparece um aviso. Sem save state; som mais simples.' };
  function compatOf(g, core) { return (g.compat && g.compat[core || g.core || 'nativo']) || { level: 'nao_testado', note: '' }; }   // do emulador escolhido
  function newCollection(thenAdd) {
    return askText('Nome da nova coleção', 'text', 'Criar').then(function (v) {
      if (!v) return null;
      return api('/api/collections', { method: 'POST', body: { name: v } }).then(function (r) {
        return (thenAdd ? api('/api/collections/' + r.id + '/games/' + thenAdd, { method: 'PUT' }) : Promise.resolve()).then(loadColls).then(function () { toast('Coleção "' + r.name + '" criada.'); return r; });
      }).catch(function (x) { toast(x.message); return null; });
    });
  }
  function gameById(id) { for (var i = 0; i < S.games.length; i++) if (S.games[i].id === id) return S.games[i]; return null; }
  function card(g, rank) {
    return '<button class="card glass" data-game="' + g.id + '" aria-label="' + esc(g.title) + (rank && g.top ? ', número ' + g.top + ' nos Melhores da Lexaloffle' : '') + '"><img class="cover" loading="lazy" decoding="async" alt="" src="/api/games/' + g.id + '/cover?v=' + (g.v || '') + '">' +
      (rank && g.top ? '<span class="rank" aria-hidden="true">' + g.top + 'º</span>' : '') +
      (g.favorite ? '<span class="badge" aria-hidden="true">★</span>' : '') +
      (window.PicoOffline.isOn(g.id) ? '<span class="obadge" title="Disponível offline" aria-label="Disponível offline"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 4v11m-4.5-4.5L12 15l4.5-4.5M5 19.5h14"/></svg></span>' : '') +
      (compatOf(g).level !== 'nao_testado' ? '<span class="cbadge" title="' + COMPAT[compatOf(g).level][1] + '" aria-label="' + COMPAT[compatOf(g).level][1] + '">' + COMPAT[compatOf(g).level][0] + '</span>' : '') + '<span class="t">' + esc(g.title) + '</span>' + (g.author ? '<span class="a">' + esc(g.author) + '</span>' : '') + '</button>';
  }
  function emptyMsg(t) { return '<div class="empty glass">' + t + '</div>'; }

  /* ---------- lobby ---------- */
  function viewLobby(page) {
    page.innerHTML = '<div class="page-head"><h1>Olá, ' + esc(S.user.username) + '</h1></div><div class="muted">Carregando…</div>';
    Promise.all([api('/api/lobby'), loadGames()]).then(function (r) {
      if (route().name !== 'lobby') return;
      var L = r[0], st = L.stats;
      var html = '<div class="page-head"><div><div class="eyebrow">Lobby</div><h1>Olá, ' + esc(S.user.username) + '</h1></div></div>';
      if (L.daily_pick) html += '<section><div class="hero glass"><img class="cover" alt="" src="/api/games/' + L.daily_pick.id + '/cover?v=' + (L.daily_pick.v || '') + '"><div class="meta"><div class="eyebrow">Escolha do dia</div><h2>' + esc(L.daily_pick.title) + '</h2><p class="muted" style="margin:0">Uma sugestão nova a cada dia.</p><div class="actions"><button class="btn primary" data-play="' + L.daily_pick.id + '">Jogar</button><button class="btn" data-game="' + L.daily_pick.id + '">Detalhes</button></div></div></div></section>';
      html += '<section><h2 style="margin-bottom:.8rem">Jogando agora</h2>' + (L.playing.length ? '<div class="row-scroll">' + L.playing.map(card).join('') + '</div>' : emptyMsg('Nada em andamento. Abra um jogo e ele aparece aqui.')) + '</section>';
      html += '<section><h2 style="margin-bottom:.8rem">Estatísticas</h2><div class="tiles"><div class="tile glass"><b>' + fmtTime(st.today) + '</b><span>Hoje</span></div><div class="tile glass"><b>' + fmtTime(st.week) + '</b><span>Últimos 7 dias</span></div><div class="tile glass"><b>' + fmtTime(st.total) + '</b><span>Total</span></div><div class="tile glass"><b>' + st.games_played + '</b><span>Jogos jogados</span></div></div>';
      if (st.top.length) html += '<div class="list glass" style="margin-top:14px">' + st.top.map(function (g) { return '<div class="li"><button class="btn ghost sm" data-game="' + g.id + '" style="justify-content:flex-start;flex:1;text-align:left">' + esc(g.title) + '</button><span class="pill">' + fmtTime(g.seconds) + '</span></div>'; }).join('') + '</div>';
      html += '</section>';
      if (L.backlog.length) html += '<section><h2 style="margin-bottom:.8rem">Quero jogar</h2><div class="row-scroll">' + L.backlog.map(card).join('') + '</div></section>';
      if (L.done.length) html += '<section><h2 style="margin-bottom:.8rem">Concluídos</h2><div class="row-scroll">' + L.done.map(card).join('') + '</div></section>';
      page.innerHTML = html;
    }).catch(function (e) { page.innerHTML = emptyMsg(esc(e.message)); });
  }

  /* ---------- biblioteca / busca / favoritos ---------- */
  function viewLibrary(page, mode) {
    var size = (S.prefs && S.prefs.library_size) || 'M';
    var title = { all: 'Jogos', search: 'Busca', fav: 'Favoritos' }[mode];
    page.innerHTML = '<div class="page-head"><h1>' + title + '</h1></div><div class="toolbar"><input class="grow" type="search" id="q" placeholder="Buscar por nome ou autor" value="' + esc(S.qs[mode] || '') + '" aria-label="Buscar"><div class="seg" role="group" aria-label="Tamanho da galeria">' +
      ['P', 'M', 'G'].map(function (k) { return '<button data-size="' + k + '" aria-pressed="' + (k === size) + '" aria-label="Tamanho ' + k + '">' + k + '</button>'; }).join('') + '</div>' +
      (S.user.is_admin && mode === 'all' ? '<button class="btn primary" data-upload="1">+ Adicionar cartuchos</button>' : '') + '</div><div class="chips" id="chips" role="group" aria-label="Filtros"></div><div id="gal"></div>' +
      (mode === 'search' && S.user.can_store ? '<div id="loja"></div>' : '');
    var loja = mode === 'search' && S.user.can_store ? lojaBox(page.querySelector('#loja')) : null;
    var q = $('#q'); if (mode === 'search') q.focus({ preventScroll: true });
    function draw() {
      if (S.filt[mode] === undefined && !window.PicoOffline.online() && Object.keys(window.PicoOffline.list()).length) S.filt[mode] = 'off';   // sem internet: comeca nos jogos guardados
      var f = S.filt[mode] || '', col = null;
      if (f.indexOf('col:') === 0) { col = S.colls.filter(function (c) { return 'col:' + c.id === f; })[0]; if (!col) { f = S.filt[mode] = ''; } }
      var inCol = col ? col.games.reduce(function (m, id) { m[id] = 1; return m; }, {}) : null;
      drawChips(f);
      var term = (S.qs[mode] || '').trim().toLowerCase(), list = S.games.filter(function (g) {
        return (mode !== 'fav' || g.favorite) && (!term || (g.title + ' ' + (g.author || '')).toLowerCase().indexOf(term) >= 0) &&
          (!f || (inCol ? inCol[g.id] : f === 'off' ? window.PicoOffline.isOn(g.id) : f === 'top' ? !!g.top : f.indexOf('cmp:') === 0 ? compatOf(g).level === f.slice(4) : g.tags.indexOf(f.slice(4)) >= 0));
      });
      if (f === 'top') list.sort(function (a, b) { return a.top - b.top; });   // na ordem do ranking da Lexaloffle
      if (loja) loja.show(f ? null : term);
      if (mode === 'search' && !term && !f) { $('#gal').innerHTML = loja ? '' : emptyMsg('Digite o nome de um jogo ou escolha um filtro.'); return; }
      if (loja && term && !f && !list.length) { $('#gal').innerHTML = '<p class="muted small lib-none">Nada com esse nome na sua biblioteca.</p>'; return; }
      var cur = (S.prefs && S.prefs.library_size) || 'M';
      $('#gal').innerHTML = list.length ? '<div class="grid" data-size="' + cur + '">' + list.map(function (g) { return card(g, f === 'top'); }).join('') + '</div>' : emptyMsg(col && !col.games.length ? 'Esta coleção está vazia. Abra um jogo e marque a coleção.' : mode === 'fav' ? 'Nenhum favorito ainda. Abra um jogo e toque em ★.' : (S.games.length ? 'Nada encontrado.' : 'A biblioteca está vazia. O administrador pode atualizar a biblioteca em Admin.'));
      $$('.seg [data-size]').forEach(function (b) { b.setAttribute('aria-pressed', b.dataset.size === cur); });
    }
    function drawChips(f) {
      var counts = {}; S.games.forEach(function (g) { g.tags.forEach(function (t) { counts[t] = (counts[t] || 0) + 1; }); });
      var nTop = S.games.filter(function (g) { return g.top; }).length;
      var h = nTop ? '<button class="chip top" data-filt="top" aria-pressed="' + (f === 'top') + '" title="Seus jogos que estão entre os 50 melhores da Lexaloffle">🏆 Melhores <span>' + nTop + '</span></button><span class="chip-sep" aria-hidden="true"></span>' : '';
      h += Object.keys(TAGS).filter(function (t) { return counts[t]; }).map(function (t) {
        return '<button class="chip" data-filt="tag:' + t + '" aria-pressed="' + (f === 'tag:' + t) + '">' + TAGS[t] + ' <span>' + counts[t] + '</span></button>';
      }).join('');
      var cc = {}; S.games.forEach(function (g) { var l = compatOf(g).level; cc[l] = (cc[l] || 0) + 1; });
      if (Object.keys(cc).some(function (l) { return l !== 'nao_testado'; })) h += '<span class="chip-sep" aria-hidden="true"></span>' + Object.keys(COMPAT).filter(function (l) { return cc[l]; }).map(function (l) {
        return '<button class="chip" data-filt="cmp:' + l + '" aria-pressed="' + (f === 'cmp:' + l) + '" title="' + COMPAT[l][1] + '">' + COMPAT[l][0] + ' ' + COMPAT[l][1] + ' <span>' + cc[l] + '</span></button>';
      }).join('');
      if (S.colls.length) h += '<span class="chip-sep" aria-hidden="true"></span>' + S.colls.map(function (c) {
        return '<button class="chip col" data-filt="col:' + c.id + '" aria-pressed="' + (f === 'col:' + c.id) + '">' + esc(c.name) + ' <span>' + c.games.length + '</span></button>';
      }).join('');
      var nOff = S.games.filter(function (g) { return window.PicoOffline.isOn(g.id); }).length;
      if (nOff) h = '<button class="chip" data-filt="off" aria-pressed="' + (f === 'off') + '" title="Jogos que abrem sem internet neste aparelho">Neste aparelho <span>' + nOff + '</span></button><span class="chip-sep" aria-hidden="true"></span>' + h;
      h += '<button class="chip add" data-newcoll="1">+ Nova coleção</button>';
      $('#chips').innerHTML = h;
    }
    page.querySelector('#chips').onclick = function (e) {
      var b = e.target.closest('[data-filt]');
      if (b) { S.filt[mode] = S.filt[mode] === b.dataset.filt ? '' : b.dataset.filt; draw(); return; }
      if (e.target.closest('[data-newcoll]')) newCollection().then(function (r) { if (r) { S.filt[mode] = 'col:' + r.id; draw(); } });
    };
    q.oninput = function () { S.qs[mode] = q.value; draw(); };
    window.onpcgames = function () { if (page.isConnected && S.games.length) draw(); };
    page.querySelector('.seg').onclick = function (e) { var b = e.target.closest('[data-size]'); if (b) { S.prefs.library_size = b.dataset.size; savePref('library_size', b.dataset.size); draw(); } };
    if (S.games.length) draw(); else { $('#gal').innerHTML = '<div class="muted">Carregando…</div>'; loadGames().then(draw).catch(function (e) { $('#gal').innerHTML = emptyMsg(esc(e.message)); }); }
  }

  /* ---------- Loja (dentro da aba Busca): Melhores e Novos da Lexaloffle, so para quem tem a permissao ---------- */
  /* Busca vazia: duas fileiras (Melhores e Novos). Digitando: resultados da biblioteca e, abaixo, "Na Loja".
     Capas com image-rendering: pixelated (checklist); vidro, molas e "reduzir movimento" vem do app.css (APPLE.md). */
  S.store = { melhores: null, novos: null, q: {}, upd: null };
  function updCard(it) {
    var vo = (it.lid_old.match(/-(\d+)$/) || [])[1], vn = (it.lid_new.match(/-(\d+)$/) || [])[1];
    return '<div class="scard glass" data-upd="' + esc(it.game_id) + '">' +
      '<div class="thumb lab" aria-hidden="true" style="background-image:url(\'/api/games/' + esc(it.game_id) + '/cover?v=' + esc(it.v) + '\')"></div>' +
      '<span class="sbadge up" aria-hidden="true">↑</span><span class="t">' + esc(it.title) + '</span>' +
      '<span class="a">' + (vo && vn ? 'versão ' + esc(vo) + ' → ' + esc(vn) : 'versão nova') + '</span>' +
      '<div class="sact"><button class="btn sm primary" data-updone="' + esc(it.game_id) + '">Atualizar</button></div></div>';
  }
  function storeCard(it) {
    var act = it.status === 'na_biblioteca'
      ? '<button class="btn sm" data-play="' + esc(it.game_id) + '">Jogar</button>'
      : '<button class="btn sm primary" data-install="' + esc(it.lid) + '">' + (it.status === 'atualizar' ? 'Atualizar' : 'Adicionar') + '</button>';
    return '<div class="scard glass" data-lid="' + esc(it.lid) + '">' +
      '<img class="thumb" loading="lazy" decoding="async" referrerpolicy="no-referrer" alt="" src="' + esc(it.thumb) + '">' +
      (it.status === 'na_biblioteca' ? '<span class="sbadge" title="Na biblioteca" aria-label="Na biblioteca">✓</span>' : it.status === 'atualizar' ? '<span class="sbadge up" title="Versão nova" aria-label="Versão nova">↑</span>' : '') +
      '<span class="t">' + esc(it.title) + '</span><span class="a">' + esc(it.author) + '</span>' +
      '<div class="sact">' + act + '<a class="btn sm ghost ext" href="' + esc(it.url) + '" target="_blank" rel="noopener noreferrer" aria-label="Abrir ' + esc(it.title) + ' na Lexaloffle" title="Abrir na Lexaloffle">↗</a></div></div>';
  }
  function lojaBox(box) {
    var shown = undefined, timer = 0, ticket = 0;
    function row(kind, label) {
      var d = S.store[kind];
      var body = !d ? '<div class="muted small">Carregando…</div>' : d.error ? storeErr(d.error) :
        '<div class="row-scroll store-row">' + d.items.map(storeCard).join('') + (d.more ? '<button class="more glass" data-more="' + kind + '">Ver mais</button>' : '') + '</div>';
      return '<section class="loja-sec" data-kind="' + kind + '"><div class="sec-head"><h2>' + label + '</h2></div>' + body + '</section>';
    }
    function storeErr(m) { return '<div class="empty glass small">' + esc(m) + '<div class="actions" style="justify-content:center;margin-top:.8rem"><button class="btn sm" data-storeretry="1">Tentar de novo</button></div></div>'; }
    function updSec() {
      var u = S.store.upd;
      if (!u) return '';
      if (u.running) return '<section class="loja-sec" data-kind="upd"><div class="sec-head"><h2>Atualizações</h2></div><div class="upd-progress glass" role="status">' +
        '<span class="spin" aria-hidden="true"></span>Procurando versões novas dos seus jogos na Lexaloffle… ' + (u.total ? u.done + ' de ' + u.total : '') + '</div></section>';
      if (u.error) return '<section class="loja-sec" data-kind="upd"><div class="sec-head"><h2>Atualizações</h2></div>' + storeErr(u.error) + '</section>';
      if (!u.items.length) return '<p class="small upd-ok">✓ Seus jogos estão na versão mais nova' + (u.checked_at ? ' · conferido em ' + fmtDate(u.checked_at) : '') +
        ' · <button type="button" class="linkbtn" data-updforce="1">Procurar de novo</button></p>';
      return '<section class="loja-sec" data-kind="upd"><div class="sec-head"><h2>Atualizações</h2><span class="pill">' + u.items.length + '</span>' +
        '<button type="button" class="btn sm primary upd-all" data-updall="1">Atualizar todos</button></div>' +
        '<div class="row-scroll store-row">' + u.items.map(updCard).join('') + '</div></section>';
    }
    function loadUpd(force) {
      return api('/api/store/updates' + (force ? '?force=1' : '')).then(function (r) { S.store.upd = r; if (!r.running) setUpdBadge(r.items.length); })
        .catch(function (e) { S.store.upd = { error: e.message, items: [] }; })
        .then(function () {
          if (shown === '' && box.isConnected && !updBusy) home();
          if (S.store.upd.running && box.isConnected) setTimeout(function () { if (box.isConnected) loadUpd(false); }, 1500);
        });
    }
    var updBusy = false;
    function markInstalled(lid, gid) {
      allItems().forEach(function (it) { if (it.lid === lid) { it.status = 'na_biblioteca'; it.game_id = gid; } });
      $$('.scard[data-lid="' + lid + '"]', box).forEach(function (c) { var it = allItems().filter(function (x) { return x.lid === lid; })[0]; if (it) c.outerHTML = storeCard(it); });
    }
    function updateOne(gid) {
      var u = S.store.upd, it = u && u.items.filter(function (x) { return x.game_id === gid; })[0];
      if (!it) return Promise.resolve(false);
      return api('/api/store/install', { method: 'POST', body: { lid: it.lid_new } }).then(function (r) {
        u.items = u.items.filter(function (x) { return x !== it; });
        var c = box.querySelector('[data-upd="' + gid + '"]'); if (c) c.remove();
        var pill = box.querySelector('[data-kind=upd] .pill'); if (pill) pill.textContent = u.items.length;
        setUpdBadge(u.items.length);
        markInstalled(it.lid_new, r.game_id);
        return true;
      });
    }
    function home() {
      var keep = {}; $$('.loja-sec[data-kind]', box).forEach(function (sec) { var r = sec.querySelector('.row-scroll'); if (r) keep[sec.dataset.kind] = r.scrollLeft; });
      box.innerHTML = '<div class="loja-head"><div class="eyebrow">Loja · Lexaloffle</div><p class="muted small">Jogos do site oficial do PICO-8. Toque em Adicionar e o jogo entra na biblioteca de todos.</p></div>' + updSec() + row('melhores', 'Melhores') + row('novos', 'Novos');
      Object.keys(keep).forEach(function (k) { var r = box.querySelector('[data-kind="' + k + '"] .row-scroll'); if (r) r.scrollLeft = keep[k]; });   // recarregar a outra fileira nao volta esta ao comeco
    }
    function load(kind, page) {
      return api('/api/store?kind=' + kind + '&page=' + page).then(function (r) {
        var d = S.store[kind];
        if (page > 1 && d && d.items) { d.items = d.items.concat(r.items); d.page = page; d.more = r.more; }
        else S.store[kind] = { items: r.items, page: 1, more: r.more };
      }).catch(function (e) { if (page === 1) S.store[kind] = { error: e.message }; else toast(e.message); });
    }
    function showHome() {
      home();
      ['melhores', 'novos'].forEach(function (k) { if (!S.store[k] || S.store[k].error) { S.store[k] = null; load(k, 1).then(function () { if (shown === '' && box.isConnected && !updBusy) home(); }); } });
      if (!S.store.upd || S.store.upd.error || S.store.upd.running) loadUpd(false);
    }
    function search(term) {
      var my = ++ticket, cached = S.store.q[term];
      function draw(d) {
        if (my !== ticket || !box.isConnected) return;
        box.innerHTML = '<section class="loja-sec"><div class="sec-head"><h2>Na Loja</h2><span class="eyebrow">Lexaloffle</span></div>' +
          (d.error ? storeErr(d.error) : d.items.length ? '<div class="grid store-grid" data-size="' + ((S.prefs && S.prefs.library_size) || 'M') + '">' + d.items.map(storeCard).join('') + '</div>' : '<div class="empty glass small">Nada com esse nome na Lexaloffle.</div>') + '</section>';
      }
      if (cached) return draw(cached);
      box.innerHTML = '<section class="loja-sec"><div class="sec-head"><h2>Na Loja</h2><span class="eyebrow">Lexaloffle</span></div><div class="muted small">Procurando na Lexaloffle…</div></section>';
      clearTimeout(timer);
      timer = setTimeout(function () {
        api('/api/store?kind=melhores&q=' + encodeURIComponent(term)).then(function (r) { S.store.q[term] = { items: r.items }; draw(S.store.q[term]); })
          .catch(function (e) { draw({ error: e.message }); });
      }, 450);
    }
    function allItems() {
      var out = [];
      ['melhores', 'novos'].forEach(function (k) { if (S.store[k] && S.store[k].items) out = out.concat(S.store[k].items); });
      Object.keys(S.store.q).forEach(function (k) { if (S.store.q[k].items) out = out.concat(S.store.q[k].items); });
      return out;
    }
    box.onclick = function (e) {
      var t = e.target.closest('[data-install],[data-more],[data-storeretry],[data-updone],[data-updall],[data-updforce]');
      if (!t) return;
      if (t.dataset.updforce) { S.store.upd = { running: true, done: 0, total: 0, items: [] }; home(); return loadUpd(true); }
      if (t.dataset.updone) {
        if (updBusy) return;
        t.disabled = true; t.textContent = 'Baixando…';
        return updateOne(t.dataset.updone).then(function () { toast('Atualizado. Saves e tempo de jogo continuam.'); if (!S.store.upd.items.length) home(); return loadGames(); })
          .catch(function (x) { t.disabled = false; t.textContent = 'Atualizar'; toast(x.message); });
      }
      if (t.dataset.updall) {
        if (updBusy) return;
        updBusy = true; t.disabled = true;
        var list = S.store.upd.items.map(function (x) { return x.game_id; }), ok = 0, bad = 0, i = 0;
        $$('[data-updone]', box).forEach(function (b) { b.disabled = true; });
        var next = function () {
          if (i >= list.length) {
            updBusy = false;
            toast(ok + (ok === 1 ? ' jogo atualizado' : ' jogos atualizados') + (bad ? ', ' + bad + ' não deu (tente de novo)' : '') + '. Saves e tempo de jogo continuam.');
            home(); return loadGames();
          }
          t.textContent = 'Atualizando ' + (i + 1) + ' de ' + list.length + '…';
          return updateOne(list[i++]).then(function () { ok++; }, function () { bad++; }).then(next);
        };
        return next();
      }
      if (t.dataset.storeretry) { var k = shown; shown = undefined; if (k) delete S.store.q[k]; else { S.store.melhores = S.store.novos = null; } return api_show(k); }
      if (t.dataset.more) {
        var kind = t.dataset.more, d = S.store[kind]; t.disabled = true; t.textContent = 'Carregando…';
        return load(kind, d.page + 1).then(function () {
          var sec = box.querySelector('[data-kind="' + kind + '"] .store-row'); if (!sec) return;
          var b = sec.querySelector('[data-more]'), have = sec.querySelectorAll('.scard').length;
          sec.insertAdjacentHTML('beforeend', S.store[kind].items.slice(have).map(storeCard).join(''));
          if (b) { sec.appendChild(b); if (S.store[kind].more) { b.disabled = false; b.textContent = 'Ver mais'; } else b.remove(); }
        });
      }
      var lid = t.dataset.install, label = t.textContent;
      t.disabled = true; t.classList.add('busy'); t.textContent = 'Baixando…';
      api('/api/store/install', { method: 'POST', body: { lid: lid } }).then(function (r) {
        markInstalled(lid, r.game_id);
        if (S.store.upd && S.store.upd.items) {          // atualizou pela fileira Melhores/Novos: tira da lista de atualizacoes
          var gone = S.store.upd.items.filter(function (x) { return x.lid_new === lid; });
          S.store.upd.items = S.store.upd.items.filter(function (x) { return x.lid_new !== lid; });
          gone.forEach(function (x) { var c = box.querySelector('[data-upd="' + x.game_id + '"]'); if (c) c.remove(); });
          var pill = box.querySelector('[data-kind=upd] .pill'); if (pill) pill.textContent = S.store.upd.items.length;
          setUpdBadge(S.store.upd.items.length);
        }
        toast(r.status === 'repetido' ? '"' + r.title + '" já estava na biblioteca.' : label === 'Atualizar' ? '"' + r.title + '" foi atualizado. Saves e tempo de jogo continuam.' : '"' + r.title + '" entrou na biblioteca.');
        return loadGames();
      }).catch(function (x) { t.disabled = false; t.classList.remove('busy'); t.textContent = label; toast(x.message); });
    };
    function api_show(term) {
      if (term === shown) return;
      shown = term; ticket++; clearTimeout(timer);
      if (term === null) { box.innerHTML = ''; return; }
      if (term === '') return showHome();
      search(term);
    }
    return { show: function (term) { api_show(term == null ? null : String(term).trim().toLowerCase()); } };
  }

  /* ---------- detalhe do jogo (sheet, arrastavel) ---------- */
  function sheetHtml(g) {
    return '<div class="grab" aria-hidden="true"></div><div class="sheet-head"><img class="cover" alt="" src="/api/games/' + g.id + '/cover?v=' + (g.v || '') + '"><div class="stack"><div id="sh-name">' + nameHtml(g) + '</div>' +
      '<div class="muted small">Tempo jogado: <b>' + fmtTime(g.seconds) + '</b>' + (g.last_played ? ' · último: ' + fmtDate(g.last_played) : '') + '</div>' +
      '<div class="actions"><button class="btn primary" data-play="' + g.id + '">Jogar</button><button class="btn" data-fav="' + g.id + '" aria-pressed="' + g.favorite + '">' + (g.favorite ? '★ Favorito' : '☆ Favoritar') + '</button><a class="btn" href="/api/games/' + g.id + '/download">Baixar</a>' + offBtn(g) + (S.user.is_admin ? '<button class="btn" data-rename="' + g.id + '">Renomear</button>' : '') + '</div></div></div>' +
      '<div class="stack" style="margin-top:1.2rem"><div><div class="eyebrow" style="margin-bottom:.4rem">Status</div><div class="seg" data-statusseg>' + STATUS.map(function (s) { return '<button data-status="' + s[0] + '" aria-pressed="' + (g.status === s[0]) + '">' + s[1] + '</button>'; }).join('') + '</div></div>' +
      '<div><div class="eyebrow" style="margin-bottom:.4rem">Emulador <span class="small">(da sua conta, só este jogo)</span></div><div class="seg" data-coreseg role="group" aria-label="Emulador">' +
        CORE_LIST.map(function (c) { return '<button data-core="' + c[0] + '" aria-pressed="' + ((g.core || 'nativo') === c[0]) + '">' + c[1] + '</button>'; }).join('') + '</div>' +
        '<div class="small" style="margin-top:.35rem">' + (CORE_NOTE[g.core || 'nativo'] || '') + '</div></div>' +
      '<div class="field"><label for="notes">Anotações pessoais</label><textarea id="notes" placeholder="Senhas, controles, onde parou…" maxlength="2000">' + esc(g.notes) + '</textarea></div>' +
      (g.top ? '<div class="top-line">🏆 <b>' + g.top + 'º</b> entre os Melhores da Lexaloffle</div>' : '') +
      (g.tags.filter(function (t) { return TAGS[t]; }).length ? '<div><div class="eyebrow" style="margin-bottom:.4rem">Tags automáticas</div><div class="chips static">' + g.tags.filter(function (t) { return TAGS[t]; }).map(function (t) { return '<span class="chip on">' + TAGS[t] + '</span>'; }).join('') + '</div></div>' : '') +
      '<div id="sh-compat">' + compatHtml(g) + '</div>' +
      '<div><div class="eyebrow" style="margin-bottom:.4rem">Coleções</div><div class="chips" id="sh-cols">' + sheetColls(g) + '</div></div>' +
      '<div class="actions"><button class="btn sm" data-backups="' + g.id + '">Backups do save</button></div><div id="bk"></div></div>';
  }
  /* modo offline (passo 3): guardar o jogo neste aparelho */
  var OFF_BUSY = {};
  function fmtSize(b) { return b >= 1048576 ? (b / 1048576).toFixed(1).replace('.', ',') + ' MB' : Math.max(1, Math.round(b / 1024)) + ' KB'; }
  /* botao junto de Jogar/Favoritar/Baixar (pedido do Igor): "Offline" guarda; "✓ Offline" ja esta guardado (toque de novo apaga) */
  var OFF_SVG = '<svg class="bi" viewBox="0 0 24 24" aria-hidden="true"><path d="M12 4v11m-4.5-4.5L12 15l4.5-4.5M5 19.5h14"/></svg>';
  function offBtn(g) {
    var O = window.PicoOffline, it = O.list()[g.id], busy = OFF_BUSY[g.id];
    var tip = !O.supported() ? 'Só funciona no endereço https do PicoCluster' : it ? 'Guardado neste aparelho em ' + fmtDate(Math.round(it.at / 1000)) + ' (' + fmtSize(it.size) + '). Abre sem internet em qualquer emulador. Toque para apagar a cópia.'
      : 'Guardar neste aparelho para jogar sem internet';
    return '<button class="btn off-btn" data-offline="' + g.id + '" aria-pressed="' + (!!it && !busy) + '" title="' + esc(tip) + '"' + (busy ? ' disabled' : '') + '>' +
      (busy ? (busy === 'baixando' ? 'Guardando…' : 'Apagando…') : (it ? '✓ Offline' : OFF_SVG + 'Offline')) + '</button>';
  }
  /* jogos guardados antes de valer para os 3 emuladores: guarda de novo, sozinho, quando houver internet */
  function offUpgrade() {
    var O = window.PicoOffline, l = O.list(); if (!O.online() || !O.supported()) return;
    S.games.forEach(function (g) {
      if (!l[g.id] || l[g.id].todos || OFF_BUSY[g.id]) return;
      OFF_BUSY[g.id] = 'baixando'; offRefresh(g.id);
      O.download(g).catch(function () {}).then(function () { delete OFF_BUSY[g.id]; offRefresh(g.id); });
    });
  }
  function offRefresh(gid) {
    var b = document.querySelector('#sheet [data-offline]'), g = gameById(gid); if (b && S.sheetId === gid && g) b.outerHTML = offBtn(g);
    var cd = document.querySelector('.card[data-game="' + gid + '"]'); if (cd && g) cd.outerHTML = card(g);
  }
  function offToggle(gid) {
    var g = gameById(gid), O = window.PicoOffline; if (!g || OFF_BUSY[g.id]) return;
    if (!O.supported()) return toast('O modo offline só funciona no endereço https do PicoCluster (o navegador exige).');
    if (!O.isOn(g.id)) {
      if (!O.online()) return toast('Sem internet agora. Toque em Offline quando a conexão voltar.');
      OFF_BUSY[g.id] = 'baixando'; offRefresh(g.id);
      O.download(g).then(function (size) { delete OFF_BUSY[g.id]; offRefresh(g.id); toast('“' + g.title + '” guardado neste aparelho (' + fmtSize(size) + '). Abre sem internet.'); })
        .catch(function (x) { delete OFF_BUSY[g.id]; offRefresh(g.id); toast('Não consegui guardar: ' + x.message); });
    } else {
      OFF_BUSY[g.id] = 'apagando'; offRefresh(g.id);
      O.remove(g.id).then(function () { delete OFF_BUSY[g.id]; offRefresh(g.id); toast('Cópia apagada deste aparelho.'); });
    }
  }
  addEventListener('offline', function () { toast('Sem internet. Os jogos guardados neste aparelho continuam abrindo.'); });
  function compatHtml(g) {
    var c = compatOf(g), L = COMPAT[c.level];
    var h = '<div class="eyebrow" style="margin-bottom:.4rem">Compatibilidade · ' + CORE_NAME[g.core || 'nativo'] + '</div><div class="compat-now"><span class="face" aria-hidden="true">' + L[0] + '</span><div><b>' + L[1] + '</b>' +
      (c.note ? '<div class="small">' + esc(c.note) + '</div>' : '') + (c.by ? '<div class="small">avaliado por ' + esc(c.by) + ' em ' + fmtDate(c.at) + '</div>' : '') + '</div></div>';
    if (S.user.can_rate) {
      h += '<div class="chips" style="margin-top:.6rem" role="group" aria-label="Avaliar compatibilidade">' + ['perfeito', 'falhas', 'nao_funciona', 'nao_testado'].map(function (l) {
        return '<button class="chip" data-compat="' + l + '" aria-pressed="' + (c.level === l) + '">' + COMPAT[l][0] + ' ' + COMPAT[l][1] + '</button>';
      }).join('') + '</div><input type="text" id="compat-note" maxlength="200" placeholder="Observação (opcional): ex. áudio estala, tela pisca" value="' + esc(c.note || '') + '" style="margin-top:.5rem">';
    }
    return h;
  }
  function saveCompat(g, level, note) {
    return api('/api/games/' + g.id + '/compat', { method: 'PUT', body: { core: g.core || 'nativo', level: level, note: note } })
      .then(function (r) { g.compat = r.compat; var box = $('#sh-compat'); if (box) { box.innerHTML = compatHtml(g); } var cd = document.querySelector('.card[data-game="' + g.id + '"]'); if (cd) cd.outerHTML = card(g); })
      .catch(function (x) { toast(x.message); });
  }
  function sheetColls(g) {
    return S.colls.map(function (c) { var on = c.games.indexOf(g.id) >= 0; return '<button class="chip col" data-coltoggle="' + c.id + '" aria-pressed="' + on + '">' + (on ? '✓ ' : '') + esc(c.name) + '</button>'; }).join('') +
      '<button class="chip add" data-newcollfor="' + g.id + '">+ Nova coleção</button>';
  }
  function nameHtml(g) {
    return '<div class="eyebrow">Cartucho PICO-8' + (g.manual ? ' · nome definido pelo admin' : '') + '</div><h2 id="sh-t">' + esc(g.title) + '</h2>' +
      (g.author ? '<div class="byline">por ' + esc(g.author) + '</div>' : '');
  }
  function renameForm(g) {
    return '<form id="ren" class="stack" style="gap:.55rem"><div class="eyebrow">Renomear cartucho</div>' +
      '<div class="field" style="margin:0"><label for="ren-t">Título</label><input id="ren-t" type="text" maxlength="80" value="' + esc(g.title) + '" required></div>' +
      '<div class="field" style="margin:0"><label for="ren-a">Autor</label><input id="ren-a" type="text" maxlength="60" value="' + esc(g.author || '') + '" placeholder="Opcional"></div>' +
      '<div class="err" id="ren-e" role="alert" style="margin:0;min-height:0"></div><div class="actions"><button class="btn primary sm" type="submit">Salvar</button>' +
      '<button class="btn sm" type="button" data-rencancel="' + g.id + '">Cancelar</button>' +
      (g.manual ? '<button class="btn ghost sm" type="button" data-renauto="' + g.id + '">Usar nome automático</button>' : '') + '</div></form>';
  }
  function applyRename(g, r) {
    g.title = r.title; g.author = r.author; g.manual = r.manual;
    $('#sh-name').innerHTML = nameHtml(g);
    var c = document.querySelector('.card[data-game="' + g.id + '"]');
    if (c) c.outerHTML = card(g);
    toast(r.manual ? 'Nome salvo.' : 'Voltou ao nome automático.');
  }
  function openSheet(id) {
    var g = gameById(id);
    if (!g) { return loadGames().then(function () { if (gameById(id)) openSheet(id); else go('#/biblioteca'); }); }
    closeSheet(true); S.sheetId = id;
    var layer = $('#layer');
    layer.insertAdjacentHTML('beforeend', '<div class="scrim" id="scrim"></div><div class="sheet glass glass-thick" id="sheet" role="dialog" aria-modal="true" aria-labelledby="sh-t">' + sheetHtml(g) + '</div>');
    var sh = $('#sheet'), sc = $('#scrim');
    requestAnimationFrame(function () { requestAnimationFrame(function () { sh.classList.add('on'); sc.classList.add('on'); }); });
    sc.onclick = function () { dismissSheet(); };
    attachDrag(sh);
    var notes = $('#notes'), t;
    notes.oninput = function () { clearTimeout(t); t = setTimeout(function () { api('/api/games/' + id + '/state', { method: 'PUT', body: { notes: notes.value } }).then(function () { g.notes = notes.value; }).catch(function (e) { toast(e.message); }); }, 600); };
    sh.focus && sh.setAttribute('tabindex', '-1');
  }
  function closeSheet(now) {
    var sh = $('#sheet'), sc = $('#scrim'); S.sheetId = null;
    if (sh) { if (now) { sh.remove(); } else { sh.classList.remove('on'); setTimeout(function () { sh.remove(); }, 450); } }
    if (sc) { if (now) sc.remove(); else { sc.classList.remove('on'); setTimeout(function () { sc.remove(); }, 400); } }
  }
  function dismissSheet() { var back = (route().name === 'jogo') ? '#/biblioteca' : null; closeSheet(false); if (back) { history.replaceState(null, '', back); onRoute(); } }
  /* arrastar para baixo: acompanha o dedo 1:1, usa a velocidade para projetar o ponto de parada (APPLE.md, secoes 2, 5, 6) */
  function attachDrag(sh) {
    var grab = $('.grab', sh), y0 = 0, dy = 0, hist = [], drag = false;
    if (!grab || matchMedia('(min-width: 900px)').matches) return;
    grab.onpointerdown = function (e) { drag = true; y0 = e.clientY; dy = 0; hist = [[performance.now(), e.clientY]]; grab.setPointerCapture(e.pointerId); sh.style.transition = 'none'; };
    grab.onpointermove = function (e) {
      if (!drag) return; dy = e.clientY - y0; hist.push([performance.now(), e.clientY]); if (hist.length > 6) hist.shift();
      var off = dy < 0 ? -(Math.abs(dy) * .55 * 120) / (120 + .55 * Math.abs(dy)) : dy; // elastico acima do topo
      sh.style.transform = 'translate(-50%,' + off + 'px)';
    };
    grab.onpointerup = grab.onpointercancel = function () {
      if (!drag) return; drag = false;
      var a = hist[0], b = hist[hist.length - 1], v = b && a && b[0] > a[0] ? (b[1] - a[1]) / (b[0] - a[0]) * 1000 : 0;
      var proj = dy + (v / 1000) * .998 / (1 - .998);               // projecao de Apple
      var close = proj > sh.offsetHeight * .4;
      var from = dy < 0 ? 0 : dy;
      sh.style.transition = ''; sh.style.transform = '';
      var to = close ? sh.offsetHeight + 40 : 0;
      var anim = sh.animate([{ transform: 'translate(-50%,' + from + 'px)' }, { transform: 'translate(-50%,' + to + 'px)' }], { duration: close ? 320 : 460, easing: 'cubic-bezier(.22,1,.36,1)', fill: 'forwards' });
      anim.onfinish = function () { if (close) { anim.cancel(); dismissSheet(); closeSheet(true); } else { anim.cancel(); } };
    };
  }

  /* ---------- jogar ---------- */
  function startPlay(id) {
    var g = gameById(id); if (!g) { go('#/biblioteca'); return; }
    closeSheet(true);
    window.PicoMusic.pause();
    window.PicoPlayer.start(g, function () { history.replaceState(null, '', '#/jogo/' + id); onRoute(); stars.sync(); scene.sync(); window.PicoMusic.resume(); });
    stars.sync(); scene.sync();
  }

  /* ---------- enviar cartuchos (so admin) ---------- */
  var ST_LABEL = { adicionado: ['ok', 'adicionado'], repetido: ['', 'já estava na biblioteca'], invalido: ['bad', 'não é cartucho'] };
  function openUpload() {
    var m = document.createElement('div'); m.className = 'modal'; m.id = 'upm';
    m.innerHTML = '<div class="box glass glass-thick upbox" role="dialog" aria-modal="true" aria-labelledby="up-t"><h2 id="up-t">Adicionar cartuchos</h2>' +
      '<p class="muted" style="margin:.4rem 0 1rem">Arquivos <b>.p8</b>, <b>.p8.png</b> ou um <b>.zip</b> com vários. Vão para a pasta de cartuchos (a mesma do RomM). Nada é sobrescrito e cópias repetidas são ignoradas.</p>' +
      '<label class="drop" id="drop"><input type="file" id="upf" multiple accept=".p8,.png,.zip" hidden><span class="drop-i" aria-hidden="true">⬆</span><b>Arraste os arquivos aqui</b><span class="small">ou toque para escolher</span></label>' +
      '<div id="upr" class="upr"></div><div class="actions" style="margin-top:1rem;justify-content:flex-end"><button class="btn" data-upclose="1">Fechar</button></div></div>';
    document.body.appendChild(m);
    api('/api/admin/can-upload').then(function (r) { if (!r.ok) $('#upr').innerHTML = '<p class="err">A pasta de cartuchos está somente leitura. Rode o instalador novo para liberar o envio.</p>'; });
    var drop = $('#drop'), inp = $('#upf');
    inp.onchange = function () { if (inp.files.length) sendFiles(inp.files); inp.value = ''; };
    ['dragenter', 'dragover'].forEach(function (ev) { drop.addEventListener(ev, function (e) { e.preventDefault(); drop.classList.add('over'); }); });
    ['dragleave', 'drop'].forEach(function (ev) { drop.addEventListener(ev, function (e) { e.preventDefault(); drop.classList.remove('over'); }); });
    drop.addEventListener('drop', function (e) { if (e.dataTransfer && e.dataTransfer.files.length) sendFiles(e.dataTransfer.files); });
    m.addEventListener('click', function (e) { if (e.target === m || e.target.closest('[data-upclose]')) closeUpload(); });
  }
  function closeUpload() { var m = $('#upm'); if (m) m.remove(); if (route().name === 'biblioteca') onRoute(); }
  function sendFiles(list) {
    var fd = new FormData(), n = 0;
    Array.prototype.forEach.call(list, function (f) { fd.append('files', f, f.name); n++; });
    var out = $('#upr'); out.innerHTML = '<div class="small" style="display:flex;align-items:center;gap:.6rem"><div class="spin" style="width:20px;height:20px;margin:0;border-color:var(--fill);border-top-color:var(--accent)"></div>Enviando ' + n + ' arquivo(s)…</div>';
    fetch('/api/admin/upload', { method: 'POST', body: fd, headers: { 'X-PC': '1' }, credentials: 'same-origin' })
      .then(function (r) { return r.json().then(function (j) { if (!r.ok) throw new Error(j.error || ('Erro ' + r.status)); return j; }); })
      .then(function (j) {
        out.innerHTML = '<div class="list glass" style="margin-top:.8rem">' + (j.results.length ? j.results.map(function (x) {
          var L = ST_LABEL[x.status] || ['', x.status];
          return '<div class="li"><span class="upn">' + esc(x.title || x.name) + '</span><span class="pill ' + L[0] + '">' + L[1] + '</span></div>';
        }).join('') : '<div class="li muted">Nenhum cartucho encontrado nesses arquivos.</div>') + '</div>';
        if (j.added) toast(j.added + ' cartucho(s) adicionado(s).');
        return loadGames();
      }).catch(function (x) { out.innerHTML = '<p class="err">' + esc(x.message) + '</p>'; });
  }

  /* ---------- admin ---------- */
  function viewAdmin(page) {
    if (!S.user.is_admin) return go('#/lobby');
    page.innerHTML = '<div class="page-head"><div><div class="eyebrow">Administração</div><h1>Admin</h1></div></div><div class="muted">Carregando…</div>';
    Promise.all([api('/api/admin/users'), api('/api/admin/status')]).then(function (r) {
      if (route().name !== 'admin') return;
      var U = r[0], st = r[1];
      var ok = function (b) { return '<span class="pill ' + (b ? 'ok' : 'bad') + '">' + (b ? 'ok' : 'faltando') + '</span>'; };
      page.innerHTML = '<div class="page-head"><div><div class="eyebrow">Administração</div><h1>Admin</h1></div></div>' +
        '<section><h2 style="margin-bottom:.8rem">Usuários</h2><div class="list glass">' + U.users.map(function (u) {
          return '<div class="li"><div><b>' + esc(u.username) + '</b> ' + (u.is_admin ? '<span class="pill">admin</span> ' : '') + (u.curator ? '<span class="pill">curador</span> ' : '') + (u.store && !u.is_admin ? '<span class="pill">loja</span> ' : '') + (u.active ? '' : '<span class="pill bad">inativo</span>') + '</div><div class="actions">' +
            '<button class="btn sm" data-uadmin="' + u.id + '" data-v="' + (u.is_admin ? 0 : 1) + '">' + (u.is_admin ? 'Remover admin' : 'Tornar admin') + '</button>' +
            (u.is_admin ? '' : '<button class="btn sm" data-ustore="' + u.id + '" data-v="' + (u.store ? 0 : 1) + '">' + (u.store ? 'Tirar Loja' : 'Liberar Loja') + '</button>') +
            (u.is_admin ? '' : '<button class="btn sm" data-ucur="' + u.id + '" data-v="' + (u.curator ? 0 : 1) + '">' + (u.curator ? 'Remover curador' : 'Tornar curador') + '</button>') +
            '<button class="btn sm" data-uactive="' + u.id + '" data-v="' + (u.active ? 0 : 1) + '">' + (u.active ? 'Inativar' : 'Ativar') + '</button>' +
            '<button class="btn sm" data-upass="' + u.id + '" data-n="' + esc(u.username) + '">Nova senha</button></div></div>';
        }).join('') + '</div>' +
        '<form class="glass" id="newu" style="margin-top:14px;padding:16px;border-radius:var(--r-md)"><h3 style="margin-bottom:.7rem">Criar usuário</h3><div class="field"><label for="nu">Usuário</label><input id="nu" type="text" autocapitalize="none" required></div><div class="field"><label for="np">Senha inicial</label><input id="np" type="password" autocomplete="new-password" required></div><label class="switch" style="margin-bottom:.6rem"><input type="checkbox" id="na"><span>Administrador</span></label><label class="switch" style="margin-bottom:.6rem"><input type="checkbox" id="ns"><span>Loja <span class="small">(pode baixar cartuchos da Lexaloffle)</span></span></label><label class="switch" style="margin-bottom:.9rem"><input type="checkbox" id="nc"><span>Curador <span class="small">(avalia a compatibilidade dos jogos; não mexe em usuários nem senhas)</span></span></label><div class="err" id="nerr"></div><button class="btn primary" type="submit">Criar</button></form></section>' +
        '<section><h2 style="margin-bottom:.8rem">Cadastro</h2><div class="list glass"><div class="li"><div><b>Cadastro aberto</b><div class="small">Quando ligado, qualquer pessoa com acesso ao serviço pode criar a própria conta na tela de login.</div></div><label class="switch"><input type="checkbox" id="so"' + (U.signup_open ? ' checked' : '') + ' aria-label="Cadastro aberto"></label></div></div></section>' +
        '<section><h2 style="margin-bottom:.8rem">Biblioteca e PICO-8</h2><div class="list glass">' +
        '<div class="li"><span>Binário <code>pico8</code>' + (st.pico8_version ? ' <span class="pill">' + esc(st.pico8_version) + '</span>' : '') + '</span>' + ok(st.pico8) + '</div><div class="li"><span><code>pico8.dat</code></span>' + ok(st.pico8_dat) + '</div>' +
        '<div class="li"><span>Pasta de cartuchos</span>' + ok(st.carts_dir_ok) + '</div><div class="li"><span>Jogos na biblioteca</span><b>' + st.games + '</b></div>' +
        '<div class="li"><span>Jogos exportados (cache)</span><b>' + st.exports + ' · ' + (st.exports_bytes / 1048576).toFixed(1) + ' MB</b></div></div>' +
        '<div class="actions" style="margin-top:12px"><button class="btn" id="scan">Atualizar biblioteca</button><button class="btn" id="clear">Limpar cache de exportação</button></div></section>';
    }).catch(function (e) { page.innerHTML = emptyMsg(esc(e.message)); });
  }

  function confirmBox(title, text, ok) {
    return new Promise(function (res) {
      var m = document.createElement('div'); m.className = 'modal';
      m.innerHTML = '<div class="box glass glass-thick" role="alertdialog" aria-modal="true"><h2>' + esc(title) + '</h2><p class="muted">' + esc(text) + '</p><div class="actions"><button class="btn danger" id="cf-ok">' + esc(ok) + '</button><button class="btn" id="ask-c">Cancelar</button></div></div>';
      document.body.appendChild(m); $('#ask-c', m).focus();
      $('#cf-ok', m).onclick = function () { m.remove(); res(true); };
      $('#ask-c', m).onclick = function () { m.remove(); res(false); };
    });
  }
  function askText(title, type, ok) {
    return new Promise(function (res) {
      var m = document.createElement('div'); m.className = 'modal';
      m.innerHTML = '<form class="box glass glass-thick"><h2>' + esc(title) + '</h2><div class="field" style="margin-top:1rem"><input type="' + type + '" id="ask" autocomplete="new-password" required></div><div class="actions"><button class="btn primary" type="submit">' + esc(ok || 'OK') + '</button><button class="btn" type="button" id="ask-c">Cancelar</button></div></form>';
      document.body.appendChild(m); $('#ask', m).focus();
      $('form', m).onsubmit = function (e) { e.preventDefault(); var v = $('#ask', m).value; m.remove(); res(v); };
      $('#ask-c', m).onclick = function () { m.remove(); res(null); };
    });
  }

  /* ---------- ajustes ---------- */
  function viewSettings(page) {
    var P = window.PicoPlayer, d = P.dev, p = S.prefs || {};
    var seg = function (key, opts, cur) { return '<div class="seg" data-dev="' + key + '">' + opts.map(function (o) { return '<button data-v="' + o[0] + '" aria-pressed="' + (String(cur) === String(o[0])) + '">' + o[1] + '</button>'; }).join('') + '</div>'; };
    page.innerHTML = '<div class="page-head"><div><div class="eyebrow">' + esc(S.user.username) + '</div><h1>Ajustes</h1></div></div>' +
      '<section><h2 style="margin-bottom:.8rem">Aparência <span class="small">(da sua conta)</span></h2><div class="swatches" id="themes">' + THEMES.map(function (t) { return '<button class="swatch sw-' + t[0] + '" data-pick="' + t[0] + '" aria-pressed="' + ((p.theme || 'preto') === t[0]) + '"><i></i>' + t[1] + '</button>'; }).join('') + '</div>' +
      '<div class="list glass" style="margin-top:14px"><div class="li"><span>Reduzir transparência</span><label class="switch"><input type="checkbox" id="rt"' + (p.reduce_transparency ? ' checked' : '') + ' aria-label="Reduzir transparência"></label></div>' +
      '<div class="li"><div><span>Música dos cartuchos no fundo</span><div class="small">Toca uma música de um jogo da biblioteca; começa no primeiro toque.</div></div><label class="switch"><input type="checkbox" id="mus"' + (p.music === false ? '' : ' checked') + ' aria-label="Música dos cartuchos no fundo"></label></div>' +
      '<div class="li"><span>Reduzir movimento (pausa as estrelas e animações)</span><label class="switch"><input type="checkbox" id="rm"' + (p.reduce_motion ? ' checked' : '') + ' aria-label="Reduzir movimento"></label></div></div></section>' +
      '<section><h2 style="margin-bottom:.2rem">Controles na tela <span class="small">(só neste aparelho)</span></h2><p class="muted" style="margin:0 0 .8rem">Cada aparelho guarda o próprio estilo, tamanho e opacidade.</p><div class="list glass">' +
      '<div class="li"><span>Mostrar controles</span>' + seg('ctl', [['auto', 'Automático'], ['on', 'Ligado'], ['off', 'Desligado']], d.ctl) + '</div>' +
      '<div class="li"><span>Direcional</span>' + seg('stick', [['dpad', 'D-pad'], ['analog', 'Analógico']], d.stick) + '</div>' +
      '<div class="li"><div><span>Botões turbo</span><div class="small">Oᵗ e Xᵗ apertam sozinhos ~10 vezes por segundo enquanto você segura.</div></div>' + seg('turbo', [['off', 'Desligado'], ['add', 'O, X + turbo'], ['only', 'Só turbo']], d.turbo) + '</div>' +
      '<div class="li"><div><span>Filtro de imagem</span><div class="small">Muda o visual do jogo: TV, só as linhas da TV, TV antiga com cor borrada e chuvisco, pixels arredondados (Suave HD capricha mais e pesa mais no celular), tela de portátil, Game Boy verde ou brilho nas partes claras.</div></div>' + seg('filter', [['none', 'Nenhum'], ['crt', 'CRT'], ['lines', 'Só linhas'], ['ntsc', 'TV antiga'], ['smooth', 'Suave'], ['xbr', 'Suave HD'], ['lcd', 'LCD'], ['gb', 'Game Boy'], ['bloom', 'Brilho']], d.filter) + '</div>' +
      '<div class="li"><span>Estilo</span>' + seg('style', [['transparente', 'Vidro transparente'], ['translucido', 'Vidro translúcido']], d.style) + '</div>' +
      '<div class="li"><span>Tamanho</span><input type="range" min="0.7" max="1.5" step="0.05" value="' + d.scale + '" data-range="scale" aria-label="Tamanho dos controles"></div>' +
      '<div class="li"><span>Opacidade</span><input type="range" min="0.3" max="1" step="0.05" value="' + d.opacity + '" data-range="opacity" aria-label="Opacidade dos controles"></div>' +
      '<div class="li"><div><span>Inverter O e X</span><div class="small">Troca os dois botões de lugar na tela.</div></div><label class="switch"><input type="checkbox" data-chk="swap"' + (d.swap ? ' checked' : '') + ' aria-label="Inverter O e X"></label></div>' +
      '<div class="li"><span>Vibração ao tocar</span><label class="switch"><input type="checkbox" data-chk="haptic"' + (d.haptic ? ' checked' : '') + ' aria-label="Vibração ao tocar"></label></div>' +
      '<div class="li"><div><span>Força da vibração</span><div class="small">Alguns celulares não sentem toques muito curtos.</div></div>' + seg('hapticMs', [['15', 'Leve'], ['30', 'Média'], ['60', 'Forte']], d.hapticMs) + '</div>' +
      '<div class="li"><div><span>Testar vibração</span><div class="small" id="hapt-res" role="status">Toque para o celular vibrar 3 vezes.</div></div><button class="btn" data-haptest>Testar</button></div>' +
      '<div class="li"><div><span>Atalho do controle para abrir o menu no jogo</span><div class="small">Fora do jogo: direcional move, A escolhe, B volta, LB e RB trocam de aba.</div></div>' +
      seg('menuKey', [['select_start', 'Select + Start'], ['home', 'Botão Home'], ['hold_select', 'Segurar Select']], d.menuKey) + '</div>' +
      '<div class="li"><div><span>Manter a tela acesa durante o jogo</span><div class="small">Útil jogando com controle, sem tocar na tela.</div></div><label class="switch"><input type="checkbox" data-chk="awake"' + (d.awake ? ' checked' : '') + ' aria-label="Manter a tela acesa durante o jogo"></label></div></div></section>' +
      '<section><h2 style="margin-bottom:.2rem">Controles físicos <span class="small">(só neste aparelho)</span></h2><p class="muted" style="margin:0 0 .8rem">O 1º controle é o jogador 1 e o 2º é o jogador 2. Se algum botão estiver trocado, configure os botões: fica salvo para esse modelo de controle.</p><div id="padlist"></div></section>' +
      '<section><h2 style="margin-bottom:.8rem">Minhas coleções</h2>' + (S.colls.length ? '<div class="list glass">' + S.colls.map(function (c) {
        return '<div class="li"><div><b>' + esc(c.name) + '</b> <span class="small">' + c.games.length + ' jogo(s)</span></div><div class="actions"><button class="btn sm" data-colren="' + c.id + '">Renomear</button><button class="btn sm" data-coldel="' + c.id + '">Apagar</button></div></div>';
      }).join('') + '</div>' : '<div class="empty glass">Nenhuma coleção ainda. Crie na aba Jogos ou na tela de um jogo.</div>') + '</section>' +
      '<section><h2 style="margin-bottom:.8rem">Conta</h2><form class="glass" id="pw" style="padding:16px;border-radius:var(--r-md)"><h3 style="margin-bottom:.7rem">Trocar senha</h3><div class="field"><label for="po">Senha atual</label><input id="po" type="password" autocomplete="current-password" required></div><div class="field"><label for="pn">Nova senha</label><input id="pn" type="password" autocomplete="new-password" required></div><div class="err" id="pe"></div><button class="btn primary" type="submit">Trocar senha</button></form>' +
      '<div class="actions" style="margin-top:12px"><a class="btn" href="/api/me/saves.zip">Baixar meus saves (ZIP)</a><button class="btn danger" id="out">Sair</button></div></section>';
    refreshPads();
  }

  /* ---------- controles fisicos: lista em Ajustes, assistente para configurar botoes, jogadores ---------- */
  /* botoes do PICO-8 sao O (bolinha) e X, nao A e B: desenhados em SVG para ficarem iguais em qualquer aparelho */
  var PICO_GLYPH = window.PICO_GLYPH = { o: '<svg class="pg" viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="7.2"/></svg>',
    x: '<svg class="pg" viewBox="0 0 24 24" aria-hidden="true"><path d="M6.6 6.6l10.8 10.8M17.4 6.6L6.6 17.4"/></svg>' };
  var PAD_STEPS = [['up', 'Cima', '▲'], ['down', 'Baixo', '▼'], ['left', 'Esquerda', '◀'], ['right', 'Direita', '▶'],
    ['o', 'Botão 🅾️ (O do PICO-8; confirma nos menus)', 'O'], ['x', 'Botão ❎ (X do PICO-8; volta nos menus)', 'X'],
    ['ot', 'Turbo 🅾️ (aperta sozinho; LT no padrão)', 'Oᵗ', 1], ['xt', 'Turbo ❎ (aperta sozinho; RT no padrão)', 'Xᵗ', 1],
    ['start', 'Start (pausa)', '▶︎'], ['select', 'Select', '⧉', 1], ['lb', 'LB (aba anterior)', 'LB', 1], ['rb', 'RB (próxima aba)', 'RB', 1], ['home', 'Home', '⌂', 1]];
  function padListHtml() {
    var pads = window.PicoPads.list(), P = window.PicoPlayer;
    if (!pads.length) return '<div class="empty glass small">Nenhum controle conectado. Ligue o controle e aperte qualquer botão nele (o navegador só mostra o controle depois de um botão apertado).</div>';
    return '<div class="list glass">' + pads.map(function (gp, i) {
      var cus = window.PicoPads.custom(gp);
      return '<div class="li"><div><span class="pl-tag">J' + (i + 1) + '</span> <b>' + esc(window.PicoPads.name(gp)) + '</b><div class="small">' + (cus ? 'Botões configurados neste aparelho' : 'Botões no padrão') + '</div></div>' +
        '<div class="actions"><button class="btn sm primary" data-padcfg="' + gp.index + '">Configurar botões</button>' + (cus ? '<button class="btn sm" data-padreset="' + gp.index + '">Voltar ao padrão</button>' : '') + '</div></div>';
    }).join('') + (pads.length >= 2 ? '<div class="li"><span>Trocar jogador 1 e jogador 2</span><label class="switch"><input type="checkbox" id="padswap"' + (P.dev.swapPlayers ? ' checked' : '') + ' aria-label="Trocar jogador 1 e jogador 2"></label></div>' : '') + '</div>';
  }
  function refreshPads() { var el = $('#padlist'); if (el) el.innerHTML = padListHtml(); if (hmOpen()) { if (HM.page === 'main') tilesMenu(); else if (HM.page === 'players') $('#hm-body').innerHTML = pageHtml('players'); } }
  ['gamepadconnected', 'gamepaddisconnected'].forEach(function (ev) { window.addEventListener(ev, function () { setTimeout(refreshPads, 50); }); });
  function gpByIndex(ix) { var gps = navigator.getGamepads ? navigator.getGamepads() : []; for (var i = 0; i < gps.length; i++) if (gps[i] && gps[i].index === ix) return gps[i]; return null; }
  /* Assistente: pede um botao por vez. Le o controle escolhido; vale o que MUDOU em relacao a como ele estava parado (alguns
     gatilhos ficam em -1 parados). Espera soltar antes do proximo. Os opcionais tem "Pular" (fica o padrao). */
  function padWizard(ix) {
    var gp0 = gpByIndex(ix); if (!gp0) return;
    var id = gp0.id, rec = {}, step = 0, base = null, waitRelease = true, raf = 0;
    window.__padWizard = true;
    var md = document.createElement('div'); md.className = 'modal'; md.id = 'padwiz';
    md.innerHTML = '<div class="box glass glass-thick" role="dialog" aria-label="Configurar botões"><div class="eyebrow">' + esc(window.PicoPads.name(gp0)) + '</div><h2 style="margin:.2rem 0 .8rem">Configurar botões</h2>' +
      '<div class="pw-dots" aria-hidden="true">' + PAD_STEPS.map(function () { return '<i></i>'; }).join('') + '</div>' +
      '<div class="pw-ask"><span class="pw-key"></span><div><div class="small">Aperte no controle:</div><div class="pw-name"></div></div></div>' +
      '<div class="actions" style="margin-top:1rem"><button class="btn" id="pw-skip">Pular</button><button class="btn" id="pw-cancel">Cancelar</button></div></div>';
    document.body.appendChild(md);
    function snap(gp) { return { b: gp.buttons.map(function (x) { return x.pressed || x.value > 0.5; }), a: gp.axes.slice() }; }
    function show() {
      var st = PAD_STEPS[step];
      $('.pw-key', md).textContent = st[2]; $('.pw-name', md).textContent = st[1] + (st[3] ? ' (opcional)' : '');
      $('#pw-skip', md).style.display = st[3] ? '' : 'none';
      $$('.pw-dots i', md).forEach(function (d, i) { d.className = i < step ? 'done' : i === step ? 'cur' : ''; });
    }
    function finish(save) {
      cancelAnimationFrame(raf); md.remove(); setTimeout(function () { window.__padWizard = false; }, 300);
      if (save) { window.PicoPads.saveMap(id, rec); toast('Botões configurados para este controle.'); }
      refreshPads();
    }
    function next() { step++; waitRelease = true; if (step >= PAD_STEPS.length) return finish(true); show(); }
    function tick() {
      var gp = gpByIndex(ix); if (!gp) { toast('O controle desconectou.'); return finish(false); }
      var now = snap(gp);
      if (!base) base = now;
      var changed = null;
      now.b.forEach(function (p, i) { if (p && !base.b[i] && !changed) changed = { b: i }; });
      if (!changed) now.a.forEach(function (v, i) { var d = v - (base.a[i] || 0); if (Math.abs(d) > 0.6 && !changed) changed = { a: i, s: d > 0 ? 1 : -1 }; });
      if (waitRelease) { if (!changed) waitRelease = false; }
      else if (changed) { rec[PAD_STEPS[step][0]] = [changed]; window.PicoPlayer.buzzTap && window.PicoPlayer.buzzTap(); next(); }
      raf = requestAnimationFrame(tick);
    }
    $('#pw-skip', md).onclick = function () { next(); };
    $('#pw-cancel', md).onclick = function () { finish(false); };
    show(); raf = requestAnimationFrame(tick);
  }

  /* ---------- cliques (delegacao) ---------- */
  document.addEventListener('click', function (e) {
    var t = e.target.closest('[data-go],[data-game],[data-play],[data-offline],[data-fav],[data-status],[data-core],[data-backups],[data-restore],[data-rename],[data-rencancel],[data-renauto],[data-upload],[data-coltoggle],[data-newcollfor],[data-colren],[data-coldel],[data-compat],[data-ucur],[data-ustore],[data-pick],[data-dev] button,[data-uadmin],[data-uactive],[data-upass],[data-padcfg],[data-padreset],[data-haptest],#scan,#clear,#out,[data-pl]');
    if (!t) return;
    var D = t.dataset, P = window.PicoPlayer;
    if (D.go) return go('#/' + D.go);
    if (D.game && !t.closest('.player')) return go('#/jogo/' + D.game);
    if (D.play) return go('#/jogar/' + D.play);
    if (D.offline) return offToggle(D.offline);
    if (D.fav) { var g = gameById(D.fav); api('/api/games/' + g.id + '/state', { method: 'PUT', body: { favorite: !g.favorite } }).then(function () { g.favorite = !g.favorite; $('#sheet').innerHTML = sheetHtml(g); attachDrag($('#sheet')); }).catch(function (x) { toast(x.message); }); return; }
    if (D.core && t.closest('[data-coreseg]')) {
      var gk = gameById(S.sheetId), prevCore = gk.core;
      gk.core = D.core; $('#sheet').innerHTML = sheetHtml(gk); attachDrag($('#sheet'));
      return api('/api/games/' + gk.id + '/state', { method: 'PUT', body: { core: D.core } }).then(function () {
        toast(D.core === 'nativo' ? 'Este jogo volta para o PICO-8 oficial.' : 'Este jogo vai abrir no ' + CORE_NAME[D.core] + '.');
        var cd = document.querySelector('.card[data-game="' + gk.id + '"]'); if (cd) cd.outerHTML = card(gk);
        if (Object.keys(window.PicoOffline.list()).length) window.PicoOffline.saveLists();   // a lista guardada no aparelho ja sai com o emulador novo
      }).catch(function (x) {
        var O = window.PicoOffline;
        if (O.isNetErr(x) && O.isOn(gk.id)) {   // sem internet, jogo guardado: troca vale neste aparelho e sobe quando a conexao voltar
          O.queueState(gk.id, { core: D.core });
          var cd2 = document.querySelector('.card[data-game="' + gk.id + '"]'); if (cd2) cd2.outerHTML = card(gk);
          return toast('Sem internet: este jogo vai abrir no ' + CORE_NAME[D.core] + ' neste aparelho. A troca vai para a sua conta quando a conexão voltar.');
        }
        gk.core = prevCore; $('#sheet').innerHTML = sheetHtml(gk); attachDrag($('#sheet')); toast(O.isNetErr(x) ? 'Sem internet: só dá para trocar o emulador de jogos guardados neste aparelho.' : x.message);
      });
    }
    if (D.status !== undefined && t.closest('[data-statusseg]')) { var g2 = gameById(S.sheetId), nv = g2.status === D.status ? '' : D.status; api('/api/games/' + g2.id + '/state', { method: 'PUT', body: { status: nv } }).then(function () { g2.status = nv; $$('[data-statusseg] button').forEach(function (b) { b.setAttribute('aria-pressed', b.dataset.status === nv); }); }).catch(function (x) { toast(x.message); }); return; }
    if (D.upload) return openUpload();
    if (D.haptest !== undefined) {
      var hr = window.PicoPlayer.testHaptic(), out = $('#hapt-res');
      if (out) out.textContent = { aceitou: 'O navegador mandou vibrar. Se não sentiu nada, o celular está segurando: confira o modo silencioso/não perturbe, a economia de bateria e, nas configurações do Android, Som e vibração > Vibração e tato (feedback ao tocar).',
        recusou: 'O navegador recusou a vibração (pode ser bloqueio do próprio navegador ou do modo de economia de bateria).',
        http: 'A vibração só funciona no endereço https do PicoCluster.', ios: 'iPhone e iPad não deixam sites vibrarem.', sem: 'Este navegador não tem vibração.' }[hr];
      return;
    }
    if (D.padcfg !== undefined) return padWizard(+D.padcfg);
    if (D.padreset !== undefined) { var gr0 = gpByIndex(+D.padreset); if (gr0) { window.PicoPads.saveMap(gr0.id, null); toast('Botões de volta ao padrão.'); } return refreshPads(); }
    if (D.compat) { var gq = gameById(S.sheetId), nt = $('#compat-note'); return saveCompat(gq, D.compat, D.compat === 'nao_testado' ? '' : (nt ? nt.value : '')).then(function () { toast(COMPAT[D.compat][0] + ' ' + COMPAT[D.compat][1]); }); }
    if (D.ustore) return api('/api/admin/users/' + D.ustore, { method: 'PATCH', body: { store: D.v === '1' } }).then(function () { onRoute(); }).catch(function (x) { toast(x.message); });
    if (D.ucur) return api('/api/admin/users/' + D.ucur, { method: 'PATCH', body: { curator: D.v === '1' } }).then(function () { onRoute(); }).catch(function (x) { toast(x.message); });
    if (D.coltoggle) {
      var gc = gameById(S.sheetId), cc = S.colls.filter(function (c) { return String(c.id) === D.coltoggle; })[0], on = cc.games.indexOf(gc.id) >= 0;
      return api('/api/collections/' + cc.id + '/games/' + gc.id, { method: on ? 'DELETE' : 'PUT' }).then(loadColls).then(function () { $('#sh-cols').innerHTML = sheetColls(gc); }).catch(function (x) { toast(x.message); });
    }
    if (D.newcollfor) { var gn2 = gameById(D.newcollfor); return newCollection(gn2.id).then(function () { if ($('#sh-cols')) $('#sh-cols').innerHTML = sheetColls(gn2); }); }
    if (D.colren) { var cr = S.colls.filter(function (c) { return String(c.id) === D.colren; })[0];
      return askText('Novo nome para "' + cr.name + '"', 'text', 'Salvar').then(function (v) { if (v) api('/api/collections/' + cr.id, { method: 'PATCH', body: { name: v } }).then(loadColls).then(onRoute).catch(function (x) { toast(x.message); }); }); }
    if (D.coldel) { var cd = S.colls.filter(function (c) { return String(c.id) === D.coldel; })[0];
      return confirmBox('Apagar a coleção "' + cd.name + '"?', 'Os jogos continuam na biblioteca; só a coleção some.', 'Apagar').then(function (ok) { if (ok) api('/api/collections/' + cd.id, { method: 'DELETE' }).then(loadColls).then(onRoute); }); }
    if (D.rename) { var gr = gameById(D.rename); $('#sh-name').innerHTML = renameForm(gr); var it = $('#ren-t'); it.focus(); it.select(); return; }
    if (D.rencancel) { $('#sh-name').innerHTML = nameHtml(gameById(D.rencancel)); return; }
    if (D.renauto) { var ga = gameById(D.renauto); api('/api/admin/games/' + ga.id, { method: 'PATCH', body: { title: '' } }).then(function (r) { applyRename(ga, r); }).catch(function (x) { toast(x.message); }); return; }
    if (D.backups) { api('/api/games/' + D.backups + '/save/backups').then(function (r) { $('#bk').innerHTML = r.backups.length ? '<div class="list glass" style="margin-top:10px">' + r.backups.map(function (b) { return '<div class="li"><span>' + fmtDate(b.updated_at) + '</span><button class="btn sm" data-restore="' + b.id + '" data-g="' + D.backups + '">Restaurar</button></div>'; }).join('') + '</div>' : '<p class="muted small">Ainda não há backups antigos.</p>'; }); return; }
    if (D.restore) { api('/api/games/' + D.g + '/save/restore/' + D.restore, { method: 'POST' }).then(function () { toast('Save restaurado.'); }).catch(function (x) { toast(x.message); }); return; }
    if (D.pick) { $$('#themes .swatch').forEach(function (b) { b.setAttribute('aria-pressed', b === t); }); return savePref('theme', D.pick); }
    var seg = t.closest('[data-dev]');
    if (seg) {
      P.dev[seg.dataset.dev] = t.dataset.v; $$('button', seg).forEach(function (b) { b.setAttribute('aria-pressed', b === t); });
      if (seg.dataset.dev === 'hapticMs') P.buzzTap();   // ja sente a forca escolhida
      if (seg.dataset.dev === 'turbo' && t.dataset.v === 'only') toast('Só turbo não é recomendado para jogos que pedem precisão (plataforma, ritmo, quebra-cabeça).');
      return P.applyDev();
    }
    if (D.uadmin) return api('/api/admin/users/' + D.uadmin, { method: 'PATCH', body: { is_admin: D.v === '1' } }).then(function () { onRoute(); }).catch(function (x) { toast(x.message); });
    if (D.uactive) return api('/api/admin/users/' + D.uactive, { method: 'PATCH', body: { active: D.v === '1' } }).then(function () { onRoute(); }).catch(function (x) { toast(x.message); });
    if (D.upass) return askText('Nova senha para ' + D.n, 'password', 'Salvar').then(function (v) { if (v) api('/api/admin/users/' + D.upass, { method: 'PATCH', body: { password: v } }).then(function () { toast('Senha alterada.'); }).catch(function (x) { toast(x.message); }); });
    if (t.id === 'scan') return api('/api/admin/scan', { method: 'POST' }).then(function (r) { toast(r.novos + ' jogo(s) novo(s).'); return loadGames(); }).then(onRoute).catch(function (x) { toast(x.message); });
    if (t.id === 'clear') return api('/api/admin/clear-cache', { method: 'POST' }).then(function () { toast('Cache limpo.'); onRoute(); });
    if (t.id === 'out') return api('/api/logout', { method: 'POST' }).then(function () { if (window.caches) caches.delete('pc-api-v1').catch(function () {}); S.user = null; S.games = []; boot(); });
    if (D.pl) return playerAct(D.pl, t);
  });
  document.addEventListener('submit', function (e) {
    var f = e.target;
    if (f.id === 'newu') { e.preventDefault(); api('/api/admin/users', { method: 'POST', body: { username: $('#nu').value, password: $('#np').value, is_admin: $('#na').checked, curator: $('#nc').checked, store: $('#ns').checked } }).then(function () { toast('Usuário criado.'); onRoute(); }).catch(function (x) { $('#nerr').textContent = x.message; }); }
    if (f.id === 'ren') { e.preventDefault(); var gn = gameById(S.sheetId); api('/api/admin/games/' + gn.id, { method: 'PATCH', body: { title: $('#ren-t').value, author: $('#ren-a').value } }).then(function (r) { applyRename(gn, r); }).catch(function (x) { $('#ren-e').textContent = x.message; }); return; }
    if (f.id === 'pw') { e.preventDefault(); api('/api/me/password', { method: 'POST', body: { old: $('#po').value, new: $('#pn').value } }).then(function () { toast('Senha alterada.'); f.reset(); $('#pe').textContent = ''; }).catch(function (x) { $('#pe').textContent = x.message; }); }
  });
  document.addEventListener('input', function (e) {
    var t = e.target, P = window.PicoPlayer;
    if (t.dataset && t.dataset.range) { P.dev[t.dataset.range] = parseFloat(t.value); P.applyDev(); }
    if (t.dataset && t.dataset.chk) { P.dev[t.dataset.chk] = t.checked; P.applyDev(); }
    if (t.id === 'rt') savePref('reduce_transparency', t.checked);
    if (t.id === 'rm') savePref('reduce_motion', t.checked);
    if (t.id === 'mus') { savePref('music', t.checked); window.PicoMusic.setEnabled(t.checked); }
    if (t.id === 'm-mouse') window.PicoPlayer.setMouse(t.checked);
    if (t.id === 'padswap') { P.dev.swapPlayers = t.checked; P.applyDev(); refreshPads(); }
    if (t.id === 'so') api('/api/admin/settings', { method: 'PUT', body: { signup_open: t.checked } }).catch(function (x) { toast(x.message); });
  });
  document.addEventListener('change', function (e) {
    if (e.target.id === 'compat-note') { var g = gameById(S.sheetId), c = compatOf(g); if (c.level !== 'nao_testado' && e.target.value.trim() !== (c.note || '')) saveCompat(g, c.level, e.target.value).then(function () { toast('Observação salva.'); }); }
  });
  document.addEventListener('keydown', function (e) { if (e.key === 'Escape') { if (hmOpen()) return HM.page !== 'main' ? openPage('main') : closeMenu(); if ($('#upm')) return closeUpload(); if (S.sheetId) dismissSheet(); } });

  /* ---------- player: HTML e menus ---------- */
  function playerHtml() {
    return '<div class="stagewrap"><div class="stage"><div class="mouse-layer" aria-label="Toque como mouse"></div><input class="kb-input" type="text" autocomplete="off" autocapitalize="none" autocorrect="off" spellcheck="false" aria-label="Teclado do jogo">' +
      '<button class="kb-close" data-pl="kbclose">Fechar teclado</button><canvas class="fx" aria-hidden="true"></canvas><iframe title="Jogo" allow="autoplay; gamepad; fullscreen"></iframe><div class="loading"></div></div></div>' +
      '<div class="hud l"><button class="hbtn" data-pl="home" aria-label="Menu Home">⌂</button></div>' +
      '<div class="pad"><div class="ctl dpad" aria-label="Direcional"><div class="dp-core"><svg viewBox="0 0 100 100"><path class="dp-shape" stroke-linejoin="round" d="M35 4h30a3 3 0 0 1 3 3v28h28a3 3 0 0 1 3 3v24a3 3 0 0 1-3 3H68v28a3 3 0 0 1-3 3H35a3 3 0 0 1-3-3V65H4a3 3 0 0 1-3-3V38a3 3 0 0 1 3-3h28V7a3 3 0 0 1 3-3z"/></svg>' +
      '<span class="dp-arrow u">▲</span><span class="dp-arrow d">▼</span><span class="dp-arrow l">◀</span><span class="dp-arrow r">▶</span></div></div>' +
      '<div class="ctl stick" aria-label="Analógico"><div class="st-base"><i class="tk u"></i><i class="tk d"></i><i class="tk l"></i><i class="tk r"></i></div><div class="st-knob"></div></div>' +
      '<div class="ctl abs"><div class="btnab B" role="button" aria-label="Botão X">' + PICO_GLYPH.x + '</div><div class="btnab A" role="button" aria-label="Botão O">' + PICO_GLYPH.o + '</div>' +
      '<div class="btnst" role="button" aria-label="Start (menu do PICO-8; alguns jogos usam para começar)"><span class="st-pill"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M8 5.5v13l11-6.5z"/></svg></span><span class="st-cap">START</span></div>' +
      '<div class="btnab Bt" role="button" aria-label="Botão X turbo">' + PICO_GLYPH.x + '<sup>t</sup></div><div class="btnab At" role="button" aria-label="Botão O turbo">' + PICO_GLYPH.o + '<sup>t</sup></div></div></div>' +
      '<div class="hm-scrim" data-pl="resume" aria-hidden="true"></div>' +
      '<div class="homemenu glass glass-thick" role="dialog" aria-modal="true" aria-label="Menu Home" data-mode="bottom"><div class="hm-grab" aria-hidden="true"></div>' +
      '<section class="hm-main"><div class="hm-a"><div class="hm-head"><div class="hm-cover" aria-hidden="true"></div><div class="hm-ti"><b id="hm-title"></b><span id="hm-sub"></span></div>' +
      '<button class="hm-x" data-pl="resume" aria-label="Fechar menu">' + ic('x') + '</button></div>' +
      '<button class="hm-go" data-pl="resume">' + ic('play') + 'Continuar</button>' +
      '<div class="hm-acts"><button data-pl="restart"><span class="hm-ic">' + ic('restart') + '</span>Reiniciar</button><button data-pl="sound" id="hm-sound"></button>' +
      '<button data-pl="full"><span class="hm-ic">' + ic('full') + '</span>Tela cheia</button><button data-pl="exit" class="hm-exit"><span class="hm-ic">' + ic('exit') + '</span>Sair</button></div></div>' +
      '<div class="hm-b"><div id="hm-states" hidden></div><div class="hm-tiles" id="hm-tiles"></div></div></section>' +
      '<section class="hm-subp" hidden><div class="hm-subh"><button class="hm-back" data-pl="back">' + ic('back') + 'Voltar</button><b id="hm-subt"></b><span></span></div><div class="hm-body" id="hm-body"></div></section></div>';
  }
  /* ---------- menu Home (prototipo aprovado em 20/12/2026) ----------
     Tela principal sem rolar: Continuar, 4 acoes, save states (so emulador que tem) e atalhos. O resto fica um nivel abaixo, com Voltar.
     Com o menu aberto o jogo PAUSA e fica inteiro a vista: em pe ele encolhe para cima e o menu sobe por baixo, sobre os controles;
     deitado ele vai para a esquerda e o menu fica em 2 colunas a direita. Em "Controles na tela" o painel sai de cima dos botoes. */
  var IC = {
    x: '<path d="M6 6l12 12M18 6L6 18"/>', play: '<path class="fill" d="M7 5v14l12-7z"/>', back: '<path d="M15 5l-7 7 7 7"/>', chev: '<path d="M9 6l6 6-6 6"/>',
    restart: '<path d="M3 12a9 9 0 1 0 3-6.7"/><path d="M3 4v5h5"/>', sound: '<path d="M4 9v6h4l5 4V5L8 9z"/><path d="M16 9a4 4 0 0 1 0 6"/><path d="M18.5 6.5a8 8 0 0 1 0 11"/>',
    mute: '<path d="M4 9v6h4l5 4V5L8 9z"/><path d="M17 9l5 6M22 9l-5 6"/>', full: '<path d="M4 9V4h5M20 9V4h-5M4 15v5h5M20 15v5h-5"/>',
    exit: '<path d="M15 4h4v16h-4"/><path d="M10 8l-4 4 4 4"/><path d="M6 12h10"/>', filter: '<circle cx="9" cy="10" r="5"/><circle cx="15" cy="10" r="5"/><circle cx="12" cy="15" r="5"/>',
    pad: '<path d="M6 8h12a4 4 0 0 1 4 4v1a4 4 0 0 1-7 2.6L14 15h-4l-1 .6A4 4 0 0 1 2 13v-1a4 4 0 0 1 4-4z"/><path d="M7 11v3M5.5 12.5h3"/>',
    sun: '<circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M2 12h2M20 12h2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/>',
    users: '<circle cx="9" cy="8" r="3.5"/><path d="M2.5 20a6.5 6.5 0 0 1 13 0"/><path d="M16 4.5a3.5 3.5 0 0 1 0 7"/><path d="M18 14a6 6 0 0 1 3.5 6"/>',
    mouse: '<rect x="6" y="3" width="12" height="18" rx="6"/><path d="M12 7v4"/>', kb: '<rect x="2" y="6" width="20" height="12" rx="2"/><path d="M6 10h.01M10 10h.01M14 10h.01M18 10h.01M7 14h10"/>',
    save: '<path d="M12 4v11"/><path d="M7 10l5 5 5-5"/><path d="M5 20h14"/>', load: '<path d="M12 15V4"/><path d="M7 9l5-5 5 5"/><path d="M5 20h14"/>', plus: '<path d="M12 6v12M6 12h12"/>'
  };
  function ic(n) { return '<svg viewBox="0 0 24 24" aria-hidden="true">' + IC[n] + '</svg>'; }
  var HM = { page: 'main', sel: '', slots: {}, base: null, baseKey: '', from: '' };
  var FILTERS = [['none', 'Nenhum'], ['crt', 'CRT'], ['lines', 'Só linhas'], ['ntsc', 'TV antiga'], ['smooth', 'Suave'], ['xbr', 'Suave HD'], ['lcd', 'LCD'], ['gb', 'Game Boy'], ['bloom', 'Brilho']];
  var SLOT_NAMES = { 1: 'Espaço 1', 2: 'Espaço 2', 3: 'Espaço 3', 4: 'Espaço 4', auto: 'Automático (ao sair)' }, SLOT_SHORT = { 1: '1', 2: '2', 3: '3', 4: '4', auto: 'Auto' };
  function hmEl() { return $('#player .homemenu'); }
  function hmOpen() { var m = hmEl(); return !!(m && m.classList.contains('on')); }
  function fillMenu() {
    var P = window.PicoPlayer, g = P.game || {};
    $('#hm-title').textContent = g.title || '';
    $('#hm-sub').textContent = (P.core ? CORE_NAME[P.core] : CORE_LIST[0][1]) + (P.pausedOk ? ' · pausado' : '');
    $('#player .hm-cover').style.backgroundImage = g.id ? 'url("/api/games/' + g.id + '/cover?v=' + (g.v || '') + '")' : '';
    soundBtn(); tilesMenu(); statesStrip();
  }
  function soundBtn() { var m = !!window.PicoPlayer.muted, b = $('#hm-sound'); b.setAttribute('aria-pressed', String(m)); b.innerHTML = '<span class="hm-ic">' + ic(m ? 'mute' : 'sound') + '</span>' + (m ? 'Mudo' : 'Som'); }
  function tile(act, icon, name, sub, pressed) {
    return '<button class="hm-tile" data-pl="' + act + '"' + (pressed === undefined ? '' : ' aria-pressed="' + pressed + '"') + '>' + ic(icon) + '<b>' + name + '</b><span>' + sub + '</span></button>';
  }
  function filterName(k) { var f = FILTERS.filter(function (x) { return x[0] === k; })[0]; return f ? f[1] : 'Nenhum'; }
  function tilesMenu() {
    var P = window.PicoPlayer, d = P.dev, g = P.game || {}, pads = window.PicoPads.list().length, mo = P.mouseOn(), mouse = (g.tags || []).indexOf('mouse') >= 0 || mo;
    var h = tile('pg-filter', 'filter', 'Filtro', filterName(d.filter)) + tile('pg-ctl', 'pad', 'Controles', 'na tela') + tile('awake', 'sun', 'Tela acesa', d.awake ? 'Ligada' : 'Desligada', !!d.awake);
    if (pads >= 2) h += tile('pg-players', 'users', 'Jogadores', pads + ' controles');
    if (mouse) h += tile('mouse', 'mouse', 'Mouse', mo ? 'Ligado' : 'Desligado', mo) + tile('kb', 'kb', 'Teclado', 'abrir');   // so em jogo que usa mouse/teclado
    keepFocus(function () { var el = $('#hm-tiles'); el.innerHTML = h; el.dataset.n = el.children.length; });
  }
  /* redesenhar sem perder o foco do controle (Modo TV) */
  function keepFocus(fn) {
    var a = document.activeElement, m = hmEl(), key = a && m && m.contains(a) ? (a.dataset.pl || '') + '|' + (a.dataset.slot || '') + '|' + (a.dataset.v || '') : '';
    fn();
    if (!key) return;
    var p = key.split('|'), sel = (p[0] ? '[data-pl="' + p[0] + '"]' : '') + (p[1] ? '[data-slot="' + p[1] + '"]' : '') + (p[2] ? '[data-v="' + p[2] + '"]' : '');
    var el = sel && m.querySelector(sel); if (el) el.focus({ preventScroll: true });
  }
  function slotDate(it) { return it ? new Date(it.at * 1000).toLocaleString('pt-BR', { dateStyle: 'short', timeStyle: 'short' }) : 'vazio'; }
  function slotThumb(k, it) { return '<span class="hm-th">' + (it && it.thumb ? '<img alt="" src="' + it.thumb + '">' : ic(k === 'auto' ? 'restart' : 'plus')) + '</span>'; }
  function quickSlot() {   // Salvar rapido: o primeiro espaco vazio; se todos tem, o mais antigo
    var sl = HM.slots, best = '1';
    for (var i = 1; i <= 4; i++) { if (!sl[i]) return String(i); if (sl[i].at < sl[best].at) best = String(i); }
    return best;
  }
  function lastSlot() { var sl = HM.slots, best = ''; Object.keys(sl).forEach(function (k) { if (sl[k] && (!best || sl[k].at > sl[best].at)) best = k; }); return best; }
  function drawStrip() {
    var box = $('#hm-states'); if (!box || box.hidden) return;
    var sl = HM.slots, k = HM.sel, it = k && sl[k], last = lastSlot();
    var act = k ? (k !== 'auto' ? '<button class="hm-pill acc" data-pl="ssave" data-slot="' + k + '">Salvar no ' + SLOT_SHORT[k] + '</button>' : '') +
        '<button class="hm-pill" data-pl="sload" data-slot="' + k + '"' + (it ? '' : ' disabled') + '>Carregar o ' + SLOT_SHORT[k] + '</button><button class="hm-pill sq" data-pl="sclear" aria-label="Cancelar">' + ic('x') + '</button>'
      : '<button class="hm-pill" data-pl="squick">' + ic('save') + 'Salvar rápido</button><button class="hm-pill" data-pl="slast"' + (last ? '' : ' disabled') + '>' + ic('load') + 'Carregar último</button>';
    keepFocus(function () {
      box.innerHTML = '<div class="hm-sh"><span>Save states</span><button class="hm-link" data-pl="pg-states">Todos' + ic('chev') + '</button></div><div class="hm-sact">' + act + '</div>' +
        '<div class="hm-slots">' + ['1', '2', '3', '4', 'auto'].map(function (s) {
          return '<button class="hm-slot" data-pl="ssel" data-slot="' + s + '" aria-pressed="' + (k === s) + '" aria-label="' + SLOT_NAMES[s] + ', ' + slotDate(sl[s]) + '">' + slotThumb(s, sl[s]) + SLOT_SHORT[s] + '</button>';
        }).join('') + '</div>';
    });
  }
  function statesStrip() {
    var P = window.PicoPlayer, box = $('#hm-states');
    box.hidden = !P.hasStates();
    if (box.hidden) { box.innerHTML = ''; return; }
    drawStrip();
    P.listStates().then(function (sl) { HM.slots = sl || {}; drawStrip(); if (HM.page === 'states') $('#hm-body').innerHTML = pageHtml('states'); layoutMenu(); })
      .catch(function (e) { toast(e.message); });
  }
  function stateDo(a, slot) {
    var P = window.PicoPlayer; if (!slot) return;
    var act = a === 'ssave' ? P.saveState(slot) : P.loadState(slot);
    return act.then(function () {
      HM.sel = '';
      if (a === 'sload') { closeMenu(); return toast('Carregado: ' + SLOT_NAMES[slot].toLowerCase() + '.'); }
      toast('Estado salvo no ' + SLOT_NAMES[slot].toLowerCase() + '.'); statesStrip();
    }).catch(function (x) { toast(x.message); });
  }
  function hmRow(label, ctl, forId) { return '<div class="hm-row">' + (forId ? '<label for="' + forId + '">' + label + '</label>' : '<span>' + label + '</span>') + ctl + '</div>'; }
  function hmSeg(key, id, opts, cur) { return '<div class="seg" data-dev="' + key + '" id="' + id + '">' + opts.map(function (o) { return '<button data-v="' + o[0] + '" aria-pressed="' + (String(cur) === String(o[0])) + '">' + o[1] + '</button>'; }).join('') + '</div>'; }
  function hmSwitch(label, chk, id, on) { return '<div class="hm-row"><label for="' + id + '">' + label + '</label><label class="switch"><input type="checkbox" data-chk="' + chk + '" id="' + id + '"' + (on ? ' checked' : '') + '></label></div>'; }
  function pageHtml(pg) {
    var P = window.PicoPlayer, d = P.dev;
    if (pg === 'filter') return '<p class="hm-note">O jogo já mostra o filtro escolhido.</p><div class="hm-fgrid" data-dev="filter" id="m-filter">' + FILTERS.map(function (f) {
      return '<button data-v="' + f[0] + '" aria-pressed="' + (d.filter === f[0]) + '"><span class="hm-fimg f-' + f[0] + '" aria-hidden="true"></span>' + f[1] + '</button>'; }).join('') + '</div>';
    if (pg === 'ctl') return '<div class="hm-rows">' +
      hmRow('Mostrar', hmSeg('ctl', 'm-ctl', [['auto', 'Auto'], ['on', 'Ligado'], ['off', 'Desligado']], d.ctl)) +
      hmRow('Estilo', hmSeg('style', 'm-style', [['transparente', 'Transparente'], ['translucido', 'Translúcido']], d.style)) +
      hmRow('Direcional', hmSeg('stick', 'm-stick', [['dpad', 'Cruz'], ['analog', 'Analógico']], d.stick)) +
      hmRow('Turbo', hmSeg('turbo', 'm-turbo', [['off', 'Não'], ['add', 'O, X + turbo'], ['only', 'Só turbo']], d.turbo)) +
      hmRow('Tamanho', '<input type="range" min="0.7" max="1.5" step="0.05" data-range="scale" id="m-scale" value="' + d.scale + '">', 'm-scale') +
      hmRow('Opacidade', '<input type="range" min="0.3" max="1" step="0.05" data-range="opacity" id="m-op" value="' + d.opacity + '">', 'm-op') +
      '<div class="hm-sw2">' + hmSwitch('Inverter O e X', 'swap', 'm-swap', d.swap) + hmSwitch('Vibração', 'haptic', 'm-hap', d.haptic) + '</div></div>';
    if (pg === 'states') return '<div class="hm-slist">' + ['1', '2', '3', '4', 'auto'].map(function (k) {
      var it = HM.slots[k];
      return '<div class="hm-srow">' + slotThumb(k, it) + '<div class="t"><b>' + SLOT_NAMES[k] + '</b><span>' + slotDate(it) + '</span></div>' +
        (k !== 'auto' ? '<button class="hm-sq" data-pl="ssave" data-slot="' + k + '" aria-label="Salvar no ' + SLOT_NAMES[k].toLowerCase() + '">' + ic('save') + '</button>' : '') +
        '<button class="hm-sq" data-pl="sload" data-slot="' + k + '" aria-label="Carregar ' + SLOT_NAMES[k].toLowerCase() + '"' + (it ? '' : ' disabled') + '>' + ic('load') + '</button></div>';
    }).join('') + '</div>';
    if (pg === 'players') { var pads = window.PicoPads.list(); return '<div class="hm-slist">' + pads.slice(0, 2).map(function (gp, i) {
      return '<div class="hm-srow"><span class="pl-tag">J' + (i + 1) + '</span><div class="t"><b>Jogador ' + (i + 1) + '</b><span>' + (i === 0 ? 'Toque na tela + ' : '') + esc(window.PicoPads.name(gp)) + '</span></div></div>'; }).join('') +
      (pads.length >= 2 ? '<button class="hm-pill" data-pl="swapplayers">Trocar jogadores</button>' : '') + '<p class="hm-note">O toque na tela é sempre do jogador 1.</p></div>'; }
    return '';
  }
  /* miniaturas dos filtros: uma foto da tela do jogo (parado) com o jeito de cada filtro; Game Boy com os 8 tons de verde de verdade */
  function filterThumbs() {
    var P = window.PicoPlayer, snap = P.snapshot(), g = P.game || {}, url, gb;
    if (snap) {
      url = snap.toDataURL();
      try {
        var t = window.PicoFilters.gbPalette(), c = document.createElement('canvas'); c.width = c.height = 128;
        var cx = c.getContext('2d'); cx.drawImage(snap, 0, 0); var im = cx.getImageData(0, 0, 128, 128), px = im.data;
        for (var i = 0; i < px.length; i += 4) {
          var r = px[i] / 255, gg = px[i + 1] / 255, b = px[i + 2] / 255, best = 0, be = 9;
          for (var j = 0; j < 32; j++) { var dr = r - t.pal[j * 3], dg = gg - t.pal[j * 3 + 1], db = b - t.pal[j * 3 + 2], e = dr * dr + dg * dg + db * db; if (e < be) { be = e; best = j; } }
          px[i] = t.out[best * 3] * 255; px[i + 1] = t.out[best * 3 + 1] * 255; px[i + 2] = t.out[best * 3 + 2] * 255; px[i + 3] = 255;
        }
        cx.putImageData(im, 0, 0); gb = c.toDataURL();
      } catch (e) { gb = url; }
    }
    $$('#m-filter .hm-fimg').forEach(function (el) {
      if (!snap) { el.classList.add('lab'); el.style.backgroundImage = g.id ? 'url("/api/games/' + g.id + '/cover?v=' + (g.v || '') + '")' : ''; return; }
      el.style.backgroundImage = 'url("' + (el.classList.contains('f-gb') ? gb : url) + '")';
    });
  }
  var PAGE_TITLES = { filter: 'Filtro', ctl: 'Controles na tela', states: 'Save states', players: 'Jogadores' };
  function openPage(pg) {
    var m = hmEl(), main = $('.hm-main', m), sub = $('.hm-subp', m), back = pg === 'main', from = HM.page;
    HM.page = pg; HM.sel = '';
    main.hidden = !back; sub.hidden = back;
    $('#player').classList.toggle('menu-ctl', pg === 'ctl');
    var shown = back ? main : sub;
    shown.classList.remove('hm-in-r', 'hm-in-l'); void shown.offsetWidth; shown.classList.add(back ? 'hm-in-l' : 'hm-in-r');   // empurra como no iOS
    if (back) { tilesMenu(); statesStrip(); }
    else { $('#hm-subt').textContent = PAGE_TITLES[pg]; $('#hm-body').innerHTML = pageHtml(pg); $$('#hm-body input[type=range]').forEach(rangeFill); if (pg === 'filter') filterThumbs(); }
    m.scrollTop = 0;
    setMode(); layoutMenu();
    if (document.documentElement.classList.contains('padnav')) {   // Modo TV: o foco vai para o lugar certo
      var f = back ? m.querySelector('[data-pl="pg-' + from + '"]') || m.querySelector('.hm-go') : m.querySelector('#hm-body [aria-pressed=true], #hm-body button:not([disabled]), #hm-body input') || m.querySelector('.hm-back');
      if (f) focusEl(f);
    }
  }
  /* onde o menu fica: em pe = folha de baixo; deitado = lado direito. SEMPRE no mesmo lugar, em todas as telas do menu
     (pedido do Igor: Controles abria no meio e confundia). Em Controles, sao os botoes que vem para a area livre (previa ao vivo). */
  function setMode() {
    var m = hmEl(), mode = innerWidth > innerHeight ? 'side' : 'bottom';
    if (m.dataset.mode !== mode) m.dataset.mode = mode;
    m.dataset.page = HM.page;
  }
  var CTL_W = function (W) { return Math.min(380, W * 0.46); };   /* largura do painel deitado em Controles (igual ao CSS) */
  function padPreview(on) {   // leva os controles da tela para a area que o menu deixa livre (ou devolve)
    var pl = $('#player'), pad = $('#player .pad'), m = hmEl(); if (!pad) return;
    var dp = $$('#player .dpad, #player .stick'), ab = $('#player .abs');
    if (!on) { pad.style.transform = ''; dp.forEach(function (e) { e.style.transform = ''; }); if (ab) ab.style.transform = ''; return; }
    var W = innerWidth, H = innerHeight, sc = parseFloat(getComputedStyle(pl).getPropertyValue('--scale')) || 1;
    if (m.dataset.mode === 'bottom') {   // em pe: a faixa dos controles sobe para cima da folha
      var top = H - m.offsetHeight, room = top - safeTop() - 8, k = Math.min(1, room / pad.offsetHeight);
      pad.style.transformOrigin = '50% 100%'; pad.style.transform = 'translateY(' + (top - 6 - H) + 'px) scale(' + k.toFixed(3) + ')';
      return;
    }
    var pw = CTL_W(W), free = W - pw - 36, need = 36 + (150 + 170) * sc + 16, k2 = Math.min(1, free / need);   // deitado: A/B vem para perto do painel
    dp.forEach(function (e) { e.style.transformOrigin = '0 100%'; e.style.transform = 'scale(' + k2.toFixed(3) + ')'; });
    if (ab) { ab.style.transformOrigin = '100% 100%'; ab.style.transform = 'translateX(' + (-(pw + 6)) + 'px) scale(' + k2.toFixed(3) + ')'; }
  }
  function safeTop() { var p = $('#hm-probe'); if (!p) { p = document.createElement('div'); p.id = 'hm-probe'; p.setAttribute('aria-hidden', 'true'); document.body.appendChild(p); } return p.offsetHeight; }
  function stageBase() {   // onde o jogo fica sem o menu (medido sem o efeito do menu; guardado ate mudar o tamanho da tela)
    var w = $('#player .stagewrap'), key = innerWidth + 'x' + innerHeight + (document.documentElement.classList.contains('nopad') ? 'n' : '');
    if (HM.base && HM.baseKey === key) return HM.base;
    var t = w.style.transform, tr = w.style.transition;
    w.style.transition = 'none'; w.style.transform = 'none';
    var r = $('#player .stage').getBoundingClientRect();
    w.style.transform = t; void w.offsetWidth; w.style.transition = tr;
    HM.base = { left: r.left, top: r.top, size: r.width }; HM.baseKey = key;
    return HM.base;
  }
  function stageTo(T) {
    var w = $('#player .stagewrap'); if (!w) return;
    if (!T) { w.style.transform = ''; return; }
    var B = stageBase(), k = Math.min(1, T.size / B.size);
    w.style.transform = 'translate(' + (T.left - k * B.left).toFixed(1) + 'px,' + (T.top - k * B.top).toFixed(1) + 'px) scale(' + k.toFixed(4) + ')';
  }
  function layoutMenu() {
    var m = hmEl(); if (!m || !m.classList.contains('on')) return;
    var W = innerWidth, H = innerHeight, mode = m.dataset.mode, B = stageBase();
    padPreview(HM.page === 'ctl');
    if (mode === 'side') {
      var free = W - (HM.page === 'ctl' ? Math.min(580, W * 0.64) : m.offsetWidth) - 24, s = Math.min(B.size, H - 24, free - 24);   // o jogo fica onde estava
      return stageTo({ size: s, left: 12 + (free - s) / 2, top: (H - s) / 2 });
    }
    var st = safeTop(), top = Math.min(B.top, st + 8), room = H - m.offsetHeight - 10 - top, s2 = Math.max(96, Math.min(B.size, room));
    stageTo({ size: s2, left: (W - s2) / 2, top: Math.max(st, Math.min(B.top, top + (room - s2) / 2)) });
  }
  function openMenu() {
    var P = window.PicoPlayer, m = hmEl(), pl = $('#player');
    HM.page = 'main'; HM.sel = '';
    $('.hm-main', m).hidden = false; $('.hm-subp', m).hidden = true; $('.hm-main', m).classList.remove('hm-in-r', 'hm-in-l');
    pl.classList.remove('menu-ctl');
    P.blockPads(true); pl.classList.toggle('paused', !!P.setPaused(true));
    fillMenu();
    m.style.transition = 'none'; setMode(); void m.offsetWidth; m.style.transition = '';   // comeca do lado certo
    pl.classList.add('menu-on'); m.classList.add('on'); m.scrollTop = 0;
    layoutMenu();
  }
  function closeMenu() {
    var m = hmEl(), pl = $('#player'), P = window.PicoPlayer; if (!m) return;
    m.classList.remove('on'); m.style.transform = ''; pl.classList.remove('menu-on', 'menu-ctl', 'paused'); HM.page = 'main';
    stageTo(null); padPreview(false);
    P.blockPads(false); P.setPaused(false);
    if (document.activeElement && m.contains(document.activeElement)) document.activeElement.blur();
  }
  addEventListener('resize', function () { if (!hmOpen()) return; var m = hmEl(); m.style.transition = 'none'; setMode(); void m.offsetWidth; m.style.transition = ''; layoutMenu(); });
  /* arrastar a folha para baixo fecha (acompanha o dedo; a velocidade conta, como no iOS) */
  (function () {
    var D = null;
    document.addEventListener('pointerdown', function (e) {
      var m = hmEl(); if (!m || !m.classList.contains('on') || m.dataset.mode !== 'bottom') return;
      var h = e.target.closest('.hm-grab, .hm-head, .hm-subh'); if (!h || e.target.closest('button') || !m.contains(h)) return;
      D = { y0: e.clientY, h: m.offsetHeight, pts: [[e.timeStamp, e.clientY]], id: e.pointerId, moved: false };
      try { h.setPointerCapture(e.pointerId); } catch (x) { /* ok */ }
    });
    document.addEventListener('pointermove', function (e) {
      if (!D || e.pointerId !== D.id) return;
      var m = hmEl(), dy = e.clientY - D.y0;
      if (!D.moved && Math.abs(dy) < 8) return;
      D.moved = true; D.pts.push([e.timeStamp, e.clientY]); if (D.pts.length > 6) D.pts.shift();
      var y = dy > 0 ? dy : -(-dy * 40) / (40 - dy * 0.55);   // passou do topo: resiste (elastico)
      m.style.transition = 'none'; m.style.transform = 'translate(-50%,' + y.toFixed(1) + 'px)';
    });
    function end(e) {
      if (!D || e.pointerId !== D.id) return;
      var m = hmEl(), d = D; D = null;
      if (!d.moved) return;
      var a = d.pts[0], b = d.pts[d.pts.length - 1], v = b[0] > a[0] ? (b[1] - a[1]) / (b[0] - a[0]) * 1000 : 0;
      var dy = e.clientY - d.y0, proj = dy + (v / 1000) * 0.998 / (1 - 0.998);   // para onde o gesto ia (APPLE.md)
      m.style.transition = '';
      if (proj > d.h * 0.4) closeMenu(); else m.style.transform = '';
    }
    document.addEventListener('pointerup', end); document.addEventListener('pointercancel', end);
  })();
  function playerAct(a, t) {
    var P = window.PicoPlayer;
    if (a === 'home') return hmOpen() ? closeMenu() : openMenu();   // Home abre e fecha
    if (a === 'resume') return closeMenu();
    if (a === 'restart') { closeMenu(); return P.restart(); }
    if (a === 'sound') { P.toggleSound(); return keepFocus(soundBtn); }
    if (a === 'full') return P.fullscreen();
    if (a === 'awake') { P.dev.awake = !P.dev.awake; P.applyDev(); tilesMenu(); return toast(P.dev.awake ? 'A tela fica sempre acesa no jogo.' : 'A tela pode apagar sozinha.'); }
    if (a === 'mouse') { P.setMouse(!P.mouseOn()); return tilesMenu(); }
    if (a === 'kb') { closeMenu(); return P.openKeyboard(); }
    if (a === 'kbclose') return P.closeKeyboard();
    if (a.indexOf('pg-') === 0) return openPage(a.slice(3));
    if (a === 'back') return openPage('main');
    if (a === 'ssel') { var k = t.dataset.slot; HM.sel = HM.sel === k ? '' : k; return drawStrip(); }
    if (a === 'sclear') { HM.sel = ''; return drawStrip(); }
    if (a === 'squick') return stateDo('ssave', quickSlot());
    if (a === 'slast') return stateDo('sload', lastSlot());
    if (a === 'ssave' || a === 'sload') return stateDo(a, t.dataset.slot);
    if (a === 'swapplayers') { P.swapPlayers(); if (HM.page === 'players') $('#hm-body').innerHTML = pageHtml('players'); return toast('Jogadores trocados.'); }
    if (a === 'exit') { closeMenu(); var id = P.game && P.game.id; return P.stop(false).then(function () { if (id) { history.replaceState(null, '', '#/jogo/' + id); } }); }
  }

  /* ---------- Modo TV: navegar so com o controle (APPLE.md: foco claro; checklist: estilo Big Picture) ---------- */
  var Nav = { prev: {}, next: {}, held: {}, raf: 0, selT: 0, selFired: false };
  var NAV_SEL = 'button:not([disabled]), a.btn, input:not([type=hidden]):not([type=file]), select, textarea, label.drop';
  function padButtons() {
    var gps = navigator.getGamepads ? navigator.getGamepads() : [], b = {}, any = false;
    for (var i = 0; i < gps.length; i++) {   // ja com os botoes remapeados de cada controle (PicoPads, player.js)
      var g = gps[i]; if (!g) continue; any = true;
      var st = window.PicoPads.read(g);
      b.a = b.a || st.o; b.b = b.b || st.x; b.lb = b.lb || st.lb; b.rb = b.rb || st.rb;
      b.select = b.select || st.select; b.start = b.start || st.start; b.home = b.home || st.home;
      b.up = b.up || st.up; b.down = b.down || st.down; b.left = b.left || st.left; b.right = b.right || st.right;
    }
    return any ? b : null;
  }
  function navScope() {
    var P = window.PicoPlayer, md = document.querySelector('.modal');
    if (md) return md;
    if (P.on) return document.querySelector('#player .homemenu.on');   // no jogo so navega dentro do menu Home
    return $('#sheet') || $('#app');
  }
  function visible(el) { var r = el.getBoundingClientRect(); return r.width > 0 && r.height > 0 && getComputedStyle(el).visibility !== 'hidden'; }
  function navItems(scope) { return $$(NAV_SEL, scope).filter(visible); }
  function focusEl(el) {
    if (!el) return;
    el.focus({ preventScroll: true });
    el.scrollIntoView({ block: 'nearest', inline: 'nearest', behavior: document.documentElement.classList.contains('rm') ? 'auto' : 'smooth' });
  }
  function navMove(dir) {
    var scope = navScope(); if (!scope) return;
    var items = navItems(scope), cur = document.activeElement;
    if (!items.length) return;
    if (!cur || items.indexOf(cur) < 0) {
      focusEl(scope.querySelector('[aria-current=page]') && scope === $('#app') ? ($('#page .card') || items[0]) : items[0]); return;
    }
    if (cur.matches('input[type=range]') && (dir === 'left' || dir === 'right')) {
      var st = parseFloat(cur.step) || 1; cur.value = Math.min(parseFloat(cur.max), Math.max(parseFloat(cur.min), parseFloat(cur.value) + (dir === 'right' ? st : -st)));
      cur.dispatchEvent(new Event('input', { bubbles: true })); return;
    }
    var a = cur.getBoundingClientRect(), ax = a.left + a.width / 2, ay = a.top + a.height / 2, best = null, bs = Infinity;
    items.forEach(function (el) {
      if (el === cur) return;
      var r = el.getBoundingClientRect(), x = r.left + r.width / 2, y = r.top + r.height / 2, dx = x - ax, dy = y - ay, main, side;
      if (dir === 'right') { main = dx; side = dy; } else if (dir === 'left') { main = -dx; side = dy; } else if (dir === 'down') { main = dy; side = dx; } else { main = -dy; side = dx; }
      if (main <= 4) return;
      var score = main + Math.abs(side) * 2.2;
      if (score < bs) { bs = score; best = el; }
    });
    if (best) focusEl(best);
  }
  function navBack() {
    var md = document.querySelector('.modal');
    if (md) { var c = md.querySelector('[data-upclose], #ask-c'); if (c) c.click(); else md.remove(); return; }
    var P = window.PicoPlayer;
    if (P.on) { if (hmOpen()) { if (HM.page !== 'main') openPage('main'); else closeMenu(); } return; }   // B: volta um nivel; no principal fecha
    if (S.sheetId) { dismissSheet(); var c2 = document.querySelector('.card[data-game]'); if (c2) setTimeout(function () { focusEl(document.querySelector('#page .card') || c2); }, 60); }
  }
  function navTab(step) {
    var tabs = $$('#tabs .tab'); if (!tabs.length || window.PicoPlayer.on || S.sheetId) return;
    var i = tabs.findIndex(function (t) { return t.getAttribute('aria-current') === 'page'; });
    var n = tabs[(i + step + tabs.length) % tabs.length]; n.click();
    setTimeout(function () { var t = $('#tabs .tab[aria-current=page]'); if (t) focusEl(t); }, 80);
  }
  function navLoop() {
    Nav.raf = 0;
    var b = padButtons();
    if (!b) return;   // sem controle: para de olhar (volta no gamepadconnected)
    if (window.__padWizard) { Nav.prev = b; Nav.raf = requestAnimationFrame(navLoop); return; }   // configurando botoes: o controle nao navega
    var now = performance.now(), P = window.PicoPlayer, inGame = P.on && !$('#player .homemenu.on') && !document.querySelector('.modal');
    function edge(k) { return b[k] && !Nav.prev[k]; }
    if (P.on) {   // atalho para abrir/fechar o menu Home no jogo
      var key = P.dev.menuKey || 'select_start', fire = false;
      if (key === 'select_start') fire = b.select && b.start && !(Nav.prev.select && Nav.prev.start);
      else if (key === 'home') fire = edge('home');
      else if (key === 'hold_select') {
        if (b.select) { if (!Nav.selT) Nav.selT = now; if (!Nav.selFired && now - Nav.selT > 800) { fire = true; Nav.selFired = true; } }
        else { Nav.selT = 0; Nav.selFired = false; }
      }
      if (fire) { playerAct('home'); if ($('#player .homemenu.on')) { document.documentElement.classList.add('padnav'); setTimeout(function () { focusEl($('#player .hm-go')); }, 50); } }   // o foco comeca em Continuar
    }
    if (!inGame) {
      var acted = false;
      ['up', 'down', 'left', 'right'].forEach(function (d) {
        if (b[d]) {
          if (!Nav.prev[d]) { Nav.next[d] = now + 380; navMove(d); acted = true; }
          else if (now >= Nav.next[d]) { Nav.next[d] = now + 110; navMove(d); acted = true; }
        }
      });
      if (edge('a')) { var el = document.activeElement; if (el && el !== document.body && navScope() && navScope().contains(el)) { el.click(); } else navMove('down'); acted = true; }
      if (edge('b')) { navBack(); acted = true; }
      if (edge('lb')) { navTab(-1); acted = true; }
      if (edge('rb')) { navTab(1); acted = true; }
      if (acted) document.documentElement.classList.add('padnav');
    }
    Nav.prev = b;
    Nav.raf = requestAnimationFrame(navLoop);
  }
  function navStart() { if (!Nav.raf) Nav.raf = requestAnimationFrame(navLoop); }
  window.addEventListener('gamepadconnected', navStart);
  ['pointerdown', 'mousemove', 'wheel'].forEach(function (ev) { document.addEventListener(ev, function (e) { if (e.type !== 'mousemove' || Math.abs(e.movementX) + Math.abs(e.movementY) > 2) document.documentElement.classList.remove('padnav'); }, { passive: true }); });
  window.__nav = { start: navStart };

  /* ---------- inicio ---------- */
  /* ---------- fileiras que rolam de lado: setas no titulo, sem barra de rolagem (pedido do Igor) ----------
     Cada .row-scroll ganha dois botoes redondos de vidro (anterior/proximo) ao lado do titulo. Cada toque anda uma "pagina" de
     cartoes inteiros, com rolagem suave (instantanea com Reduzir movimento). Seta apagada no comeco/fim; sem setas se tudo cabe.
     No celular o dedo continua arrastando a fileira normalmente. */
  var CHEV = { prev: '<path d="M14.5 5.5L8 12l6.5 6.5"/>', next: '<path d="M9.5 5.5L16 12l-6.5 6.5"/>' };
  function rowNav(row) {
    var head = row.previousElementSibling;
    if (!head) return;
    if (head.tagName === 'H2') {
      var w = document.createElement('div'); w.className = 'sec-head';
      head.parentNode.insertBefore(w, head); w.appendChild(head); head.style.marginBottom = '0'; head = w;
    }
    if (!head.classList.contains('sec-head')) return;
    var nav = head.querySelector('.row-nav');
    if (!nav) {
      nav = document.createElement('div'); nav.className = 'row-nav'; nav.setAttribute('role', 'group');
      nav.setAttribute('aria-label', 'Rolar ' + ((head.querySelector('h2') || {}).textContent || 'fileira'));
      nav.innerHTML = ['prev', 'next'].map(function (k) {
        return '<button type="button" class="rn glass" data-rn="' + k + '" aria-label="' + (k === 'prev' ? 'Anteriores' : 'Próximos') + '"><svg viewBox="0 0 24 24" aria-hidden="true">' + CHEV[k] + '</svg></button>';
      }).join('');
      head.appendChild(nav);
    }
    row.__nav = nav;
    nav.onclick = function (e) {
      var b = e.target.closest('[data-rn]'); if (!b || b.disabled) return;
      var c = row.querySelector('.card, .scard, .more'), gap = parseFloat(getComputedStyle(row).columnGap) || 14;
      var step = c ? c.getBoundingClientRect().width + gap : 160, pad = parseFloat(getComputedStyle(row).paddingLeft) || 0;
      var n = Math.max(1, Math.floor((row.clientWidth - 2 * pad + gap) / step));
      row.scrollBy({ left: (b.dataset.rn === 'next' ? 1 : -1) * n * step, behavior: document.documentElement.classList.contains('rm') ? 'auto' : 'smooth' });
    };
    if (!row.__wired) { row.__wired = true; row.addEventListener('scroll', function () { rowState(row); }, { passive: true }); }
    rowState(row);
  }
  function rowState(row) {
    var nav = row.__nav; if (!nav) return;
    var max = row.scrollWidth - row.clientWidth;
    nav.hidden = max <= 2;
    nav.querySelector('[data-rn=prev]').disabled = row.scrollLeft <= 2;
    nav.querySelector('[data-rn=next]').disabled = row.scrollLeft >= max - 2;
  }
  var rowsQueued = false;
  function rowsSoon() {
    if (rowsQueued) return; rowsQueued = true;
    requestAnimationFrame(function () { rowsQueued = false; $$('.row-scroll').forEach(function (r) { if (r.__nav && r.__nav.isConnected) rowState(r); else rowNav(r); }); $$('input[type=range]').forEach(rangeFill); });
  }
  new MutationObserver(rowsSoon).observe(document.body, { childList: true, subtree: true });
  window.addEventListener('resize', rowsSoon);
  document.addEventListener('load', function (e) { if (e.target.tagName === 'IMG') rowsSoon(); }, true);

  function boot() {
    return api('/api/state').then(function (st) {
      S.setup = st.setup_needed; S.signup = st.signup_open; S.user = st.user;
      setPico8Version(st.pico8_version);
      if (S.user) { S.prefs = S.user.prefs || {}; window.PicoOffline.init(api, toast, function () {}, S.user.username); }
      applyPrefs();
      window.PicoMusic.setEnabled(!!S.user && S.prefs.music !== false);
      if (!S.user) return renderAuth();
      return loadGames().then(function () {
        peekUpd();
        var O = window.PicoOffline, semRede = !O.online() && Object.keys(O.list()).length;   // sem internet: abre direto nos jogos guardados
        if (!location.hash || location.hash === '#/' || (semRede && location.hash === '#/lobby')) history.replaceState(null, '', semRede ? '#/biblioteca' : '#/lobby');
        onRoute();
      });
    }).catch(function (e) {
      var rede = !navigator.onLine || e instanceof TypeError;   // fetch sem rede da TypeError ("Failed to fetch")
      $('#app').innerHTML = '<div class="center-wrap"><div class="login-card glass glass-thick"><h2>Sem conexão com o PicoCluster</h2><p class="muted">' +
        (rede ? 'Confira a internet e se o Tailscale está ligado neste aparelho. Assim que a conexão voltar, o PicoCluster abre sozinho.' : esc(e.message)) +
        '</p><button class="btn primary" onclick="location.reload()">Tentar de novo</button></div></div>';
      if (rede) addEventListener('online', function () { location.reload(); }, { once: true });
    });
  }
  /* modo offline (passo 2): instalar como app. O navegador so aceita no endereco https. */
  if ('serviceWorker' in navigator && window.isSecureContext) {
    addEventListener('load', function () { navigator.serviceWorker.register('/sw.js').catch(function () { /* ok: segue como site */ }); });
  }
  var pl = document.createElement('div'); pl.id = 'player'; pl.innerHTML = playerHtml(); document.body.appendChild(pl);
  window.PicoPlayer.init(api, toast); window.PicoPlayer.wire(); window.PicoPlayer.applyDev();
  window.PicoMusic.init(api, $('#mplayer'));
  applyPrefs();
  boot();
  navStart();
})();
