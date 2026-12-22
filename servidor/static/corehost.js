/* PicoCluster - "frontend" libretro proprio para os emuladores alternativos (FAKE-08 e Retro8).
   Roda dentro do /frame/core.html?g=ID&core=fake08, no lugar do HTML exportado pelo PICO-8, e imita o que o player.js espera dele:
   - #canvas com a imagem 128x128 (os filtros leem dali);
   - window.pico8_buttons[jogador] e window.pico8_mouse (o player.js escreve, aqui vira entrada do nucleo);
   - saves do jogo (cartdata) em /user_data no IndexedDB (IDBFS), o mesmo lugar do PICO-8: a sincronizacao com o servidor nao muda;
   - window.p8_create_audio_context() para liberar o som no 1o toque;
   - window.__pcCore.saveState()/loadState() = save state (retro_serialize/retro_unserialize do nucleo).
   Nada aqui e do PICO-8 oficial. */
(function () {
  'use strict';
  var q = new URLSearchParams(location.search), GAME = q.get('g') || '', CORE = q.get('core') || 'fake08';
  var FACTORY = { fake08: 'createFake08', retro8: 'createRetro8' };
  var B = window.pico8_buttons = window.pico8_buttons || [0, 0, 0, 0, 0, 0, 0, 0];
  window.pico8_mouse = window.pico8_mouse || [0, 0, 0];
  var cv = document.getElementById('canvas'), cx = cv.getContext('2d'), img = cx.createImageData(128, 128);
  var M = null, A = { ctx: null, node: null, buf: new Float32Array(22050), r: 0, w: 0, n: 0, rate: 22050, src: 22050 };   // src = taxa que o nucleo entrega
  var state = { ready: false, frames: 0, error: '', fps: 60, core: CORE, log: [] };
  window.__pcCore = state;

  function str(s) { var n = M.lengthBytesUTF8(s) + 1, p = M._malloc(n); M.stringToUTF8(s, p, n); return p; }
  var SAVE_DIR = null, SYS_DIR = null, LOG = 0;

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
  /* ---- imagem: RGB565 -> RGBA no #canvas ---- */
  function video(data, w, h, pitch) {
    if (!data) return;
    if (w !== img.width || h !== img.height) { cv.width = w; cv.height = h; img = cx.createImageData(w, h); }
    var src = M.HEAPU16, d = img.data, row = pitch >> 1, base = data >> 1, i = 0;
    for (var y = 0; y < h; y++) {
      var o = base + y * row;
      for (var x = 0; x < w; x++) {
        var c = src[o + x];
        d[i] = ((c >> 11) & 31) * 255 / 31; d[i + 1] = ((c >> 5) & 63) * 255 / 63; d[i + 2] = (c & 31) * 255 / 31; d[i + 3] = 255; i += 4;
      }
    }
    cx.putImageData(img, 0, 0);
  }
  /* ---- som: o nucleo entrega 22050 Hz (FAKE-08) ou 44100 Hz (Retro8); fila circular tocada por um ScriptProcessor (funciona em todo navegador) ---- */
  function audioBatch(data, frames) {
    var s = M.HEAP16, p = data >> 1, cap = A.buf.length;
    if (A.n + frames > cap * 0.5) { A.r = (A.r + frames) % cap; A.n -= frames; if (A.n < 0) A.n = 0; }   // atrasou demais: descarta o mais velho
    for (var i = 0; i < frames; i++) { A.buf[A.w] = s[p + i * 2] / 32768; A.w = (A.w + 1) % cap; }
    A.n = Math.min(cap, A.n + frames);
    return frames;
  }
  function startAudio() {
    if (A.ctx) { if (A.ctx.state === 'suspended') A.ctx.resume(); return; }
    var AC = window.AudioContext || window.webkitAudioContext; if (!AC) return;
    // TV box (app Android na TV): processador fraco, o som craquelava -> mais folga (buffer 4x maior e latencia de reproducao)
    var tv = false; try { tv = !!(window.parent.PicoApp && window.parent.PicoApp.tv && window.parent.PicoApp.tv()); } catch (e) { /* ok */ }
    var opt = tv ? { sampleRate: A.src, latencyHint: 'playback' } : { sampleRate: A.src };
    try { A.ctx = new AC(opt); } catch (e) { A.ctx = new AC(); }
    A.rate = A.ctx.sampleRate;
    var frac = 0;
    A.node = A.ctx.createScriptProcessor(tv ? 4096 : 1024, 0, 1);
    A.node.onaudioprocess = function (ev) {
      var out = ev.outputBuffer.getChannelData(0), cap = A.buf.length, step = A.src / A.rate;
      for (var i = 0; i < out.length; i++) {
        if (state.paused) out[i] = 0;
        else if (A.n > 1) { var a = A.buf[A.r], b = A.buf[(A.r + 1) % cap]; out[i] = A.muted ? 0 : a + (b - a) * frac; frac += step; while (frac >= 1) { frac -= 1; A.r = (A.r + 1) % cap; A.n--; } }
        else out[i] = 0;
      }
    };
    A.node.connect(A.ctx.destination);
    if (A.ctx.state === 'suspended') A.ctx.resume();
  }
  window.p8_create_audio_context = startAudio;
  ['pointerdown', 'keydown', 'touchstart'].forEach(function (e) { document.addEventListener(e, startAudio, { passive: true }); });
  window.__pcAudio = A;

  /* ---- entrada: pico8_buttons[jogador] (bits do PICO-8) -> botoes libretro ---- */
  var ID2BIT = CORE === 'retro8' ? { 6: 1, 7: 2, 4: 4, 5: 8, 8: 16, 0: 32, 3: 64 }    // o Retro8 le A=O e B=X
    : { 6: 1, 7: 2, 4: 4, 5: 8, 0: 16, 8: 32, 3: 64 };     // esquerda, direita, cima, baixo, B=O, A=X, Start
  function inputState(port, device, index, id) {
    if ((device & 0xff) === 1) { var bit = ID2BIT[id]; return bit && (B[port] & bit) ? 1 : 0; }
    if ((device & 0xff) === 6 && port === 0) {
      var m = window.pico8_mouse || [0, 0, 0];
      if (id === 0) return Math.max(-32767, Math.min(32767, Math.round((m[0] - 64) * 512)));
      if (id === 1) return Math.max(-32767, Math.min(32767, Math.round((m[1] - 64) * 512)));
      if (id === 2) return m[2] & 1 ? 1 : 0;
    }
    return 0;
  }

  /* ---- saves do jogo: IDBFS em /user_data (mesmo banco que o PICO-8 usa) ---- */
  function sync(fromDb) { return new Promise(function (ok) { try { M.FS.syncfs(fromDb, function () { ok(); }); } catch (e) { ok(); } }); }
  var syncing = false;
  function saveSoon() {   // o FAKE-08 so grava o cartdata ao fechar o cartucho: pc_flush_cartdata (remendo nosso) grava agora
    if (syncing || !state.ready) return; syncing = true;
    try { if (M._pc_flush_cartdata) M._pc_flush_cartdata(); } catch (e) { /* ok */ }
    sync(false).then(function () { syncing = false; });
  }

  /* ---- laco: 60 quadros por segundo de jogo, independente da tela ---- */
  var last = 0, acc = 0, STEP = 1000 / 60;
  function loop(t) {
    if (!last) last = t;
    acc += Math.min(250, t - last); last = t;
    var n = 0;
    if (state.paused) acc = 0;   // menu Home aberto: o jogo fica parado (sem quadros e sem som)
    while (acc >= STEP && n < 4) { M._retro_run(); acc -= STEP; n++; state.frames++; }
    if (n === 4) acc = 0;
    requestAnimationFrame(loop);
  }

  state.saveState = function () {
    var n = M._retro_serialize_size(), p = M._malloc(n);
    try { if (!M._retro_serialize(p, n)) throw new Error('o emulador nao conseguiu salvar o estado'); return M.HEAPU8.slice(p, p + n); }
    finally { M._free(p); }
  };
  state.loadState = function (u8) {
    var p = M._malloc(u8.length);
    try { M.HEAPU8.set(u8, p); if (!M._retro_unserialize(p, u8.length)) throw new Error('estado salvo incompativel'); return true; }
    finally { M._free(p); }
  };
  state.pause = function (on) { state.paused = !!on; if (on) A.n = 0; return state.paused; };
  state.toggleSound = function () { A.muted = !A.muted; return A.muted; };
  state.flushSaves = function () { try { if (M._pc_flush_cartdata) M._pc_flush_cartdata(); } catch (e) { /* ok */ } return sync(false); };

  function fail(msg) { state.error = msg; var d = document.createElement('div'); d.className = 'pc-err'; d.textContent = msg; document.body.appendChild(d); }

  Promise.all([   // stdin vazio (null): o nucleo nunca abre a caixa "Input" do navegador
    window[FACTORY[CORE]]({ stdin: function () { return null; }, locateFile: function (f) { return '/static/cores/' + f; }, print: function (t) { state.log.push(String(t)); if (state.log.length > 60) state.log.shift(); }, printErr: function (t) { state.log.push('! ' + t); } }),
    fetch('/api/games/' + encodeURIComponent(GAME) + '/cart', { credentials: 'same-origin' }).then(function (r) {
      if (!r.ok) throw new Error('nao consegui abrir o cartucho (' + r.status + ')');
      var nm = (r.headers.get('X-Cart-Name') || 'cart.p8.png').replace(/[^A-Za-z0-9._-]/g, '_');
      return r.arrayBuffer().then(function (b) { return { name: nm, bytes: new Uint8Array(b) }; });
    })
  ]).then(function (res) {
    M = res[0]; var cart = res[1];
    M.FS.mkdir('/user_data'); M.FS.mount(M.FS.filesystems.IDBFS, {}, '/user_data');
    M.FS.mkdir('/system'); M.FS.mkdir('/carts');
    M.FS.writeFile('/carts/' + cart.name, cart.bytes);
    return sync(true).then(function () {
      SAVE_DIR = str('/user_data'); SYS_DIR = str('/system');
      LOG = M.addFunction(function (lvl, fmt) { state.log.push(lvl + ' ' + M.UTF8ToString(fmt).trim()); if (state.log.length > 60) state.log.shift(); }, 'viii');
      M._retro_set_environment(M.addFunction(env, 'iii'));
      M._retro_set_video_refresh(M.addFunction(video, 'viiii'));
      M._retro_set_audio_sample(M.addFunction(function () {}, 'vii'));
      M._retro_set_audio_sample_batch(M.addFunction(audioBatch, 'iii'));
      M._retro_set_input_poll(M.addFunction(function () {}, 'v'));
      M._retro_set_input_state(M.addFunction(inputState, 'iiiii'));
      M._retro_init();
      var av = M._malloc(48); M._retro_get_system_av_info(av);   // timing.sample_rate (double) fica no byte 32
      var sr = Math.round(new DataView(M.HEAPU8.buffer).getFloat64(av + 32, true)); M._free(av);
      if (sr >= 8000 && sr <= 96000 && sr !== A.src) { A.src = sr; A.buf = new Float32Array(sr); A.r = A.w = A.n = 0; }
      var info = M._malloc(16), dp = M._malloc(cart.bytes.length + 1);
      M.HEAPU8.set(cart.bytes, dp); M.HEAPU8[dp + cart.bytes.length] = 0;   // o Retro8 le o .p8 como texto terminado em zero
      M.HEAPU32[info >> 2] = str('/carts/' + cart.name); M.HEAPU32[(info >> 2) + 1] = dp; M.HEAPU32[(info >> 2) + 2] = cart.bytes.length; M.HEAPU32[(info >> 2) + 3] = 0;
      if (!M._retro_load_game(info)) throw new Error('o emulador nao abriu este cartucho');
      var bad = state.log.filter(function (l) { return /Error on luaL_loadString/.test(l); }).length;
      if (bad) {   // o Retro8 nao entendeu o codigo (cartucho feito para um PICO-8 mais novo): avisa em vez de tela preta
        var why = state.log[state.log.indexOf('Error on luaL_loadString') + 1] || '';
        throw new Error('O ' + (CORE === 'retro8' ? 'Retro8' : 'emulador') + ' não entende este cartucho (feito para um PICO-8 mais novo). Use o FAKE-08 ou o PICO-8 nativo.' + (why ? '\n\n' + why.slice(0, 140) : ''));
      }
      state.ready = true; window.__ready = true;
      setInterval(saveSoon, 3000);                       // cartdata vai para o IndexedDB; o player.js manda ao servidor
      addEventListener('pagehide', function () { sync(false); });
      requestAnimationFrame(loop);
    });
  }).catch(function (e) { fail(String(e && e.message || e)); });
})();
