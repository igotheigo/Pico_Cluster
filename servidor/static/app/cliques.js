/* PicoCluster - cliques: um so ouvinte para os botoes de todas as telas */
/* Parte da interface (antes tudo num app.js so). Segue PICOCLUSTER_CHECKLIST.md e APPLE.md.
   Topo: o que usa dos arquivos carregados antes. PC.nome: algo de um arquivo carregado depois (resolvido na hora). */
(function (PC) {
  'use strict';
  var $ = PC.$, $$ = PC.$$, COMPAT = PC.COMPAT, CORE_NAME = PC.CORE_NAME, S = PC.S, api = PC.api, applyRename = PC.applyRename, askText = PC.askText,
      attachDrag = PC.attachDrag, card = PC.card, closeUpload = PC.closeUpload, compatOf = PC.compatOf, confirmBox = PC.confirmBox,
      dismissSheet = PC.dismissSheet, fmtDate = PC.fmtDate, gameById = PC.gameById, go = PC.go, gpByIndex = PC.gpByIndex, loadColls = PC.loadColls,
      loadGames = PC.loadGames, nameHtml = PC.nameHtml, newCollection = PC.newCollection, offToggle = PC.offToggle, onRoute = PC.onRoute,
      openUpload = PC.openUpload, padWizard = PC.padWizard, refreshPads = PC.refreshPads, renameForm = PC.renameForm, saveCompat = PC.saveCompat,
      savePref = PC.savePref, sheetColls = PC.sheetColls, sheetHtml = PC.sheetHtml, toast = PC.toast;

  /* ---------- favoritar: muda NA HORA (amarelo com transicao) e o servidor confirma depois; se der erro, volta como estava ---------- */
  var favQ = {};
  function favPaint(g, anim) {
    var b = document.querySelector('#sheet [data-fav="' + g.id + '"]');
    if (b) {
      b.setAttribute('aria-pressed', String(g.favorite)); b.innerHTML = PC.favInner(g.favorite);
      if (anim && g.favorite) { b.classList.remove('pop'); void b.offsetWidth; b.classList.add('pop'); }
    }
    var cd = document.querySelector('.card[data-game="' + g.id + '"]'); if (cd) cd.outerHTML = card(g);   // estrela no cartao da biblioteca
  }
  function favToggle(id) {
    var g = gameById(id); if (!g) return;
    var nv = !g.favorite; g.favorite = nv; favPaint(g, true);
    favQ[id] = (favQ[id] || Promise.resolve()).then(function () {      // toques seguidos vao em ordem (o ultimo vale)
      return api('/api/games/' + id + '/state', { method: 'PUT', body: { favorite: nv } });
    }).catch(function (x) {
      if (g.favorite === nv) { g.favorite = !nv; favPaint(g, false); }
      toast(x.message);
    });
  }

  /* ---------- cliques (delegacao) ---------- */
  document.addEventListener('click', function (e) {
    var t = e.target.closest('[data-go],[data-game],[data-play],[data-offline],[data-fav],[data-status],[data-core],[data-backups],[data-restore],[data-rename],[data-rencancel],[data-renauto],[data-upload],[data-coltoggle],[data-newcollfor],[data-colren],[data-coldel],[data-compat],[data-ucur],[data-ustore],[data-pick],[data-dev] button,[data-mrep],[data-tvsom],[data-natseg],[data-appserver],[data-uadmin],[data-uactive],[data-upass],[data-padcfg],[data-padtest],[data-padreset],[data-haptest],#scan,#clear,#out,[data-pl]');
    if (!t) return;
    var D = t.dataset, P = window.PicoPlayer;
    if (D.go) return go('#/' + D.go);
    if (D.game && !t.closest('.player')) return go('#/jogo/' + D.game);
    if (D.play) return go('#/jogar/' + D.play);
    if (D.offline) return offToggle(D.offline);
    if (D.fav) return favToggle(D.fav, t);
    if (D.appserver && window.PicoApp) return window.PicoApp.trocar();   // app Android: tela do endereco do servidor
    if (D.natseg) {   // Ajustes > App Android > Emulador na TV
      P.nativo.liga(D.natseg === 'on');
      $$('[data-natseg]').forEach(function (b) { b.setAttribute('aria-pressed', String(b === t)); });
      toast(D.natseg === 'on' ? 'Os jogos abrem no emulador nativo.' : 'Os jogos abrem pela página, no emulador da ficha.'); return;
    }
    if (D.tvsom) {   // Ajustes > App Android > Som dos jogos (so na TV, neste aparelho): vale no proximo jogo aberto
      try { localStorage.setItem('pc.tvsom', D.tvsom); localStorage.removeItem('pc.tvsom.info'); localStorage.removeItem('pc.tvsom.folga2'); } catch (er) { /* ok */ }
      $$('#tvsom [data-tvsom]').forEach(function (b) { b.setAttribute('aria-pressed', String(b === t)); });
      toast(D.tvsom === 'fila' ? 'Som em fila: vale no próximo jogo.' : 'Som normal: vale no próximo jogo.'); return;
    }
    if (D.mrep !== undefined) {   // Ajustes > Musica > Repetir cada musica (da conta)
      var nrep = parseInt(D.mrep, 10); S.prefs.music_repeat = nrep; savePref('music_repeat', nrep); window.PicoMusic.setRepeat(nrep);
      $$('#mrep [data-mrep]').forEach(function (b) { b.setAttribute('aria-pressed', String(b === t)); }); return;
    }
    if (D.core && (t.closest('[data-coreseg]') || D.coreuse)) {   // escolher o emulador (ou "Usar" da sugestao de compatibilidade)
      var gk = gameById(S.sheetId), prevCore = gk.core;
      if (PC.natTV()) {   // TV com o app nativo: vale so nesta TV. O PICO-8 oficial tambem vai para a conta (o servidor precisa saber a versao)
        P.nativo.escolhe(gk.id, D.core); $('#sheet').innerHTML = sheetHtml(gk);
        var bn = $('#sheet [data-coreseg] [data-core="' + D.core + '"]'); if (bn) bn.focus({ preventScroll: true });
        var ofN = P.nativo.oficial(D.core), nomeN = D.core === 'fake08' ? 'FAKE-08 nativo' : ofN ? 'PICO-8 ' + ofN + ' nativo' : CORE_NAME[D.core];
        if (D.core === 'fake08' || D.core === 'retro8' || ofN) return toast('Nesta TV, este jogo vai abrir no ' + nomeN + '.');
        gk.core = D.core;
        return api('/api/games/' + gk.id + '/state', { method: 'PUT', body: { core: D.core } }).then(function () { toast('Este jogo vai abrir no ' + nomeN + '.'); })
          .catch(function (x) { gk.core = prevCore; P.nativo.escolhe(gk.id, 'fake08'); $('#sheet').innerHTML = sheetHtml(gk); toast(x.message); });
      }
      gk.core = D.core; $('#sheet').innerHTML = sheetHtml(gk); attachDrag($('#sheet'));
      if (PC.tvOn()) { var bk = $('#sheet [data-coreseg] [data-core="' + D.core + '"]'); if (bk) bk.focus({ preventScroll: true }); }   // TV: o foco fica no emulador escolhido
      return api('/api/games/' + gk.id + '/state', { method: 'PUT', body: { core: D.core } }).then(function () {
        toast('Este jogo vai abrir no ' + CORE_NAME[D.core] + '.');
        var cd = document.querySelector('.card[data-game="' + gk.id + '"]'); if (cd) cd.outerHTML = card(gk);
        if (Object.keys(window.PicoOffline.list()).length) window.PicoOffline.saveLists();   // a lista guardada no aparelho ja sai com o emulador novo
      }).catch(function (x) {
        var O = window.PicoOffline;
        if (O.isNetErr(x) && O.isOn(gk.id)) {   // sem internet, jogo guardado: troca vale neste aparelho e sobe quando a conexao voltar
          O.queueState(gk.id, { core: D.core });
          var cd2 = document.querySelector('.card[data-game="' + gk.id + '"]'); if (cd2) cd2.outerHTML = card(gk);
          return toast('Sem internet: este jogo vai abrir no ' + CORE_NAME[D.core] + ' neste aparelho. A troca vai para a sua conta quando a conexão voltar.');
        }
        gk.core = prevCore; $('#sheet').innerHTML = sheetHtml(gk); attachDrag($('#sheet')); toast(O.isNetErr(x) ? 'Sem internet: só dá para trocar o emulador de jogos guardados neste aparelho.' : x.message);
      });
    }
    if (D.status !== undefined && t.closest('[data-statusseg]')) { var g2 = gameById(S.sheetId), nv = g2.status === D.status ? '' : D.status; api('/api/games/' + g2.id + '/state', { method: 'PUT', body: { status: nv } }).then(function () { g2.status = nv; $$('[data-statusseg] button').forEach(function (b) { b.setAttribute('aria-pressed', b.dataset.status === nv); }); }).catch(function (x) { toast(x.message); }); return; }
    if (D.upload) return openUpload();
    if (D.haptest !== undefined) {
      var hr = window.PicoPlayer.testHaptic(), out = $('#hapt-res');
      if (out) out.textContent = { aceitou: 'O navegador mandou vibrar. Se não sentiu nada, o celular está segurando: confira o modo silencioso/não perturbe, a economia de bateria e, nas configurações do Android, Som e vibração > Vibração e tato (feedback ao tocar).',
        recusou: 'O navegador recusou a vibração (pode ser bloqueio do próprio navegador ou do modo de economia de bateria).',
        http: 'A vibração só funciona no endereço https do PicoCluster.', ios: 'iPhone e iPad não deixam sites vibrarem.', sem: 'Este navegador não tem vibração.' }[hr];
      return;
    }
    if (D.padcfg !== undefined) return padWizard(+D.padcfg);
    if (D.padtest !== undefined) return PC.padTest(+D.padtest);
    if (D.padreset !== undefined) { var gr0 = gpByIndex(+D.padreset); if (gr0) { window.PicoPads.saveMap(gr0.id, null); toast('Botões de volta ao padrão.'); } return refreshPads(); }
    if (D.compat) { var gq = gameById(S.sheetId), nt = $('#compat-note'); return saveCompat(gq, D.compat, D.compat === 'nao_testado' ? '' : (nt ? nt.value : '')).then(function () { toast(COMPAT[D.compat][0] + ' ' + COMPAT[D.compat][1]); }); }
    if (D.ustore) return api('/api/admin/users/' + D.ustore, { method: 'PATCH', body: { store: D.v === '1' } }).then(function () { onRoute(); }).catch(function (x) { toast(x.message); });
    if (D.ucur) return api('/api/admin/users/' + D.ucur, { method: 'PATCH', body: { curator: D.v === '1' } }).then(function () { onRoute(); }).catch(function (x) { toast(x.message); });
    if (D.coltoggle) {
      var gc = gameById(S.sheetId), cc = S.colls.filter(function (c) { return String(c.id) === D.coltoggle; })[0], on = cc.games.indexOf(gc.id) >= 0;
      return api('/api/collections/' + cc.id + '/games/' + gc.id, { method: on ? 'DELETE' : 'PUT' }).then(loadColls).then(function () { $('#sh-cols').innerHTML = sheetColls(gc); var bc = $('#sh-cols [data-coltoggle="' + cc.id + '"]'); if (bc && PC.tvOn()) bc.focus({ preventScroll: true }); }).catch(function (x) { toast(x.message); });
    }
    if (D.newcollfor) { var gn2 = gameById(D.newcollfor); return newCollection(gn2.id).then(function () { if ($('#sh-cols')) $('#sh-cols').innerHTML = sheetColls(gn2); }); }
    if (D.colren) { var cr = S.colls.filter(function (c) { return String(c.id) === D.colren; })[0];
      return askText('Novo nome para "' + cr.name + '"', 'text', 'Salvar').then(function (v) { if (v) api('/api/collections/' + cr.id, { method: 'PATCH', body: { name: v } }).then(loadColls).then(onRoute).catch(function (x) { toast(x.message); }); }); }
    if (D.coldel) { var cd = S.colls.filter(function (c) { return String(c.id) === D.coldel; })[0];
      return confirmBox('Apagar a coleção "' + cd.name + '"?', 'Os jogos continuam na biblioteca; só a coleção some.', 'Apagar').then(function (ok) { if (ok) api('/api/collections/' + cd.id, { method: 'DELETE' }).then(loadColls).then(onRoute); }); }
    if (D.rename) { var gr = gameById(D.rename); $('#sh-name').innerHTML = renameForm(gr); var it = $('#ren-t'); it.focus(); it.select(); return; }
    if (D.rencancel) { $('#sh-name').innerHTML = nameHtml(gameById(D.rencancel)); return; }
    if (D.renauto) { var ga = gameById(D.renauto); api('/api/admin/games/' + ga.id, { method: 'PATCH', body: { title: '' } }).then(function (r) { applyRename(ga, r); }).catch(function (x) { toast(x.message); }); return; }
    if (D.backups) { api('/api/games/' + D.backups + '/save/backups').then(function (r) { $('#bk').innerHTML = r.backups.length ? '<div class="list glass" style="margin-top:10px">' + r.backups.map(function (b) { return '<div class="li"><span>' + fmtDate(b.updated_at) + '</span><button class="btn sm" data-restore="' + b.id + '" data-g="' + D.backups + '">Restaurar</button></div>'; }).join('') + '</div>' : '<p class="muted small">Ainda não há backups antigos.</p>'; }); return; }
    if (D.restore) { api('/api/games/' + D.g + '/save/restore/' + D.restore, { method: 'POST' }).then(function () { toast('Save restaurado.'); }).catch(function (x) { toast(x.message); }); return; }
    if (D.pick) { $$('#themes .swatch').forEach(function (b) { b.setAttribute('aria-pressed', b === t); }); return savePref('theme', D.pick); }
    var seg = t.closest('[data-dev]');
    if (seg) {
      P.dev[seg.dataset.dev] = t.dataset.v; $$('button', seg).forEach(function (b) { b.setAttribute('aria-pressed', b === t); });
      if (seg.dataset.dev === 'hapticMs') P.buzzTap();   // ja sente a forca escolhida
      if (seg.dataset.dev === 'turbo' && t.dataset.v === 'only') toast('Só turbo não é recomendado para jogos que pedem precisão (plataforma, ritmo, quebra-cabeça).');
      P.applyDev();
      if (seg.dataset.dev === 'fundo') { PC.fundo.esquece(); PC.stars.sync(); PC.scene.sync(); $('#fundo-info').textContent = PC.fundoTxt(); }      // escolheu de novo: mede de novo
      if (seg.dataset.dev === 'tvui' && PC.applyTV()) {   // layout da TV mudou: redesenha a tela e volta o foco para a mesma opcao
        var v = t.dataset.v; onRoute();
        setTimeout(function () { var b2 = document.querySelector('[data-dev=tvui] [data-v="' + v + '"]'); if (b2) PC.focusEl(b2); }, 60);
      }
      return;
    }
    if (D.uadmin) return api('/api/admin/users/' + D.uadmin, { method: 'PATCH', body: { is_admin: D.v === '1' } }).then(function () { onRoute(); }).catch(function (x) { toast(x.message); });
    if (D.uactive) return api('/api/admin/users/' + D.uactive, { method: 'PATCH', body: { active: D.v === '1' } }).then(function () { onRoute(); }).catch(function (x) { toast(x.message); });
    if (D.upass) return askText('Nova senha para ' + D.n, 'password', 'Salvar').then(function (v) { if (v) api('/api/admin/users/' + D.upass, { method: 'PATCH', body: { password: v } }).then(function () { toast('Senha alterada.'); }).catch(function (x) { toast(x.message); }); });
    if (t.id === 'scan') return api('/api/admin/scan', { method: 'POST' }).then(function (r) { toast(r.novos + ' jogo(s) novo(s).'); return loadGames(); }).then(onRoute).catch(function (x) { toast(x.message); });
    if (t.id === 'clear') return api('/api/admin/clear-cache', { method: 'POST' }).then(function () { toast('Cache limpo.'); onRoute(); });
    if (t.id === 'out') return api('/api/logout', { method: 'POST' }).then(function () { if (window.caches) caches.delete('pc-api-v1').catch(function () {}); S.user = null; S.games = []; PC.boot(); });
    if (D.pl) return PC.playerAct(D.pl, t);
  });
  document.addEventListener('submit', function (e) {
    var f = e.target;
    if (f.id === 'newu') { e.preventDefault(); api('/api/admin/users', { method: 'POST', body: { username: $('#nu').value, password: $('#np').value, is_admin: $('#na').checked, curator: $('#nc').checked, store: $('#ns').checked } }).then(function () { toast('Usuário criado.'); onRoute(); }).catch(function (x) { $('#nerr').textContent = x.message; }); }
    if (f.id === 'ren') { e.preventDefault(); var gn = gameById(S.sheetId); api('/api/admin/games/' + gn.id, { method: 'PATCH', body: { title: $('#ren-t').value, author: $('#ren-a').value } }).then(function (r) { applyRename(gn, r); }).catch(function (x) { $('#ren-e').textContent = x.message; }); return; }
    if (f.id === 'pw') { e.preventDefault(); api('/api/me/password', { method: 'POST', body: { old: $('#po').value, new: $('#pn').value } }).then(function () { toast('Senha alterada.'); f.reset(); $('#pe').textContent = ''; }).catch(function (x) { $('#pe').textContent = x.message; }); }
  });
  document.addEventListener('input', function (e) {
    var t = e.target, P = window.PicoPlayer;
    if (t.dataset && t.dataset.range) { P.dev[t.dataset.range] = parseFloat(t.value); P.applyDev(); }
    if (t.dataset && t.dataset.chk) { P.dev[t.dataset.chk] = t.checked; P.applyDev(); }
    if (t.id === 'rt') savePref('reduce_transparency', t.checked);
    if (t.id === 'rm') savePref('reduce_motion', t.checked);
    if (t.id === 'mus') { savePref('music', t.checked); window.PicoMusic.setEnabled(t.checked); }
    if (t.id === 'm-mouse') window.PicoPlayer.setMouse(t.checked);
    if (t.id === 'padswap') { P.dev.swapPlayers = t.checked; P.applyDev(); refreshPads(); }
    if (t.id === 'so') api('/api/admin/settings', { method: 'PUT', body: { signup_open: t.checked } }).catch(function (x) { toast(x.message); });
  });
  document.addEventListener('change', function (e) {
    if (e.target.id === 'compat-note') { var g = gameById(S.sheetId), c = compatOf(g); if (c.level !== 'nao_testado' && e.target.value.trim() !== (c.note || '')) saveCompat(g, c.level, e.target.value).then(function () { toast('Observação salva.'); }); }
  });
  document.addEventListener('keydown', function (e) { if (e.key === 'Escape') { if (PC.filtersOpen()) return PC.filtersBack(); if (PC.hmOpen()) return PC.HM.page !== 'main' ? PC.openPage('main') : PC.closeMenu(); if ($('#upm')) return closeUpload(); if (S.sheetId) dismissSheet(); } });
})(window.PC = window.PC || {});
