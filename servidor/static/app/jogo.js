/* PicoCluster - pagina do jogo (folha arrastavel), botao Offline e abrir o jogo */
/* Parte da interface (antes tudo num app.js so). Segue PICOCLUSTER_CHECKLIST.md e APPLE.md.
   Topo: o que usa dos arquivos carregados antes. PC.nome: algo de um arquivo carregado depois (resolvido na hora). */
(function (PC) {
  'use strict';
  var $ = PC.$, COMPAT = PC.COMPAT, CORE_LIST = PC.CORE_LIST, CORE_NAME = PC.CORE_NAME, CORE_NOTE = PC.CORE_NOTE, S = PC.S, STATUS = PC.STATUS,
      TAGS = PC.TAGS, api = PC.api, card = PC.card, compatOf = PC.compatOf, esc = PC.esc, fmtDate = PC.fmtDate, fmtTime = PC.fmtTime,
      gameById = PC.gameById, go = PC.go, loadGames = PC.loadGames, onRoute = PC.onRoute, route = PC.route, scene = PC.scene, stars = PC.stars,
      toast = PC.toast;

  /* ---------- detalhe do jogo (sheet, arrastavel) ---------- */
  /* botao Favoritar: estrela vazia; favoritado = amarelo com estrela cheia (pedido do Igor: o coracao vazio/cheio nao deixava claro) */
  function favInner(on) {
    return '<svg class="fav-ic" viewBox="0 0 24 24" aria-hidden="true"><path d="M12 3.6l2.6 5.3 5.8.8-4.2 4.1 1 5.8L12 16.9l-5.2 2.7 1-5.8-4.2-4.1 5.8-.8z"/></svg>' +
      '<span class="fav-lb"><span class="fav-a">Favoritar</span><span class="fav-b">Favorito</span></span>';   // as 2 palavras ocupam o mesmo lugar: o botao nao muda de largura
  }
  /* Ficha na TV (tela cheia): capa grande a esquerda; Jogar e Favoritar, Status, Emulador (com a compatibilidade) e Colecoes.
     Sem Baixar, Offline, Renomear, Anotacoes e backups (pedido do Igor: so o que se usa com o controle). */
  function sheetTV(g) {
    var tags = g.tags.filter(function (t) { return TAGS[t]; }), nat = PC.natTV();
    return '<img class="cover tvs-cover" alt="" src="/api/games/' + g.id + '/cover?v=' + (g.v || '') + '"><div class="tvs-info"><div id="sh-name">' + nameHtml(g) + '</div>' +
      '<div class="muted small">Tempo jogado: <b>' + fmtTime(g.seconds) + '</b>' + (g.last_played ? ' · último: ' + fmtDate(g.last_played) : '') + '</div>' +
      '<div class="actions tvs-main"><button class="btn primary" data-play="' + g.id + '">Jogar</button><button class="btn fav" data-fav="' + g.id + '" aria-pressed="' + g.favorite + '">' + favInner(g.favorite) + '</button></div>' +
      '<div><div class="eyebrow tvs-lb">Status</div><div class="seg" data-statusseg>' + STATUS.map(function (x) { return '<button data-status="' + x[0] + '" aria-pressed="' + (g.status === x[0]) + '">' + x[1] + '</button>'; }).join('') + '</div></div>' +
      '<div><div class="eyebrow tvs-lb">Emulador' + (nat ? ' nesta TV' : '') + '</div><div class="seg' + (CORE_LIST.length > 3 ? ' seg-grade' : '') + (nat ? ' seg-nat' : '') + '" data-coreseg role="group" aria-label="Emulador">' +
        (nat ? CORE_LIST.slice().sort(function (a, b) { return (b[0] === 'fake08') - (a[0] === 'fake08'); }) : CORE_LIST).map(function (c) { return '<button data-core="' + c[0] + '" aria-pressed="' + (PC.coreDe(g) === c[0]) + '">' + (nat && (c[0] === 'fake08' || window.PicoPlayer.nativo.oficial(c[0])) ? c[1] + ' nativo' : c[1]) + '</button>'; }).join('') + '</div>' +
        '<div class="small" style="margin-top:.35rem">' + (nat && PC.coreDe(g) === 'fake08' ? 'Roda direto na TV, sem navegador: o mais leve. Tem save state no menu Home.' : nat && window.PicoPlayer.nativo.oficial(PC.coreDe(g)) ? 'O PICO-8 oficial, direto na TV, sem navegador (em teste). Na primeira vez a TV baixa ele da sua VM. Sem save state; o save do jogo vai para a sua conta.' : (CORE_NOTE[PC.coreDe(g)] || '') + (nat ? ' Roda pela página: na TV pode picotar.' : '')) + '</div></div>' +
      '<div id="sh-compat">' + compatHtml(g) + '</div>' +
      '<div><div class="eyebrow tvs-lb">Coleções</div><div class="chips static-wrap" id="sh-cols">' + sheetColls(g) + '</div></div>' +
      (g.top ? '<div class="top-line">🏆 <b>' + g.top + 'º</b> entre os Melhores da Lexaloffle</div>' : '') +
      (tags.length ? '<div><div class="eyebrow tvs-lb">Tags automáticas</div><div class="chips static">' + tags.map(function (t) { return '<span class="chip on">' + TAGS[t] + '</span>'; }).join('') + '</div></div>' : '') + '</div>';
  }
  function sheetHtml(g) {
    if (PC.tvOn()) return sheetTV(g);
    return '<div class="grab" aria-hidden="true"></div><div class="sheet-head"><img class="cover" alt="" src="/api/games/' + g.id + '/cover?v=' + (g.v || '') + '"><div class="stack"><div id="sh-name">' + nameHtml(g) + '</div>' +
      '<div class="muted small">Tempo jogado: <b>' + fmtTime(g.seconds) + '</b>' + (g.last_played ? ' · último: ' + fmtDate(g.last_played) : '') + '</div>' +
      '<div class="actions"><button class="btn primary" data-play="' + g.id + '">Jogar</button><button class="btn fav" data-fav="' + g.id + '" aria-pressed="' + g.favorite + '">' + favInner(g.favorite) + '</button><a class="btn" href="/api/games/' + g.id + '/download">Baixar</a>' + offBtn(g) + (S.user.is_admin ? '<button class="btn" data-rename="' + g.id + '">Renomear</button>' : '') + '</div></div></div>' +
      '<div class="stack" style="margin-top:1.2rem"><div><div class="eyebrow" style="margin-bottom:.4rem">Status</div><div class="seg" data-statusseg>' + STATUS.map(function (s) { return '<button data-status="' + s[0] + '" aria-pressed="' + (g.status === s[0]) + '">' + s[1] + '</button>'; }).join('') + '</div></div>' +
      '<div><div class="eyebrow" style="margin-bottom:.4rem">Emulador <span class="small">(da sua conta, só este jogo)</span></div><div class="seg' + (CORE_LIST.length > 3 ? ' seg-grade' : '') + '" data-coreseg role="group" aria-label="Emulador">' +
        CORE_LIST.map(function (c) { return '<button data-core="' + c[0] + '" aria-pressed="' + (PC.coreDe(g) === c[0]) + '">' + c[1] + '</button>'; }).join('') + '</div>' +
        '<div class="small" style="margin-top:.35rem">' + (CORE_NOTE[PC.coreDe(g)] || '') + '</div></div>' +
      '<div class="field"><label for="notes">Anotações pessoais</label><textarea id="notes" placeholder="Senhas, controles, onde parou…" maxlength="2000">' + esc(g.notes) + '</textarea></div>' +
      (g.top ? '<div class="top-line">🏆 <b>' + g.top + 'º</b> entre os Melhores da Lexaloffle</div>' : '') +
      (g.tags.filter(function (t) { return TAGS[t]; }).length ? '<div><div class="eyebrow" style="margin-bottom:.4rem">Tags automáticas</div><div class="chips static">' + g.tags.filter(function (t) { return TAGS[t]; }).map(function (t) { return '<span class="chip on">' + TAGS[t] + '</span>'; }).join('') + '</div></div>' : '') +
      '<div id="sh-compat">' + compatHtml(g) + '</div>' +
      '<div><div class="eyebrow" style="margin-bottom:.4rem">Coleções</div><div class="chips" id="sh-cols">' + sheetColls(g) + '</div></div>' +
      '<div class="actions"><button class="btn sm" data-backups="' + g.id + '">Backups do save</button></div><div id="bk"></div></div>';
  }
  /* modo offline (passo 3): guardar o jogo neste aparelho */
  var OFF_BUSY = {};
  function fmtSize(b) { return b >= 1048576 ? (b / 1048576).toFixed(1).replace('.', ',') + ' MB' : Math.max(1, Math.round(b / 1024)) + ' KB'; }
  /* botao junto de Jogar/Favoritar/Baixar (pedido do Igor): "Offline" guarda; "✓ Offline" ja esta guardado (toque de novo apaga) */
  var OFF_SVG = '<svg class="bi" viewBox="0 0 24 24" aria-hidden="true"><path d="M12 4v11m-4.5-4.5L12 15l4.5-4.5M5 19.5h14"/></svg>';
  function offBtn(g) {
    var O = window.PicoOffline, it = O.list()[g.id], busy = OFF_BUSY[g.id];
    var tip = !O.supported() ? 'Só funciona no endereço https do PicoCluster' : it ? 'Guardado neste aparelho em ' + fmtDate(Math.round(it.at / 1000)) + ' (' + fmtSize(it.size) + '). Abre sem internet em qualquer emulador. Toque para apagar a cópia.'
      : 'Guardar neste aparelho para jogar sem internet';
    return '<button class="btn off-btn" data-offline="' + g.id + '" aria-pressed="' + (!!it && !busy) + '" title="' + esc(tip) + '"' + (busy ? ' disabled' : '') + '>' +
      (busy ? (busy === 'baixando' ? 'Guardando…' : 'Apagando…') : (it ? '✓ Offline' : OFF_SVG + 'Offline')) + '</button>';
  }
  /* jogos guardados antes de valer para os 3 emuladores: guarda de novo, sozinho, quando houver internet */
  function offUpgrade() {
    var O = window.PicoOffline, l = O.list(); if (!O.online() || !O.supported()) return;
    S.games.forEach(function (g) {
      if (!l[g.id] || l[g.id].todos || OFF_BUSY[g.id]) return;
      OFF_BUSY[g.id] = 'baixando'; offRefresh(g.id);
      O.download(g).catch(function () {}).then(function () { delete OFF_BUSY[g.id]; offRefresh(g.id); });
    });
  }
  function offRefresh(gid) {
    var b = document.querySelector('#sheet [data-offline]'), g = gameById(gid); if (b && S.sheetId === gid && g) b.outerHTML = offBtn(g);
    var cd = document.querySelector('.card[data-game="' + gid + '"]'); if (cd && g) cd.outerHTML = card(g);
  }
  function offToggle(gid) {
    var g = gameById(gid), O = window.PicoOffline; if (!g || OFF_BUSY[g.id]) return;
    if (!O.supported()) return toast('O modo offline só funciona no endereço https do PicoCluster (o navegador exige).');
    if (!O.isOn(g.id)) {
      if (!O.online()) return toast('Sem internet agora. Toque em Offline quando a conexão voltar.');
      OFF_BUSY[g.id] = 'baixando'; offRefresh(g.id);
      O.download(g).then(function (size) { delete OFF_BUSY[g.id]; offRefresh(g.id); toast('“' + g.title + '” guardado neste aparelho (' + fmtSize(size) + '). Abre sem internet.'); })
        .catch(function (x) { delete OFF_BUSY[g.id]; offRefresh(g.id); toast('Não consegui guardar: ' + x.message); });
    } else {
      OFF_BUSY[g.id] = 'apagando'; offRefresh(g.id);
      O.remove(g.id).then(function () { delete OFF_BUSY[g.id]; offRefresh(g.id); toast('Cópia apagada deste aparelho.'); });
    }
  }
  addEventListener('offline', function () { toast('Sem internet. Os jogos guardados neste aparelho continuam abrindo.'); });
  /* compatibilidade: como o jogo funciona em CADA emulador (o escolhido marcado), sugestao de trocar para o que funciona
     melhor e, para quem avalia, as opcoes valem para o emulador escolhido agora (pedido do Igor, opcao 1) */
  function compatHtml(g) {
    var cur = PC.coreDe(g), c = compatOf(g), best = PC.bestCompat(g);
    var linhas = CORE_LIST.map(function (k) { return [k[0], compatOf(g, k[0])]; }).filter(function (x) { return x[1].level !== 'nao_testado' || x[0] === cur; });
    var h = '<div class="eyebrow" style="margin-bottom:.4rem">Compatibilidade</div><div class="compat-list">' + linhas.map(function (x) {
      var L = COMPAT[x[1].level];
      return '<div class="compat-now' + (x[0] === cur ? ' atual' : '') + '"><span class="face" aria-hidden="true">' + L[0] + '</span><div><b>' + L[1] + '</b> <span class="small">no ' + esc(CORE_NAME[x[0]]) +
        (x[0] === cur ? ' · escolhido' : '') + '</span>' + (x[1].note ? '<div class="small">' + esc(x[1].note) + '</div>' : '') +
        (x[1].by ? '<div class="small">avaliado por ' + esc(x[1].by) + ' em ' + fmtDate(x[1].at) + '</div>' : '') + '</div></div>';
    }).join('') + '</div>';
    if (best.core !== cur && PC.RANK_OF(best.level) > PC.RANK_OF(c.level))
      h += '<div class="compat-sug"><span>' + COMPAT[best.level][0] + ' ' + (best.level === 'perfeito' ? 'Funciona perfeito' : 'Funciona') + ' no <b>' + esc(CORE_NAME[best.core]) + '</b></span>' +
        '<button class="btn sm primary" data-core="' + best.core + '" data-coreuse="1">Usar</button></div>';
    if (S.user.can_rate && !PC.tvOn()) {   // avaliar pede digitar: fica no PC e no celular
      h += '<div class="small" style="margin-top:.7rem">Avaliar no ' + esc(CORE_NAME[cur]) + ':</div><div class="chips" style="margin-top:.35rem" role="group" aria-label="Avaliar compatibilidade no emulador escolhido">' +
        ['perfeito', 'falhas', 'nao_funciona', 'nao_testado'].map(function (l) {
          return '<button class="chip" data-compat="' + l + '" aria-pressed="' + (c.level === l) + '">' + COMPAT[l][0] + ' ' + COMPAT[l][1] + '</button>';
        }).join('') + '</div><input type="text" id="compat-note" maxlength="200" placeholder="Observação (opcional): ex. áudio estala, tela pisca" value="' + esc(c.note || '') + '" style="margin-top:.5rem">';
    }
    return h;
  }
  function saveCompat(g, level, note) {
    return api('/api/games/' + g.id + '/compat', { method: 'PUT', body: { core: PC.coreDe(g), level: level, note: note } })
      .then(function (r) { g.compat = r.compat; var box = $('#sh-compat'); if (box) { box.innerHTML = compatHtml(g); } var cd = document.querySelector('.card[data-game="' + g.id + '"]'); if (cd) cd.outerHTML = card(g); })
      .catch(function (x) { toast(x.message); });
  }
  function sheetColls(g) {
    return S.colls.map(function (c) { var on = c.games.indexOf(g.id) >= 0; return '<button class="chip col" data-coltoggle="' + c.id + '" aria-pressed="' + on + '">' + (on ? '✓ ' : '') + esc(c.name) + '</button>'; }).join('') +
      '<button class="chip add" data-newcollfor="' + g.id + '">+ Nova coleção</button>';
  }
  function nameHtml(g) {
    return '<div class="eyebrow">Cartucho PICO-8' + (g.manual ? ' · nome definido pelo admin' : '') + '</div><h2 id="sh-t">' + esc(g.title) + '</h2>' +
      (g.author ? '<div class="byline">por ' + esc(g.author) + '</div>' : '');
  }
  function renameForm(g) {
    return '<form id="ren" class="stack" style="gap:.55rem"><div class="eyebrow">Renomear cartucho</div>' +
      '<div class="field" style="margin:0"><label for="ren-t">Título</label><input id="ren-t" type="text" maxlength="80" value="' + esc(g.title) + '" required></div>' +
      '<div class="field" style="margin:0"><label for="ren-a">Autor</label><input id="ren-a" type="text" maxlength="60" value="' + esc(g.author || '') + '" placeholder="Opcional"></div>' +
      '<div class="err" id="ren-e" role="alert" style="margin:0;min-height:0"></div><div class="actions"><button class="btn primary sm" type="submit">Salvar</button>' +
      '<button class="btn sm" type="button" data-rencancel="' + g.id + '">Cancelar</button>' +
      (g.manual ? '<button class="btn ghost sm" type="button" data-renauto="' + g.id + '">Usar nome automático</button>' : '') + '</div></form>';
  }
  function applyRename(g, r) {
    g.title = r.title; g.author = r.author; g.manual = r.manual;
    $('#sh-name').innerHTML = nameHtml(g);
    var c = document.querySelector('.card[data-game="' + g.id + '"]');
    if (c) c.outerHTML = card(g);
    toast(r.manual ? 'Nome salvo.' : 'Voltou ao nome automático.');
  }
  function openSheet(id) {
    var g = gameById(id);
    if (!g && S.parcial) return api('/api/games/' + id).then(function (j) { if (!gameById(id)) S.games.push(j); openSheet(id); }, function () { go('#/biblioteca'); });   // TV: jogo que nao esta no Lobby (ex.: o da musica)
    if (!g) { return loadGames().then(function () { if (gameById(id)) openSheet(id); else go('#/biblioteca'); }); }
    closeSheet(true); S.sheetId = id; document.documentElement.classList.add('ficha'); if (PC.tvOn()) { stars.sync(); scene.sync(); }      // TV: a ficha cobre a tela, o fundo espera
    var layer = $('#layer');
    layer.insertAdjacentHTML('beforeend', '<div class="scrim" id="scrim"></div><div class="sheet glass glass-thick" id="sheet" role="dialog" aria-modal="true" aria-labelledby="sh-t">' + sheetHtml(g) + '</div>');
    var sh = $('#sheet'), sc = $('#scrim');
    requestAnimationFrame(function () { requestAnimationFrame(function () { sh.classList.add('on'); sc.classList.add('on'); }); });
    sc.onclick = function () { dismissSheet(); };
    attachDrag(sh);
    var notes = $('#notes'), t;
    if (notes) notes.oninput = function () { clearTimeout(t); t = setTimeout(function () { api('/api/games/' + id + '/state', { method: 'PUT', body: { notes: notes.value } }).then(function () { g.notes = notes.value; }).catch(function (e) { toast(e.message); }); }, 600); };
    sh.focus && sh.setAttribute('tabindex', '-1');
    if (PC.tvOn()) { sh.classList.add('tvs'); var jb = sh.querySelector('[data-play]'); if (jb) jb.focus({ preventScroll: true }); }   // TV: o foco ja comeca no Jogar
  }
  function closeSheet(now) {
    var sh = $('#sheet'), sc = $('#scrim'); S.sheetId = null;
    if (document.documentElement.classList.contains('ficha')) { document.documentElement.classList.remove('ficha'); if (PC.tvOn()) { stars.sync(); scene.sync(); } }
    if (sh) { if (now) { sh.remove(); } else { sh.classList.remove('on'); setTimeout(function () { sh.remove(); }, 450); } }
    if (sc) { if (now) sc.remove(); else { sc.classList.remove('on'); setTimeout(function () { sc.remove(); }, 400); } }
  }
  function dismissSheet() { var back = (route().name === 'jogo') ? (S.backTo || '#/biblioteca') : null; closeSheet(false); if (back) { history.replaceState(null, '', back); onRoute(); } }
  /* arrastar para baixo: acompanha o dedo 1:1, usa a velocidade para projetar o ponto de parada (APPLE.md, secoes 2, 5, 6) */
  function attachDrag(sh) {
    var grab = $('.grab', sh), y0 = 0, dy = 0, hist = [], drag = false;
    if (!grab || matchMedia('(min-width: 900px)').matches || PC.tvOn()) return;
    grab.onpointerdown = function (e) { drag = true; y0 = e.clientY; dy = 0; hist = [[performance.now(), e.clientY]]; grab.setPointerCapture(e.pointerId); sh.style.transition = 'none'; };
    grab.onpointermove = function (e) {
      if (!drag) return; dy = e.clientY - y0; hist.push([performance.now(), e.clientY]); if (hist.length > 6) hist.shift();
      var off = dy < 0 ? -(Math.abs(dy) * .55 * 120) / (120 + .55 * Math.abs(dy)) : dy; // elastico acima do topo
      sh.style.transform = 'translate(-50%,' + off + 'px)';
    };
    grab.onpointerup = grab.onpointercancel = function () {
      if (!drag) return; drag = false;
      var a = hist[0], b = hist[hist.length - 1], v = b && a && b[0] > a[0] ? (b[1] - a[1]) / (b[0] - a[0]) * 1000 : 0;
      var proj = dy + (v / 1000) * .998 / (1 - .998);               // projecao de Apple
      var close = proj > sh.offsetHeight * .4;
      var from = dy < 0 ? 0 : dy;
      sh.style.transition = ''; sh.style.transform = '';
      var to = close ? sh.offsetHeight + 40 : 0;
      var anim = sh.animate([{ transform: 'translate(-50%,' + from + 'px)' }, { transform: 'translate(-50%,' + to + 'px)' }], { duration: close ? 320 : 460, easing: 'cubic-bezier(.22,1,.36,1)', fill: 'forwards' });
      anim.onfinish = function () { if (close) { anim.cancel(); dismissSheet(); closeSheet(true); } else { anim.cancel(); } };
    };
  }

  /* ---------- jogar ---------- */
  function startPlay(id) {
    var g = gameById(id); if (!g) { go('#/biblioteca'); return; }
    closeSheet(true);
    window.PicoMusic.pause();
    window.PicoPlayer.start(g, function () { history.replaceState(null, '', '#/jogo/' + id); onRoute(); stars.sync(); scene.sync(); window.PicoMusic.resume(); });
    stars.sync(); scene.sync();
  }

  /* usado pelos outros arquivos */
  PC.applyRename = applyRename; PC.attachDrag = attachDrag; PC.closeSheet = closeSheet; PC.dismissSheet = dismissSheet; PC.nameHtml = nameHtml;
  PC.offToggle = offToggle; PC.offUpgrade = offUpgrade; PC.openSheet = openSheet; PC.renameForm = renameForm; PC.saveCompat = saveCompat;
  PC.sheetColls = sheetColls; PC.sheetHtml = sheetHtml; PC.startPlay = startPlay; PC.favInner = favInner;
})(window.PC = window.PC || {});
