/* PicoCluster - jogador: HTML do jogo, botoes na tela e o menu Home */
/* Parte da interface (antes tudo num app.js so). Segue PICOCLUSTER_CHECKLIST.md e APPLE.md.
   Topo: o que usa dos arquivos carregados antes. PC.nome: algo de um arquivo carregado depois (resolvido na hora). */
(function (PC) {
  'use strict';
  var $ = PC.$, $$ = PC.$$, CORE_LIST = PC.CORE_LIST, CORE_NAME = PC.CORE_NAME, PICO_GLYPH = PC.PICO_GLYPH, esc = PC.esc, rangeFill = PC.rangeFill,
      toast = PC.toast;

  /* ---------- player: HTML e menus ---------- */
  function playerHtml() {
    return '<div class="stagewrap"><div class="stage"><div class="mouse-layer" aria-label="Toque como mouse"></div><input class="kb-input" type="text" autocomplete="off" autocapitalize="none" autocorrect="off" spellcheck="false" aria-label="Teclado do jogo">' +
      '<button class="kb-close" data-pl="kbclose">Fechar teclado</button><canvas class="fx" aria-hidden="true"></canvas><iframe title="Jogo" allow="autoplay; gamepad; fullscreen"></iframe><div class="loading"></div></div></div>' +
      '<div class="hud l"><button class="hbtn" data-pl="home" aria-label="Menu Home">⌂</button></div>' +
      '<div class="pad"><div class="ctl dpad" aria-label="Direcional"><div class="dp-core"><svg viewBox="0 0 100 100"><path class="dp-shape" stroke-linejoin="round" d="M35 4h30a3 3 0 0 1 3 3v28h28a3 3 0 0 1 3 3v24a3 3 0 0 1-3 3H68v28a3 3 0 0 1-3 3H35a3 3 0 0 1-3-3V65H4a3 3 0 0 1-3-3V38a3 3 0 0 1 3-3h28V7a3 3 0 0 1 3-3z"/></svg>' +
      '<span class="dp-arrow u">▲</span><span class="dp-arrow d">▼</span><span class="dp-arrow l">◀</span><span class="dp-arrow r">▶</span></div></div>' +
      '<div class="ctl stick" aria-label="Analógico"><div class="st-base"><i class="tk u"></i><i class="tk d"></i><i class="tk l"></i><i class="tk r"></i></div><div class="st-knob"></div></div>' +
      '<div class="ctl abs"><div class="btnab B" role="button" aria-label="Botão O">' + PICO_GLYPH.o + '</div><div class="btnab A" role="button" aria-label="Botão X">' + PICO_GLYPH.x + '</div>' +
      '<div class="btnst" role="button" aria-label="Start (menu do PICO-8; alguns jogos usam para começar)"><span class="st-pill"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M8 5.5v13l11-6.5z"/></svg></span><span class="st-cap">START</span></div>' +
      '<div class="btnab Bt" role="button" aria-label="Botão O turbo">' + PICO_GLYPH.o + '<sup>t</sup></div><div class="btnab At" role="button" aria-label="Botão X turbo">' + PICO_GLYPH.x + '<sup>t</sup></div></div></div>' +
      '<div class="hm-scrim" data-pl="resume" aria-hidden="true"></div>' +
      '<div class="homemenu glass glass-thick" role="dialog" aria-modal="true" aria-label="Menu Home" data-mode="bottom"><div class="hm-grab" aria-hidden="true"></div>' +
      '<section class="hm-main"><div class="hm-a"><div class="hm-head"><div class="hm-cover" aria-hidden="true"></div><div class="hm-ti"><b id="hm-title"></b><span id="hm-sub"></span></div>' +
      '<button class="hm-x" data-pl="resume" aria-label="Fechar menu">' + ic('x') + '</button></div>' +
      '<button class="hm-go" data-pl="resume">' + ic('play') + 'Continuar</button>' +
      '<div class="hm-acts"><button data-pl="restart"><span class="hm-ic">' + ic('restart') + '</span>Reiniciar</button><button data-pl="sound" id="hm-sound"></button>' +
      '<button data-pl="full"><span class="hm-ic">' + ic('full') + '</span>Tela cheia</button><button data-pl="exit" class="hm-exit"><span class="hm-ic">' + ic('exit') + '</span>Sair</button></div></div>' +
      '<div class="hm-b"><div id="hm-states" hidden></div><div class="hm-tiles" id="hm-tiles"></div></div></section>' +
      '<section class="hm-subp" hidden><div class="hm-subh"><button class="hm-back" data-pl="back">' + ic('back') + 'Voltar</button><b id="hm-subt"></b><span></span></div><div class="hm-body" id="hm-body"></div></section></div>';
  }
  /* ---------- menu Home (prototipo aprovado em 20/12/2026) ----------
     Tela principal sem rolar: Continuar, 4 acoes, save states (so emulador que tem) e atalhos. O resto fica um nivel abaixo, com Voltar.
     Com o menu aberto o jogo PAUSA e fica inteiro a vista: em pe ele encolhe para cima e o menu sobe por baixo, sobre os controles;
     deitado ele vai para a esquerda e o menu fica em 2 colunas a direita. Em "Controles na tela" o painel sai de cima dos botoes. */
  var IC = {
    x: '<path d="M6 6l12 12M18 6L6 18"/>', play: '<path class="fill" d="M7 5v14l12-7z"/>', back: '<path d="M15 5l-7 7 7 7"/>', chev: '<path d="M9 6l6 6-6 6"/>',
    restart: '<path d="M3 12a9 9 0 1 0 3-6.7"/><path d="M3 4v5h5"/>', sound: '<path d="M4 9v6h4l5 4V5L8 9z"/><path d="M16 9a4 4 0 0 1 0 6"/><path d="M18.5 6.5a8 8 0 0 1 0 11"/>',
    mute: '<path d="M4 9v6h4l5 4V5L8 9z"/><path d="M17 9l5 6M22 9l-5 6"/>', full: '<path d="M4 9V4h5M20 9V4h-5M4 15v5h5M20 15v5h-5"/>',
    exit: '<path d="M15 4h4v16h-4"/><path d="M10 8l-4 4 4 4"/><path d="M6 12h10"/>', filter: '<circle cx="9" cy="10" r="5"/><circle cx="15" cy="10" r="5"/><circle cx="12" cy="15" r="5"/>',
    pad: '<path d="M6 8h12a4 4 0 0 1 4 4v1a4 4 0 0 1-7 2.6L14 15h-4l-1 .6A4 4 0 0 1 2 13v-1a4 4 0 0 1 4-4z"/><path d="M7 11v3M5.5 12.5h3"/>',
    sun: '<circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M2 12h2M20 12h2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/>',
    users: '<circle cx="9" cy="8" r="3.5"/><path d="M2.5 20a6.5 6.5 0 0 1 13 0"/><path d="M16 4.5a3.5 3.5 0 0 1 0 7"/><path d="M18 14a6 6 0 0 1 3.5 6"/>',
    mouse: '<rect x="6" y="3" width="12" height="18" rx="6"/><path d="M12 7v4"/>', kb: '<rect x="2" y="6" width="20" height="12" rx="2"/><path d="M6 10h.01M10 10h.01M14 10h.01M18 10h.01M7 14h10"/>',
    save: '<path d="M12 4v11"/><path d="M7 10l5 5 5-5"/><path d="M5 20h14"/>', load: '<path d="M12 15V4"/><path d="M7 9l5-5 5 5"/><path d="M5 20h14"/>', plus: '<path d="M12 6v12M6 12h12"/>'
  };
  function ic(n) { return '<svg viewBox="0 0 24 24" aria-hidden="true">' + IC[n] + '</svg>'; }
  var HM = { page: 'main', sel: '', slots: {}, base: null, baseKey: '', from: '' };
  var FILTERS = [['none', 'Nenhum'], ['crt', 'CRT'], ['lines', 'Só linhas'], ['ntsc', 'TV antiga'], ['smooth', 'Suave'], ['xbr', 'Suave HD'], ['lcd', 'LCD'], ['gb', 'Game Boy'], ['bloom', 'Brilho']];
  var SLOT_NAMES = { 1: 'Espaço 1', 2: 'Espaço 2', 3: 'Espaço 3', 4: 'Espaço 4', auto: 'Automático (ao sair)' }, SLOT_SHORT = { 1: '1', 2: '2', 3: '3', 4: '4', auto: 'Auto' };
  function hmEl() { return $('#player .homemenu'); }
  function hmOpen() { var m = hmEl(); return !!(m && m.classList.contains('on')); }
  function fillMenu() {
    var P = window.PicoPlayer, g = P.game || {};
    $('#hm-title').textContent = g.title || '';
    $('#hm-sub').textContent = (P.nat ? (P.oficial ? 'PICO-8 ' + P.oficial + ' nativo' : 'FAKE-08 nativo') : CORE_NAME[P.core || PC.coreDe(P.game)] || CORE_LIST[0][1]) + (P.pausedOk && !P.nat ? ' · pausado' : '');
    $('#player .hm-cover').style.backgroundImage = g.id ? 'url("/api/games/' + g.id + '/cover?v=' + (g.v || '') + '")' : '';
    soundBtn(); tilesMenu(); statesStrip();
  }
  function soundBtn() { var m = !!window.PicoPlayer.muted, b = $('#hm-sound'); b.setAttribute('aria-pressed', String(m)); b.innerHTML = '<span class="hm-ic">' + ic(m ? 'mute' : 'sound') + '</span>' + (m ? 'Mudo' : 'Som'); }
  function tile(act, icon, name, sub, pressed) {
    return '<button class="hm-tile" data-pl="' + act + '"' + (pressed === undefined ? '' : ' aria-pressed="' + pressed + '"') + '>' + ic(icon) + '<b>' + name + '</b><span>' + sub + '</span></button>';
  }
  function filterName(k) { var f = FILTERS.filter(function (x) { return x[0] === k; })[0]; return f ? f[1] : 'Nenhum'; }
  function tilesMenu() {
    var P = window.PicoPlayer, d = P.dev, g = P.game || {}, pads = window.PicoPads.list().length, mo = P.mouseOn(), mouse = (g.tags || []).indexOf('mouse') >= 0 || mo;
    var h = tile('pg-filter', 'filter', 'Filtro', filterName(d.filter)) + tile('pg-ctl', 'pad', 'Controles', 'na tela') + tile('awake', 'sun', 'Tela acesa', d.awake ? 'Ligada' : 'Desligada', !!d.awake);
    if (pads >= 2) h += tile('pg-players', 'users', 'Jogadores', pads + ' controles');
    if (mouse) h += tile('mouse', 'mouse', 'Mouse', mo ? 'Ligado' : 'Desligado', mo) + tile('kb', 'kb', 'Teclado', 'abrir');   // so em jogo que usa mouse/teclado
    keepFocus(function () { var el = $('#hm-tiles'); el.innerHTML = h; el.dataset.n = el.children.length; });
  }
  /* redesenhar sem perder o foco do controle (Modo TV) */
  function keepFocus(fn) {
    var a = document.activeElement, m = hmEl(), key = a && m && m.contains(a) ? (a.dataset.pl || '') + '|' + (a.dataset.slot || '') + '|' + (a.dataset.v || '') : '';
    fn();
    if (!key) return;
    var p = key.split('|'), sel = (p[0] ? '[data-pl="' + p[0] + '"]' : '') + (p[1] ? '[data-slot="' + p[1] + '"]' : '') + (p[2] ? '[data-v="' + p[2] + '"]' : '');
    var el = sel && m.querySelector(sel); if (el) el.focus({ preventScroll: true });
  }
  function slotDate(it) { return it ? new Date(it.at * 1000).toLocaleString('pt-BR', { dateStyle: 'short', timeStyle: 'short' }) : 'vazio'; }
  function slotThumb(k, it) { return '<span class="hm-th">' + (it && it.thumb ? '<img alt="" src="' + it.thumb + '">' : ic(k === 'auto' ? 'restart' : 'plus')) + '</span>'; }
  function quickSlot() {   // Salvar rapido: o primeiro espaco vazio; se todos tem, o mais antigo
    var sl = HM.slots, best = '1';
    for (var i = 1; i <= 4; i++) { if (!sl[i]) return String(i); if (sl[i].at < sl[best].at) best = String(i); }
    return best;
  }
  function lastSlot() { var sl = HM.slots, best = ''; Object.keys(sl).forEach(function (k) { if (sl[k] && (!best || sl[k].at > sl[best].at)) best = k; }); return best; }
  function drawStrip() {
    var box = $('#hm-states'); if (!box || box.hidden) return;
    var sl = HM.slots, k = HM.sel, it = k && sl[k], last = lastSlot();
    var act = k ? (k !== 'auto' ? '<button class="hm-pill acc" data-pl="ssave" data-slot="' + k + '">Salvar no ' + SLOT_SHORT[k] + '</button>' : '') +
        '<button class="hm-pill" data-pl="sload" data-slot="' + k + '"' + (it ? '' : ' disabled') + '>Carregar o ' + SLOT_SHORT[k] + '</button><button class="hm-pill sq" data-pl="sclear" aria-label="Cancelar">' + ic('x') + '</button>'
      : '<button class="hm-pill" data-pl="squick">' + ic('save') + 'Salvar rápido</button><button class="hm-pill" data-pl="slast"' + (last ? '' : ' disabled') + '>' + ic('load') + 'Carregar último</button>';
    keepFocus(function () {
      box.innerHTML = '<div class="hm-sh"><span>Save states</span><button class="hm-link" data-pl="pg-states">Todos' + ic('chev') + '</button></div><div class="hm-sact">' + act + '</div>' +
        '<div class="hm-slots">' + ['1', '2', '3', '4', 'auto'].map(function (s) {
          return '<button class="hm-slot" data-pl="ssel" data-slot="' + s + '" aria-pressed="' + (k === s) + '" aria-label="' + SLOT_NAMES[s] + ', ' + slotDate(sl[s]) + '">' + slotThumb(s, sl[s]) + SLOT_SHORT[s] + '</button>';
        }).join('') + '</div>';
    });
  }
  function statesStrip() {
    var P = window.PicoPlayer, box = $('#hm-states');
    box.hidden = !P.hasStates();
    if (box.hidden) { box.innerHTML = ''; return; }
    drawStrip();
    P.listStates().then(function (sl) { HM.slots = sl || {}; drawStrip(); if (HM.page === 'states') $('#hm-body').innerHTML = pageHtml('states'); layoutMenu(); })
      .catch(function (e) { toast(e.message); });
  }
  function stateDo(a, slot) {
    var P = window.PicoPlayer; if (!slot) return;
    var act = a === 'ssave' ? P.saveState(slot) : P.loadState(slot);
    return act.then(function () {
      HM.sel = '';
      if (a === 'sload') { closeMenu(); return P.toast('Carregado: ' + SLOT_NAMES[slot].toLowerCase() + '.'); }
      toast('Estado salvo no ' + SLOT_NAMES[slot].toLowerCase() + '.'); statesStrip();
    }).catch(function (x) { toast(x.message); });
  }
  function hmRow(label, ctl, forId) { return '<div class="hm-row">' + (forId ? '<label for="' + forId + '">' + label + '</label>' : '<span>' + label + '</span>') + ctl + '</div>'; }
  function hmSeg(key, id, opts, cur) { return '<div class="seg" data-dev="' + key + '" id="' + id + '">' + opts.map(function (o) { return '<button data-v="' + o[0] + '" aria-pressed="' + (String(cur) === String(o[0])) + '">' + o[1] + '</button>'; }).join('') + '</div>'; }
  function hmSwitch(label, chk, id, on) { return '<div class="hm-row"><label for="' + id + '">' + label + '</label><label class="switch"><input type="checkbox" data-chk="' + chk + '" id="' + id + '"' + (on ? ' checked' : '') + '></label></div>'; }
  function pageHtml(pg) {
    var P = window.PicoPlayer, d = P.dev;
    if (pg === 'filter') return '<p class="hm-note">O jogo já mostra o filtro escolhido.</p><div class="hm-fgrid" data-dev="filter" id="m-filter">' + FILTERS.map(function (f) {
      return '<button data-v="' + f[0] + '" aria-pressed="' + (d.filter === f[0]) + '"><span class="hm-fimg f-' + f[0] + '" aria-hidden="true"></span>' + f[1] + '</button>'; }).join('') + '</div>';
    if (pg === 'ctl') return '<div class="hm-rows">' +
      hmRow('Mostrar', hmSeg('ctl', 'm-ctl', [['auto', 'Auto'], ['on', 'Ligado'], ['off', 'Desligado']], d.ctl)) +
      hmRow('Estilo', hmSeg('style', 'm-style', [['transparente', 'Transparente'], ['translucido', 'Translúcido']], d.style)) +
      hmRow('Direcional', hmSeg('stick', 'm-stick', [['dpad', 'Cruz'], ['analog', 'Analógico']], d.stick)) +
      hmRow('Turbo', hmSeg('turbo', 'm-turbo', [['off', 'Não'], ['add', 'O, X + turbo'], ['only', 'Só turbo']], d.turbo)) +
      hmRow('Tamanho', '<input type="range" min="0.7" max="1.5" step="0.05" data-range="scale" id="m-scale" value="' + d.scale + '">', 'm-scale') +
      hmRow('Opacidade', '<input type="range" min="0.3" max="1" step="0.05" data-range="opacity" id="m-op" value="' + d.opacity + '">', 'm-op') +
      '<div class="hm-sw2">' + hmSwitch('Inverter O e X', 'swap', 'm-swap', d.swap) + hmSwitch('Vibração', 'haptic', 'm-hap', d.haptic) + '</div></div>';
    if (pg === 'states') return '<div class="hm-slist">' + ['1', '2', '3', '4', 'auto'].map(function (k) {
      var it = HM.slots[k];
      return '<div class="hm-srow">' + slotThumb(k, it) + '<div class="t"><b>' + SLOT_NAMES[k] + '</b><span>' + slotDate(it) + '</span></div>' +
        (k !== 'auto' ? '<button class="hm-sq" data-pl="ssave" data-slot="' + k + '" aria-label="Salvar no ' + SLOT_NAMES[k].toLowerCase() + '">' + ic('save') + '</button>' : '') +
        '<button class="hm-sq" data-pl="sload" data-slot="' + k + '" aria-label="Carregar ' + SLOT_NAMES[k].toLowerCase() + '"' + (it ? '' : ' disabled') + '>' + ic('load') + '</button></div>';
    }).join('') + '</div>';
    if (pg === 'players') { var pads = window.PicoPads.list(); return '<div class="hm-slist">' + pads.slice(0, 2).map(function (gp, i) {
      return '<div class="hm-srow"><span class="pl-tag">J' + (i + 1) + '</span><div class="t"><b>Jogador ' + (i + 1) + '</b><span>' + (i === 0 ? 'Toque na tela + ' : '') + esc(window.PicoPads.name(gp)) + '</span></div></div>'; }).join('') +
      (pads.length >= 2 ? '<button class="hm-pill" data-pl="swapplayers">Trocar jogadores</button>' : '') + '<p class="hm-note">O toque na tela é sempre do jogador 1.</p></div>'; }
    return '';
  }
  /* miniaturas dos filtros: uma foto da tela do jogo (parado) com o jeito de cada filtro; Game Boy com os 8 tons de verde de verdade */
  function filterThumbs() {
    var P = window.PicoPlayer, snap = P.snapshot(), g = P.game || {}, url, gb;
    if (snap) {
      url = snap.toDataURL();
      try {
        var t = window.PicoFilters.gbPalette(), c = document.createElement('canvas'); c.width = c.height = 128;
        var cx = c.getContext('2d'); cx.drawImage(snap, 0, 0); var im = cx.getImageData(0, 0, 128, 128), px = im.data;
        for (var i = 0; i < px.length; i += 4) {
          var r = px[i] / 255, gg = px[i + 1] / 255, b = px[i + 2] / 255, best = 0, be = 9;
          for (var j = 0; j < 32; j++) { var dr = r - t.pal[j * 3], dg = gg - t.pal[j * 3 + 1], db = b - t.pal[j * 3 + 2], e = dr * dr + dg * dg + db * db; if (e < be) { be = e; best = j; } }
          px[i] = t.out[best * 3] * 255; px[i + 1] = t.out[best * 3 + 1] * 255; px[i + 2] = t.out[best * 3 + 2] * 255; px[i + 3] = 255;
        }
        cx.putImageData(im, 0, 0); gb = c.toDataURL();
      } catch (e) { gb = url; }
    }
    $$('#m-filter .hm-fimg').forEach(function (el) {
      if (!snap) { el.classList.add('lab'); el.style.backgroundImage = g.id ? 'url("/api/games/' + g.id + '/cover?v=' + (g.v || '') + '")' : ''; return; }
      el.style.backgroundImage = 'url("' + (el.classList.contains('f-gb') ? gb : url) + '")';
    });
  }
  var PAGE_TITLES = { filter: 'Filtro', ctl: 'Controles na tela', states: 'Save states', players: 'Jogadores' };
  function openPage(pg) {
    var m = hmEl(), main = $('.hm-main', m), sub = $('.hm-subp', m), back = pg === 'main', from = HM.page;
    HM.page = pg; HM.sel = '';
    main.hidden = !back; sub.hidden = back;
    $('#player').classList.toggle('menu-ctl', pg === 'ctl');
    var shown = back ? main : sub;
    shown.classList.remove('hm-in-r', 'hm-in-l'); void shown.offsetWidth; shown.classList.add(back ? 'hm-in-l' : 'hm-in-r');   // empurra como no iOS
    if (back) { tilesMenu(); statesStrip(); }
    else { $('#hm-subt').textContent = PAGE_TITLES[pg]; $('#hm-body').innerHTML = pageHtml(pg); $$('#hm-body input[type=range]').forEach(rangeFill); if (pg === 'filter') filterThumbs(); }
    m.scrollTop = 0;
    setMode(); layoutMenu();
    if (document.documentElement.classList.contains('padnav')) {   // Modo TV: o foco vai para o lugar certo
      var f = back ? m.querySelector('[data-pl="pg-' + from + '"]') || m.querySelector('.hm-go') : m.querySelector('#hm-body [aria-pressed=true], #hm-body button:not([disabled]), #hm-body input') || m.querySelector('.hm-back');
      if (f) PC.focusEl(f);
    }
  }
  /* onde o menu fica: em pe = folha de baixo; deitado = lado direito. SEMPRE no mesmo lugar, em todas as telas do menu
     (pedido do Igor: Controles abria no meio e confundia). Em Controles, sao os botoes que vem para a area livre (previa ao vivo). */
  function setMode() {
    var m = hmEl(), mode = innerWidth > innerHeight ? 'side' : 'bottom';
    if (m.dataset.mode !== mode) m.dataset.mode = mode;
    m.dataset.page = HM.page;
  }
  var CTL_W = function (W) { return Math.min(380, W * 0.46); };   /* largura do painel deitado em Controles (igual ao CSS) */
  function padPreview(on) {   // leva os controles da tela para a area que o menu deixa livre (ou devolve)
    var pl = $('#player'), pad = $('#player .pad'), m = hmEl(); if (!pad) return;
    var dp = $$('#player .dpad, #player .stick'), ab = $('#player .abs');
    if (!on) { pad.style.transform = ''; dp.forEach(function (e) { e.style.transform = ''; }); if (ab) ab.style.transform = ''; return; }
    var W = innerWidth, H = innerHeight, sc = parseFloat(getComputedStyle(pl).getPropertyValue('--scale')) || 1;
    if (m.dataset.mode === 'bottom') {   // em pe: a faixa dos controles sobe para cima da folha
      var top = H - m.offsetHeight, room = top - safeTop() - 8, k = Math.min(1, room / pad.offsetHeight);
      pad.style.transformOrigin = '50% 100%'; pad.style.transform = 'translateY(' + (top - 6 - H) + 'px) scale(' + k.toFixed(3) + ')';
      return;
    }
    var pw = CTL_W(W), free = W - pw - 36, need = 36 + (150 + 170) * sc + 16, k2 = Math.min(1, free / need);   // deitado: A/B vem para perto do painel
    dp.forEach(function (e) { e.style.transformOrigin = '0 100%'; e.style.transform = 'scale(' + k2.toFixed(3) + ')'; });
    if (ab) { ab.style.transformOrigin = '100% 100%'; ab.style.transform = 'translateX(' + (-(pw + 6)) + 'px) scale(' + k2.toFixed(3) + ')'; }
  }
  function safeTop() { var p = $('#hm-probe'); if (!p) { p = document.createElement('div'); p.id = 'hm-probe'; p.setAttribute('aria-hidden', 'true'); document.body.appendChild(p); } return p.offsetHeight; }
  function stageBase() {   // onde o jogo fica sem o menu (medido sem o efeito do menu; guardado ate mudar o tamanho da tela)
    var w = $('#player .stagewrap'), key = innerWidth + 'x' + innerHeight + (document.documentElement.classList.contains('nopad') ? 'n' : '');
    if (HM.base && HM.baseKey === key) return HM.base;
    var t = w.style.transform, tr = w.style.transition;
    w.style.transition = 'none'; w.style.transform = 'none';
    var r = $('#player .stage').getBoundingClientRect();
    w.style.transform = t; void w.offsetWidth; w.style.transition = tr;
    HM.base = { left: r.left, top: r.top, size: r.width }; HM.baseKey = key;
    return HM.base;
  }
  function stageTo(T) {
    var w = $('#player .stagewrap'); if (!w) return;
    if (!T) { w.style.transform = ''; return; }
    var B = stageBase(), k = Math.min(1, T.size / B.size);
    w.style.transform = 'translate(' + (T.left - k * B.left).toFixed(1) + 'px,' + (T.top - k * B.top).toFixed(1) + 'px) scale(' + k.toFixed(4) + ')';
  }
  function layoutMenu() {
    var m = hmEl(); if (!m || !m.classList.contains('on')) return;
    var W = innerWidth, H = innerHeight, mode = m.dataset.mode, B = stageBase();
    padPreview(HM.page === 'ctl');
    if (mode === 'side') {
      var free = W - (HM.page === 'ctl' ? Math.min(580, W * 0.64) : m.offsetWidth) - 24, s = Math.min(B.size, H - 24, free - 24);   // o jogo fica onde estava
      return stageTo({ size: s, left: 12 + (free - s) / 2, top: (H - s) / 2 });
    }
    var st = safeTop(), top = Math.min(B.top, st + 8), room = H - m.offsetHeight - 10 - top, s2 = Math.max(96, Math.min(B.size, room));
    stageTo({ size: s2, left: (W - s2) / 2, top: Math.max(st, Math.min(B.top, top + (room - s2) / 2)) });
  }
  function openMenu() {
    var P = window.PicoPlayer, m = hmEl(), pl = $('#player');
    HM.page = 'main'; HM.sel = '';
    $('.hm-main', m).hidden = false; $('.hm-subp', m).hidden = true; $('.hm-main', m).classList.remove('hm-in-r', 'hm-in-l');
    pl.classList.remove('menu-ctl');
    P.blockPads(true); pl.classList.toggle('paused', !!P.setPaused(true));
    fillMenu();
    m.style.transition = 'none'; setMode(); void m.offsetWidth; m.style.transition = '';   // comeca do lado certo
    pl.classList.add('menu-on'); m.classList.add('on'); m.scrollTop = 0;
    layoutMenu();
  }
  function closeMenu() {
    var m = hmEl(), pl = $('#player'), P = window.PicoPlayer; if (!m) return;
    m.classList.remove('on'); m.style.transform = ''; pl.classList.remove('menu-on', 'menu-ctl', 'paused'); HM.page = 'main';
    stageTo(null); padPreview(false);
    P.blockPads(false); P.setPaused(false);
    if (document.activeElement && m.contains(document.activeElement)) document.activeElement.blur();
  }
  addEventListener('resize', function () { if (!hmOpen()) return; var m = hmEl(); m.style.transition = 'none'; setMode(); void m.offsetWidth; m.style.transition = ''; layoutMenu(); });
  /* arrastar a folha para baixo fecha (acompanha o dedo; a velocidade conta, como no iOS) */
  (function () {
    var D = null;
    document.addEventListener('pointerdown', function (e) {
      var m = hmEl(); if (!m || !m.classList.contains('on') || m.dataset.mode !== 'bottom') return;
      var h = e.target.closest('.hm-grab, .hm-head, .hm-subh'); if (!h || e.target.closest('button') || !m.contains(h)) return;
      D = { y0: e.clientY, h: m.offsetHeight, pts: [[e.timeStamp, e.clientY]], id: e.pointerId, moved: false };
      try { h.setPointerCapture(e.pointerId); } catch (x) { /* ok */ }
    });
    document.addEventListener('pointermove', function (e) {
      if (!D || e.pointerId !== D.id) return;
      var m = hmEl(), dy = e.clientY - D.y0;
      if (!D.moved && Math.abs(dy) < 8) return;
      D.moved = true; D.pts.push([e.timeStamp, e.clientY]); if (D.pts.length > 6) D.pts.shift();
      var y = dy > 0 ? dy : -(-dy * 40) / (40 - dy * 0.55);   // passou do topo: resiste (elastico)
      m.style.transition = 'none'; m.style.transform = 'translate(-50%,' + y.toFixed(1) + 'px)';
    });
    function end(e) {
      if (!D || e.pointerId !== D.id) return;
      var m = hmEl(), d = D; D = null;
      if (!d.moved) return;
      var a = d.pts[0], b = d.pts[d.pts.length - 1], v = b[0] > a[0] ? (b[1] - a[1]) / (b[0] - a[0]) * 1000 : 0;
      var dy = e.clientY - d.y0, proj = dy + (v / 1000) * 0.998 / (1 - 0.998);   // para onde o gesto ia (APPLE.md)
      m.style.transition = '';
      if (proj > d.h * 0.4) closeMenu(); else m.style.transform = '';
    }
    document.addEventListener('pointerup', end); document.addEventListener('pointercancel', end);
  })();
  function playerAct(a, t) {
    var P = window.PicoPlayer;
    if (a === 'home') return hmOpen() ? closeMenu() : openMenu();   // Home abre e fecha
    if (a === 'resume') return closeMenu();
    if (a === 'restart') { closeMenu(); return P.restart(); }
    if (a === 'sound') { P.toggleSound(); return keepFocus(soundBtn); }
    if (a === 'full') return P.fullscreen();
    if (a === 'awake') { P.dev.awake = !P.dev.awake; P.applyDev(); tilesMenu(); return toast(P.dev.awake ? 'A tela fica sempre acesa no jogo.' : 'A tela pode apagar sozinha.'); }
    if (a === 'mouse') { P.setMouse(!P.mouseOn()); return tilesMenu(); }
    if (a === 'kb') { closeMenu(); return P.openKeyboard(); }
    if (a === 'kbclose') return P.closeKeyboard();
    if (a.indexOf('pg-') === 0) return openPage(a.slice(3));
    if (a === 'back') return openPage('main');
    if (a === 'ssel') { var k = t.dataset.slot; HM.sel = HM.sel === k ? '' : k; return drawStrip(); }
    if (a === 'sclear') { HM.sel = ''; return drawStrip(); }
    if (a === 'squick') return stateDo('ssave', quickSlot());
    if (a === 'slast') return stateDo('sload', lastSlot());
    if (a === 'ssave' || a === 'sload') return stateDo(a, t.dataset.slot);
    if (a === 'swapplayers') { P.swapPlayers(); if (HM.page === 'players') $('#hm-body').innerHTML = pageHtml('players'); return toast('Jogadores trocados.'); }
    if (a === 'exit') { P.saindo = !!P.nat; closeMenu(); var id = P.game && P.game.id; return P.stop(false).then(function () { if (id) { history.replaceState(null, '', '#/jogo/' + id); } }); }
  }

  /* usado pelos outros arquivos */
  PC.HM = HM; PC.closeMenu = closeMenu; PC.hmOpen = hmOpen; PC.openPage = openPage; PC.pageHtml = pageHtml; PC.playerAct = playerAct;
  PC.playerHtml = playerHtml; PC.openMenu = openMenu; PC.tilesMenu = tilesMenu;
})(window.PC = window.PC || {});
