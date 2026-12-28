/* PicoCluster - inicio: fileiras com setas, boot (abrir o app) e ligar tudo */
/* Parte da interface (antes tudo num app.js so). Segue PICOCLUSTER_CHECKLIST.md e APPLE.md.
   Topo: o que usa dos arquivos carregados antes. PC.nome: algo de um arquivo carregado depois (resolvido na hora). */
(function (PC) {
  'use strict';
  var $ = PC.$, $$ = PC.$$, S = PC.S, api = PC.api, applyPrefs = PC.applyPrefs, esc = PC.esc, loadGames = PC.loadGames, navStart = PC.navStart,
      onRoute = PC.onRoute, peekUpd = PC.peekUpd, playerHtml = PC.playerHtml, rangeFill = PC.rangeFill, renderAuth = PC.renderAuth,
      setPico8Version = PC.setPico8Version, toast = PC.toast;

  /* ---------- inicio ---------- */
  /* ---------- fileiras que rolam de lado: setas no titulo, sem barra de rolagem (pedido do Igor) ----------
     Cada .row-scroll ganha dois botoes redondos de vidro (anterior/proximo) ao lado do titulo. Cada toque anda uma "pagina" de
     cartoes inteiros, com rolagem suave (instantanea com Reduzir movimento). Seta apagada no comeco/fim; sem setas se tudo cabe.
     No celular o dedo continua arrastando a fileira normalmente. */
  var CHEV = { prev: '<path d="M14.5 5.5L8 12l6.5 6.5"/>', next: '<path d="M9.5 5.5L16 12l-6.5 6.5"/>' };
  function rowNav(row) {
    var head = row.previousElementSibling;
    if (!head) return;
    if (head.tagName === 'H2') {
      var w = document.createElement('div'); w.className = 'sec-head';
      head.parentNode.insertBefore(w, head); w.appendChild(head); head.style.marginBottom = '0'; head = w;
    }
    if (!head.classList.contains('sec-head')) return;
    var nav = head.querySelector('.row-nav');
    if (!nav) {
      nav = document.createElement('div'); nav.className = 'row-nav'; nav.setAttribute('role', 'group');
      nav.setAttribute('aria-label', 'Rolar ' + ((head.querySelector('h2') || {}).textContent || 'fileira'));
      nav.innerHTML = ['prev', 'next'].map(function (k) {
        return '<button type="button" class="rn glass" data-rn="' + k + '" aria-label="' + (k === 'prev' ? 'Anteriores' : 'Próximos') + '"><svg viewBox="0 0 24 24" aria-hidden="true">' + CHEV[k] + '</svg></button>';
      }).join('');
      head.appendChild(nav);
    }
    row.__nav = nav;
    nav.onclick = function (e) {
      var b = e.target.closest('[data-rn]'); if (!b || b.disabled) return;
      var c = row.querySelector('.card, .scard, .more'), gap = parseFloat(getComputedStyle(row).columnGap) || 14;
      var step = c ? c.getBoundingClientRect().width + gap : 160, pad = parseFloat(getComputedStyle(row).paddingLeft) || 0;
      var n = Math.max(1, Math.floor((row.clientWidth - 2 * pad + gap) / step));
      row.scrollBy({ left: (b.dataset.rn === 'next' ? 1 : -1) * n * step, behavior: document.documentElement.classList.contains('rm') ? 'auto' : 'smooth' });
    };
    if (!row.__wired) { row.__wired = true; row.addEventListener('scroll', function () { rowState(row); }, { passive: true }); }
    rowState(row);
  }
  function rowState(row) {
    var nav = row.__nav; if (!nav) return;
    var max = row.scrollWidth - row.clientWidth;
    nav.hidden = max <= 2;
    nav.querySelector('[data-rn=prev]').disabled = row.scrollLeft <= 2;
    nav.querySelector('[data-rn=next]').disabled = row.scrollLeft >= max - 2;
  }
  var rowsQueued = false;
  function rowsSoon() {
    if (rowsQueued) return; rowsQueued = true;
    requestAnimationFrame(function () {
      rowsQueued = false; $$('input[type=range]').forEach(rangeFill);
      if (PC.tvOn()) return;      // na TV as fileiras nao tem setas (o direcional ja anda)
      $$('.row-scroll').forEach(function (r) { if (r.__nav && r.__nav.isConnected) rowState(r); else rowNav(r); });
    });
  }
  new MutationObserver(rowsSoon).observe(document.body, { childList: true, subtree: true });
  window.addEventListener('resize', rowsSoon);
  document.addEventListener('load', function (e) { if (e.target.tagName === 'IMG') rowsSoon(); }, true);

  function boot() {
    return api('/api/state').then(function (st) {
      S.setup = st.setup_needed; S.signup = st.signup_open; S.user = st.user;
      setPico8Version(st.pico8_version, st.pico8_versions);
      if (S.user) { S.prefs = S.user.prefs || {}; window.PicoOffline.init(api, toast, function () {}, S.user.username); }
      applyPrefs();
      window.PicoMusic.setEnabled(!!S.user && S.prefs.music !== false);
      window.PicoMusic.setRepeat(S.prefs.music_repeat === undefined ? 2 : S.prefs.music_repeat);
      if (!S.user) return renderAuth();
      var O = window.PicoOffline, semRede = !O.online() && Object.keys(O.list()).length;   // sem internet: abre direto nos jogos guardados
      var noLobby = ['', '#/', '#/lobby'].indexOf(location.hash) >= 0;
      return (PC.tvOn() && noLobby && !semRede ? Promise.resolve() : loadGames()).then(function () {      // TV: o Lobby busca so o que mostra
        peekUpd();
        if (!location.hash || location.hash === '#/' || (semRede && location.hash === '#/lobby')) history.replaceState(null, '', semRede ? '#/biblioteca' : '#/lobby');
        onRoute();
      });
    }).catch(function (e) {
      var rede = !navigator.onLine || e instanceof TypeError;   // fetch sem rede da TypeError ("Failed to fetch")
      $('#app').innerHTML = '<div class="center-wrap"><div class="login-card glass glass-thick"><h2>Sem conexão com o PicoCluster</h2><p class="muted">' +
        (rede ? 'Confira a internet e se o Tailscale está ligado neste aparelho. Assim que a conexão voltar, o PicoCluster abre sozinho.' : esc(e.message)) +
        '</p><button class="btn primary" onclick="location.reload()">Tentar de novo</button></div></div>';
      if (rede) addEventListener('online', function () { location.reload(); }, { once: true });
    });
  }
  /* modo offline (passo 2): instalar como app. O navegador so aceita no endereco https. */
  if ('serviceWorker' in navigator && window.isSecureContext) {
    addEventListener('load', function () { navigator.serviceWorker.register('/sw.js').catch(function () { /* ok: segue como site */ }); });
  }
  var pl = document.createElement('div'); pl.id = 'player'; pl.innerHTML = playerHtml(); document.body.appendChild(pl);
  window.PicoPlayer.init(api, toast);
  window.PicoPlayer.natMenu = function () {   // o app pediu o menu Home (jogo nativo): abre com o foco em Continuar
    if (PC.hmOpen()) return;
    PC.openMenu(); document.documentElement.classList.add('padnav'); setTimeout(function () { PC.focusEl($('#player .hm-go')); }, 50);
  };
  window.PicoPlayer.wire(); window.PicoPlayer.applyDev();
  setTimeout(function () {   // o app fechou sozinho no meio de um jogo nativo: esse jogo passa a abrir pela pagina (da para voltar na ficha)
    var N = window.PicoPlayer.nativo, c = N.existe() && N.caiu(); if (!c) return;
    if (N.oficial(N.core(c))) { N.escolhe(c, 'fake08'); return toast('O app fechou sozinho com o PICO-8 nativo aberto. Nesta TV, esse jogo voltou para o FAKE-08 nativo; dá para trocar na ficha dele.'); }
    N.escolhe(c, 'nativo'); toast('O emulador nativo fechou sozinho no último jogo. Nesta TV, esse jogo agora abre no PICO-8 oficial; para voltar, escolha FAKE-08 nativo na ficha dele.');
  }, 1500);
  window.PicoMusic.init(api, $('#mplayer'));
  window.PicoMusic.onOpen(function (g) { if (S.user && !window.PicoPlayer.on) PC.go('#/jogo/' + g.id); });   // tocar no nome da musica abre o jogo
  applyPrefs();
  boot();
  navStart();

  /* ---------- app Android (android/, WebView): o botao Voltar do Android pergunta aqui o que fechar ----------
     true = fechou algo; false = nada aberto na tela inicial (o app vai para o fundo) */
  window.__pcBack = function () {
    /* Voltar que veio de um botao do controle (app 1.3+ repassa as teclas do controle): alguns controles mandam o Select
       como "Voltar". Configurando botoes, vale como botao; no jogo, se o mapa do controle usa esse botao, e do jogo. */
    var NL = window.PicoPads && window.PicoPads.lastKey();
    if (NL && NL.code === 4 && performance.now() - NL.t < 500 && (window.__padWizard || (window.PicoPlayer.on && window.PicoPads.usesKey('n4')))) return true;
    if (PC.filtersOpen()) { PC.filtersBack(); return true; }
    if (PC.hmOpen()) { if (PC.HM.page !== 'main') PC.openPage('main'); else PC.closeMenu(); return true; }
    var md = document.querySelector('.modal');
    if (md) { var c = md.querySelector('[data-navback], [data-upclose], #ask-c'); if (c) c.click(); else md.remove(); return true; }
    if (window.PicoPlayer.on) { var h = document.querySelector('#player [data-pl=home]'); if (h) h.click(); return true; }   // no jogo: abre o menu Home
    if (S.sheetId) { PC.voltarDaFicha(); return true; }
    if (S.user && PC.route().name !== 'lobby') { PC.go('#/lobby'); return true; }
    return false;
  };
  if (window.PicoApp) {
    document.documentElement.classList.add('app-android');
    // a WebView do Android nao informa o furo da camera para o CSS (env(safe-area-inset-*) vem 0): o app manda
    window.__pcInsets = function (t, r, b, l) {
      var st = document.documentElement.style;
      st.setProperty('--safe-t', t + 'px'); st.setProperty('--safe-r', r + 'px'); st.setProperty('--safe-b', b + 'px'); st.setProperty('--safe-l', l + 'px');
    };
    try { if (window.PicoApp.insets) window.__pcInsets.apply(null, String(window.PicoApp.insets()).split(',').map(Number)); } catch (e) { /* app 1.0 */ }
  }

  /* usado pelos outros arquivos */
  PC.boot = boot;
})(window.PC = window.PC || {});
