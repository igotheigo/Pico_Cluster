/* PicoCluster - menu de filtros da biblioteca (Jogos e Favoritos) */
/* Parte da interface. Segue PICOCLUSTER_CHECKLIST.md e APPLE.md.
   Pedido do Igor (20/12/2026): a fileira de filtros estava grande demais; refazer simples "como o menu Home".
   Tela principal curta (Todos, Melhores, Neste aparelho) e os grupos (Tipo de jogo, Funcionamento, Colecoes) um nivel abaixo,
   com Voltar e a mesma animacao de empurrar do menu Home. No celular e uma folha que sobe por baixo (arrastar para baixo fecha);
   no PC/tablet deitado e um balao que nasce do botao Filtros (APPLE.md 7: sai de onde foi tocado e volta para la).
   Topo: o que usa dos arquivos carregados antes. PC.nome: algo de um arquivo carregado depois (resolvido na hora). */
(function (PC) {
  'use strict';
  var $ = PC.$, $$ = PC.$$, COMPAT = PC.COMPAT, S = PC.S, TAGS = PC.TAGS, esc = PC.esc;

  var IC = {
    x: '<path d="M7 7l10 10M17 7L7 17"/>', back: '<path d="M15 5l-7 7 7 7"/>', chev: '<path d="M9 6l6 6-6 6"/>',
    check: '<path d="M5 12.5l4.5 4.5L19 7.5"/>', plus: '<path d="M12 6v12M6 12h12"/>'
  };
  function ic(n, cls) { return '<svg class="' + (cls || '') + '" viewBox="0 0 24 24" aria-hidden="true">' + IC[n] + '</svg>'; }
  var GRUPOS = { tipo: 'Tipo de jogo', func: 'Funcionamento', col: 'Coleções' };
  var FM = null;   // { o: opcoes, el, page, closing }

  function num(n) { return Number(n).toLocaleString('pt-BR'); }
  function contar(base) {
    var c = { tags: {}, cmp: {}, top: 0, off: 0, rated: false, total: base.length };
    base.forEach(function (g) {
      g.tags.forEach(function (t) { c.tags[t] = (c.tags[t] || 0) + 1; });
      var l = PC.bestCompat(g).level; c.cmp[l] = (c.cmp[l] || 0) + 1; if (l !== 'nao_testado') c.rated = true;
      if (g.top) c.top++;
      if (window.PicoOffline.isOn(g.id)) c.off++;
    });
    return c;
  }
  function grupoDe(f) { return f.indexOf('tag:') === 0 ? 'tipo' : f.indexOf('cmp:') === 0 ? 'func' : f.indexOf('col:') === 0 ? 'col' : ''; }
  function nomeDe(f) {
    if (f.indexOf('tag:') === 0) return TAGS[f.slice(4)] || f.slice(4);
    if (f.indexOf('cmp:') === 0) return (COMPAT[f.slice(4)] || ['', f.slice(4)]).join(' ');
    if (f.indexOf('col:') === 0) { var c = S.colls.filter(function (x) { return 'col:' + x.id === f; })[0]; return c ? c.name : ''; }
    return '';
  }
  function row(f, label, n, title) {
    var on = FM.o.cur === f;
    return '<button class="fm-row" data-filt="' + esc(f) + '" aria-pressed="' + on + '"' + (title ? ' title="' + esc(title) + '"' : '') + '><span class="fm-l">' + label + '</span>' +
      '<span class="fm-n">' + num(n) + '</span>' + ic('check', 'fm-ck') + '</button>';
  }
  function grp(pg) {
    var sel = grupoDe(FM.o.cur) === pg ? nomeDe(FM.o.cur) : '';
    return '<button class="fm-row fm-grp" data-fpg="' + pg + '"><span class="fm-l">' + GRUPOS[pg] + (sel ? '<small>' + esc(sel) + '</small>' : '') + '</span>' + ic('chev', 'fm-chev') + '</button>';
  }
  function pageHtml(pg) {
    var c = contar(FM.o.base), h;
    if (pg === 'main') {
      var size = (S.prefs && S.prefs.library_size) || 'M';
      h = '<div class="fm-head"><b id="fm-t">Filtros</b><button class="fm-x" data-fclose="1" data-navback="1" aria-label="Fechar filtros">' + ic('x') + '</button></div>' +
        '<div class="fm-list">' + row('', 'Todos os jogos', c.total) +
        (c.top ? row('top', '🏆 Melhores da Lexaloffle', c.top, 'Seus jogos que estão entre os 50 melhores da Lexaloffle') : '') +
        (c.off ? row('off', 'Neste aparelho', c.off, 'Jogos que abrem sem internet neste aparelho') : '') + '</div>' +
        '<div class="fm-list">' + (Object.keys(TAGS).some(function (t) { return c.tags[t]; }) ? grp('tipo') : '') + (c.rated ? grp('func') : '') + grp('col') + '</div>' +
        '<div class="fm-size"><span id="fm-sz">Tamanho dos cartões</span><div class="seg" role="group" aria-labelledby="fm-sz">' +
        ['P', 'M', 'G'].map(function (k) { return '<button data-size="' + k + '" aria-pressed="' + (k === size) + '" aria-label="Tamanho ' + k + '">' + k + '</button>'; }).join('') + '</div></div>';
      return h;
    }
    h = '<div class="fm-head"><button class="fm-back" data-fback="1" data-navback="1">' + ic('back') + 'Filtros</button><b id="fm-t">' + GRUPOS[pg] + '</b><span class="fm-sp"></span></div><div class="fm-list">';
    if (pg === 'tipo') h += Object.keys(TAGS).filter(function (t) { return c.tags[t]; }).map(function (t) { return row('tag:' + t, TAGS[t], c.tags[t]); }).join('');
    if (pg === 'func') h += Object.keys(COMPAT).filter(function (l) { return c.cmp[l]; }).map(function (l) {
      return row('cmp:' + l, COMPAT[l][0] + ' ' + COMPAT[l][1], c.cmp[l], COMPAT[l][1] + ' (o melhor resultado entre os emuladores)');
    }).join('');
    if (pg === 'col') {
      var ids = {}; FM.o.base.forEach(function (g) { ids[g.id] = 1; });
      h += S.colls.map(function (cl) { return row('col:' + cl.id, esc(cl.name), cl.games.filter(function (id) { return ids[id]; }).length); }).join('') +
        '<button class="fm-row fm-add" data-fnew="1"><span class="fm-l">Nova coleção</span>' + ic('plus', 'fm-chev') + '</button>';
    }
    return h + '</div>' + (pg === 'col' && !S.colls.length ? '<p class="small muted fm-tip">Crie uma coleção e marque os jogos nela pela ficha de cada jogo.</p>' : '');
  }
  function render(pg, dir) {
    var from = FM.page, body = $('.fm-body', FM.el);
    FM.page = pg;
    body.innerHTML = pageHtml(pg);
    body.classList.remove('fm-in-r', 'fm-in-l'); void body.offsetWidth;
    if (dir) body.classList.add(dir === 'r' ? 'fm-in-r' : 'fm-in-l');   // empurra como no iOS (igual ao menu Home)
    FM.el.querySelector('.fm-panel').setAttribute('aria-labelledby', 'fm-t');
    place();
    var f = pg === 'main' && from !== 'main' ? body.querySelector('[data-fpg="' + from + '"]') : null;
    focusIn(f || body.querySelector('.fm-row[aria-pressed=true]') || body.querySelector('.fm-row'));
  }
  function focusIn(el) { if (el) el.focus({ preventScroll: true }); }
  /* onde fica (igual ao menu Home): celular em pe = folha de baixo; celular deitado (tela baixa) = painel na direita;
     tela grande = balao preso embaixo do botao Filtros */
  function place() {
    if (!FM) return;
    var p = FM.el.querySelector('.fm-panel'), W = innerWidth, H = innerHeight, mode = document.documentElement.classList.contains('tv') ? 'side' : W < 700 ? 'bottom' : H < 560 ? 'side' : 'pop';   // TV: painel do lado
    FM.el.dataset.mode = mode;
    if (mode !== 'pop') { p.style.left = p.style.top = p.style.maxHeight = p.style.transformOrigin = ''; return; }
    var a = FM.o.anchor && FM.o.anchor.isConnected ? FM.o.anchor.getBoundingClientRect() : { left: W - 360, right: W - 12, top: 60, bottom: 60, width: 0 };
    var w = Math.min(340, W - 24), left = Math.max(12, Math.min(a.right - w, W - w - 12)), top = Math.min(a.bottom + 8, H - 160);
    p.style.left = left + 'px'; p.style.top = top + 'px'; p.style.maxHeight = (H - top - 12) + 'px';
    p.style.transformOrigin = Math.round(a.left + a.width / 2 - left) + 'px -8px';
  }
  function open(o) {
    if (FM) close(true);
    var el = document.createElement('div');
    el.className = 'modal fm'; el.id = 'fm';
    el.innerHTML = '<div class="fm-panel glass glass-thick" role="dialog" aria-modal="true"><div class="fm-grab" aria-hidden="true"></div><div class="fm-body"></div></div>';
    document.body.appendChild(el);
    FM = { o: o, el: el, page: 'main' };
    if (o.anchor) o.anchor.setAttribute('aria-expanded', 'true');
    render('main');
    void el.offsetWidth; el.classList.add('on');   // entra do lugar certo (folha de baixo ou do botao)
    el.addEventListener('click', onClick);
    drag(el);
  }
  function close(now) {
    if (!FM) return;
    var el = FM.el, o = FM.o; FM = null;
    if (o.anchor) { o.anchor.setAttribute('aria-expanded', 'false'); if (!now && document.activeElement && el.contains(document.activeElement)) o.anchor.focus({ preventScroll: true }); }
    el.classList.remove('on'); el.style.pointerEvents = 'none';
    var p = el.querySelector('.fm-panel'); p.style.transform = '';
    if (now) return el.remove();
    var done = function () { el.remove(); };
    p.addEventListener('transitionend', done, { once: true }); setTimeout(done, 520);   // sem transicao (reduzir movimento): sai na hora
  }
  function back() { if (!FM) return; if (FM.page !== 'main') render('main', 'l'); else close(); }
  function onClick(e) {
    if (!FM) return;
    var t = e.target;
    if (t === FM.el) return close();                                   // tocou fora: fecha
    var b = t.closest('button'); if (!b) return;
    if (b.dataset.fclose) return close();
    if (b.dataset.fback) return render('main', 'l');
    if (b.dataset.fpg) return render(b.dataset.fpg, 'r');
    if (b.dataset.size) {                                              // tamanho: muda na hora, atras do menu, e o menu fica
      $$('.fm-size [data-size]', FM.el).forEach(function (x) { x.setAttribute('aria-pressed', String(x === b)); });
      return FM.o.size(b.dataset.size);
    }
    if (b.dataset.fnew) { var nc = FM.o.newColl; close(); return nc(); }
    if (b.hasAttribute('data-filt')) {
      var v = b.dataset.filt, pick = FM.o.pick;
      $$('.fm-row[data-filt]', FM.el).forEach(function (x) { x.setAttribute('aria-pressed', String(x === b)); });   // marca na hora (resposta no toque)
      close(); pick(v);
    }
  }
  /* folha de baixo: arrastar pela alca acompanha o dedo 1:1; solta rapido ou passou de 1/3 = fecha (APPLE.md 2, 5, 6) */
  function drag(el) {
    var grab = $('.fm-grab', el), p = $('.fm-panel', el), y0 = 0, dy = 0, hist = [], on = false;
    grab.onpointerdown = function (e) {
      if (el.dataset.mode !== 'bottom') return;
      on = true; y0 = e.clientY; dy = 0; hist = [[performance.now(), e.clientY]]; grab.setPointerCapture(e.pointerId); p.style.transition = 'none';
    };
    grab.onpointermove = function (e) {
      if (!on) return; dy = e.clientY - y0; hist.push([performance.now(), e.clientY]); if (hist.length > 6) hist.shift();
      var off = dy < 0 ? -(Math.abs(dy) * .55 * 80) / (80 + .55 * Math.abs(dy)) : dy;   // para cima: elastico
      p.style.transform = 'translate(-50%,' + off + 'px)';
    };
    grab.onpointerup = grab.onpointercancel = function () {
      if (!on) return; on = false; p.style.transition = '';
      var a = hist[0], z = hist[hist.length - 1], v = z && a && z[0] > a[0] ? (z[1] - a[1]) / (z[0] - a[0]) * 1000 : 0;
      var proj = dy + (v / 1000) * 0.99 / (1 - 0.99);
      if (proj > p.offsetHeight / 3) close(); else p.style.transform = '';
    };
  }
  addEventListener('resize', function () { if (FM) place(); });

  /* usado pelos outros arquivos */
  PC.openFilters = open; PC.closeFilters = close; PC.filtersBack = back; PC.filtersOpen = function () { return !!FM; };
})(window.PC = window.PC || {});
