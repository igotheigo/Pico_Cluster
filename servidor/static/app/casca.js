/* PicoCluster - casca: rotas, entrada/primeiro acesso, barra de navegacao, lista de jogos e dados comuns (emuladores, selos) */
/* Parte da interface (antes tudo num app.js so). Segue PICOCLUSTER_CHECKLIST.md e APPLE.md.
   Topo: o que usa dos arquivos carregados antes. PC.nome: algo de um arquivo carregado depois (resolvido na hora). */
(function (PC) {
  'use strict';
  var $ = PC.$, ICONS = PC.ICONS, S = PC.S, api = PC.api, esc = PC.esc, toast = PC.toast;

  /* ---------- roteamento ---------- */
  function route() { var h = (location.hash || '#/lobby').replace(/^#\/?/, '').split('/'); return { name: h[0] || 'lobby', arg: h[1] }; }
  function go(h) { if (location.hash === h) onRoute(); else location.hash = h; }
  window.addEventListener('hashchange', onRoute);

  function onRoute() {
    if (!S.user) return renderAuth();
    var r = route();
    if (r.name === 'jogar') { if (S.games.length) return PC.startPlay(r.arg); return; }
    if (window.PicoPlayer.on) window.PicoPlayer.stop(false);
    if (r.name === 'jogo') { if (!$('.nav')) renderShell('biblioteca'); return PC.openSheet(r.arg); }
    if (r.name === 'admin' && PC.tvOn()) { history.replaceState(null, '', '#/lobby'); return onRoute(); }   // Admin fica so no PC e no celular
    if (r.name === 'busca' || (r.name === 'loja' && !S.user.can_store)) {   // a aba Busca virou Loja (a busca da biblioteca fica em Jogos)
      history.replaceState(null, '', S.user.can_store ? '#/loja' : '#/biblioteca'); return onRoute();
    }
    PC.closeSheet(true);
    S.backTo = '#/' + r.name;   // fechar a ficha de um jogo volta para a aba de onde ela foi aberta (Busca, Favoritos, Lobby...)
    renderShell(r.name);
  }

  /* ---------- login / primeiro acesso ---------- */
  function renderAuth() {
    var setup = S.setup, signup = S.signup && S.mode === 'signup';
    var title = setup ? 'Bem-vindo ao PicoCluster' : (signup ? 'Criar conta' : 'Entrar');
    var sub = setup ? 'Este é o primeiro acesso. A conta que você criar agora será a administradora.' : (signup ? 'Escolha um usuário e uma senha.' : 'Seus jogos e saves, em qualquer aparelho.');
    $('#app').innerHTML = '<div class="center-wrap"><form class="login-card glass glass-thick" id="auth" autocomplete="on">' +
      '<div class="logo"><div class="logo-mark"><i></i><i></i><i></i><i></i></div><h1 style="font-size:1.7rem">PicoCluster</h1></div>' +
      '<h2>' + title + '</h2><p class="muted" style="margin:.3rem 0 1.1rem">' + sub + '</p>' +
      '<div class="field"><label for="u">Usuário</label><input id="u" type="text" name="username" autocomplete="username" autocapitalize="none" spellcheck="false" required></div>' +
      '<div class="field"><label for="p">Senha</label><input id="p" type="password" name="password" autocomplete="' + (setup || signup ? 'new-password' : 'current-password') + '" required></div>' +
      (setup || signup ? '<div class="field"><label for="p2">Repita a senha</label><input id="p2" type="password" autocomplete="new-password" required></div>' : '') +
      '<div class="err" id="err" role="alert"></div>' +
      '<button class="btn primary" style="width:100%" type="submit">' + (setup ? 'Criar administrador' : (signup ? 'Criar conta' : 'Entrar')) + '</button>' +
      (!setup && S.signup ? '<p style="text-align:center;margin:1rem 0 0"><button type="button" class="btn ghost sm" id="swm">' + (signup ? 'Já tenho conta' : 'Criar uma conta') + '</button></p>' : '') +
      '</form></div>';
    var f = $('#auth'); $('#u').focus();
    var sw = $('#swm'); if (sw) sw.onclick = function () { S.mode = signup ? 'login' : 'signup'; renderAuth(); };
    f.onsubmit = function (e) {
      e.preventDefault(); var err = $('#err'); err.textContent = '';
      var u = $('#u').value, p = $('#p').value;
      if ((setup || signup) && p !== $('#p2').value) { err.textContent = 'As senhas não são iguais.'; return; }
      api(setup ? '/api/setup' : (signup ? '/api/signup' : '/api/login'), { method: 'POST', body: { username: u, password: p } })
        .then(PC.boot).catch(function (x) { err.textContent = x.message; });
    };
  }

  /* ---------- casca (navegacao de vidro) ---------- */
  function renderShell(view) {
    /* Jogos = tudo que esta na biblioteca (busca, filtros, Me surpreenda); Loja = Lexaloffle (so quem tem a permissao) */
    var tv = PC.tvOn(), tabs;
    if (tv) tabs = [['lobby', 'Lobby'], ['biblioteca', 'Jogos'], ['favoritos', 'Favoritos']].concat(S.user.can_store ? [['loja', 'Loja']] : []).concat([['ajustes', 'Ajustes']]);   // TV: sem Admin
    else {
      tabs = [['lobby', 'Lobby'], ['biblioteca', 'Jogos']].concat(S.user.can_store ? [['loja', 'Loja']] : []).concat([['favoritos', 'Favoritos']]);
      if (S.user.is_admin) tabs.push(['admin', 'Admin']);
      tabs.push(['ajustes', 'Ajustes']);
    }
    if (!$('.nav')) {
      $('#app').innerHTML = '<nav class="nav glass" aria-label="Principal"><div class="brand"><div class="logo-mark"><i></i><i></i><i></i><i></i></div>PicoCluster</div><div class="tabs" id="tabs"></div></nav><main class="page" id="page"></main><div id="layer"></div>';
    }
    $('#tabs').innerHTML = tabs.map(function (t) { return '<button class="tab" data-go="' + t[0] + '"' + (t[0] === view ? ' aria-current="page"' : '') + '><svg class="ti" viewBox="0 0 24 24" aria-hidden="true">' + ICONS[t[0]] + '</svg><span>' + t[1] + '</span>' + (t[0] === 'loja' && S.updCount ? updBadgeHtml() : '') + '</button>'; }).join('');
    var page = $('#page'); page.dataset.view = view; page.onclick = null;   // cada aba poe o seu
    var fn = { lobby: PC.viewLobby, biblioteca: function (p) { PC.viewLibrary(p, 'all'); }, loja: PC.viewStore, favoritos: function (p) { PC.viewLibrary(p, 'fav'); }, admin: PC.viewAdmin, ajustes: PC.viewSettings }[view] || PC.viewLobby;
    fn(page);
    if (PC.tvAfterRender) PC.tvAfterRender(view);
  }

  /* selo na aba Loja: quantos jogos tem atualizacao na Loja (a procura roda sozinha todo dia as 3h, no servidor) */
  function updBadgeHtml() { return '<b class="tbadge" aria-label="' + S.updCount + ' atualização(ões) na Loja">' + (S.updCount > 99 ? '99+' : S.updCount) + '</b>'; }
  function setUpdBadge(n) {
    S.updCount = n || 0;
    var tab = document.querySelector('.tab[data-go=loja]'); if (!tab) return;
    var b = tab.querySelector('.tbadge'); if (b) b.remove();
    if (S.updCount) tab.insertAdjacentHTML('beforeend', updBadgeHtml());
  }
  function peekUpd() {
    if (!S.user || !S.user.can_store) return;
    api('/api/store/updates?peek=1').then(function (r) { setUpdBadge(r.items.length); }).catch(function () {});
  }
  var topRetry = 0;
  /* A biblioteca inteira. Na TV box (16 mil jogos pesam nela) vem no formato enxuto e so quando uma tela precisa de todos os jogos:
     o Lobby da TV (lobbyDados) pede so o que mostra. S.parcial = so os jogos do Lobby; S.velha = a biblioteca mudou no servidor.
     recente = serve a que acabou de chegar (abrir o app pedia a lista duas vezes seguidas). */
  function montaLeve(r) {
    return r.jogos.map(function (j) {
      var g = { id: j[0], title: j[1], author: j[2], v: j[3] || j[0], tags: j[4] ? j[4].split(',') : [], kind: j[5], manual: !!j[6], added_at: j[7], compat: r.compat[j[0]] || {}, top: r.ranks[j[0]] || null };
      return meus(g, r.meus[j[0]]);
    });
  }
  function meus(g, m) {   // o que e do usuario neste jogo (lista_meus, no servidor)
    m = m || [0, '', 0, 0, '', ''];
    g.favorite = !!m[0]; g.status = m[1]; g.seconds = m[2]; g.last_played = m[3]; g.notes = m[4]; g.core = m[5] || 'nativo'; return g;
  }
  function lobbyDados() {   // TV
    return Promise.all([api('/api/lobby?tv=1'), api('/api/collections')]).then(function (r) {
      var L = r[0], ja = {}; S.colls = r[1].collections;
      if (S.games.length && !S.parcial) {      // ja tem a lista toda: so atualiza o que e do usuario
        S.games.forEach(function (g) { if (L.meus[g.id]) meus(g, L.meus[g.id]); });
        S.velha = L.marca !== S.marca;
      } else {
        S.games = [].concat(L.favoritos, L.playing, L.backlog, L.done, L.recent, L.az, L.daily_pick || []).filter(function (g) { return !ja[g.id] && (ja[g.id] = 1); });
        S.parcial = true;
      }
      window.PicoOffline.applyPending(S.games);
      return L;
    });
  }
  function loadGames(recente) {
    var tv = PC.tvOn();
    if (recente && S.games.length && !S.parcial && Date.now() - S.chegou < 5000) return Promise.resolve();
    return Promise.all([api(tv ? '/api/games?leve=1' : '/api/games'), api('/api/collections')]).then(function (r) {
      S.games = tv ? montaLeve(r[0]) : r[0].games; S.colls = r[1].collections; S.top = r[0].top || {};
      S.parcial = S.velha = false; S.marca = r[0].marca; S.chegou = Date.now();
      window.PicoOffline.applyPending(S.games);   // trocas feitas sem internet que ainda nao subiram
      PC.offUpgrade();
      // o ranking "Melhores" da Lexaloffle esta sendo buscado no servidor: pega de novo daqui a pouco e redesenha a biblioteca
      // (na TV nao: baixaria a lista toda de novo no meio da navegacao; a marca muda e a proxima visita a Jogos ja traz o ranking)
      if (S.top.running && !topRetry && !tv) topRetry = setTimeout(function () { topRetry = 0; loadGames().then(function () { window.dispatchEvent(new Event('pc-games')); }); }, 4000);
    });
  }
  function loadColls() { return api('/api/collections').then(function (r) { S.colls = r.collections; }); }
  var TAGS = { mouse: 'Mouse', '2p': '2 jogadores', save: 'Save', multi: 'Vários cartuchos' };
  var COMPAT = { perfeito: ['😄', 'Perfeito'], falhas: ['😕', 'Funciona com falhas'], nao_funciona: ['😵', 'Não funciona'], nao_testado: ['🤔', 'Não testado'] };
  var CORE_LIST = [['nativo', 'PICO-8'], ['fake08', 'FAKE-08'], ['retro8', 'Retro8']], CORE_NAME = { nativo: 'PICO-8 nativo', fake08: 'FAKE-08', retro8: 'Retro8' };
  /* versoes do PICO-8 instaladas na VM: a mais nova e o "nativo"; as outras aparecem como "PICO-8 <versao>" (id p8-<versao>).
     Os emuladores abertos vem depois. As listas sao mudadas no lugar porque outros arquivos guardam a referencia. */
  function setPico8Version(v, lista) {
    lista = lista && lista.length ? lista : [{ id: 'nativo', ver: v || '' }];
    var abertos = CORE_LIST.filter(function (c) { return c[0] === 'fake08' || c[0] === 'retro8'; });
    Object.keys(CORE_NAME).forEach(function (k) { if (k === 'nativo' || k.indexOf('p8-') === 0) { delete CORE_NAME[k]; delete CORE_NOTE[k]; } });
    CORE_LIST.length = 0; var arm = {}; if (window.PicoPlayer) window.PicoPlayer.p8arm = arm;
    lista.forEach(function (x) {
      if (x.arq === 'armhf' && x.ver) arm[x.id] = x.ver;      // esta roda no app da TV
      var nome = 'PICO-8' + (x.ver ? ' ' + x.ver : '');
      CORE_LIST.push([x.id, nome]);
      CORE_NAME[x.id] = nome + ' (oficial)';
      CORE_NOTE[x.id] = 'PICO-8 oficial' + (x.ver ? ', versão ' + x.ver : '') + (x.id === 'nativo' && lista.length > 1 ? ' (a mais nova instalada)' : '') +
        (x.arq === 'armhf' ? '. É a versão de ARM (PocketCHIP), rodando por um tradutor na hora de preparar o jogo' : '') + '. Sem save state.';
    });
    abertos.forEach(function (c) { CORE_LIST.push(c); });
  }
  /* app da TV com emulador nativo: o emulador e escolhido por TV (nao na conta) e o padrao e o FAKE-08 nativo */
  function natTV() { var P = window.PicoPlayer; return !!(P && P.nativo && P.nativo.ligado()); }
  function coreDe(g) { var c = (g && natTV() ? window.PicoPlayer.nativo.core(g.id) : g && g.core) || 'nativo'; return CORE_NAME[c] ? c : 'nativo'; }   // versao que saiu da VM: volta ao padrao
  var CORE_NOTE = { nativo: 'PICO-8 oficial. Sem save state.', fake08: 'FAKE-08 (código aberto). Tem save state no menu Home; alguns jogos podem rodar diferente.',
    retro8: 'Retro8 (código aberto, parado desde 2020): só roda jogos mais antigos; nos novos aparece um aviso. Sem save state; som mais simples.' };
  /* compatibilidade: a do PICO-8 oficial e guardada pela versao ("p8-0.2.6b"); "nativo" = a versao padrao (a 1a da lista) */
  function compatKey(core) { return core === 'nativo' ? 'p8-' + ((CORE_LIST[0] && CORE_LIST[0][1].replace(/^PICO-8 ?/, '')) || 'local') : core; }
  function compatOf(g, core) {   // de UM emulador (o escolhido, se nao disser qual)
    var c = g.compat || {}, k = core || coreDe(g);
    return c[compatKey(k)] || (k === 'nativo' && c.nativo) || { level: 'nao_testado', note: '' };
  }
  var RANK = { perfeito: 3, falhas: 2, nao_funciona: 1, nao_testado: 0 };
  function RANK_OF(l) { return RANK[l] || 0; }
  /* o melhor resultado entre os emuladores instalados (pedido do Igor): e o que o selo e os filtros mostram,
     para o jogo nao "pular" de filtro quando se troca o emulador. Empate: fica o emulador escolhido. */
  function bestCompat(g) {
    var cur = coreDe(g), best = null;
    [cur].concat(CORE_LIST.map(function (c) { return c[0]; })).forEach(function (k) {
      var c = compatOf(g, k);
      if (c.level !== 'nao_testado' && (!best || RANK[c.level] > RANK[best.level])) best = Object.assign({ core: k }, c);
    });
    return best || { level: 'nao_testado', note: '', core: cur };
  }
  function newCollection(thenAdd) {
    return PC.askText('Nome da nova coleção', 'text', 'Criar').then(function (v) {
      if (!v) return null;
      return api('/api/collections', { method: 'POST', body: { name: v } }).then(function (r) {
        return (thenAdd ? api('/api/collections/' + r.id + '/games/' + thenAdd, { method: 'PUT' }) : Promise.resolve()).then(loadColls).then(function () { toast('Coleção "' + r.name + '" criada.'); return r; });
      }).catch(function (x) { toast(x.message); return null; });
    });
  }
  function gameById(id) { for (var i = 0; i < S.games.length; i++) if (S.games[i].id === id) return S.games[i]; return null; }
  function card(g, rank) {
    return '<button class="card glass" data-game="' + g.id + '" aria-label="' + esc(g.title) + (rank && g.top ? ', número ' + g.top + ' nos Melhores da Lexaloffle' : '') + '"><img class="cover" loading="lazy" decoding="async" alt="" src="/api/games/' + g.id + '/cover?v=' + (g.v || '') + '">' +
      (rank && g.top ? '<span class="rank" aria-hidden="true">' + g.top + 'º</span>' : '') +
      (g.favorite ? '<span class="badge" aria-hidden="true">★</span>' : '') +
      (window.PicoOffline.isOn(g.id) ? '<span class="obadge" title="Disponível offline" aria-label="Disponível offline"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 4v11m-4.5-4.5L12 15l4.5-4.5M5 19.5h14"/></svg></span>' : '') +
      (function (b) { return b.level !== 'nao_testado' ? '<span class="cbadge" title="' + COMPAT[b.level][1] + ' no ' + CORE_NAME[b.core] + '" aria-label="' + COMPAT[b.level][1] + ' no ' + CORE_NAME[b.core] + '">' + COMPAT[b.level][0] + '</span>' : ''; })(bestCompat(g)) + '<span class="t">' + esc(g.title) + '</span>' + (g.author ? '<span class="a">' + esc(g.author) + '</span>' : '') + '</button>';
  }
  function emptyMsg(t) { return '<div class="empty glass">' + t + '</div>'; }

  /* usado pelos outros arquivos */
  PC.COMPAT = COMPAT; PC.CORE_LIST = CORE_LIST; PC.CORE_NAME = CORE_NAME; PC.CORE_NOTE = CORE_NOTE; PC.TAGS = TAGS; PC.card = card;
  PC.compatOf = compatOf; PC.bestCompat = bestCompat; PC.RANK_OF = RANK_OF; PC.compatKey = compatKey; PC.emptyMsg = emptyMsg; PC.gameById = gameById; PC.go = go; PC.loadColls = loadColls; PC.loadGames = loadGames; PC.lobbyDados = lobbyDados;
  PC.newCollection = newCollection; PC.onRoute = onRoute; PC.peekUpd = peekUpd; PC.renderAuth = renderAuth; PC.route = route;
  PC.setPico8Version = setPico8Version; PC.coreDe = coreDe; PC.natTV = natTV; PC.setUpdBadge = setUpdBadge;
})(window.PC = window.PC || {});
