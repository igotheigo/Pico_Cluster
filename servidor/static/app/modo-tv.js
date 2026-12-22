/* PicoCluster - Modo TV: navegar so com o controle */
/* Parte da interface (antes tudo num app.js so). Segue PICOCLUSTER_CHECKLIST.md e APPLE.md.
   Topo: o que usa dos arquivos carregados antes. PC.nome: algo de um arquivo carregado depois (resolvido na hora). */
(function (PC) {
  'use strict';
  var $ = PC.$, $$ = PC.$$, HM = PC.HM, S = PC.S, closeMenu = PC.closeMenu, dismissSheet = PC.dismissSheet, hmOpen = PC.hmOpen,
      openPage = PC.openPage, playerAct = PC.playerAct;

  /* ---------- Modo TV: navegar so com o controle (APPLE.md: foco claro; checklist: estilo Big Picture) ---------- */
  var Nav = { prev: {}, next: {}, held: {}, raf: 0, selT: 0, selFired: false };
  var NAV_SEL = 'button:not([disabled]), a.btn, input:not([type=hidden]):not([type=file]), select, textarea, label.drop';
  function padButtons() {
    var gps = navigator.getGamepads ? navigator.getGamepads() : [], b = {}, any = false;
    for (var i = 0; i < gps.length; i++) {   // ja com os botoes remapeados de cada controle (PicoPads, player.js)
      var g = gps[i]; if (!g) continue; any = true;
      var st = window.PicoPads.read(g);
      b.a = b.a || st.o; b.b = b.b || st.x; b.lb = b.lb || st.lb; b.rb = b.rb || st.rb;
      b.select = b.select || st.select; b.start = b.start || st.start; b.home = b.home || st.home;
      b.up = b.up || st.up; b.down = b.down || st.down; b.left = b.left || st.left; b.right = b.right || st.right;
    }
    return any ? b : null;
  }
  function navScope() {
    var P = window.PicoPlayer, md = document.querySelector('.modal');
    if (md) return md;
    if (P.on) return document.querySelector('#player .homemenu.on');   // no jogo so navega dentro do menu Home
    return $('#sheet') || $('#app');
  }
  function visible(el) { var r = el.getBoundingClientRect(); return r.width > 0 && r.height > 0 && getComputedStyle(el).visibility !== 'hidden'; }
  function navItems(scope) { return $$(NAV_SEL, scope).filter(visible); }
  function focusEl(el) {
    if (!el) return;
    el.focus({ preventScroll: true });
    el.scrollIntoView({ block: 'nearest', inline: 'nearest', behavior: document.documentElement.classList.contains('rm') ? 'auto' : 'smooth' });
  }
  function navMove(dir) {
    var scope = navScope(); if (!scope) return;
    var items = navItems(scope), cur = document.activeElement;
    if (!items.length) return;
    if (!cur || items.indexOf(cur) < 0) {
      focusEl(scope.querySelector('[aria-current=page]') && scope === $('#app') ? ($('#page .card') || items[0]) : items[0]); return;
    }
    if (cur.matches('input[type=range]') && (dir === 'left' || dir === 'right')) {
      var st = parseFloat(cur.step) || 1; cur.value = Math.min(parseFloat(cur.max), Math.max(parseFloat(cur.min), parseFloat(cur.value) + (dir === 'right' ? st : -st)));
      cur.dispatchEvent(new Event('input', { bubbles: true })); return;
    }
    var a = cur.getBoundingClientRect(), ax = a.left + a.width / 2, ay = a.top + a.height / 2, best = null, bs = Infinity;
    items.forEach(function (el) {
      if (el === cur) return;
      var r = el.getBoundingClientRect(), x = r.left + r.width / 2, y = r.top + r.height / 2, dx = x - ax, dy = y - ay, main, side;
      if (dir === 'right') { main = dx; side = dy; } else if (dir === 'left') { main = -dx; side = dy; } else if (dir === 'down') { main = dy; side = dx; } else { main = -dy; side = dx; }
      if (main <= 4) return;
      var score = main + Math.abs(side) * 2.2;
      if (score < bs) { bs = score; best = el; }
    });
    if (best) focusEl(best);
  }
  function navBack() {
    var md = document.querySelector('.modal');
    if (md) { var c = md.querySelector('[data-navback], [data-upclose], #ask-c'); if (c) c.click(); else md.remove(); return; }   // [data-navback]: menu de filtros (volta um nivel)
    var P = window.PicoPlayer;
    if (P.on) { if (hmOpen()) { if (HM.page !== 'main') openPage('main'); else closeMenu(); } return; }   // B: volta um nivel; no principal fecha
    if (S.sheetId) { dismissSheet(); var c2 = document.querySelector('.card[data-game]'); if (c2) setTimeout(function () { focusEl(document.querySelector('#page .card') || c2); }, 60); }
  }
  function navTab(step) {
    var tabs = $$('#tabs .tab'); if (!tabs.length || window.PicoPlayer.on || S.sheetId) return;
    var i = tabs.findIndex(function (t) { return t.getAttribute('aria-current') === 'page'; });
    var n = tabs[(i + step + tabs.length) % tabs.length]; n.click();
    setTimeout(function () { var t = $('#tabs .tab[aria-current=page]'); if (t) focusEl(t); }, 80);
  }
  function navLoop() {
    Nav.raf = 0;
    var b = padButtons();
    if (!b) return;   // sem controle: para de olhar (volta no gamepadconnected)
    if (window.__padWizard) { Nav.prev = b; Nav.raf = requestAnimationFrame(navLoop); return; }   // configurando botoes: o controle nao navega
    var now = performance.now(), P = window.PicoPlayer, inGame = P.on && !$('#player .homemenu.on') && !document.querySelector('.modal');
    function edge(k) { return b[k] && !Nav.prev[k]; }
    if (P.on) {   // atalho para abrir/fechar o menu Home no jogo
      var key = P.dev.menuKey || 'select_start', fire = false;
      if (key === 'select_start') fire = b.select && b.start && !(Nav.prev.select && Nav.prev.start);
      else if (key === 'home') fire = edge('home');
      else if (key === 'hold_select') {
        if (b.select) { if (!Nav.selT) Nav.selT = now; if (!Nav.selFired && now - Nav.selT > 800) { fire = true; Nav.selFired = true; } }
        else { Nav.selT = 0; Nav.selFired = false; }
      }
      if (fire) { playerAct('home'); if ($('#player .homemenu.on')) { document.documentElement.classList.add('padnav'); setTimeout(function () { focusEl($('#player .hm-go')); }, 50); } }   // o foco comeca em Continuar
    }
    if (!inGame) {
      var acted = false;
      ['up', 'down', 'left', 'right'].forEach(function (d) {
        if (b[d]) {
          if (!Nav.prev[d]) { Nav.next[d] = now + 380; navMove(d); acted = true; }
          else if (now >= Nav.next[d]) { Nav.next[d] = now + 110; navMove(d); acted = true; }
        }
      });
      if (edge('a')) { var el = document.activeElement; if (el && el !== document.body && navScope() && navScope().contains(el)) { el.click(); } else navMove('down'); acted = true; }
      if (edge('b')) { navBack(); acted = true; }
      if (edge('lb')) { navTab(-1); acted = true; }
      if (edge('rb')) { navTab(1); acted = true; }
      if (acted) document.documentElement.classList.add('padnav');
    }
    Nav.prev = b;
    Nav.raf = requestAnimationFrame(navLoop);
  }
  function navStart() { if (!Nav.raf) Nav.raf = requestAnimationFrame(navLoop); }

  /* Controle remoto da TV (app Android na TV box): as setas movem o foco como o direcional do controle e o OK (Enter)
     abre; o Voltar do remoto chega pelo app (window.__pcBack). So no app: no PC as setas continuam rolando a pagina.
     No jogo as setas sao do jogo (o PICO-8 recebe direto). */
  var REMOTO = { ArrowUp: 'up', ArrowDown: 'down', ArrowLeft: 'left', ArrowRight: 'right' };
  document.addEventListener('keydown', function (e) {
    if (!document.documentElement.classList.contains('app-android') || window.__padWizard) return;
    var P = window.PicoPlayer;
    if (P.on && !$('#player .homemenu.on') && !document.querySelector('.modal')) return;
    var t = e.target, texto = t && t.matches && t.matches('input:not([type]), input[type=text], input[type=search], input[type=url], input[type=password], textarea');
    var d = REMOTO[e.key];
    if (d) {
      if (texto && (d === 'left' || d === 'right')) return;   // dentro do campo de texto: anda o cursor
      e.preventDefault(); navMove(d); document.documentElement.classList.add('padnav'); return;
    }
    if (e.key === 'Enter' && !texto) {
      var el = document.activeElement;
      if (!el || el === document.body) { e.preventDefault(); navMove('down'); document.documentElement.classList.add('padnav'); return; }
      if (el.matches('input[type=checkbox], input[type=radio], label.drop')) { e.preventDefault(); el.click(); }   // botao de verdade ja abre sozinho com Enter
    }
  }, true);
  window.addEventListener('gamepadconnected', navStart);
  ['pointerdown', 'mousemove', 'wheel'].forEach(function (ev) { document.addEventListener(ev, function (e) { if (e.type !== 'mousemove' || Math.abs(e.movementX) + Math.abs(e.movementY) > 2) document.documentElement.classList.remove('padnav'); }, { passive: true }); });
  window.__nav = { start: navStart };

  /* usado pelos outros arquivos */
  PC.focusEl = focusEl; PC.navStart = navStart;
})(window.PC = window.PC || {});
