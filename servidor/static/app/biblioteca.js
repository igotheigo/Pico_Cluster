/* PicoCluster - lobby e biblioteca (Jogos, Busca, Favoritos) */
/* Parte da interface (antes tudo num app.js so). Segue PICOCLUSTER_CHECKLIST.md e APPLE.md.
   Topo: o que usa dos arquivos carregados antes. PC.nome: algo de um arquivo carregado depois (resolvido na hora). */
(function (PC) {
  'use strict';
  var $ = PC.$, $$ = PC.$$, COMPAT = PC.COMPAT, S = PC.S, TAGS = PC.TAGS, api = PC.api, card = PC.card, compatOf = PC.compatOf,
      emptyMsg = PC.emptyMsg, esc = PC.esc, fmtTime = PC.fmtTime, loadGames = PC.loadGames, newCollection = PC.newCollection, route = PC.route,
      savePref = PC.savePref;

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
  /* Com milhares de cartuchos, desenhar todos de uma vez trava o celular: mostra 100 por vez e, no fim da lista,
     "Mostrar mais" acrescenta os proximos 100 (pedido do Igor). Filtro, busca e contagens continuam valendo para todos. */
  var PAGE = 100;
  var DICE = '<svg class="dice" viewBox="0 0 24 24" aria-hidden="true"><rect x="4" y="4" width="16" height="16" rx="4"/><circle cx="9" cy="9" r="1.3"/><circle cx="15" cy="15" r="1.3"/><circle cx="15" cy="9" r="1.3"/><circle cx="9" cy="15" r="1.3"/><circle cx="12" cy="12" r="1.3"/></svg>';
  function sortear(list, n) {   // n jogos ao acaso, sem repetir (Fisher-Yates parcial)
    var a = list.map(function (g) { return g.id; }), k = Math.min(n, a.length);
    for (var i = 0; i < k; i++) { var j = i + Math.floor(Math.random() * (a.length - i)), t = a[i]; a[i] = a[j]; a[j] = t; }
    return a.slice(0, k);
  }
  function moreHtml(shown, total) {
    if (total <= shown) return '';
    var next = Math.min(PAGE, total - shown);
    return '<div class="more-row"><p class="small muted" aria-live="polite">Mostrando ' + shown.toLocaleString('pt-BR') + ' de ' + total.toLocaleString('pt-BR') + '</p>' +
      '<button class="btn glass more-btn" data-more="1">Mostrar mais ' + next + '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6.5 9.5L12 15l5.5-5.5"/></svg></button></div>';
  }
  function viewLibrary(page, mode) {
    var size = (S.prefs && S.prefs.library_size) || 'M';
    var title = { all: 'Jogos', search: 'Busca', fav: 'Favoritos' }[mode];
    page.innerHTML = '<div class="page-head"><h1>' + title + '</h1></div><div class="toolbar"><input class="grow" type="search" id="q" placeholder="Buscar por nome ou autor" value="' + esc(S.qs[mode] || '') + '" aria-label="Buscar"><div class="seg" role="group" aria-label="Tamanho da galeria">' +
      ['P', 'M', 'G'].map(function (k) { return '<button data-size="' + k + '" aria-pressed="' + (k === size) + '" aria-label="Tamanho ' + k + '">' + k + '</button>'; }).join('') + '</div>' +
      (S.user.is_admin && mode === 'all' ? '<button class="btn primary" data-upload="1">+ Adicionar cartuchos</button>' : '') +
      (mode === 'search' ? '<button class="btn glass surp-btn" data-surp="1" aria-pressed="' + !!S.surp + '">' + DICE + 'Me surpreenda</button>' : '') + '</div><div class="chips" id="chips" role="group" aria-label="Filtros"></div><div id="gal"></div>' +
      (mode === 'search' && S.user.can_store ? '<div id="loja"></div>' : '');
    var loja = mode === 'search' && S.user.can_store ? PC.lojaBox(page.querySelector('#loja')) : null;
    var q = $('#q'); if (mode === 'search') q.focus({ preventScroll: true });
    function draw() {
      if (S.filt[mode] === undefined && !window.PicoOffline.online() && Object.keys(window.PicoOffline.list()).length) S.filt[mode] = 'off';   // sem internet: comeca nos jogos guardados
      var f = S.filt[mode] || '', col = null;
      if (f.indexOf('col:') === 0) { col = S.colls.filter(function (c) { return 'col:' + c.id === f; })[0]; if (!col) { f = S.filt[mode] = ''; } }
      var inCol = col ? col.games.reduce(function (m, id) { m[id] = 1; return m; }, {}) : null;
      drawChips(f);
      var term = (S.qs[mode] || '').trim().toLowerCase(), list = S.games.filter(function (g) {
        return (mode !== 'fav' || g.favorite) && (!term || (g.title + ' ' + (g.author || '')).toLowerCase().indexOf(term) >= 0) &&
          (!f || (inCol ? inCol[g.id] : f === 'off' ? window.PicoOffline.isOn(g.id) : f === 'top' ? !!g.top : f.indexOf('cmp:') === 0 ? PC.bestCompat(g).level === f.slice(4) : g.tags.indexOf(f.slice(4)) >= 0));
      });
      if (f === 'top') list.sort(function (a, b) { return a.top - b.top; });   // na ordem do ranking da Lexaloffle
      var sb = page.querySelector('[data-surp]'); if (sb) sb.setAttribute('aria-pressed', !!S.surp);
      if (mode === 'search' && S.surp) {   // "Me surpreenda": 100 sorteados (do filtro escolhido, se tiver)
        if (loja) loja.show(null);
        if (S.surp.f !== f || S.surp.novo) S.surp = { f: f, ids: sortear(list, PAGE) };
        var byId = {}; list.forEach(function (g) { byId[g.id] = g; });
        var sl = S.surp.ids.map(function (id) { return byId[id]; }).filter(Boolean), curS = (S.prefs && S.prefs.library_size) || 'M';
        shownList = sl; shownTop = false;
        $('#gal').innerHTML = '<div class="surp-head"><p class="small muted" aria-live="polite">' + (sl.length === 1 ? '1 jogo sorteado' : sl.length + ' jogos sorteados') + (f ? ' deste filtro' : ' da biblioteca') + '</p>' +
          '<div class="actions"><button class="btn sm" data-surp="1">' + DICE + 'Sortear de novo</button><button class="btn sm ghost" data-surpoff="1">Fechar</button></div></div>' +
          (sl.length ? '<div class="grid" data-size="' + curS + '">' + sl.map(function (g) { return card(g); }).join('') + '</div>' : emptyMsg('Nenhum jogo neste filtro.'));
        $$('.seg [data-size]').forEach(function (b) { b.setAttribute('aria-pressed', b.dataset.size === curS); });
        return;
      }
      if (loja) loja.show(f ? null : term);
      if (mode === 'search' && !term && !f) { $('#gal').innerHTML = loja ? '' : emptyMsg('Digite o nome de um jogo ou escolha um filtro.'); return; }
      if (loja && term && !f && !list.length) { $('#gal').innerHTML = '<p class="muted small lib-none">Nada com esse nome na sua biblioteca.</p>'; return; }
      var cur = (S.prefs && S.prefs.library_size) || 'M';
      var key = f + '|' + term, pg = S.pag[mode];
      if (!pg || pg.key !== key) pg = S.pag[mode] = { key: key, n: PAGE };   // filtro ou busca novos: volta aos 100 primeiros
      shownList = list; shownTop = f === 'top';
      $('#gal').innerHTML = list.length ? '<div class="grid" data-size="' + cur + '">' + list.slice(0, pg.n).map(function (g) { return card(g, shownTop); }).join('') + '</div>' + moreHtml(Math.min(pg.n, list.length), list.length) : emptyMsg(col && !col.games.length ? 'Esta coleção está vazia. Abra um jogo e marque a coleção.' : mode === 'fav' ? 'Nenhum favorito ainda. Abra um jogo e toque em ★.' : (S.games.length ? 'Nada encontrado.' : 'A biblioteca está vazia. O administrador pode atualizar a biblioteca em Admin.'));
      $$('.seg [data-size]').forEach(function (b) { b.setAttribute('aria-pressed', b.dataset.size === cur); });
    }
    var shownList = [], shownTop = false;
    function showMore() {
      var pg = S.pag[mode], grid = $('#gal .grid'), row = $('#gal .more-row'); if (!pg || !grid) return;
      var from = Math.min(pg.n, shownList.length); pg.n = from + PAGE;
      grid.insertAdjacentHTML('beforeend', shownList.slice(from, pg.n).map(function (g) { return card(g, shownTop); }).join(''));
      if (row) row.outerHTML = moreHtml(Math.min(pg.n, shownList.length), shownList.length);
      var first = grid.children[from]; if (first) first.focus({ preventScroll: true });   // controle/teclado seguem do 1o jogo novo
    }
    page.querySelector('#gal').onclick = function (e) { if (e.target.closest('[data-more]')) showMore(); };
    function drawChips(f) {
      var counts = {}; S.games.forEach(function (g) { g.tags.forEach(function (t) { counts[t] = (counts[t] || 0) + 1; }); });
      var nTop = S.games.filter(function (g) { return g.top; }).length;
      var h = nTop ? '<button class="chip top" data-filt="top" aria-pressed="' + (f === 'top') + '" title="Seus jogos que estão entre os 50 melhores da Lexaloffle">🏆 Melhores <span>' + nTop + '</span></button><span class="chip-sep" aria-hidden="true"></span>' : '';
      h += Object.keys(TAGS).filter(function (t) { return counts[t]; }).map(function (t) {
        return '<button class="chip" data-filt="tag:' + t + '" aria-pressed="' + (f === 'tag:' + t) + '">' + TAGS[t] + ' <span>' + counts[t] + '</span></button>';
      }).join('');
      var cc = {}; S.games.forEach(function (g) { var l = PC.bestCompat(g).level; cc[l] = (cc[l] || 0) + 1; });
      if (Object.keys(cc).some(function (l) { return l !== 'nao_testado'; })) h += '<span class="chip-sep" aria-hidden="true"></span>' + Object.keys(COMPAT).filter(function (l) { return cc[l]; }).map(function (l) {
        return '<button class="chip" data-filt="cmp:' + l + '" aria-pressed="' + (f === 'cmp:' + l) + '" title="' + COMPAT[l][1] + ' (o melhor resultado entre os emuladores)">' + COMPAT[l][0] + ' ' + COMPAT[l][1] + ' <span>' + cc[l] + '</span></button>';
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
    q.oninput = function () { S.qs[mode] = q.value; if (q.value.trim()) S.surp = null; draw(); };
    if (mode === 'search') page.addEventListener('click', function (e) {
      if (e.target.closest('[data-surp]')) {
        S.surp = { f: null, novo: true }; S.qs[mode] = ''; q.value = ''; draw();
        var dice = e.target.closest('[data-surp]').querySelector('.dice'); if (dice) { dice.classList.remove('roll'); void dice.offsetWidth; dice.classList.add('roll'); }
        return;
      }
      if (e.target.closest('[data-surpoff]')) { S.surp = null; draw(); var b = page.querySelector('.toolbar [data-surp]'); if (b) b.focus({ preventScroll: true }); }
    });
    window.onpcgames = function () { if (page.isConnected && S.games.length) draw(); };
    page.querySelector('.seg').onclick = function (e) { var b = e.target.closest('[data-size]'); if (b) { S.prefs.library_size = b.dataset.size; savePref('library_size', b.dataset.size); draw(); } };
    if (S.games.length) draw(); else { $('#gal').innerHTML = '<div class="muted">Carregando…</div>'; loadGames().then(draw).catch(function (e) { $('#gal').innerHTML = emptyMsg(esc(e.message)); }); }
  }

  /* usado pelos outros arquivos */
  PC.viewLibrary = viewLibrary; PC.viewLobby = viewLobby;
})(window.PC = window.PC || {});
