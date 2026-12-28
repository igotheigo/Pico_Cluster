/* PicoCluster - musica dos cartuchos no fundo (sintetizador proprio do som do PICO-8 + mini-player de vidro).
   Checklist: "leitor de musicas dos cartuchos"; comeca suave no 1o toque (navegadores bloqueiam som automatico), mostra o jogo,
   da para mutar e trocar. Pausa durante o jogo. */
(function () {
  'use strict';
  var SR = 22050, TICK = 183;   // o PICO-8 avanca as notas em passos de 183 amostras a 22050 Hz (velocidade 1 = 1/120 s)

  function freq(p) { return 440 * Math.pow(2, (p - 33) / 12); }
  function tri(x) { x -= Math.floor(x); return x < 0.5 ? 4 * x - 1 : 3 - 4 * x; }
  function wave(w, ph, st) {
    var x = ph - Math.floor(ph);
    switch (w) {
      case 0: return tri(x);                                                   // triangulo
      case 1: return x < 0.875 ? x / 0.875 * 2 - 1 : 1 - (x - 0.875) / 0.125 * 2; // dente inclinado
      case 2: return (2 * x - 1) * 0.7;                                         // dente de serra
      case 3: return x < 0.5 ? 0.6 : -0.6;                                      // quadrada
      case 4: return x < 0.3125 ? 0.6 : -0.6;                                   // pulso
      case 5: return (tri(x) + tri(2 * x) * 0.5) * 0.66;                         // orgao
      case 6:                                                                   // ruido: novo valor a cada fracao do ciclo
        var k = Math.floor(ph * 8); if (k !== st.nk) { st.nk = k; st.nv = Math.random() * 2 - 1; } return st.nv * 0.7;
      default: return (tri(x) + tri(ph * 1.012)) * 0.5;                          // phaser
    }
  }
  function sfxLen(s) {   // [notas tocadas, inicio do loop, fim do loop] (loop so se fim > inicio)
    if (s.le === 0 && s.ls > 0) return [s.ls, -1, -1];
    return s.le > s.ls ? [32, s.ls, s.le] : [32, -1, -1];
  }
  /** Sintetiza um sfx por `count` amostras somando em `out` a partir de `at`. */
  function playSfx(A, idx, out, at, count) {
    var s = A.sfx[idx], spd = Math.max(1, s.speed), per = spd * TICK, L = sfxLen(s), st = { ph: 0, nk: -1, nv: 0, amp: 0 };
    var prevF = 0, prevV = 0;
    for (var t = 0; t < count; t++) {
      var step = Math.floor(t / per), n;
      if (L[1] >= 0 && step >= L[2]) n = L[1] + (step - L[2]) % (L[2] - L[1]); else n = step;
      if (n >= L[0]) break;
      var note = s.notes[n], fx = note[3], w = note[1], v = note[2] / 7, f = freq(note[0]), u = (t % per) / per;
      if (note[4]) { var ins = A.sfx[w]; for (var q = 0; q < 32; q++) if (ins.notes[q][2] > 0) { w = ins.notes[q][1]; break; } }
      if (u === 0 && t > 0) { var pn = s.notes[n > 0 ? n - 1 : 0]; prevF = freq(pn[0]); prevV = pn[2] / 7; }
      if (fx === 1) { f = prevF + (f - prevF) * u; v = prevV + (v - prevV) * u; }
      else if (fx === 2) f *= 1 + 0.018 * Math.sin(t / SR * 2 * Math.PI * 7.5);
      else if (fx === 3) f *= 1 - u;
      else if (fx === 4) v *= u;
      else if (fx === 5) v *= 1 - u;
      else if (fx === 6 || fx === 7) { var g = n & ~3, k = Math.floor(t / ((fx === 6 ? 2 : 4) * TICK)) % 4; f = freq(s.notes[g + k][0]); }
      if (v <= 0) { st.amp *= 0.995; if (st.amp < 0.001) { st.ph += f / SR; continue; } }
      st.amp += (v - st.amp) * 0.02;   // suaviza mudanca de volume (sem estalos)
      st.ph += f / SR;
      out[at + t] += wave(w, st.ph, st) * st.amp * 0.3;
    }
  }
  function patternLen(A, pat) {
    var first = -1;
    for (var c = 0; c < 4; c++) {
      var i = pat.ch[c]; if (i < 0) continue;
      var s = A.sfx[i], L = sfxLen(s), len = L[0] * Math.max(1, s.speed) * TICK;
      if (first < 0) first = len;
      if (L[1] < 0) return len;   // o padrao termina quando acaba o primeiro canal que nao fica em loop
    }
    return first;
  }
  function silent(A, pat) { return pat.ch.every(function (c) { return c < 0 || A.sfx[c].notes.every(function (n) { return n[2] === 0; }); }); }
  function firstPattern(A) { for (var i = 0; i < 64; i++) if (!silent(A, A.music[i])) return i; return -1; }
  /** Renderiza a musica a partir do padrao `start`. Devolve {data, loopStart (amostra) ou -1}. */
  function render(A, start, maxSec) {
    maxSec = maxSec || 180;
    var seq = [], i = start, loopIdx = -1, total = 0, visited = {}, maxS = maxSec * SR;
    while (i >= 0 && i < 64 && total < maxS) {
      var pat = A.music[i];
      if (silent(A, pat)) break;
      if (visited[i]) { loopIdx = i; break; }
      visited[i] = total;
      var len = patternLen(A, pat); if (len <= 0) break;
      seq.push([i, total, len]); total += len;
      if (pat.flags & 4) break;
      if (pat.flags & 2) { var j = i; while (j > 0 && !(A.music[j].flags & 1)) j--; if (visited[j] !== undefined) { loopIdx = j; break; } i = j; continue; }
      i++;
    }
    var out = new Float32Array(Math.max(1, Math.min(total, maxS)));
    seq.forEach(function (sq) { for (var c = 0; c < 4; c++) { var x = A.music[sq[0]].ch[c]; if (x >= 0) playSfx(A, x, out, sq[1], Math.min(sq[2], out.length - sq[1])); } });
    for (var k = 0; k < out.length; k++) { var y = out[k]; out[k] = y / (1 + Math.abs(y)); }   // limitador suave
    return { data: out, loopStart: loopIdx >= 0 ? visited[loopIdx] : -1 };
  }

  /* Fabricar uma musica leva de 0,1 a 0,4 s num PC e segundos numa TV box; feito na pagina, a tela congelava a cada troca de musica.
     Por isso este mesmo arquivo tambem roda numa linha separada (Web Worker): ali ele so fabrica a musica e devolve o som. */
  if (typeof window === 'undefined') {
    self.onmessage = function (e) { var r = render(e.data.A, e.data.st, e.data.seg); self.postMessage(r, [r.data.buffer]); };
    return;
  }
  function gera(A, st, seg) {
    return new Promise(function (ok, ruim) {
      var w = null, aqui = function () { if (w) w.terminate(); w = null; try { ok(render(A, st, seg)); } catch (e) { ruim(e); } };   // sem linha separada: na pagina, como antes
      if (!window.Worker) return aqui();
      try {
        w = new Worker('/static/music.js');
        w.onmessage = function (e) { M.linha = true; w.terminate(); ok(e.data); };
        w.onerror = function (e) { if (e.preventDefault) e.preventDefault(); M.linha = false; aqui(); };
        w.postMessage({ A: { sfx: A.sfx, music: A.music }, st: st, seg: seg });
      } catch (e) { aqui(); }
    });
  }

  /* ---------- mini-player ---------- */
  var M = { ctx: null, gain: null, src: null, game: null, started: false, muted: false, api: null, el: null, enabled: true, busy: false,
            repeat: 2, hist: [], target: Infinity, t0: 0, timer: 0, onOpen: null };
  try { M.muted = localStorage.getItem('pc.musicMuted') === '1'; } catch (e) { /* ok */ }
  try { M.hist = JSON.parse(localStorage.getItem('pc.musicHist') || '[]').slice(-40); } catch (e) { M.hist = []; }
  /* historico: as ultimas musicas tocadas neste aparelho ("jogo:padrao"), para o sorteio nao repetir as mesmas */
  function lembra(id, st) {
    var k = id + ':' + st; M.hist = M.hist.filter(function (x) { return x !== k; }).concat([k]).slice(-40);
    try { localStorage.setItem('pc.musicHist', JSON.stringify(M.hist)); } catch (e) { /* ok */ }
  }
  function jogosRecentes() {   // ultimos jogos tocados, do mais recente para o mais antigo, sem repetir (ate 20)
    var out = []; for (var i = M.hist.length - 1; i >= 0 && out.length < 20; i--) { var g = M.hist[i].split(':')[0]; if (out.indexOf(g) < 0) out.push(g); }
    return out;
  }
  function esc(s) { return String(s || '').replace(/[&<>"']/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]; }); }
  function ui() {
    if (!M.el) return;
    M.el.hidden = !M.enabled || !M.game;
    M.el.classList.toggle('muted', M.muted);
    document.documentElement.classList.toggle('mp-vis', !M.el.hidden);
    var t = M.el.querySelector('.mp-t');
    t.innerHTML = M.game ? '<span class="mp-in"><b>' + esc(M.game.title) + '</b>' + (M.game.author ? '<span> · ' + esc(M.game.author) + '</span>' : '') + '</span>' : '';
    var op = M.el.querySelector('[data-mp=open]'); if (op && M.game) op.setAttribute('aria-label', 'Tocando ' + M.game.title + '. Abrir o jogo');
    letreiro();
    var mb = M.el.querySelector('[data-mp=mute]');
    mb.textContent = M.muted ? '🔇' : '🔊'; mb.setAttribute('aria-label', M.muted ? 'Ligar a música' : 'Silenciar a música');
  }
  function fadeTo(v, sec) {
    if (!M.gain) return;
    var now = M.ctx.currentTime, g = M.gain.gain;
    g.cancelScheduledValues(now); g.setValueAtTime(g.value, now); g.linearRampToValueAtTime(v, now + sec);
  }
  /* nome comprido: passa devagar dentro da pilula (vai e volta, com pausa nas pontas); Reduzir movimento = reticencias */
  function letreiro() {
    var t = M.el && M.el.querySelector('.mp-t'), inn = t && t.querySelector('.mp-in'); if (!inn) return;
    t.classList.remove('scroll'); inn.style.removeProperty('--d');
    requestAnimationFrame(function () {
      var over = inn.scrollWidth - t.clientWidth;
      if (over > 4) { t.classList.add('scroll'); inn.style.setProperty('--d', (-over - 6) + 'px'); inn.style.setProperty('--t', Math.max(5, over / 30 + 3).toFixed(1) + 's'); }
    });
  }
  /* quantas voltas a musica que repete toca antes de trocar sozinha (pedido do Igor; 0 = sem parar) */
  function vigia() {
    clearInterval(M.timer); M.timer = 0;
    if (!isFinite(M.target)) return;
    M.timer = setInterval(function () {   // tempo do audio (para junto quando o jogo pausa a musica)
      if (!M.ctx || !M.src || M.busy) return;
      if (M.ctx.currentTime - M.t0 >= M.target - 1.6) { clearInterval(M.timer); M.timer = 0; fadeTo(0, 1.5); setTimeout(function () { next(); }, 1500); }
    }, 400);
  }
  function alvo(r) {
    if (r.loopStart < 0) return Infinity;                      // sem repeticao: troca no fim (onended)
    if (!M.repeat) return Infinity;
    var full = r.data.length / SR, volta = (r.data.length - r.loopStart) / SR;
    return full + (M.repeat - 1) * volta;
  }
  function stopSrc() { clearInterval(M.timer); M.timer = 0; if (M.src) { try { M.src.onended = null; M.src.stop(); } catch (e) { /* ok */ } M.src = null; } }
  function playGame(pick) {
    if (!pick) { M.game = null; ui(); return Promise.resolve(); }
    M.busy = true;
    return M.api('/api/games/' + pick.id + '/audio').then(function (A) {
      // todas as musicas do cartucho (antes so a mais longa): sorteia uma que nao tocou ha pouco
      var lista = (A.songs && A.songs.length ? A.songs : A.song ? [A.song] : []);
      if (!lista.length) throw new Error('sem musica');
      var novas = lista.filter(function (s) { return M.hist.indexOf(pick.id + ':' + s.start) < 0; });
      var esc2 = (novas.length ? novas : lista)[Math.floor(Math.random() * (novas.length || lista.length))];
      return gera(A, esc2.start, 180).then(function (r) { toca(pick, esc2.start, r); });
    }).catch(function () { M.busy = false; M.tries = (M.tries || 0) + 1; if (M.tries < 6) return next(pick.id); M.tries = 0; });
  }
  function toca(pick, st, r) {
    var buf = M.ctx.createBuffer(1, r.data.length, SR); buf.copyToChannel(r.data, 0);
    stopSrc();
    var s = M.ctx.createBufferSource(); s.buffer = buf;
    if (r.loopStart >= 0) { s.loop = true; s.loopStart = r.loopStart / SR; s.loopEnd = r.data.length / SR; }
    else s.onended = function () { next(); };
    s.connect(M.gain); s.start();
    M.src = s; M.game = pick; M.song = st; M.busy = false; M.tries = 0; ui();
    M.t0 = M.ctx.currentTime; M.r = { loopStart: r.loopStart, len: r.data.length }; M.target = alvo(r); vigia(); lembra(pick.id, st);
    M.gain.gain.setValueAtTime(0, M.ctx.currentTime);
    if (!M.muted && !M.paused) fadeTo(0.5, 2.5);   // entra suave
  }
  function next(avoid) {
    var ev = [avoid || (M.game && M.game.id)].concat(jogosRecentes()).filter(function (x, i, a) { return x && a.indexOf(x) === i; });   // o atual primeiro
    var q = '/api/music/pick' + (ev.length ? '?not=' + encodeURIComponent(ev.join(',')) : '');
    return M.api(q).then(function (r) {
      if (!r.game && M.game) return playGame(M.game);   // so ha uma musica na biblioteca: repete a mesma
      return playGame(r.game);
    }).catch(function () { M.busy = false; });
  }
  function start() {
    if (M.started || !M.enabled || !M.api) return;
    var AC = window.AudioContext || window.webkitAudioContext; if (!AC) return;
    M.started = true;
    // musica de fundo nao precisa de resposta rapida: folga maior na saida (no TV box o som craquelava)
    try { M.ctx = new AC({ latencyHint: 'playback' }); } catch (e) { M.ctx = new AC(); }
    M.gain = M.ctx.createGain(); M.gain.gain.value = 0; M.gain.connect(M.ctx.destination);
    if (M.ctx.resume) M.ctx.resume();
    next();
  }
  function firstTouch() { if (M.enabled && !document.documentElement.classList.contains('playing')) start(); }
  ['pointerdown', 'keydown'].forEach(function (ev) { document.addEventListener(ev, firstTouch, { capture: true, passive: true }); });

  window.PicoMusic = {
    render: render, firstPattern: firstPattern, SR: SR,
    init: function (api, el) {
      M.api = api; M.el = el; ui();
      el.addEventListener('click', function (e) {
        var b = e.target.closest('[data-mp]'); if (!b) return;
        if (b.dataset.mp === 'mute') {
          M.muted = !M.muted; try { localStorage.setItem('pc.musicMuted', M.muted ? '1' : '0'); } catch (x) { /* ok */ }
          if (!M.started) start(); else fadeTo(M.muted ? 0 : 0.5, 0.4); ui();
        }
        if (b.dataset.mp === 'next' && !M.busy) { if (!M.started) start(); else next(); }
        if (b.dataset.mp === 'open' && M.game && M.onOpen) M.onOpen(M.game);   // tocar no nome abre a ficha do jogo
      });
      addEventListener('resize', letreiro);
    },
    onOpen: function (fn) { M.onOpen = fn; },
    _pular: function () { if (M.ctx && isFinite(M.target)) M.t0 = M.ctx.currentTime - M.target + 2; },   // testes: chega perto do fim das voltas
    setRepeat: function (n) {
      M.repeat = n === 0 ? 0 : (n || 2);
      if (M.src && M.r) { M.target = alvo({ loopStart: M.r.loopStart, data: { length: M.r.len } }); vigia(); }
    },
    setEnabled: function (on) {
      M.enabled = !!on; ui();
      if (!on && M.started) { fadeTo(0, 0.3); setTimeout(function () { if (!M.enabled && M.ctx) M.ctx.suspend(); }, 350); }
      if (on && M.started && M.ctx) { M.ctx.resume(); if (!M.muted) fadeTo(0.5, 1); }
    },
    pause: function () { M.paused = true; if (M.started) { fadeTo(0, 0.25); setTimeout(function () { if (M.paused && M.ctx) M.ctx.suspend(); }, 300); } if (M.el) M.el.hidden = true; },
    resume: function () { M.paused = false; ui(); if (M.started && M.enabled && M.ctx) { M.ctx.resume(); if (!M.muted) fadeTo(0.5, 1.5); } },
    state: function () { return { started: M.started, muted: M.muted, game: M.game, ctx: M.ctx && M.ctx.state, gain: M.gain && M.gain.gain.value, loop: !!(M.src && M.src.loop), dur: M.src && M.src.buffer ? M.src.buffer.duration : 0,
                                   song: M.song, linha: M.linha, repeat: M.repeat, target: M.target, played: M.ctx && M.src ? M.ctx.currentTime - M.t0 : 0, hist: M.hist.slice() }; }
  };
})();
