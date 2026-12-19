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

  /* ---------- mini-player ---------- */
  var M = { ctx: null, gain: null, src: null, game: null, started: false, muted: false, api: null, el: null, enabled: true, busy: false };
  try { M.muted = localStorage.getItem('pc.musicMuted') === '1'; } catch (e) { /* ok */ }
  function esc(s) { return String(s || '').replace(/[&<>"']/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]; }); }
  function ui() {
    if (!M.el) return;
    M.el.hidden = !M.enabled || !M.game;
    M.el.classList.toggle('muted', M.muted);
    M.el.querySelector('.mp-t').innerHTML = M.game ? '<b>' + esc(M.game.title) + '</b>' + (M.game.author ? '<span> · ' + esc(M.game.author) + '</span>' : '') : '';
    var mb = M.el.querySelector('[data-mp=mute]');
    mb.textContent = M.muted ? '🔇' : '🔊'; mb.setAttribute('aria-label', M.muted ? 'Ligar a música' : 'Silenciar a música');
  }
  function fadeTo(v, sec) {
    if (!M.gain) return;
    var now = M.ctx.currentTime, g = M.gain.gain;
    g.cancelScheduledValues(now); g.setValueAtTime(g.value, now); g.linearRampToValueAtTime(v, now + sec);
  }
  function stopSrc() { if (M.src) { try { M.src.onended = null; M.src.stop(); } catch (e) { /* ok */ } M.src = null; } }
  function playGame(pick) {
    if (!pick) { M.game = null; ui(); return Promise.resolve(); }
    M.busy = true;
    return M.api('/api/games/' + pick.id + '/audio').then(function (A) {
      if (!A.song) throw new Error('sem musica longa');   // o servidor escolhe a musica mais longa do cartucho
      var st = A.song.start;
      var r = render(A, st, 180);
      var buf = M.ctx.createBuffer(1, r.data.length, SR); buf.copyToChannel(r.data, 0);
      stopSrc();
      var s = M.ctx.createBufferSource(); s.buffer = buf;
      if (r.loopStart >= 0) { s.loop = true; s.loopStart = r.loopStart / SR; s.loopEnd = r.data.length / SR; }
      else s.onended = function () { next(); };
      s.connect(M.gain); s.start();
      M.src = s; M.game = pick; M.busy = false; M.tries = 0; ui();
      M.gain.gain.setValueAtTime(0, M.ctx.currentTime);
      if (!M.muted && !M.paused) fadeTo(0.5, 2.5);   // entra suave
    }).catch(function () { M.busy = false; M.tries = (M.tries || 0) + 1; if (M.tries < 6) return next(pick.id); M.tries = 0; });
  }
  function next(avoid) {
    var q = '/api/music/pick' + ((avoid || (M.game && M.game.id)) ? '?not=' + encodeURIComponent(avoid || M.game.id) : '');
    return M.api(q).then(function (r) {
      if (!r.game && M.game) return playGame(M.game);   // so ha uma musica na biblioteca: repete a mesma
      return playGame(r.game);
    }).catch(function () { M.busy = false; });
  }
  function start() {
    if (M.started || !M.enabled || !M.api) return;
    var AC = window.AudioContext || window.webkitAudioContext; if (!AC) return;
    M.started = true;
    M.ctx = new AC(); M.gain = M.ctx.createGain(); M.gain.gain.value = 0; M.gain.connect(M.ctx.destination);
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
      });
    },
    setEnabled: function (on) {
      M.enabled = !!on; ui();
      if (!on && M.started) { fadeTo(0, 0.3); setTimeout(function () { if (!M.enabled && M.ctx) M.ctx.suspend(); }, 350); }
      if (on && M.started && M.ctx) { M.ctx.resume(); if (!M.muted) fadeTo(0.5, 1); }
    },
    pause: function () { M.paused = true; if (M.started) { fadeTo(0, 0.25); setTimeout(function () { if (M.paused && M.ctx) M.ctx.suspend(); }, 300); } if (M.el) M.el.hidden = true; },
    resume: function () { M.paused = false; ui(); if (M.started && M.enabled && M.ctx) { M.ctx.resume(); if (!M.muted) fadeTo(0.5, 1.5); } },
    state: function () { return { started: M.started, muted: M.muted, game: M.game, ctx: M.ctx && M.ctx.state, gain: M.gain && M.gain.gain.value, loop: !!(M.src && M.src.loop), dur: M.src && M.src.buffer ? M.src.buffer.duration : 0 }; }
  };
})();
