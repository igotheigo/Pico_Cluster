/* PicoCluster - Loja da Lexaloffle (dentro da aba Busca) e atualizacoes */
/* Parte da interface (antes tudo num app.js so). Segue PICOCLUSTER_CHECKLIST.md e APPLE.md.
   Topo: o que usa dos arquivos carregados antes. PC.nome: algo de um arquivo carregado depois (resolvido na hora). */
(function (PC) {
  'use strict';
  var $$ = PC.$$, S = PC.S, api = PC.api, esc = PC.esc, fmtDate = PC.fmtDate, loadGames = PC.loadGames, setUpdBadge = PC.setUpdBadge,
      toast = PC.toast;

  /* ---------- Loja (dentro da aba Busca): Melhores e Novos da Lexaloffle, so para quem tem a permissao ---------- */
  /* Busca vazia: duas fileiras (Melhores e Novos). Digitando: resultados da biblioteca e, abaixo, "Na Loja".
     Capas com image-rendering: pixelated (checklist); vidro, molas e "reduzir movimento" vem do app.css (APPLE.md). */
  S.store = { melhores: null, novos: null, q: {}, upd: null };
  function updCard(it) {
    var vo = (it.lid_old.match(/-(\d+)$/) || [])[1], vn = (it.lid_new.match(/-(\d+)$/) || [])[1];
    return '<div class="scard glass" data-upd="' + esc(it.game_id) + '">' +
      '<div class="thumb lab" aria-hidden="true" style="background-image:url(\'/api/games/' + esc(it.game_id) + '/cover?v=' + esc(it.v) + '\')"></div>' +
      '<span class="sbadge up" aria-hidden="true">↑</span><span class="t">' + esc(it.title) + '</span>' +
      '<span class="a">' + (vo && vn ? 'versão ' + esc(vo) + ' → ' + esc(vn) : 'versão nova') + '</span>' +
      '<div class="sact"><button class="btn sm primary" data-updone="' + esc(it.game_id) + '">Atualizar</button></div></div>';
  }
  function storeCard(it) {
    var act = it.status === 'na_biblioteca'
      ? '<button class="btn sm" data-game="' + esc(it.game_id) + '">Ver jogo</button>'   /* abre a ficha (emulador, favoritar...), como na biblioteca */
      : '<button class="btn sm primary" data-install="' + esc(it.lid) + '">' + (it.status === 'atualizar' ? 'Atualizar' : 'Adicionar') + '</button>';
    return '<div class="scard glass" data-lid="' + esc(it.lid) + '">' +
      '<img class="thumb" loading="lazy" decoding="async" referrerpolicy="no-referrer" alt="" src="' + esc(it.thumb) + '">' +
      (it.status === 'na_biblioteca' ? '<span class="sbadge" title="Na biblioteca" aria-label="Na biblioteca">✓</span>' : it.status === 'atualizar' ? '<span class="sbadge up" title="Versão nova" aria-label="Versão nova">↑</span>' : '') +
      '<span class="t">' + esc(it.title) + '</span><span class="a">' + esc(it.author) + '</span>' +
      '<div class="sact">' + act + '<a class="btn sm ghost ext" href="' + esc(it.url) + '" target="_blank" rel="noopener noreferrer" aria-label="Abrir ' + esc(it.title) + ' na Lexaloffle" title="Abrir na Lexaloffle">↗</a></div></div>';
  }
  function lojaBox(box) {
    var shown = undefined, timer = 0, ticket = 0;
    function row(kind, label) {
      var d = S.store[kind];
      var body = !d ? '<div class="muted small">Carregando…</div>' : d.error ? storeErr(d.error) :
        '<div class="row-scroll store-row">' + d.items.map(storeCard).join('') + (d.more ? '<button class="more glass" data-more="' + kind + '">Ver mais</button>' : '') + '</div>';
      return '<section class="loja-sec" data-kind="' + kind + '"><div class="sec-head"><h2>' + label + '</h2></div>' + body + '</section>';
    }
    function storeErr(m) { return '<div class="empty glass small">' + esc(m) + '<div class="actions" style="justify-content:center;margin-top:.8rem"><button class="btn sm" data-storeretry="1">Tentar de novo</button></div></div>'; }
    function updSec() {
      var u = S.store.upd;
      if (!u) return '';
      if (u.running) return '<section class="loja-sec" data-kind="upd"><div class="sec-head"><h2>Atualizações</h2></div><div class="upd-progress glass" role="status">' +
        '<span class="spin" aria-hidden="true"></span>Procurando versões novas dos seus jogos na Lexaloffle… ' + (u.total ? u.done + ' de ' + u.total : '') + '</div></section>';
      if (u.error) return '<section class="loja-sec" data-kind="upd"><div class="sec-head"><h2>Atualizações</h2></div>' + storeErr(u.error) + '</section>';
      if (!u.items.length) return '<p class="small upd-ok">✓ Seus jogos estão na versão mais nova' + (u.checked_at ? ' · conferido em ' + fmtDate(u.checked_at) : '') +
        ' · <button type="button" class="linkbtn" data-updforce="1">Procurar de novo</button></p>';
      return '<section class="loja-sec" data-kind="upd"><div class="sec-head"><h2>Atualizações</h2><span class="pill">' + u.items.length + '</span>' +
        '<button type="button" class="btn sm primary upd-all" data-updall="1">Atualizar todos</button></div>' +
        '<div class="row-scroll store-row">' + u.items.map(updCard).join('') + '</div></section>';
    }
    function loadUpd(force) {
      return api('/api/store/updates' + (force ? '?force=1' : '')).then(function (r) { S.store.upd = r; if (!r.running) setUpdBadge(r.items.length); })
        .catch(function (e) { S.store.upd = { error: e.message, items: [] }; })
        .then(function () {
          if (shown === '' && box.isConnected && !updBusy) home();
          if (S.store.upd.running && box.isConnected) setTimeout(function () { if (box.isConnected) loadUpd(false); }, 1500);
        });
    }
    var updBusy = false;
    function markInstalled(lid, gid) {
      allItems().forEach(function (it) { if (it.lid === lid) { it.status = 'na_biblioteca'; it.game_id = gid; } });
      $$('.scard[data-lid="' + lid + '"]', box).forEach(function (c) { var it = allItems().filter(function (x) { return x.lid === lid; })[0]; if (it) c.outerHTML = storeCard(it); });
    }
    function updateOne(gid) {
      var u = S.store.upd, it = u && u.items.filter(function (x) { return x.game_id === gid; })[0];
      if (!it) return Promise.resolve(false);
      return api('/api/store/install', { method: 'POST', body: { lid: it.lid_new } }).then(function (r) {
        u.items = u.items.filter(function (x) { return x !== it; });
        var c = box.querySelector('[data-upd="' + gid + '"]'); if (c) c.remove();
        var pill = box.querySelector('[data-kind=upd] .pill'); if (pill) pill.textContent = u.items.length;
        setUpdBadge(u.items.length);
        markInstalled(it.lid_new, r.game_id);
        return true;
      });
    }
    function home() {
      var keep = {}; $$('.loja-sec[data-kind]', box).forEach(function (sec) { var r = sec.querySelector('.row-scroll'); if (r) keep[sec.dataset.kind] = r.scrollLeft; });
      box.innerHTML = '<div class="loja-head"><div class="eyebrow">Loja · Lexaloffle</div><p class="muted small">Jogos do site oficial do PICO-8. Toque em Adicionar e o jogo entra na biblioteca de todos.</p></div>' + updSec() + row('melhores', 'Melhores') + row('novos', 'Novos');
      Object.keys(keep).forEach(function (k) { var r = box.querySelector('[data-kind="' + k + '"] .row-scroll'); if (r) r.scrollLeft = keep[k]; });   // recarregar a outra fileira nao volta esta ao comeco
    }
    function load(kind, page) {
      return api('/api/store?kind=' + kind + '&page=' + page).then(function (r) {
        var d = S.store[kind];
        if (page > 1 && d && d.items) { d.items = d.items.concat(r.items); d.page = page; d.more = r.more; }
        else S.store[kind] = { items: r.items, page: 1, more: r.more };
      }).catch(function (e) { if (page === 1) S.store[kind] = { error: e.message }; else toast(e.message); });
    }
    function showHome() {
      home();
      ['melhores', 'novos'].forEach(function (k) { if (!S.store[k] || S.store[k].error) { S.store[k] = null; load(k, 1).then(function () { if (shown === '' && box.isConnected && !updBusy) home(); }); } });
      if (!S.store.upd || S.store.upd.error || S.store.upd.running) loadUpd(false);
    }
    function search(term) {
      var my = ++ticket, cached = S.store.q[term];
      function draw(d) {
        if (my !== ticket || !box.isConnected) return;
        box.innerHTML = '<section class="loja-sec"><div class="sec-head"><h2>Na Loja</h2><span class="eyebrow">Lexaloffle</span></div>' +
          (d.error ? storeErr(d.error) : d.items.length ? '<div class="grid store-grid" data-size="' + ((S.prefs && S.prefs.library_size) || 'M') + '">' + d.items.map(storeCard).join('') + '</div>' : '<div class="empty glass small">Nada com esse nome na Lexaloffle.</div>') + '</section>';
      }
      if (cached) return draw(cached);
      box.innerHTML = '<section class="loja-sec"><div class="sec-head"><h2>Na Loja</h2><span class="eyebrow">Lexaloffle</span></div><div class="muted small">Procurando na Lexaloffle…</div></section>';
      clearTimeout(timer);
      timer = setTimeout(function () {
        api('/api/store?kind=melhores&q=' + encodeURIComponent(term)).then(function (r) { S.store.q[term] = { items: r.items }; draw(S.store.q[term]); })
          .catch(function (e) { draw({ error: e.message }); });
      }, 450);
    }
    function allItems() {
      var out = [];
      ['melhores', 'novos'].forEach(function (k) { if (S.store[k] && S.store[k].items) out = out.concat(S.store[k].items); });
      Object.keys(S.store.q).forEach(function (k) { if (S.store.q[k].items) out = out.concat(S.store.q[k].items); });
      return out;
    }
    box.onclick = function (e) {
      var t = e.target.closest('[data-install],[data-more],[data-storeretry],[data-updone],[data-updall],[data-updforce]');
      if (!t) return;
      if (t.dataset.updforce) { S.store.upd = { running: true, done: 0, total: 0, items: [] }; home(); return loadUpd(true); }
      if (t.dataset.updone) {
        if (updBusy) return;
        t.disabled = true; t.textContent = 'Baixando…';
        return updateOne(t.dataset.updone).then(function () { toast('Atualizado. Saves e tempo de jogo continuam.'); if (!S.store.upd.items.length) home(); return loadGames(); })
          .catch(function (x) { t.disabled = false; t.textContent = 'Atualizar'; toast(x.message); });
      }
      if (t.dataset.updall) {
        if (updBusy) return;
        updBusy = true; t.disabled = true;
        var list = S.store.upd.items.map(function (x) { return x.game_id; }), ok = 0, bad = 0, i = 0;
        $$('[data-updone]', box).forEach(function (b) { b.disabled = true; });
        var next = function () {
          if (i >= list.length) {
            updBusy = false;
            toast(ok + (ok === 1 ? ' jogo atualizado' : ' jogos atualizados') + (bad ? ', ' + bad + ' não deu (tente de novo)' : '') + '. Saves e tempo de jogo continuam.');
            home(); return loadGames();
          }
          t.textContent = 'Atualizando ' + (i + 1) + ' de ' + list.length + '…';
          return updateOne(list[i++]).then(function () { ok++; }, function () { bad++; }).then(next);
        };
        return next();
      }
      if (t.dataset.storeretry) { var k = shown; shown = undefined; if (k) delete S.store.q[k]; else { S.store.melhores = S.store.novos = null; } return api_show(k); }
      if (t.dataset.more) {
        var kind = t.dataset.more, d = S.store[kind]; t.disabled = true; t.textContent = 'Carregando…';
        return load(kind, d.page + 1).then(function () {
          var sec = box.querySelector('[data-kind="' + kind + '"] .store-row'); if (!sec) return;
          var b = sec.querySelector('[data-more]'), have = sec.querySelectorAll('.scard').length;
          sec.insertAdjacentHTML('beforeend', S.store[kind].items.slice(have).map(storeCard).join(''));
          if (b) { sec.appendChild(b); if (S.store[kind].more) { b.disabled = false; b.textContent = 'Ver mais'; } else b.remove(); }
        });
      }
      var lid = t.dataset.install, label = t.textContent;
      t.disabled = true; t.classList.add('busy'); t.textContent = 'Baixando…';
      api('/api/store/install', { method: 'POST', body: { lid: lid } }).then(function (r) {
        markInstalled(lid, r.game_id);
        if (S.store.upd && S.store.upd.items) {          // atualizou pela fileira Melhores/Novos: tira da lista de atualizacoes
          var gone = S.store.upd.items.filter(function (x) { return x.lid_new === lid; });
          S.store.upd.items = S.store.upd.items.filter(function (x) { return x.lid_new !== lid; });
          gone.forEach(function (x) { var c = box.querySelector('[data-upd="' + x.game_id + '"]'); if (c) c.remove(); });
          var pill = box.querySelector('[data-kind=upd] .pill'); if (pill) pill.textContent = S.store.upd.items.length;
          setUpdBadge(S.store.upd.items.length);
        }
        toast(r.status === 'repetido' ? '"' + r.title + '" já estava na biblioteca.' : label === 'Atualizar' ? '"' + r.title + '" foi atualizado. Saves e tempo de jogo continuam.' : '"' + r.title + '" entrou na biblioteca.');
        return loadGames();
      }).catch(function (x) { t.disabled = false; t.classList.remove('busy'); t.textContent = label; toast(x.message); });
    };
    function api_show(term) {
      if (term === shown) return;
      shown = term; ticket++; clearTimeout(timer);
      if (term === null) { box.innerHTML = ''; return; }
      if (term === '') return showHome();
      search(term);
    }
    return { show: function (term) { api_show(term == null ? null : String(term).trim().toLowerCase()); } };
  }

  /* usado pelos outros arquivos */
  PC.lojaBox = lojaBox;
})(window.PC = window.PC || {});
