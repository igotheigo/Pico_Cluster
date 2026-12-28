/* PicoCluster - modo offline, passo 3: jogos "Disponivel offline" neste aparelho.
   - Baixar um jogo guarda no navegador (Cache Storage "pc-jogo-<id>") tudo o que ele precisa para abrir sem internet:
     a pagina do jogo (PICO-8 exportado ou o emulador escolhido), o cartucho, a capa, os dados do jogo e o save do servidor.
     O service worker (sw.js) usa essas copias so quando a rede falha.
   - Sem conexao, o save e o tempo de jogo ficam numa fila neste aparelho (localStorage) e sobem sozinhos quando a conexao volta.
     Se outro aparelho salvou depois, o PicoCluster pergunta qual save manter (nada e apagado sem perguntar).
   So funciona no endereco https (o navegador exige para guardar). */
(function () {
  'use strict';
  var KEY = 'pc.offline', QKEY = 'pc.pendentes';   // trocados por pc.offline.<usuario> no init
  function load(k) { try { return JSON.parse(localStorage.getItem(k) || '{}') || {}; } catch (e) { return {}; } }
  function store(k, v) { try { localStorage.setItem(k, JSON.stringify(v)); } catch (e) { /* cheio: segue sem fila */ } }
  var O = { api: null, toast: function () {}, onChange: function () {} };
  O.supported = function () { return !!(window.caches && 'serviceWorker' in navigator && window.isSecureContext); };
  O.list = function () { return load(KEY); };
  O.isOn = function (gid) { return !!load(KEY)[gid]; };
  O.online = function () { return navigator.onLine !== false; };
  function cacheName(gid) { return 'pc-jogo-' + gid; }
  function coreOf(g) { return g.core && g.core !== 'nativo' && g.core.indexOf('p8-') !== 0 ? g.core : ''; }   // p8-<versao> = PICO-8 oficial
  /* o jogo vai guardado para os 3 emuladores (da para trocar sem internet). Os emuladores ficam numa copia so, para todos os jogos. */
  var NUCLEOS = ['fake08', 'retro8'], NCACHE = 'pc-nucleos';
  function urls(g) {
    var id = encodeURIComponent(g.id);
    var u = ['/api/games/' + id, '/api/games/' + id + '/save', '/api/games/' + id + '/cover?v=' + (g.v || ''), '/api/games/' + id + '/cart',
      '/frame/game.html?g=' + id, '/frame/game.js?g=' + id];
    NUCLEOS.forEach(function (c) { u.push('/frame/core.html?core=' + c + '&g=' + id); });
    return u;
  }
  function nucleoUrls() { var u = ['/static/corehost.js']; NUCLEOS.forEach(function (c) { u.push('/static/cores/' + c + '.js', '/static/cores/' + c + '.wasm'); }); return u; }
  function baixa(cache, list) {
    var size = 0;
    return Promise.all(list.map(function (u) {
      return fetch(u, { credentials: 'same-origin', headers: { 'X-PC': '1' } }).then(function (r) {
        if (!r.ok) throw new Error('nao consegui baixar ' + u.split('?')[0] + ' (' + r.status + ')');
        return r.clone().blob().then(function (b) { size += b.size; return cache.put(u, r); });
      });
    })).then(function () { return size; });
  }
  /* bloco novo na VM trocou os emuladores: a copia deste aparelho tem de trocar junto (todos de uma vez, nunca metade), senao
     a pagina nova do jogo encontraria o emulador antigo quando faltasse internet. Compara o ETag; se nada mudou, nao baixa nada. */
  O.refreshCores = function () {
    if (!O.supported() || !O.online()) return Promise.resolve(false);
    return caches.has(NCACHE).then(function (tem) {
      if (!tem) return false;
      return caches.open(NCACHE).then(function (nc) {
        var l = nucleoUrls();
        return Promise.all(l.map(function (u) {
          return Promise.all([nc.match(u, { ignoreVary: true }), fetch(u, { method: 'HEAD', credentials: 'same-origin' })]).then(function (r) {
            return r[1].ok && (!r[0] || r[0].headers.get('ETag') !== r[1].headers.get('ETag'));
          });
        })).then(function (mudou) {
          if (mudou.indexOf(true) < 0) return false;
          return Promise.all(l.map(function (u) {
            return fetch(u, { credentials: 'same-origin' }).then(function (r) { if (!r.ok) throw new Error(u); return r.blob().then(function (b) { return new Response(b, { headers: r.headers }); }); });
          })).then(function (rs) { return Promise.all(rs.map(function (r, i) { return nc.put(l[i], r); })); }).then(function () { return true; });
        });
      });
    }).catch(function () { return false; });
  };
  O.download = function (g) {
    if (!O.supported()) return Promise.reject(new Error('O modo offline so funciona no endereco https do PicoCluster.'));
    var c = coreOf(g), gid = encodeURIComponent(g.id);
    // o PICO-8 oficial precisa do jogo exportado (feito uma vez no servidor), mesmo que hoje o jogo esteja no FAKE-08
    var prep = O.api('/api/games/' + gid).then(function (j) { return j.exported ? null : O.api('/api/games/' + gid + '/export', { method: 'POST' }); });
    return prep.then(function () { return caches.open(NCACHE).then(function (nc) { return baixa(nc, nucleoUrls()); }); })
      .then(function () { return caches.delete(cacheName(g.id)); }).then(function () { return caches.open(cacheName(g.id)); }).then(function (cache) {
      return baixa(cache, urls(g)).then(function (size) {
        var l = load(KEY); l[g.id] = { core: c, at: Date.now(), size: size, title: g.title, todos: true }; store(KEY, l); O.onChange();
        return O.saveLists().then(function () { return size; });
      });
    }).catch(function (e) { return caches.delete(cacheName(g.id)).then(function () { throw e; }); });
  };
  /* conta e listas para o app abrir sem internet. Guardadas direto aqui (nao depende do service worker ja estar no
     controle da pagina: na 1a abertura depois de uma atualizacao ele ainda nao esta, e o app nao abria sem internet). */
  var LISTAS = ['/api/state', '/api/games', '/api/collections', '/api/lobby'], LISTAS_TV = ['/api/state', '/api/games?leve=1', '/api/collections', '/api/lobby?tv=1'];
  O.saveLists = function () {
    if (!O.supported()) return Promise.resolve();
    return caches.open('pc-api-v1').then(function (c) {
      return Promise.all((document.documentElement.classList.contains('tv') ? LISTAS_TV : LISTAS).map(function (u) {
        return fetch(u, { credentials: 'same-origin', headers: { 'X-PC': '1' } }).then(function (r) { if (r.ok) return c.put(u, r); }).catch(function () {});
      }));
    }).catch(function () {});
  };
  O.remove = function (gid) {
    var l = load(KEY); delete l[gid]; store(KEY, l); O.onChange();
    if (!window.caches) return Promise.resolve();
    return caches.delete(cacheName(gid)).then(function () { if (!Object.keys(l).length) return caches.delete(NCACHE); });
  };
  /* mudancas na conta feitas sem internet (por enquanto: o emulador do jogo). Ficam valendo neste aparelho e sobem depois. */
  O.queueState = function (gid, patch) { var q = load(QKEY); q.state = q.state || {}; q.state[gid] = Object.assign(q.state[gid] || {}, patch); store(QKEY, q); };
  O.applyPending = function (games) {   // a lista guardada e de antes da troca: aplica o que ainda nao subiu
    var st = load(QKEY).state || {};
    (games || []).forEach(function (g) { if (st[g.id]) Object.assign(g, st[g.id]); });
  };

  /* ---------- fila do que nao subiu (save e tempo de jogo) ---------- */
  O.isNetErr = function (e) { return !O.online() || (e && !e.status && (e instanceof TypeError || /fetch|network|rede/i.test(String(e.message)))); };
  O.queueSave = function (gid, snap, base) {
    var q = load(QKEY); q.saves = q.saves || {}; q.saves[gid] = { db: snap.db, files: snap.files, base: base || 0, at: Date.now() }; store(QKEY, q);
    // o save do jogo guardado no aparelho tambem vale para abrir de novo sem internet
    if (window.caches && O.isOn(gid)) caches.open(cacheName(gid)).then(function (c) {
      return c.put('/api/games/' + encodeURIComponent(gid) + '/save', new Response(JSON.stringify({ exists: true, updated_at: base || 0, db: snap.db, files: snap.files, local: true }), { headers: { 'Content-Type': 'application/json' } }));
    }).catch(function () {});
  };
  O.pendingSave = function (gid) { var q = load(QKEY); return q.saves && q.saves[gid] || null; };
  O.queuePlay = function (gid, secs) { var q = load(QKEY); q.play = q.play || {}; q.play[gid] = Math.min(36000, (q.play[gid] || 0) + secs); store(QKEY, q); };
  O.pendingCount = function () { var q = load(QKEY); return Object.keys(q.saves || {}).length + Object.keys(q.play || {}).length + Object.keys(q.state || {}).length; };
  var flushing = null;
  O.flush = function () {
    if (flushing || !O.online() || !O.api) return flushing || Promise.resolve();
    var q = load(QKEY), saves = q.saves || {}, play = q.play || {}, st = q.state || {};
    var jobs = Object.keys(play).map(function (gid) {
      var s = play[gid];
      return O.api('/api/games/' + encodeURIComponent(gid) + '/playtime', { method: 'POST', body: { seconds: Math.min(600, s) } }).then(function () {
        var q2 = load(QKEY); if (q2.play) { q2.play[gid] = (q2.play[gid] || 0) - Math.min(600, s); if (q2.play[gid] <= 0) delete q2.play[gid]; } store(QKEY, q2);
      }).catch(function () {});
    });
    jobs = jobs.concat(Object.keys(st).map(function (gid) {
      var patch = st[gid];
      return O.api('/api/games/' + encodeURIComponent(gid) + '/state', { method: 'PUT', body: patch }).then(dropState, function (e) { if (e.status === 404 || e.status === 400) dropState(); });
      function dropState() { var q2 = load(QKEY); if (q2.state && JSON.stringify(q2.state[gid]) === JSON.stringify(patch)) { delete q2.state[gid]; store(QKEY, q2); } }
    }));
    var conflicts = [];
    jobs = jobs.concat(Object.keys(saves).map(function (gid) {
      var sv = saves[gid];
      return O.api('/api/games/' + encodeURIComponent(gid) + '/save', { method: 'PUT', body: { db: sv.db, files: sv.files, base_updated_at: sv.base } }).then(function (r) {
        dropSave(gid, sv.at); refreshCachedSave(gid);
      }).catch(function (e) { if (e.status === 409) conflicts.push(gid); else if (e.status === 404 || e.status === 400) dropSave(gid, sv.at); });
    }));
    flushing = Promise.all(jobs).then(function () {
      flushing = null;
      var n = jobs.length - conflicts.length;
      if (n > 0 && !conflicts.length) O.toast('Conexão de volta: o que você jogou sem internet foi enviado.');
      return conflicts.reduce(function (p, gid) { return p.then(function () { return askConflict(gid); }); }, Promise.resolve());
    });
    return flushing;
  };
  function dropSave(gid, at) { var q = load(QKEY); if (q.saves && q.saves[gid] && q.saves[gid].at === at) { delete q.saves[gid]; store(QKEY, q); } }
  function refreshCachedSave(gid) {   // jogo baixado: a copia do save no aparelho passa a ser a do servidor
    if (!window.caches || !O.isOn(gid)) return;
    var u = '/api/games/' + encodeURIComponent(gid) + '/save';
    fetch(u, { credentials: 'same-origin', headers: { 'X-PC': '1' } }).then(function (r) { if (r.ok) return caches.open(cacheName(gid)).then(function (c) { return c.put(u, r); }); }).catch(function () {});
  }
  function askConflict(gid) {
    return new Promise(function (done) {
      var title = (load(KEY)[gid] || {}).title || 'um jogo';
      var m = document.createElement('div'); m.className = 'modal';
      m.innerHTML = '<div class="box glass glass-thick" role="alertdialog" aria-modal="true" aria-label="Save em conflito"><h2>Save em conflito</h2><p class="muted">Você jogou <b></b> sem internet neste aparelho, mas outro aparelho salvou esse jogo depois. Qual save manter?</p>' +
        '<div class="actions"><button class="btn primary" data-k="local">Manter o deste aparelho</button><button class="btn" data-k="server">Usar o do servidor</button></div>' +
        '<p class="small" style="margin-top:.8rem">Se manter o deste aparelho, o do servidor fica guardado em Backups do save, na página do jogo.</p></div>';
      m.querySelector('b').textContent = title;
      document.body.appendChild(m);
      m.addEventListener('click', function (e) {
        var k = e.target.getAttribute && e.target.getAttribute('data-k'); if (!k) return;
        m.remove();
        var sv = O.pendingSave(gid);
        if (k === 'server' || !sv) { if (sv) dropSave(gid, sv.at); refreshCachedSave(gid); return done(); }
        O.api('/api/games/' + encodeURIComponent(gid) + '/save', { method: 'PUT', body: { db: sv.db, files: sv.files, force: true } })
          .then(function () { dropSave(gid, sv.at); refreshCachedSave(gid); O.toast('Save deste aparelho enviado.'); })
          .catch(function (x) { O.toast(x.message); }).then(done);
      });
    });
  }
  addEventListener('online', function () { O.flush(); O.onChange(); O.refreshCores(); });
  addEventListener('offline', function () { O.onChange(); });
  setInterval(function () { if (O.pendingCount()) O.flush(); }, 60000);
  O.init = function (api, toast, onChange, user) { if (user) { KEY = 'pc.offline.' + user; QKEY = 'pc.pendentes.' + user; } O.api = api; O.toast = toast; O.onChange = onChange || function () {};
    setTimeout(function () { O.flush(); if (O.online() && Object.keys(load(KEY)).length) { O.saveLists(); O.refreshCores(); } }, 1500); };
  window.PicoOffline = O;
})();
