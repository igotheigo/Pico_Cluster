/* PicoCluster - Modo TV: navegar so com o controle */
/* Parte da interface (antes tudo num app.js so). Segue PICOCLUSTER_CHECKLIST.md e APPLE.md.
   Topo: o que usa dos arquivos carregados antes. PC.nome: algo de um arquivo carregado depois (resolvido na hora). */
(function (PC) {
  'use strict';
  var $ = PC.$, $$ = PC.$$, HM = PC.HM, S = PC.S, closeMenu = PC.closeMenu, dismissSheet = PC.dismissSheet, hmOpen = PC.hmOpen,
      openPage = PC.openPage, playerAct = PC.playerAct;

  /* ---------- Modo TV: navegar so com o controle (APPLE.md: foco claro; checklist: estilo Big Picture) ---------- */
  var Nav = { prev: {}, next: {}, held: {}, raf: 0, selT: 0, selFired: false, last: {}, colX: null };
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
    if (P.on) return document.querySelector('#player .homemenu.on') || (P.nat && document.querySelector('#player .resume')) || null;   // no jogo so navega no menu Home (e em "Continuar de onde parou?", no nativo)
    return $('#sheet') || $('#app');
  }
  function visible(el) { var r = el.getBoundingClientRect(); return r.width > 0 && r.height > 0 && getComputedStyle(el).visibility !== 'hidden'; }
  /* fora do caminho do controle: as setinhas das fileiras (o direcional ja rola a fileira) */
  var NAV_SKIP = '.rn, [tabindex="-1"], [data-navskip]';
  function navItems(scope) { return $$(NAV_SEL, scope).filter(function (el) { return !el.matches(NAV_SKIP) && visible(el); }); }
  function focusEl(el) {
    if (!el) return;
    el.focus({ preventScroll: true });
    el.scrollIntoView({ block: 'nearest', inline: 'nearest', behavior: document.documentElement.classList.contains('rm') ? 'auto' : 'smooth' });
  }

  /* Movimento do foco, no jeito das TVs (pedido do Igor 21/12: "a selecao fica pulando entre os menus de cima e as outras
     opcoes"). A tela tem 3 zonas: abas, pagina e a pilula da musica.
     - Esquerda/direita: so na MESMA fileira (cartoes lado a lado, botoes da barra). No fim da fileira o foco fica parado:
       nunca pula para as abas nem para outra parte.
     - Cima/baixo: vai para a fileira mais proxima naquela direcao, na mesma coluna (lembra a coluna enquanto sobe/desce,
       mesmo passando por fileiras com menos itens).
     - Acabou a zona (topo ou fim da pagina): ai sim passa para a zona vizinha (abas: a aba atual; pagina: volta para o
       ultimo item escolhido nela). A ordem das zonas vem da tela: no celular as abas ficam embaixo e a musica em cima. */
  function zoneOf(el) {   // no layout da TV a pilula da musica fica na fileira das abas (canto de cima): mesma zona
    return el.closest('.nav') ? 'abas' : el.closest('#mplayer') ? (document.documentElement.classList.contains('tv') ? 'abas' : 'musica') : 'pagina';
  }
  function zoneEl(z) { return z === 'abas' ? $('.nav') : z === 'musica' ? $('#mplayer') : $('#page'); }
  function zoneY(z) {   // altura da zona na tela, para saber quem fica em cima de quem
    var el = zoneEl(z); if (!el || !visible(el)) return null;
    if (z === 'pagina') return innerHeight / 2;
    var r = el.getBoundingClientRect(); return (r.top + r.bottom) / 2;
  }
  function vOverlap(a, b) { return Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top); }
  function midX(r) { return (r.left + r.right) / 2; }
  function midY(r) { return (r.top + r.bottom) / 2; }
  /* a fileira da ponta: o topo mais alto (descendo) ou o fundo mais baixo (subindo), e a altura de quem esta la */
  function ponta(rs, desce) {
    var k = 0;
    rs.forEach(function (r, i) { if (desce ? r.top < rs[k].top : r.bottom > rs[k].bottom) k = i; });
    return { v: desce ? rs[k].top : rs[k].bottom, h: rs[k].height };
  }
  function entrada(z, items, vindoDeCima, ref, cartoes) {
    var it = items.filter(function (el) { return zoneOf(el) === z; });
    if (!it.length) return null;
    if (z === 'abas') return $('#tabs [aria-current=page]') || it[0];
    var last = Nav.last[z];
    if (last && last.isConnected && it.indexOf(last) >= 0) return last;
    if (z === 'musica') return $('#mplayer [data-mp=open]') || it[0];
    // pagina: o que aparece na tela na fileira mais perto do lado de onde se veio (de cima: a mais alta), na coluna mais
    // perto de onde o foco estava. Sem foco nenhum ainda (cartoes=true): o 1o cartao que aparece.
    var top = 0, bot = innerHeight, nv = $('.nav'), mp = $('#mplayer');
    [nv, mp].forEach(function (x) { if (x && visible(x)) { var r = x.getBoundingClientRect(); if (midY(r) < innerHeight / 2) top = Math.max(top, r.bottom); else bot = Math.min(bot, r.top); } });
    var vis = it.filter(function (el) { var r = el.getBoundingClientRect(); return r.bottom > top + 4 && r.top < bot - 4; });
    if (cartoes) {
      var cards = vis.filter(function (el) { return el.matches('.card'); });
      var pool = cards.length ? cards : vis.length ? vis : it;
      return vindoDeCima ? pool[0] : pool[pool.length - 1];
    }
    if (!vis.length) vis = it;
    var rs = vis.map(function (el) { return el.getBoundingClientRect(); });
    var ed = ponta(rs, vindoDeCima), edge = ed.v, eh = ed.h;
    var cx = ref ? midX(ref) : 0, best = null, bd = Infinity;
    vis.forEach(function (el, k) {
      var r = rs[k], tol = Math.min(r.height, eh) * 0.5;
      if (vindoDeCima ? r.top > edge + tol : r.bottom < edge - tol) return;   // so a fileira da ponta
      var d = Math.abs(midX(r) - cx); if (d < bd) { bd = d; best = el; }
    });
    return best || vis[0];
  }
  function navMove(dir) {
    var scope = navScope(); if (!scope) return;
    var inApp = scope === $('#app'), mp = $('#mplayer'), cur = document.activeElement;
    var items = navItems(scope).concat(inApp && mp && !mp.hidden ? navItems(mp) : []);   // a pilula fica fora do #app
    if (!items.length) return;
    if (!cur || items.indexOf(cur) < 0) {
      Nav.colX = null;
      // sem foco ainda: no layout da TV o 1o item do alto (como o resto da TV); no PC o 1o cartao que aparece
      focusEl(inApp ? (entrada('pagina', items, true, null, !document.documentElement.classList.contains('tv')) || items[0]) : items[0]); return;
    }
    if (cur.matches('input[type=range]') && (dir === 'left' || dir === 'right')) {
      var st = parseFloat(cur.step) || 1; cur.value = Math.min(parseFloat(cur.max), Math.max(parseFloat(cur.min), parseFloat(cur.value) + (dir === 'right' ? st : -st)));
      cur.dispatchEvent(new Event('input', { bubbles: true })); return;
    }
    var a = cur.getBoundingClientRect(), z = inApp ? zoneOf(cur) : 'x';
    var mesmos = items.filter(function (el) { return el !== cur && (!inApp || zoneOf(el) === z); });
    if (dir === 'left' || dir === 'right') {
      Nav.colX = null;
      var sgn = dir === 'right' ? 1 : -1, best = null, bd = Infinity;
      mesmos.forEach(function (el) {
        var r = el.getBoundingClientRect();
        if (vOverlap(a, r) < Math.min(a.height, r.height) * 0.4) return;            // outra fileira
        var d = sgn * (midX(r) - midX(a)); if (d <= 4) return;
        if (d < bd) { bd = d; best = el; }
      });
      if (best) focusEl(best);
      return;                                                                       // fim da fileira: fica onde esta
    }
    var down = dir === 'down', cx = Nav.colX != null ? Nav.colX : midX(a), ca = midY(a);
    var cand = mesmos.filter(function (el) {
      var r = el.getBoundingClientRect(), c = midY(r);
      return down ? (c > ca + 4 && vOverlap(a, r) < Math.min(a.height, r.height) * 0.4) : (c < ca - 4 && vOverlap(a, r) < Math.min(a.height, r.height) * 0.4);
    });
    if (cand.length) {
      var rs = cand.map(function (el) { return el.getBoundingClientRect(); });
      var ed = ponta(rs, down), edge = ed.v, eh = ed.h;
      var best2 = null, bd2 = Infinity;
      cand.forEach(function (el, k) {
        var r = rs[k], tol = Math.min(r.height, eh) * 0.5;   // tolerancia pelo MENOR (campo baixo ao lado de capa alta nao viram a mesma fileira)
        if (down ? r.top > edge + tol : r.bottom < edge - tol) return;   // so a fileira mais perto
        var d = Math.abs(midX(r) - cx);
        if (d < bd2) { bd2 = d; best2 = el; }
      });
      Nav.colX = cx; focusEl(best2); return;
    }
    if (!inApp) return;
    // acabou a zona: passa para a vizinha naquela direcao (ordem pela posicao na tela)
    var zs = ['abas', 'pagina', 'musica'].filter(function (q) { return zoneY(q) !== null && items.some(function (el) { return zoneOf(el) === q; }); })
      .sort(function (p, q) { return zoneY(p) - zoneY(q); });
    var nz = zs[zs.indexOf(z) + (down ? 1 : -1)];
    if (!nz) return;
    Nav.colX = null;
    focusEl(entrada(nz, items, down, a));
  }
  /* lembra o ultimo item de cada zona (voltar das abas para a pagina cai onde estava) */
  document.addEventListener('focusin', function (e) {
    var el = e.target; if (!el || !el.closest || !el.closest('#app, #mplayer')) return;
    Nav.last[zoneOf(el)] = el;
  });
  function navBack() {
    var md = document.querySelector('.modal');
    if (md) { var c = md.querySelector('[data-navback], [data-upclose], #ask-c'); if (c) c.click(); else md.remove(); return; }   // [data-navback]: menu de filtros (volta um nivel)
    var P = window.PicoPlayer;
    if (P.on) { if (hmOpen()) { if (HM.page !== 'main') openPage('main'); else closeMenu(); } return; }   // B: volta um nivel; no principal fecha
    if (S.sheetId) { PC.voltarDaFicha(Nav.last.pagina); return; }   // tv.js: o foco volta para o mesmo jogo
    // nada aberto: B leva o foco para as abas (de qualquer ponto da pagina, sem subir item por item)
    var ab = $('#tabs [aria-current=page]'); if (ab && document.activeElement !== ab) focusEl(ab);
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
    if (window.__navEspera) {   // voltou do jogo nativo: os botoes que abriram o menu so valem depois de soltos
      if (Object.keys(b).some(function (k) { return b[k]; })) { Nav.prev = b; Nav.raf = requestAnimationFrame(navLoop); return; }
      window.__navEspera = false;
    }
    if (window.__padWizard) { Nav.prev = b; Nav.raf = requestAnimationFrame(navLoop); return; }   // configurando botoes: o controle nao navega
    var now = performance.now(), P = window.PicoPlayer, inGame = P.on && !navScope();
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
    var H = document.documentElement;
    if (!(H.classList.contains('app-android') || H.classList.contains('tv')) || window.__padWizard) return;   // app Android ou layout da TV
    var P = window.PicoPlayer;
    if (P.on && !navScope()) return;
    var t = e.target, texto = t && t.matches && t.matches('input:not([type]), input[type=text], input[type=search], input[type=url], input[type=password], textarea');
    var d = REMOTO[e.key];
    if (d) {
      if (texto && (d === 'left' || d === 'right')) {   // dentro do campo de texto: anda o cursor; na ponta do texto, sai do campo
        var ini = t.selectionStart, fim = t.selectionEnd, n = (t.value || '').length;
        if (ini !== fim || (d === 'left' ? ini > 0 : fim < n)) return;
      }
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
