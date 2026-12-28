/* PicoCluster - lobby e biblioteca (Jogos, Busca, Favoritos) */
/* Parte da interface (antes tudo num app.js so). Segue PICOCLUSTER_CHECKLIST.md e APPLE.md.
   Topo: o que usa dos arquivos carregados antes. PC.nome: algo de um arquivo carregado depois (resolvido na hora). */
(function (PC) {
  'use strict';
  var $ = PC.$, $$ = PC.$$, COMPAT = PC.COMPAT, S = PC.S, TAGS = PC.TAGS, api = PC.api, card = PC.card, compatOf = PC.compatOf,
      emptyMsg = PC.emptyMsg, esc = PC.esc, fmtTime = PC.fmtTime, go = PC.go, loadGames = PC.loadGames, newCollection = PC.newCollection, route = PC.route,
      savePref = PC.savePref;

  /* ---------- lobby ---------- */
  /* Lobby da TV (estilo Apple TV): a Escolha do dia em destaque e depois so fileiras de jogos; fileira vazia nao aparece.
     Esquerda/direita andam na fileira, cima/baixo trocam de fileira. "Todos de A a Z" termina em "Ver todos" (aba Jogos). */
  var AZ = 30;
  function lobbyTV(L, st) {
    var row = function (t, list, extra) { return list.length ? '<section class="tv-row"><h2>' + t + '</h2><div class="row-scroll">' + list.map(function (g) { return card(g); }).join('') + (extra || '') + '</div></section>' : ''; };
    var html = '';
    if (L.daily_pick) html += '<section><div class="hero tv-hero glass"><img class="cover" alt="" src="/api/games/' + L.daily_pick.id + '/cover?v=' + (L.daily_pick.v || '') + '"><div class="meta"><div class="eyebrow">Escolha do dia</div><h2>' + esc(L.daily_pick.title) + '</h2>' +
      (L.daily_pick.author ? '<div class="byline">por ' + esc(L.daily_pick.author) + '</div>' : '') + '<div class="actions"><button class="btn primary" data-play="' + L.daily_pick.id + '">Jogar</button><button class="btn" data-game="' + L.daily_pick.id + '">Detalhes</button></div></div></div></section>';
    html += row('Jogando agora', L.playing) + row('Favoritos', L.favoritos.slice(0, AZ)) + row('Quero jogar', L.backlog) + row('Concluídos', L.done) +
      row('Todos de A a Z', L.az, L.jogos > AZ ? '<button class="card vt" data-go="biblioteca"><span class="vt-i" aria-hidden="true">›</span><span class="t">Ver todos</span><span class="a">' + L.jogos.toLocaleString('pt-BR') + ' jogos</span></button>' : '');
    if (!L.jogos) html += emptyMsg('A biblioteca está vazia. O administrador adiciona cartuchos pelo PC ou pelo celular.');
    html += '<section class="tv-row"><h2>Estatísticas</h2><div class="tiles"><div class="tile glass"><b>' + fmtTime(st.today) + '</b><span>Hoje</span></div><div class="tile glass"><b>' + fmtTime(st.week) + '</b><span>Últimos 7 dias</span></div><div class="tile glass"><b>' + fmtTime(st.total) + '</b><span>Total</span></div><div class="tile glass"><b>' + st.games_played + '</b><span>Jogos jogados</span></div></div></section>';
    return html;
  }
  function viewLobby(page) {
    page.innerHTML = '<div class="page-head"><h1>Olá, ' + esc(S.user.username) + '</h1></div><div class="muted">Carregando…</div>';
    if (PC.tvOn()) return PC.lobbyDados().then(function (L) { if (route().name === 'lobby') page.innerHTML = lobbyTV(L, L.stats); }).catch(function (e) { page.innerHTML = emptyMsg(esc(e.message)); });
    Promise.all([api('/api/lobby'), loadGames(true)]).then(function (r) {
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
  var PAGE = 100, PAGE_TV = 36;      // na TV entram sozinhos, em porcoes menores: 100 de uma vez dava um tranco na rolagem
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
  var FILT_IC = '<svg class="fic" viewBox="0 0 24 24" aria-hidden="true"><path d="M4 6h16M7 12h10M10 18h4"/></svg>';
  /* nome do filtro escolhido (para a pilula com X embaixo da barra) */
  function filtLabel(f) {
    if (!f) return '';
    if (f === 'top') return '🏆 Melhores da Lexaloffle';
    if (f === 'off') return 'Neste aparelho';
    if (f.indexOf('tag:') === 0) return TAGS[f.slice(4)] || f.slice(4);
    if (f.indexOf('cmp:') === 0) return (COMPAT[f.slice(4)] || ['', f.slice(4)]).join(' ');
    if (f.indexOf('col:') === 0) { var c = S.colls.filter(function (x) { return 'col:' + x.id === f; })[0]; return c ? c.name : ''; }
    return f;
  }
  function matchFilt(g, f) {
    if (!f) return true;
    if (f === 'off') return window.PicoOffline.isOn(g.id);
    if (f === 'top') return !!g.top;
    if (f.indexOf('cmp:') === 0) return PC.bestCompat(g).level === f.slice(4);
    if (f.indexOf('col:') === 0) { var c = S.colls.filter(function (x) { return 'col:' + x.id === f; })[0]; return !!c && c.games.indexOf(g.id) >= 0; }
    return g.tags.indexOf(f.slice(4)) >= 0;
  }
  /* Jogos e Favoritos: barra simples (busca, Filtros, Me surpreenda) e o menu de filtros em paginas (filtros.js), como o menu Home */
  function viewLibrary(page, mode) {
    var title = { all: 'Jogos', fav: 'Favoritos' }[mode] || 'Jogos';
    page.innerHTML = '<div class="page-head"><h1>' + title + '</h1></div><div class="toolbar"><input class="grow" type="search" id="q" placeholder="Buscar por nome ou autor" value="' + esc(S.qs[mode] || '') + '" aria-label="Buscar">' +
      '<button class="btn glass fbtn" data-fopen="1" aria-haspopup="dialog" aria-expanded="false">' + FILT_IC + 'Filtros<b class="fdot" hidden aria-hidden="true"></b></button>' +
      (mode === 'all' ? '<button class="btn glass surp-btn" data-surp="1" aria-pressed="' + !!S.surp + '">' + DICE + 'Me surpreenda</button>' : '') +
      (S.user.is_admin && mode === 'all' && !PC.tvOn() ? '<button class="btn primary" data-upload="1" aria-label="Adicionar cartuchos">+<span class="up-l"> Adicionar cartuchos</span></button>' : '') + '</div>' +
      '<div class="factive" id="factive"></div><div id="gal"></div>';
    var q = $('#q');
    function base() { return mode === 'fav' ? S.games.filter(function (g) { return g.favorite; }) : S.games; }
    function draw() {
      if (S.filt[mode] === undefined && !window.PicoOffline.online() && Object.keys(window.PicoOffline.list()).length) S.filt[mode] = 'off';   // sem internet: comeca nos jogos guardados
      var f = S.filt[mode] || '';
      if (f.indexOf('col:') === 0 && !filtLabel(f)) f = S.filt[mode] = '';   // colecao apagada
      var term = (S.qs[mode] || '').trim().toLowerCase(), all = base().filter(function (g) { return matchFilt(g, f); });
      var list = term ? all.filter(function (g) { return (g.title + ' ' + (g.author || '')).toLowerCase().indexOf(term) >= 0; }) : all;
      if (f === 'top') list.sort(function (a, b) { return a.top - b.top; });   // na ordem do ranking da Lexaloffle
      // filtro escolhido: pilula com X (um toque tira) e ponto no botao Filtros
      $('#factive').innerHTML = f ? '<button class="fpill" data-filtoff="1" aria-label="Tirar o filtro ' + esc(filtLabel(f)) + '"><span class="fp-l">' + esc(filtLabel(f)) + '</span><span class="fp-n">' + all.length.toLocaleString('pt-BR') + '</span><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M7 7l10 10M17 7L7 17"/></svg></button>' : '';
      var fb = page.querySelector('.fbtn'); fb.classList.toggle('on', !!f); fb.querySelector('.fdot').hidden = !f;
      var sb = page.querySelector('.toolbar [data-surp]'); if (sb) sb.setAttribute('aria-pressed', !!S.surp);
      var cur = (S.prefs && S.prefs.library_size) || 'M';
      if (mode === 'all' && S.surp) {   // "Me surpreenda": 100 sorteados (do filtro escolhido, se tiver)
        if (S.surp.f !== f || S.surp.novo) S.surp = { f: f, ids: sortear(all, PAGE) };
        var byId = {}; all.forEach(function (g) { byId[g.id] = g; });
        var sl = S.surp.ids.map(function (id) { return byId[id]; }).filter(Boolean);
        shownList = sl; shownTop = false;
        $('#gal').innerHTML = '<div class="surp-head"><p class="small muted" aria-live="polite">' + (sl.length === 1 ? '1 jogo sorteado' : sl.length + ' jogos sorteados') + (f ? ' deste filtro' : ' da biblioteca') + '</p>' +
          '<div class="actions"><button class="btn sm" data-surp="1">' + DICE + 'Sortear de novo</button><button class="btn sm ghost" data-surpoff="1">Fechar</button></div></div>' +
          (sl.length ? '<div class="grid" data-size="' + cur + '">' + sl.map(function (g) { return card(g); }).join('') + '</div>' : emptyMsg('Nenhum jogo neste filtro.'));
        return;
      }
      var key = f + '|' + term, pg = S.pag[mode];
      if (!pg || pg.key !== key) pg = S.pag[mode] = { key: key, n: PAGE };   // filtro ou busca novos: volta aos 100 primeiros
      shownList = list; shownTop = f === 'top';
      var vazio = f.indexOf('col:') === 0 && !all.length ? 'Esta coleção está vazia. Abra um jogo e marque a coleção.' : mode === 'fav' && !base().length ? 'Nenhum favorito ainda. Abra um jogo e toque em ★.' :
        !S.games.length ? 'A biblioteca está vazia. O administrador pode atualizar a biblioteca em Admin.' : 'Nada encontrado.' +
        (term && S.user.can_store ? '<div class="actions" style="justify-content:center;margin-top:.8rem"><button class="btn sm" data-naloja="1">Procurar "' + esc(S.qs[mode].trim()) + '" na Loja</button></div>' : '');
      $('#gal').innerHTML = list.length ? '<div class="grid" data-size="' + cur + '">' + list.slice(0, pg.n).map(function (g) { return card(g, shownTop); }).join('') + '</div>' + moreHtml(Math.min(pg.n, list.length), list.length) : emptyMsg(vazio);
    }
    var shownList = [], shownTop = false;
    function showMore(semFoco) {
      var pg = S.pag[mode], grid = $('#gal .grid'), row = $('#gal .more-row'); if (!pg || !grid) return;
      var from = Math.min(pg.n, shownList.length); pg.n = from + (semFoco ? PAGE_TV : PAGE);
      grid.insertAdjacentHTML('beforeend', shownList.slice(from, pg.n).map(function (g) { return card(g, shownTop); }).join(''));
      if (row) row.outerHTML = moreHtml(Math.min(pg.n, shownList.length), shownList.length);
      if (semFoco) return;
      var first = grid.children[from]; if (first) first.focus({ preventScroll: true });   // controle/teclado seguem do 1o jogo novo
    }
    /* TV: sem botao "Mostrar mais": chegando perto do fim da grade, os proximos entram sozinhos, de 36 em 36 (o foco nao pula) */
    tvMais = function (el) {
      if (!page.isConnected || !el.matches('#gal .grid > .card')) return;
      var grid = el.parentNode, i = Array.prototype.indexOf.call(grid.children, el), pg = S.pag[mode];
      if (pg && grid.children.length < shownList.length && i >= grid.children.length - 16) showMore(true);
    };
    function setFilt(v) { S.filt[mode] = v; draw(); }
    function openFilters() {
      PC.openFilters({
        anchor: page.querySelector('.fbtn'), base: base(), cur: S.filt[mode] || '',
        pick: function (v) { setFilt(v); },
        size: function (k) { S.prefs.library_size = k; savePref('library_size', k); draw(); },
        newColl: function () { newCollection().then(function (r) { if (r) setFilt('col:' + r.id); }); }
      });
    }
    page.onclick = function (e) {   // onclick (e nao addEventListener): #page e o mesmo para todas as abas
      var t = e.target;
      if (t.closest('[data-more]')) return showMore();
      if (t.closest('[data-fopen]')) return openFilters();
      if (t.closest('[data-filtoff]')) { setFilt(''); var b0 = page.querySelector('.fbtn'); if (b0) b0.focus({ preventScroll: true }); return; }
      if (t.closest('[data-naloja]')) { S.qs.loja = S.qs[mode].trim(); return go('#/loja'); }
      if (t.closest('[data-surp]')) {
        S.surp = { f: null, novo: true }; S.qs[mode] = ''; q.value = ''; draw();
        var dice = t.closest('[data-surp]').querySelector('.dice'); if (dice) { dice.classList.remove('roll'); void dice.offsetWidth; dice.classList.add('roll'); }
        return;
      }
      if (t.closest('[data-surpoff]')) { S.surp = null; draw(); var b = page.querySelector('.toolbar [data-surp]'); if (b) b.focus({ preventScroll: true }); }
    };
    q.oninput = function () { S.qs[mode] = q.value; if (q.value.trim()) S.surp = null; draw(); };
    window.onpcgames = function () { if (page.isConnected && S.games.length) draw(); };
    var falta = S.velha || (S.parcial && mode !== 'fav');      // TV: o Lobby ja trouxe todos os favoritos; Jogos precisa da lista inteira
    if (S.games.length && !falta) draw(); else { $('#gal').innerHTML = '<div class="muted">Carregando…</div>'; loadGames().then(draw).catch(function (e) { $('#gal').innerHTML = emptyMsg(esc(e.message)); }); }
  }

  var tvMais = null;
  document.addEventListener('focusin', function (e) { if (tvMais && document.documentElement.classList.contains('tv')) tvMais(e.target); });

  /* ---------- Loja: so a Lexaloffle (Melhores, Novos, atualizacoes e busca no site) ---------- */
  function viewStore(page) {
    page.innerHTML = '<div class="page-head"><div><div class="eyebrow">Lexaloffle</div><h1>Loja</h1></div></div><div class="toolbar"><input class="grow" type="search" id="q" placeholder="Buscar na Lexaloffle" value="' + esc(S.qs.loja || '') + '" aria-label="Buscar na Lexaloffle"></div><div id="loja"></div>';
    var loja = PC.lojaBox(page.querySelector('#loja')), q = $('#q');
    q.oninput = function () { S.qs.loja = q.value; loja.show(q.value); };
    loja.show(S.qs.loja || '');
  }

  /* usado pelos outros arquivos */
  PC.viewLibrary = viewLibrary; PC.viewLobby = viewLobby; PC.viewStore = viewStore;
})(window.PC = window.PC || {});
