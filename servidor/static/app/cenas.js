/* PicoCluster - cenas de fundo: estrelas do tema PicoCluster e as cenas dos temas Candy, Sun e Aurora */
/* Parte da interface (antes tudo num app.js so). Segue PICOCLUSTER_CHECKLIST.md e APPLE.md.
   Topo: o que usa dos arquivos carregados antes. PC.nome: algo de um arquivo carregado depois (resolvido na hora). */
(function (PC) {
  'use strict';
  var $ = PC.$;

  /* ---------- fundo animado na TV ----------
     Cada quadro do fundo faz a tela inteira ser pintada de novo; numa TV box isso tomava o processador mesmo com o menu parado.
     Na TV: resolucao simples (1x), 30 quadros por segundo e parado enquanto a ficha cobre a tela. No Automatico, se mesmo assim a tela
     nao acompanhar (menos de 40 atualizacoes por segundo durante uns 6 s), o fundo fica parado, com a cena desenhada, por 14 dias
     neste aparelho. Ajustes > Tela > Fundo animado: Automatico, Ligado ou Parado. */
  var fundo = (function () {
    var KEY = 'pc.fundo', n = 0, t0 = 0, ruins = 0, feito = 0;
    function tv() { return document.documentElement.classList.contains('tv'); }
    function modo() { var d = window.PicoPlayer && window.PicoPlayer.dev; return (d && d.fundo) || 'auto'; }
    function lento() {      // o que ja foi medido nesta TV, para este tema
      try { var j = JSON.parse(localStorage.getItem(KEY) || 'null'); return j && j.tema === document.documentElement.dataset.theme && Date.now() - j.t < 14 * 864e5 ? j : null; } catch (e) { return null; }
    }
    return {
      tv: tv, lento: lento,
      dpr: function () { return tv() ? 1 : Math.min(window.devicePixelRatio || 1, 2); },
      parado: function () { return document.documentElement.classList.contains('rm') || (tv() && (modo() === 'off' || (modo() === 'auto' && !!lento()))); },
      espera: function () { return tv() && document.documentElement.classList.contains('ficha'); },      // a ficha da TV cobre a tela toda
      zera: function () { n = t0 = ruins = feito = 0; },
      esquece: function () { try { localStorage.removeItem(KEY); } catch (e) { /* ok */ } },
      /* chamada a cada quadro da tela; true = este quadro nao desenha (30 por segundo) */
      pula: function (t) {
        if (!tv()) return false;
        n++; if (!t0) { t0 = t; n = 0; }
        if (t - t0 >= 2000) {
          var q = n * 1000 / (t - t0); n = 0; t0 = t; ruins = q < 40 ? ruins + 1 : 0;
          if (ruins >= 3 && modo() === 'auto') {
            try { localStorage.setItem(KEY, JSON.stringify({ tema: document.documentElement.dataset.theme, q: Math.round(q), t: Date.now() })); } catch (e) { /* ok */ }
            setTimeout(function () { stars.sync(); scene.sync(); }, 0);
          }
        }
        if (t - feito < 30) return true;      // 60 -> 30 por segundo (com folga para a tela de 59,94)
        feito = t; return false;
      }
    };
  })();

  /* ---------- estrelas do tema PicoCluster (pausam no jogo, com movimento reduzido e com a aba oculta) ---------- */
  var stars = (function () {
    /* Tema PicoCluster: estrelas azuis e vermelhas que brilham e descem devagar, e de vez em quando uma luz cruza o ceu.
       Pedido do Igor: poucas estrelas e TODAS se movendo de forma visivel. Quem decide parar e o ajuste "Reduzir movimento"
       do PicoCluster (nao o do sistema, que deixava as estrelas paradas sem ele querer); com ele ligado ficam paradas (APPLE.md, secao 14).
       Pausa durante o jogo e com a aba escondida, para nao gastar GPU. */
    var cv = $('#stars'), cx = cv.getContext('2d'), pts = [], lights = [], raf = 0, w = 0, h = 0, t0 = 0, next = 0;
    var COL = ['41,173,255', '255,0,77', '120,200,255', '255,90,130'];
    function size() { var d = fundo.dpr(); w = innerWidth; h = innerHeight; cv.width = Math.round(w * d); cv.height = Math.round(h * d); cx.setTransform(d, 0, 0, d, 0, 0); }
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
    function loop(t) { if (fundo.pula(t)) { raf = requestAnimationFrame(loop); return; } var k = lastT ? Math.min(4, (t - lastT) / (1000 / 60)) : 1; lastT = t; draw(t - t0, true, k); raf = requestAnimationFrame(loop); }
    function sync() {
      var el = document.documentElement;
      cancelAnimationFrame(raf); raf = 0;
      if (el.dataset.theme !== 'picocluster' || el.classList.contains('playing') || document.visibilityState !== 'visible' || fundo.espera()) return;
      var still = fundo.parado(); fundo.zera();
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
    function size() { dpr = fundo.dpr(); w = innerWidth; h = innerHeight; cv.width = Math.round(w * dpr); cv.height = Math.round(h * dpr); cx.setTransform(dpr, 0, 0, dpr, 0, 0); }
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
      if (fundo.pula(t)) { raf = requestAnimationFrame(frame); return; }
      var dt = last ? Math.min(3, (t - last) / 16.67) : 1; last = t;
      draw(dt, true);
      raf = requestAnimationFrame(frame);
    }
    function sync() {
      var el = document.documentElement, k = el.dataset.theme;
      cancelAnimationFrame(raf); raf = 0; last = 0;
      if ((k !== 'candy' && k !== 'sun' && k !== 'aurora') || el.classList.contains('playing') || document.visibilityState !== 'visible' || fundo.espera()) return;
      fundo.zera();
      if (k !== kind || !items.length || cv.width !== Math.round(innerWidth * fundo.dpr())) { kind = k; size(); if (k === 'candy') seedCandy(); else if (k === 'sun') seedSun(); else seedAurora(); }
      if (fundo.parado()) draw(0, false);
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

  /* usado pelos outros arquivos */
  PC.rangeFill = rangeFill; PC.scene = scene; PC.stars = stars; PC.fundo = fundo;
})(window.PC = window.PC || {});
