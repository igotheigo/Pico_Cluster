/* PicoCluster - jogo no emulador nativo do app Android (TV box). Entra no lugar do corehost.js em /frame/core.html?nat=1 e tem a mesma
   cara para o player.js (window.__pcCore, #canvas), mas quem roda o jogo e o app (window.PicoNativo, android/): imagem, som e controle
   nao passam pelo navegador. Jogando, a pagina some; no menu Home ela volta com a foto do jogo parado, e o menu, os temas, os filtros
   e os save states sao os mesmos de sempre.
   Saves: o player.js continua usando o IndexedDB (/user_data). Aqui os arquivos vao de la para o app ao abrir e voltam a cada gravacao. */
(function () {
  'use strict';
  var q = new URLSearchParams(location.search), GAME = q.get('g') || '', CORE = q.get('core') || 'fake08', A = window.PicoNativo || window.parent.PicoNativo, P = window.parent.PicoPlayer;
  window.pico8_buttons = [0, 0, 0, 0, 0, 0, 0, 0]; window.pico8_mouse = [0, 0, 0];
  var OF = CORE === 'pico8' ? P.oficial : '';      // versao do PICO-8 oficial (de ARM), ou '' = FAKE-08
  var cv = document.getElementById('canvas'), cx = cv.getContext('2d');
  var state = { ready: false, frames: 0, error: '', core: CORE, modo: 'nativo', paused: true, vel: 0, uso: 0, faltas: 0, log: [] }, mudo = false;
  window.__pcCore = state;

  function b64(u8) { var s = '', i; for (i = 0; i < u8.length; i += 0x8000) s += String.fromCharCode.apply(null, u8.subarray(i, i + 0x8000)); return btoa(s); }
  function bytes(b) { var s = atob(b), u = new Uint8Array(s.length); for (var i = 0; i < s.length; i++) u[i] = s.charCodeAt(i); return u; }
  function falha(m) { state.error = m; if (P.natFalhou) P.natFalhou(m); }

  /* foto do jogo parado -> #canvas (o menu, os filtros e as miniaturas leem dali) */
  state.foto = function () {
    var b = A.foto(); if (!b) return false;
    var u = bytes(b), im = cx.createImageData(128, 128), d = im.data;
    for (var i = 0, p = 0; i < 16384; i++, p += 4) {
      var c = u[i * 2] | (u[i * 2 + 1] << 8), r = c >> 11 & 31, g = c >> 5 & 63, z = c & 31;
      d[p] = Math.round(r * 255 / 31); d[p + 1] = Math.round(g * 255 / 63); d[p + 2] = Math.round(z * 255 / 31); d[p + 3] = 255;
    }
    cx.putImageData(im, 0, 0); return true;
  };

  /* mapas de botoes de Ajustes > Controles fisicos, para o app */
  function teclas() { var K = window.parent.PicoPads; return { padrao: K.DEFAULT, mapas: K.maps(), menu: P.dev.menuKey || 'select_start', troca: !!P.dev.swapPlayers }; }
  function filtro() { var F = window.parent.PicoFilters; return F && F.nativo ? F.nativo(P.dev.filter, innerHeight * (window.devicePixelRatio || 1)) : []; }
  state.filtro = function () { A.filtro(JSON.stringify(filtro())); };
  state.teclas = function () { A.teclas(JSON.stringify(teclas())); };

  /* ---- saves do jogo: app -> IndexedDB, so quando mudou. O player.js manda ao servidor como sempre ---- */
  var ultimo = {};
  function traz() {
    var l = []; try { l = JSON.parse(A.arquivos() || '[]'); } catch (e) { l = []; }
    var mudou = l.filter(function (f) { return ultimo[f.path] !== f.b64; });
    if (!mudou.length) return Promise.resolve();
    return P.snapshotAll().then(function (s) {
      var por = {}, agora = Date.now(); (s && s.files || []).forEach(function (f) { por[f.path] = f; });
      mudou.forEach(function (f) {
        var partes = f.path.split('/'), i, d;      // o IDBFS tambem guarda as pastas
        for (i = 3; i < partes.length; i++) { d = partes.slice(0, i).join('/'); if (!por[d]) por[d] = { path: d, mode: 16895, timestamp: agora, b64: null }; }
        por[f.path] = { path: f.path, mode: (por[f.path] && por[f.path].mode) || 33206, timestamp: agora, b64: f.b64 };
      });
      return P.wipeAndRestore({ db: '/user_data', files: Object.keys(por).sort().map(function (k) { var f = por[k]; f.db = '/user_data'; return f; }) });
    }).then(function () { mudou.forEach(function (f) { ultimo[f.path] = f.b64; }); });
  }
  var fila = Promise.resolve();
  state.flushSaves = function () { return (fila = fila.then(traz, traz)); };

  /* ---- contas do jogo, para Ajustes > App Android > Som dos jogos ---- */
  state.parou = function () { state.paused = true; state.foto(); contas(); };
  function contas() {
    var c; try { c = JSON.parse(A.contas()); } catch (e) { return; }
    state.frames = c.quadros; state.faltas = c.faltas;
    if (c.filtroRuim) { A.filtro('[]'); if (P.dev.filter !== 'none') { P.dev.filter = 'none'; P.applyDev(); A.aviso('Este aparelho não aceita esse filtro; filtro desligado.'); } }
    if (c.ms < 3000) return;
    if (OF) {      // o oficial tem o proprio ritmo: conta as imagens que ele mandou e o processador que gastou
      state.vel = c.imagens * 1000 / c.ms; state.uso = Math.min(1, c.cpu / c.ms);
      try { window.parent.localStorage.setItem('pc.tvsom.info', JSON.stringify({ nucleo: true, modo: 'oficial', ver: OF, faltas: c.faltas, folga: c.folga, fps: Math.round(state.vel), carga: Math.round(state.uso * 100), t: Date.now() })); } catch (e) { /* ok */ }
      return;
    }
    state.vel = Math.min(1, c.quadros * 1000 / 60 / c.ms); state.uso = Math.min(1, c.ocupado / c.ms);
    try { window.parent.localStorage.setItem('pc.tvsom.info', JSON.stringify({ nucleo: true, modo: 'nativo', faltas: c.faltas, folga: c.folga, vel: Math.round(state.vel * 100), carga: Math.round(state.uso * 100), pior: Math.round(c.pior / 10), t: Date.now() })); } catch (e) { /* ok */ }
  }
  setInterval(function () { if (state.ready && !state.paused) contas(); }, 5000);

  state.pause = function (on) {
    on = !!on; if (!state.ready || on === state.paused) return state.paused;
    state.paused = on; A.anda(!on); if (on) { state.foto(); contas(); }
    return state.paused;
  };
  state.saveState = function () { return Promise.resolve().then(function () { var b = A.estado(); if (!b) throw new Error('o emulador não conseguiu salvar o estado'); return bytes(b); }); };
  state.loadState = function (u8) { return Promise.resolve().then(function () { if (!A.volta(b64(u8))) throw new Error('estado salvo incompatível'); state.foto(); return true; }); };
  state.toggleSound = function () { mudo = !mudo; A.calar(mudo); return mudo; };
  if (OF) state.encerra = function () { A.encerra(); };
  state.fecha = function () { state.ready = false; A.fecha(); };

  /* PICO-8 oficial: a TV baixa da VM na primeira vez (uns 13 MB) */
  function busca() {
    if (!OF || A.oficialTem(OF)) return Promise.resolve();
    P.diz('Baixando o PICO-8 ' + OF + ' para esta TV (só na primeira vez)…'); state.baixando = true;
    return fetch('/api/nativo/pico8/' + encodeURIComponent(OF), { credentials: 'same-origin' }).then(function (r) { if (!r.ok) throw new Error('a VM não tem o PICO-8 ' + OF + ' (' + r.status + ')'); return r.text(); }).then(function (j) {
      var e = A.oficialBaixa(j); if (e) throw new Error(e);
      return new Promise(function (ok, ruim) {
        var t = setInterval(function () {
          var s = {}; try { s = JSON.parse(A.oficialEstado()); } catch (x) { /* tenta de novo */ }
          if (!P.on) { clearInterval(t); return; }
          if (s.erro) { clearInterval(t); return ruim(new Error(s.erro)); }
          if (s.total) P.diz('Baixando o PICO-8 ' + OF + ' para esta TV (só na primeira vez)… ' + Math.floor(s.feito * 100 / s.total) + '%');
          if (s.baixando === false) { clearInterval(t); state.baixando = false; if (A.oficialTem(OF)) { P.diz('Abrindo o PICO-8 ' + OF + '…'); ok(); } else ruim(new Error('o PICO-8 não ficou guardado na TV')); }
        }, 400);
      });
    });
  }

  busca().then(function () { return Promise.all([
    fetch('/api/games/' + encodeURIComponent(GAME) + '/cart', { credentials: 'same-origin' }).then(function (r) {
      if (!r.ok) throw new Error('não consegui abrir o cartucho (' + r.status + ')');
      return r.arrayBuffer().then(function (b) { return { nome: r.headers.get('X-Cart-Name') || 'cart.p8.png', b: b64(new Uint8Array(b)) }; });
    }), P.snapshotAll()
  ]); }).then(function (r) {
    var arqs = (r[1] && r[1].files || []).filter(function (f) { return f.b64 && f.path.indexOf('/user_data/') === 0; }).map(function (f) { ultimo[f.path] = f.b64; return { path: f.path, b64: f.b64 }; });
    var erro = A.abre(JSON.stringify({ id: GAME, nome: r[0].nome, cart: r[0].b, arquivos: arqs, teclas: teclas(), filtro: filtro(), oficial: OF }));
    if (erro) throw new Error(erro);
    A.calar(false); state.ready = true; window.__ready = true;
  }).catch(function (e) { falha(String(e && e.message || e)); });
})();
