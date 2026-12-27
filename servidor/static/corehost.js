/* PicoCluster - "frontend" libretro proprio para os emuladores alternativos (FAKE-08 e Retro8).
   Roda dentro do /frame/core.html?g=ID&core=fake08, no lugar do HTML exportado pelo PICO-8, e imita o que o player.js espera dele:
   - #canvas com a imagem 128x128 (os filtros leem dali);
   - window.pico8_buttons[jogador] e window.pico8_mouse (o player.js escreve, aqui vira entrada do nucleo);
   - saves do jogo (cartdata) em /user_data no IndexedDB (IDBFS), o mesmo lugar do PICO-8: a sincronizacao com o servidor nao muda;
   - window.p8_create_audio_context() para liberar o som no 1o toque;
   - window.__pcCore.saveState()/loadState() = save state (retro_serialize/retro_unserialize do nucleo).
   Nada aqui e do PICO-8 oficial.

   Duas partes no mesmo arquivo (26/12, som picotado na Mi Box):
   - MOTOR: o emulador em si. Roda numa linha separada (Web Worker, outro nucleo do processador), entao desenhar a pagina e ler o
     controle nao atrasam o jogo, e o jogo pesado nao trava a pagina.
   - TELA: o que fica na pagina: imagem no #canvas, som, controle. O som nao vem mais preso a cada quadro do jogo: a TELA pede ao
     MOTOR (pc_som, remendo nosso nos nucleos) e entrega os pedacos ao navegador ja prontos, com folga. Jogo lento = jogo lento,
     mas com a musica inteira. Sem Web Worker (navegador antigo), o MOTOR roda na pagina, com o mesmo codigo. */
(function () {
  'use strict';
  var FACTORY = { fake08: 'createFake08', retro8: 'createRetro8' }, STEP = 1000 / 60;

  /* ================= MOTOR: conversa so por mensagens. enviar(msg, transferir) -> TELA; devolve a funcao que recebe ================= */
  function motor(enviar, carrega) {
    var G = typeof self !== 'undefined' ? self : window;
    var M = null, CORE = '', B = [0, 0, 0, 0, 0, 0, 0, 0], RATO = [0, 0, 0], log = [], pronto = false, parado = false;
    var SAVE_DIR = null, SYS_DIR = null, LOG = 0;
    function anota(t) { log.push(String(t)); if (log.length > 60) log.shift(); }
    function str(s) { var n = M.lengthBytesUTF8(s) + 1, p = M._malloc(n); M.stringToUTF8(s, p, n); return p; }

    /* ---- environment: so o que o FAKE-08 pede ---- */
    function env(cmd, data) {
      cmd = cmd & 0xffff;
      switch (cmd) {
        case 3: M.HEAPU8[data] = 1; return 1;                                            // GET_CAN_DUPE
        case 9: M.HEAPU32[data >> 2] = SYS_DIR; return 1;                                 // GET_SYSTEM_DIRECTORY
        case 31: M.HEAPU32[data >> 2] = SAVE_DIR; return 1;                               // GET_SAVE_DIRECTORY -> /user_data
        case 10: return M.HEAP32[data >> 2] === 2 ? 1 : 0;                                // SET_PIXEL_FORMAT: so RGB565
        case 17: M.HEAPU8[data] = 0; return 1;                                            // GET_VARIABLE_UPDATE: nada mudou
        case 24: M.HEAPU32[data >> 2] = (1 << 1) | (1 << 6); M.HEAPU32[(data >> 2) + 1] = 0; return 1;   // joypad + ponteiro
        case 27: M.HEAPU32[data >> 2] = LOG; return 1;                                    // GET_LOG_INTERFACE (so o texto, para depurar)
        default: return 0;
      }
    }

    /* ---- imagem: guarda onde o nucleo desenhou; converte (RGB565 -> RGBA, por tabela) so o ultimo quadro, e so se mudou ---- */
    var quadro = null, antes = null, livres = [], COR = null;
    function video(data, w, h, pitch) { if (data) quadro = { p: data >> 1, w: w, h: h, l: pitch >> 1 }; }
    function tabela() {
      COR = new Uint32Array(65536);
      for (var c = 0; c < 65536; c++) COR[c] = (0xff000000 | (Math.round((c & 31) * 255 / 31) << 16) | (Math.round(((c >> 5) & 63) * 255 / 63) << 8) | Math.round(((c >> 11) & 31) * 255 / 31)) >>> 0;
    }
    function imagem() {   // devolve o ArrayBuffer RGBA, ou null se a tela esta igual a de antes
      var q = quadro; quadro = null; if (!q) return null;
      if (!COR) tabela();
      var src = M.HEAPU16, n = q.w * q.h, x, y, o, i = 0, mudou = !antes || antes.length !== n;
      if (mudou) antes = new Uint16Array(n);
      for (y = 0; y < q.h; y++) { o = q.p + y * q.l; for (x = 0; x < q.w; x++, i++) if (antes[i] !== src[o + x]) { antes[i] = src[o + x]; mudou = true; } }
      if (!mudou) return null;
      var b = livres.pop(); if (!b || b.byteLength !== n * 4) b = new ArrayBuffer(n * 4);
      var d = new Uint32Array(b);
      for (i = 0; i < n; i++) d[i] = COR[antes[i]];
      return b;
    }

    /* ---- som: so quando a TELA pede (pc_som); o nucleo entrega estereo igual nos dois lados ---- */
    var som = null, somN = 0;
    function audioBatch(data, frames) {
      if (som) { var s = M.HEAP16, p = data >> 1, k = Math.min(frames, som.length - somN); for (var i = 0; i < k; i++) som[somN++] = s[p + i * 2] / 32768; }
      return frames;
    }
    function gera(n) { som = new Float32Array(n); somN = 0; M._pc_som(n); var r = som; som = null; return r; }

    /* ---- entrada: pico8_buttons[jogador] (bits do PICO-8) -> botoes libretro ---- */
    var ID2BIT = null;
    function inputState(port, device, index, id) {
      if ((device & 0xff) === 1) { var bit = ID2BIT[id]; return bit && (B[port] & bit) ? 1 : 0; }
      if ((device & 0xff) === 6 && port === 0) {
        if (id === 0) return Math.max(-32767, Math.min(32767, Math.round((RATO[0] - 64) * 512)));
        if (id === 1) return Math.max(-32767, Math.min(32767, Math.round((RATO[1] - 64) * 512)));
        if (id === 2) return RATO[2] & 1 ? 1 : 0;
      }
      return 0;
    }

    /* ---- saves do jogo: IDBFS em /user_data (mesmo banco que o PICO-8 usa). O nucleo so gravaria o cartdata ao fechar o
       cartucho: pc_flush_cartdata (remendo nosso) grava agora ---- */
    function sync(fromDb) { return new Promise(function (ok) { try { M.FS.syncfs(fromDb, function () { ok(); }); } catch (e) { ok(); } }); }
    var fila = Promise.resolve();   // um syncfs de cada vez
    function grava() {
      try { if (M._pc_flush_cartdata) M._pc_flush_cartdata(); } catch (e) { /* ok */ }
      return (fila = fila.then(function () { return sync(false); }));
    }

    /* ---- laco: 60 passos por segundo de jogo. Atrasou: roda alguns passos a mais; atrasou demais (aparelho lento), o jogo
       fica mais lento em vez de travar. Entre uma volta e outra atende os pedidos de som e de controle. ---- */
    var last = 0, acc = 0, frames = 0, volta = 0, uso = 0, medeT = 0, medeF = 0, canal = new MessageChannel(), tm = 0;
    canal.port1.onmessage = function () { passo(); };
    function passo() {
      tm = 0; if (!pronto || parado) { last = 0; return; }
      var t = performance.now(), n = 0, img = null;
      if (!last) { last = t; if (!medeT) { medeT = t; medeF = frames; uso = 0; } }
      acc = Math.min(acc + t - last, 120); last = t;
      while (acc >= STEP && n < 4) { M._retro_run(); acc -= STEP; n++; frames++; if (performance.now() - t > 24) break; }
      if (n) img = imagem();
      if (img) enviar({ t: 'q', n: frames, w: 128, h: antes.length / 128, img: img }, [img]);
      else if (++volta % 6 === 0) enviar({ t: 'q', n: frames });
      var fim = performance.now(); uso += fim - t;
      if (fim - medeT > 2000) { enviar({ t: 'm', vel: (frames - medeF) * STEP / (fim - medeT), uso: uso / (fim - medeT) }); medeT = fim; medeF = frames; uso = 0; }
      agenda(STEP - acc - (fim - t));
    }
    function agenda(ms) { if (ms < 1) canal.port2.postMessage(0); else tm = setTimeout(passo, ms); }
    function anda(on) {
      if (on === !parado) return;
      parado = !on; clearTimeout(tm); last = 0; acc = 0; medeT = 0;
      if (on) canal.port2.postMessage(0);
    }

    function abre(game, core) {
      CORE = core;
      ID2BIT = CORE === 'retro8' ? { 6: 1, 7: 2, 4: 4, 5: 8, 8: 16, 0: 32, 3: 64 }    // o Retro8 le A=O e B=X
        : { 6: 1, 7: 2, 4: 4, 5: 8, 0: 16, 8: 32, 3: 64 };     // esquerda, direita, cima, baixo, B=O, A=X, Start
      Promise.resolve().then(function () { return carrega('/static/cores/' + CORE + '.js'); }).then(function () {
        return Promise.all([   // stdin vazio (null): o nucleo nunca abre a caixa "Input" do navegador
          G[FACTORY[CORE]]({ stdin: function () { return null; }, locateFile: function (f) { return '/static/cores/' + f; }, print: anota, printErr: function (t) { anota('! ' + t); } }),
          fetch('/api/games/' + encodeURIComponent(game) + '/cart', { credentials: 'same-origin' }).then(function (r) {
            if (!r.ok) throw new Error('nao consegui abrir o cartucho (' + r.status + ')');
            var nm = (r.headers.get('X-Cart-Name') || 'cart.p8.png').replace(/[^A-Za-z0-9._-]/g, '_');
            return r.arrayBuffer().then(function (b) { return { name: nm, bytes: new Uint8Array(b) }; });
          })
        ]);
      }).then(function (res) {
        M = res[0]; var cart = res[1];
        M.FS.mkdir('/user_data'); M.FS.mount(M.FS.filesystems.IDBFS, {}, '/user_data');
        M.FS.mkdir('/system'); M.FS.mkdir('/carts');
        M.FS.writeFile('/carts/' + cart.name, cart.bytes);
        return sync(true).then(function () {
          SAVE_DIR = str('/user_data'); SYS_DIR = str('/system');
          LOG = M.addFunction(function (lvl, fmt) { anota(lvl + ' ' + M.UTF8ToString(fmt).trim()); }, 'viii');
          M._retro_set_environment(M.addFunction(env, 'iii'));
          M._retro_set_video_refresh(M.addFunction(video, 'viiii'));
          M._retro_set_audio_sample(M.addFunction(function () {}, 'vii'));
          M._retro_set_audio_sample_batch(M.addFunction(audioBatch, 'iii'));
          M._retro_set_input_poll(M.addFunction(function () {}, 'v'));
          M._retro_set_input_state(M.addFunction(inputState, 'iiiii'));
          M._retro_init();
          var av = M._malloc(48); M._retro_get_system_av_info(av);   // timing.sample_rate (double) fica no byte 32
          var sr = Math.round(new DataView(M.HEAPU8.buffer).getFloat64(av + 32, true)); M._free(av);
          if (!(sr >= 8000 && sr <= 96000)) sr = 22050;
          var info = M._malloc(16), dp = M._malloc(cart.bytes.length + 1);
          M.HEAPU8.set(cart.bytes, dp); M.HEAPU8[dp + cart.bytes.length] = 0;   // o Retro8 le o .p8 como texto terminado em zero
          M.HEAPU32[info >> 2] = str('/carts/' + cart.name); M.HEAPU32[(info >> 2) + 1] = dp; M.HEAPU32[(info >> 2) + 2] = cart.bytes.length; M.HEAPU32[(info >> 2) + 3] = 0;
          if (!M._retro_load_game(info)) throw new Error('o emulador nao abriu este cartucho');
          var bad = log.filter(function (l) { return /Error on luaL_loadString/.test(l); }).length;
          if (bad) {   // o Retro8 nao entendeu o codigo (cartucho feito para um PICO-8 mais novo): avisa em vez de tela preta
            var why = log[log.indexOf('Error on luaL_loadString') + 1] || '';
            throw new Error('O ' + (CORE === 'retro8' ? 'Retro8' : 'emulador') + ' não entende este cartucho (feito para um PICO-8 mais novo). Use o FAKE-08 ou o PICO-8 nativo.' + (why ? '\n\n' + why.slice(0, 140) : ''));
          }
          M._pc_som_separado(1);
          pronto = true; enviar({ t: 'pronto', src: sr, log: log });
          setInterval(function () { if (!parado) grava(); }, 3000);   // cartdata vai para o IndexedDB; o player.js manda ao servidor
          if (!parado) passo();
        });
      }).catch(function (e) { enviar({ t: 'erro', msg: String(e && e.message || e), log: log }); });
    }

    function estado() {
      var n = M._retro_serialize_size(), p = M._malloc(n);
      try { if (!M._retro_serialize(p, n)) throw new Error('o emulador nao conseguiu salvar o estado'); return M.HEAPU8.slice(p, p + n); }
      finally { M._free(p); }
    }
    function volta_estado(u8) {
      var p = M._malloc(u8.length);
      try { M.HEAPU8.set(u8, p); if (!M._retro_unserialize(p, u8.length)) throw new Error('estado salvo incompativel'); return true; }
      finally { M._free(p); }
    }
    var PEDIDOS = { estado: estado, volta: function (m) { return volta_estado(m.v); }, salva: function () { return grava().then(function () { return true; }); } };

    return function (m) {
      if (m.t === 'abre') return abre(m.game, m.core);
      if (m.t === 'b') { B = m.b; RATO = m.r; return; }
      if (m.t === 'img') { if (livres.length < 3) livres.push(m.b); return; }
      if (m.t === 'anda') return anda(m.v);
      if (m.t === 'som') { if (!pronto) return; var t = performance.now(), d = gera(m.n); uso += performance.now() - t; return enviar({ t: 'som', d: d }, [d.buffer]); }
      if (PEDIDOS[m.t]) Promise.resolve().then(function () { return PEDIDOS[m.t](m); })
        .then(function (v) { enviar({ t: 'r', id: m.id, v: v }); }, function (e) { enviar({ t: 'r', id: m.id, erro: String(e && e.message || e) }); });
    };
  }

  if (typeof document === 'undefined') {   // dentro do Web Worker: so o MOTOR
    var recebe = motor(function (m, tr) { self.postMessage(m, tr || []); }, function (u) { importScripts(u); });
    self.onmessage = function (e) { recebe(e.data); };
    return;
  }

  /* ================= TELA ================= */
  var q = new URLSearchParams(location.search), GAME = q.get('g') || '', CORE = q.get('core') || 'fake08';
  window.pico8_buttons = window.pico8_buttons || [0, 0, 0, 0, 0, 0, 0, 0];
  window.pico8_mouse = window.pico8_mouse || [0, 0, 0];
  var cv = document.getElementById('canvas'), cx = cv.getContext('2d');
  var A = { ctx: null, saida: null, buf: new Float32Array(22050), w: 0, rate: 22050, src: 22050, vazio: 0, muted: false };   // src = taxa que o nucleo entrega; buf = ultimo segundo tocado
  var state = { ready: false, frames: 0, error: '', fps: 60, core: CORE, log: [], modo: '', vel: 0, uso: 0, faltas: 0 };
  window.__pcCore = state; window.__pcAudio = A;
  var SF = window.PicoSomFila, TV = !!(SF && SF.tv()), FILA = TV && SF.modo() === 'fila';

  function fail(msg) { state.error = msg; var d = document.createElement('div'); d.className = 'pc-err'; d.textContent = msg; document.body.appendChild(d); }

  /* ---- MOTOR numa linha separada; se o navegador nao deixar, na propria pagina ---- */
  var manda = null, esperando = {}, pedidoN = 0;
  function naPagina() {
    state.modo = 'junto';
    var r = motor(function (m) { setTimeout(function () { chegou(m); }, 0); }, function (u) {
      return new Promise(function (ok, nao) { var s = document.createElement('script'); s.src = u; s.onload = ok; s.onerror = function () { nao(new Error('nao consegui carregar o emulador')); }; document.head.appendChild(s); });
    });
    manda = function (m) { r(m); };
    manda({ t: 'abre', game: GAME, core: CORE });
  }
  function liga() {
    var w = null; try { if (window.Worker && !window.__pcSemWorker) w = new Worker('/static/corehost.js'); } catch (e) { w = null; }
    if (!w) return naPagina();
    state.modo = 'separado';
    var vivo = false;
    w.onmessage = function (e) { vivo = true; chegou(e.data); };
    w.onerror = function (e) { if (e && e.preventDefault) e.preventDefault(); if (vivo) { if (!state.ready) fail('O emulador parou: ' + (e.message || 'erro')); return; } w.terminate(); naPagina(); };
    manda = function (m, tr) { w.postMessage(m, tr || []); };
    manda({ t: 'abre', game: GAME, core: CORE });
  }
  function pede(t, extra) { return new Promise(function (ok, nao) { var id = ++pedidoN; esperando[id] = [ok, nao]; manda(Object.assign({ t: t, id: id }, extra || {})); }); }

  function chegou(m) {
    if (m.t === 'q') { state.frames = m.n; if (m.img) mostra(m); }
    else if (m.t === 'som') toca(m.d);
    else if (m.t === 'm') { state.vel = m.vel; state.uso = m.uso; guarda(); }
    else if (m.t === 'r') { var p = esperando[m.id]; delete esperando[m.id]; if (p) { if (m.erro) p[1](new Error(m.erro)); else p[0](m.v); } }
    else if (m.t === 'pronto') {
      state.log = m.log; if (m.src !== A.src) { A.src = m.src; A.buf = new Float32Array(m.src); A.w = 0; if (A.ctx) { A.ctx.close(); A.ctx = null; startAudio(); } }
      state.ready = true; window.__ready = true; if (document.hidden) visivel(); controle();
    } else if (m.t === 'erro') { state.log = m.log; fail(m.msg); }
  }

  /* ---- imagem: o quadro mais novo entra no #canvas quando a tela for desenhar ---- */
  var novo = null, marcado = false;
  function mostra(m) {
    if (novo) manda({ t: 'img', b: novo.img }, [novo.img]);
    novo = m; if (!marcado) { marcado = true; requestAnimationFrame(desenha); }
  }
  function desenha() {
    marcado = false; var m = novo; novo = null; if (!m) return;
    if (cv.width !== m.w || cv.height !== m.h) { cv.width = m.w; cv.height = m.h; }
    cx.putImageData(new ImageData(new Uint8ClampedArray(m.img), m.w, m.h), 0, 0);
    manda({ t: 'img', b: m.img }, [m.img]);
  }

  /* ---- som: pede ao MOTOR ate ter "folga" segundos prontos e marca a hora de cada pedaco. Faltou som: a folga aumenta. ---- */
  var folga = FILA ? 0.2 : 0.09, MAX = FILA ? 0.6 : 0.3, quadroSom = -1, voando = 0, inicio = 0, resto = 0, ultimo = 0;
  function startAudio() {
    if (A.ctx) { if (A.ctx.state === 'suspended' && !state.paused && !document.hidden) A.ctx.resume(); return; }
    var AC = window.AudioContext || window.webkitAudioContext; if (!AC) return;
    try { A.ctx = new AC({ sampleRate: A.src, latencyHint: TV ? 'playback' : 'interactive' }); } catch (e) { A.ctx = new AC(); }
    A.rate = A.ctx.sampleRate; quadroSom = -1; inicio = 0; resto = 0; ultimo = 0;
    A.saida = A.ctx.createGain(); A.saida.gain.value = A.muted ? 0 : 1; A.saida.connect(A.ctx.destination);
    folga = Math.min(MAX, Math.max(folga, 2 * (A.ctx.baseLatency || 0) + 0.05));
    if (A.ctx.state === 'suspended') A.ctx.resume();
  }
  function enche() {
    if (!A.ctx || A.ctx.state !== 'running' || !state.ready || state.paused || document.hidden) return;
    var n = Math.round(A.src * 0.0232), tem = (quadroSom < 0 ? 0 : Math.max(0, quadroSom / A.rate - A.ctx.currentTime)) + voando / A.src;
    for (var g = 0; g < 30 && tem < folga; g++) { voando += n; tem += n / A.src; manda({ t: 'som', n: n }); }
  }
  function toca(d) {
    voando = Math.max(0, voando - d.length); if (!A.ctx) return;
    for (var i = 0; i < d.length; i++) { A.buf[A.w] = d[i]; A.w = (A.w + 1) % A.buf.length; }
    var o = A.rate === A.src ? d : outraTaxa(d); if (!o.length) return;
    var agora = A.ctx.currentTime, emenda = false;
    if (!inicio) inicio = agora || 0.0001;
    if (quadroSom < 0 || quadroSom / A.rate < agora + 0.003) {   // comeco, ou a fila esvaziou
      if (quadroSom >= 0 && A.ctx.state === 'running') {
        A.vazio += Math.max(0, Math.round((agora - quadroSom / A.rate) * A.rate));
        if (agora - inicio > 3) { state.faltas++; folga = Math.min(MAX, folga + 0.05); }
      }
      quadroSom = Math.ceil((agora + 0.02) * A.rate); emenda = true;
    }
    var b = A.ctx.createBuffer(1, o.length, A.rate), c = b.getChannelData(0); c.set(o);
    if (emenda) { var k = Math.min(o.length, Math.round(A.rate * 0.005)); for (i = 0; i < k; i++) c[i] *= i / k; }
    var s = A.ctx.createBufferSource(); s.buffer = b; s.connect(A.saida); s.start(quadroSom / A.rate); quadroSom += o.length;
    enche();
  }
  function outraTaxa(d) {   // navegador que nao aceita a taxa do nucleo: converte sem emenda entre os pedacos
    var passo = A.src / A.rate, out = [], x = resto;   // x conta a partir da ultima amostra do pedaco anterior
    while (x < d.length) { var i = Math.floor(x), a = i ? d[i - 1] : ultimo, b = d[i]; out.push(a + (b - a) * (x - i)); x += passo; }
    resto = x - d.length; ultimo = d[d.length - 1]; return out;
  }
  setInterval(enche, 15);
  window.p8_create_audio_context = startAudio;
  ['pointerdown', 'keydown', 'touchstart'].forEach(function (e) { document.addEventListener(e, startAudio, { passive: true }); });

  /* ---- controle: o player.js escreve em pico8_buttons/pico8_mouse; aqui so avisa o MOTOR quando muda ---- */
  var ant = '';
  /* teclado do computador e controle remoto, com as teclas do PICO-8: setas, Z/C/N = O, X/V/M = X, Enter/P = Pausa; jogador 2: S F E D, Tab/Shift
     = O, Q/A = X. Na TV o OK do controle remoto (Enter) e X, como no emulador nativo. (e.code: a tecla de mentira do teclado virtual nao conta.) */
  var TECLA = { ArrowLeft: 0, ArrowRight: 1, ArrowUp: 2, ArrowDown: 3, KeyZ: 4, KeyC: 4, KeyN: 4, KeyX: 5, KeyV: 5, KeyM: 5, Enter: TV ? 5 : 6, NumpadEnter: TV ? 5 : 6, KeyP: 6,
    KeyS: 8, KeyF: 9, KeyE: 10, KeyD: 11, Tab: 12, ShiftLeft: 12, KeyQ: 13, KeyA: 13 }, presas = {};
  function tecla(e) {
    var n = TECLA[e.code]; if (n === undefined || e.ctrlKey || e.metaKey || e.altKey) return;
    if (e.type === 'keydown') presas[e.code] = 1; else delete presas[e.code];
    e.preventDefault();
  }
  document.addEventListener('keydown', tecla); document.addEventListener('keyup', tecla); addEventListener('blur', function () { presas = {}; });
  function controle() {
    var b = Array.prototype.slice.call(window.pico8_buttons), r = window.pico8_mouse || [0, 0, 0], c, k;
    for (c in presas) b[TECLA[c] >> 3] |= 1 << (TECLA[c] & 7);
    k = b.join() + ';' + r.join();
    if (k !== ant) { ant = k; manda({ t: 'b', b: b, r: Array.prototype.slice.call(r) }); }
    enche(); requestAnimationFrame(controle);
  }

  /* ---- TV: como foi o ultimo jogo (Ajustes > App Android > Som dos jogos) ---- */
  function guarda() {
    if (!TV) return;
    try { window.parent.localStorage.setItem('pc.tvsom.info', JSON.stringify({ nucleo: true, modo: state.modo, faltas: state.faltas, folga: Math.round(folga * 1000), vel: Math.round(state.vel * 100), carga: Math.round(state.uso * 100), t: Date.now() })); } catch (e) { /* ok */ }
  }

  /* ---- parar e voltar: menu Home aberto ou aba escondida = jogo e som congelados no lugar ---- */
  function visivel() {
    var anda = !state.paused && !document.hidden; if (manda) manda({ t: 'anda', v: anda });
    if (A.ctx) { if (anda) A.ctx.resume(); else if (A.ctx.state === 'running') A.ctx.suspend(); }
  }
  document.addEventListener('visibilitychange', visivel);

  state.saveState = function () { return pede('estado'); };
  state.loadState = function (u8) { return pede('volta', { v: u8 }); };
  state.pause = function (on) { state.paused = !!on; presas = {}; visivel(); return state.paused; };
  state.toggleSound = function () { A.muted = !A.muted; if (A.saida) A.saida.gain.value = A.muted ? 0 : 1; return A.muted; };
  state.flushSaves = function () { return pede('salva'); };
  addEventListener('pagehide', function () { if (state.ready) manda({ t: 'salva', id: 0 }); });
  liga();
})();
