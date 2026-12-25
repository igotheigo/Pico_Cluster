/* PicoCluster - layout da TV (estilo Apple TV): abas grandes que saem de cena ao descer, foco inicial e volta da ficha */
/* Parte da interface. Segue PICOCLUSTER_CHECKLIST.md e APPLE.md. O visual fica em css/tv.css; quem decide se liga e o
   nucleo.js (PC.tvOn: sozinho no app da TV ou pela opcao em Ajustes > Tela). */
(function (PC) {
  'use strict';
  var H = document.documentElement, $ = PC.$;
  function tv() { return H.classList.contains('tv'); }

  /* abas: somem quando o foco desce para a pagina (a tela fica toda para os jogos) e voltam ao subir ate o topo ou ao
     focar uma aba. Na pagina o foco anda por cima/baixo; as abas so recebem o foco saindo do topo da pagina (modo-tv.js). */
  function abas() {
    if (!tv()) { H.classList.remove('tv-abas-fora'); return; }
    var el = document.activeElement, nada = !el || el === document.body, naAba = !nada && !!(el.closest && el.closest('.nav, #mplayer'));
    // como no Apple TV: o foco entrou na pagina, as abas saem; sem foco (mouse), saem so depois de rolar um pouco
    H.classList.toggle('tv-abas-fora', !!$('.nav') && !naAba && (nada ? scrollY > 40 : true));
  }
  addEventListener('scroll', abas, { passive: true });
  document.addEventListener('focusin', abas);

  /* toda tela nova da TV comeca com o foco na aba atual (como no Apple TV): para baixo entra nos jogos */
  PC.tvAfterRender = function () {
    H.classList.remove('tv-abas-fora');
    if (!tv()) return;
    if (PC.S.sheetId) return;
    scrollTo(0, 0);   // aba nova comeca do alto
    if (H.dataset.theme === '1996') { if (document.activeElement && document.activeElement !== document.body) document.activeElement.blur(); return; }   // 1996: barra embaixo; a 1a seta entra na pagina
    var t = $('#tabs .tab[aria-current=page]'); if (t) t.focus({ preventScroll: true });
  };

  /* fechar a ficha do jogo: a tela de tras e redesenhada; o foco volta para o MESMO jogo (mesmo 300 jogos abaixo),
     esperando a tela ficar pronta (o Lobby busca os dados de novo) */
  PC.voltarDaFicha = function (ultimo) {
    var gid = S().sheetId, t0 = performance.now();
    PC.dismissSheet();
    (function tenta() {
      var el = (gid && document.querySelector('#page [data-game="' + gid + '"]')) || (ultimo && ultimo.isConnected && ultimo);
      if (el) return PC.focusEl(el);
      if (performance.now() - t0 < 2000) return setTimeout(tenta, 50);
      var c = document.querySelector('#page .card'); if (c) PC.focusEl(c);
    })();
  };
  function S() { return PC.S; }
})(window.PC = window.PC || {});
