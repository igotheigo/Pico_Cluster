/* App Android 2.0 de mentira, para o e2e: window.PicoNativo com a mesma cara do JogoNativo.java, rodando o FAKE-08 de verdade
   (o do navegador) dentro da pagina. Prova tudo o que e' da pagina: abrir, menu, saves, save states, filtros, sair. */
(function () {
  if (window !== window.top) return;
  window.PicoApp = { endereco: function () { return 'x'; }, versao: function () { return '2.1'; }, salvar: function () {}, trocar: function () {}, insets: function () { return '0,0,0,0'; }, tv: function () { return true; } };
  var N = window.__nat = { log: [], teclas: null, filtro: null, visivel: true, erro: '', caiu: '', bits: 0, avisos: [], prontos: [] };
  function b64(u) { var s = ''; for (var i = 0; i < u.length; i += 0x8000) s += String.fromCharCode.apply(null, u.subarray(i, i + 0x8000)); return btoa(s); }
  function by(b) { var s = atob(b), u = new Uint8Array(s.length); for (var i = 0; i < s.length; i++) u[i] = s.charCodeAt(i); return u; }
  function novo() { return createFake08({ stdin: function () { return null; }, locateFile: function (f) { return '/static/cores/' + f; }, print: function () {}, printErr: function () {} }); }
  addEventListener('DOMContentLoaded', function () {
    var s = document.createElement('script'); s.src = '/static/cores/fake08.js';
    s.onload = function () { [1, 2, 3, 4, 5].reduce(function (p) { return p.then(novo).then(function (m) { N.prontos.push(m); }); }, Promise.resolve()); }; document.head.appendChild(s);
  });
  var M = null, img = null, tm = 0, q = 0, t0 = 0, ms = 0;
  function str(s) { var n = M.lengthBytesUTF8(s) + 1, p = M._malloc(n); M.stringToUTF8(s, p, n); return p; }
  function passo() { M._retro_run(); M._pc_som(367); q++; }
  window.PicoNativo = {
    info: function () { var c = N.caiu; N.caiu = ''; return JSON.stringify({ ok: !N.sem, oficial: !!N.temOficial, caiu: c }); },
    /* PICO-8 oficial: aqui quem roda ainda e' o FAKE-08; o que se prova e' a pagina (baixar, abrir, fechar, cair) */
    oficialTem: function (v) { return N.baixado === v; },
    oficialBaixa: function (j) { N.pedido = JSON.parse(j); N.log.push('baixa ' + N.pedido.ver); N.feito = 0; N.tot = N.pedido.arquivos.reduce(function (t, a) { return t + a.tam; }, 0); N.passos = 0; return ''; },
    oficialEstado: function () { N.passos++; var fim = N.passos >= 3; if (fim && !N.erroBaixa) N.baixado = N.pedido.ver; return JSON.stringify({ baixando: !fim, feito: Math.min(N.tot, N.passos * N.tot / 3), total: N.tot, erro: fim ? N.erroBaixa || '' : '' }); },
    encerra: function () { N.log.push('encerra'); clearInterval(tm); tm = 0; },
    abre: function (j) {
      j = JSON.parse(j); N.log.push('abre ' + j.id); N.oficial = j.oficial; if (N.erro) return N.erro;
      this.fecha(); M = N.prontos.shift(); if (!M) return 'acabaram os emuladores do teste';
      N.teclas = j.teclas; N.filtro = j.filtro; N.arquivos = j.arquivos; q = 0; ms = 0;
      ['/user_data', '/user_data/cdata', '/system', '/carts'].forEach(function (d) { M.FS.mkdir(d); });
      j.arquivos.forEach(function (f) { M.FS.writeFile(f.path, by(f.b64)); });
      var c = by(j.cart), SV = str('/user_data'), SY = str('/system'); M.FS.writeFile('/carts/' + j.nome, c);
      M._retro_set_environment(M.addFunction(function (k, d) { k &= 0xffff; if (k === 3) { M.HEAPU8[d] = 1; return 1; } if (k === 9) { M.HEAPU32[d >> 2] = SY; return 1; } if (k === 31) { M.HEAPU32[d >> 2] = SV; return 1; } return k === 10 && M.HEAP32[d >> 2] === 2 ? 1 : 0; }, 'iii'));
      M._retro_set_video_refresh(M.addFunction(function (d) { if (d) img = d; }, 'viiii')); M._retro_set_audio_sample(M.addFunction(function () {}, 'vii'));
      M._retro_set_audio_sample_batch(M.addFunction(function (d, n) { return n; }, 'iii')); M._retro_set_input_poll(M.addFunction(function () {}, 'v'));
      M._retro_set_input_state(M.addFunction(function (p, d, i, id) { var B = { 6: 1, 7: 2, 4: 4, 5: 8, 0: 16, 8: 32, 3: 64 }; return p === 0 && (d & 255) === 1 && (N.bits & B[id]) ? 1 : 0; }, 'iiiii'));
      M._retro_init(); var i = M._malloc(16), dp = M._malloc(c.length + 1); M.HEAPU8.set(c, dp); M.HEAPU32[i >> 2] = str('/carts/' + j.nome); M.HEAPU32[(i >> 2) + 1] = dp; M.HEAPU32[(i >> 2) + 2] = c.length; M.HEAPU32[(i >> 2) + 3] = 0;
      if (!M._retro_load_game(i)) return 'recusou'; M._pc_som_separado(1); N.aberto = true; return '';
    },
    anda: function (on) { N.log.push('anda ' + on); clearInterval(tm); tm = 0; N.visivel = !on; if (on) { t0 = performance.now(); tm = setInterval(function () { passo(); }, 16); } else if (t0) { ms += performance.now() - t0; t0 = 0; } },
    fecha: function () { if (N.aberto) N.log.push('fecha'); clearInterval(tm); tm = 0; N.aberto = false; N.visivel = true; },
    calar: function (m) { N.mudo = m; },
    estado: function () { var n = M._retro_serialize_size(), p = M._malloc(n), ok = M._retro_serialize(p, n), r = ok ? b64(M.HEAPU8.slice(p, p + n)) : ''; M._free(p); return r; },
    volta: function (b) { N.log.push('volta'); if (!q) { passo(); passo(); } var u = by(b), p = M._malloc(u.length); M.HEAPU8.set(u, p); var ok = !!M._retro_unserialize(p, u.length); M._free(p); if (ok) passo(); return ok; },
    foto: function () { return img ? b64(M.HEAPU8.slice(img, img + 32768)) : ''; },
    arquivos: function () { M._pc_flush_cartdata(); var o = []; (function v(d) { M.FS.readdir(d).forEach(function (f) { if (f === '.' || f === '..') return; var p = d + '/' + f; if (M.FS.isDir(M.FS.stat(p).mode)) v(p); else o.push({ path: p, b64: b64(M.FS.readFile(p)) }); }); })('/user_data'); return JSON.stringify(o); },
    teclas: function (j) { N.teclas = JSON.parse(j); }, filtro: function (j) { N.filtro = JSON.parse(j); },
    contas: function () { return JSON.stringify({ quadros: q, ms: Math.round(ms + (t0 ? performance.now() - t0 : 0)), ocupado: 100, faltas: 0, folga: 80, pior: 52, lado: 540, imagens: Math.round(q / 2), cpu: 900, filtroRuim: !!N.ruim }); },
    aviso: function (t) { N.avisos.push(t); }
  };
})();
