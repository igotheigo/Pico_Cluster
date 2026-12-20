/* PicoCluster - Admin e enviar cartuchos */
/* Parte da interface (antes tudo num app.js so). Segue PICOCLUSTER_CHECKLIST.md e APPLE.md.
   Topo: o que usa dos arquivos carregados antes. PC.nome: algo de um arquivo carregado depois (resolvido na hora). */
(function (PC) {
  'use strict';
  var $ = PC.$, $$ = PC.$$, S = PC.S, api = PC.api, emptyMsg = PC.emptyMsg, esc = PC.esc, go = PC.go, loadGames = PC.loadGames, onRoute = PC.onRoute,
      route = PC.route, toast = PC.toast;

  /* ---------- enviar cartuchos (so admin) ---------- */
  var ST_LABEL = { adicionado: ['ok', 'adicionado'], repetido: ['', 'já estava na biblioteca'], invalido: ['bad', 'não é cartucho'],
    pequeno: ['', 'escondido: pequeno demais para ser jogo'] };
  function openUpload() {
    var m = document.createElement('div'); m.className = 'modal'; m.id = 'upm';
    m.innerHTML = '<div class="box glass glass-thick upbox" role="dialog" aria-modal="true" aria-labelledby="up-t"><h2 id="up-t">Adicionar cartuchos</h2>' +
      '<p class="muted" style="margin:.4rem 0 1rem">Arquivos <b>.p8</b>, <b>.p8.png</b> ou um <b>.zip</b> com vários. Vão para a pasta de cartuchos (a mesma do RomM). Nada é sobrescrito e cópias repetidas são ignoradas.</p>' +
      '<label class="drop" id="drop"><input type="file" id="upf" multiple accept=".p8,.png,.zip" hidden><span class="drop-i" aria-hidden="true">⬆</span><b>Arraste os arquivos aqui</b><span class="small">ou toque para escolher</span></label>' +
      '<div id="upr" class="upr"></div><div class="actions" style="margin-top:1rem;justify-content:flex-end"><button class="btn" data-upclose="1">Fechar</button></div></div>';
    document.body.appendChild(m);
    api('/api/admin/can-upload').then(function (r) { if (!r.ok) $('#upr').innerHTML = '<p class="err">A pasta de cartuchos está somente leitura. Rode o instalador novo para liberar o envio.</p>'; });
    var drop = $('#drop'), inp = $('#upf');
    inp.onchange = function () { if (inp.files.length) sendFiles(inp.files); inp.value = ''; };
    ['dragenter', 'dragover'].forEach(function (ev) { drop.addEventListener(ev, function (e) { e.preventDefault(); drop.classList.add('over'); }); });
    ['dragleave', 'drop'].forEach(function (ev) { drop.addEventListener(ev, function (e) { e.preventDefault(); drop.classList.remove('over'); }); });
    drop.addEventListener('drop', function (e) { if (e.dataTransfer && e.dataTransfer.files.length) sendFiles(e.dataTransfer.files); });
    m.addEventListener('click', function (e) { if (e.target === m || e.target.closest('[data-upclose]')) closeUpload(); });
  }
  function closeUpload() { var m = $('#upm'); if (m) m.remove(); if (route().name === 'biblioteca') onRoute(); }
  function sendFiles(list) {
    var fd = new FormData(), n = 0;
    Array.prototype.forEach.call(list, function (f) { fd.append('files', f, f.name); n++; });
    var out = $('#upr'); out.innerHTML = '<div class="small" style="display:flex;align-items:center;gap:.6rem"><div class="spin" style="width:20px;height:20px;margin:0;border-color:var(--fill);border-top-color:var(--accent)"></div>Enviando ' + n + ' arquivo(s)…</div>';
    fetch('/api/admin/upload', { method: 'POST', body: fd, headers: { 'X-PC': '1' }, credentials: 'same-origin' })
      .then(function (r) { return r.json().then(function (j) { if (!r.ok) throw new Error(j.error || ('Erro ' + r.status)); return j; }); })
      .then(function (j) {
        out.innerHTML = '<div class="list glass" style="margin-top:.8rem">' + (j.results.length ? j.results.map(function (x) {
          var L = ST_LABEL[x.status] || ['', x.status];
          return '<div class="li"><span class="upn">' + esc(x.title || x.name) + '</span><span class="pill ' + L[0] + '">' + L[1] + '</span></div>';
        }).join('') : '<div class="li muted">Nenhum cartucho encontrado nesses arquivos.</div>') + '</div>';
        if (j.added) toast(j.added + ' cartucho(s) adicionado(s).');
        return loadGames();
      }).catch(function (x) { out.innerHTML = '<p class="err">' + esc(x.message) + '</p>'; });
  }

  /* ---------- admin ---------- */
  function viewAdmin(page) {
    if (!S.user.is_admin) return go('#/lobby');
    page.innerHTML = '<div class="page-head"><div><div class="eyebrow">Administração</div><h1>Admin</h1></div></div><div class="muted">Carregando…</div>';
    Promise.all([api('/api/admin/users'), api('/api/admin/status')]).then(function (r) {
      if (route().name !== 'admin') return;
      var U = r[0], st = r[1];
      var ok = function (b) { return '<span class="pill ' + (b ? 'ok' : 'bad') + '">' + (b ? 'ok' : 'faltando') + '</span>'; };
      page.innerHTML = '<div class="page-head"><div><div class="eyebrow">Administração</div><h1>Admin</h1></div></div>' +
        '<section><h2 style="margin-bottom:.8rem">Usuários</h2><div class="list glass">' + U.users.map(function (u) {
          return '<div class="li"><div><b>' + esc(u.username) + '</b> ' + (u.is_admin ? '<span class="pill">admin</span> ' : '') + (u.curator ? '<span class="pill">curador</span> ' : '') + (u.store && !u.is_admin ? '<span class="pill">loja</span> ' : '') + (u.active ? '' : '<span class="pill bad">inativo</span>') + '</div><div class="actions">' +
            '<button class="btn sm" data-uadmin="' + u.id + '" data-v="' + (u.is_admin ? 0 : 1) + '">' + (u.is_admin ? 'Remover admin' : 'Tornar admin') + '</button>' +
            (u.is_admin ? '' : '<button class="btn sm" data-ustore="' + u.id + '" data-v="' + (u.store ? 0 : 1) + '">' + (u.store ? 'Tirar Loja' : 'Liberar Loja') + '</button>') +
            (u.is_admin ? '' : '<button class="btn sm" data-ucur="' + u.id + '" data-v="' + (u.curator ? 0 : 1) + '">' + (u.curator ? 'Remover curador' : 'Tornar curador') + '</button>') +
            '<button class="btn sm" data-uactive="' + u.id + '" data-v="' + (u.active ? 0 : 1) + '">' + (u.active ? 'Inativar' : 'Ativar') + '</button>' +
            '<button class="btn sm" data-upass="' + u.id + '" data-n="' + esc(u.username) + '">Nova senha</button></div></div>';
        }).join('') + '</div>' +
        '<form class="glass" id="newu" style="margin-top:14px;padding:16px;border-radius:var(--r-md)"><h3 style="margin-bottom:.7rem">Criar usuário</h3><div class="field"><label for="nu">Usuário</label><input id="nu" type="text" autocapitalize="none" required></div><div class="field"><label for="np">Senha inicial</label><input id="np" type="password" autocomplete="new-password" required></div><label class="switch" style="margin-bottom:.6rem"><input type="checkbox" id="na"><span>Administrador</span></label><label class="switch" style="margin-bottom:.6rem"><input type="checkbox" id="ns"><span>Loja <span class="small">(pode baixar cartuchos da Lexaloffle)</span></span></label><label class="switch" style="margin-bottom:.9rem"><input type="checkbox" id="nc"><span>Curador <span class="small">(avalia a compatibilidade dos jogos; não mexe em usuários nem senhas)</span></span></label><div class="err" id="nerr"></div><button class="btn primary" type="submit">Criar</button></form></section>' +
        '<section><h2 style="margin-bottom:.8rem">Cadastro</h2><div class="list glass"><div class="li"><div><b>Cadastro aberto</b><div class="small">Quando ligado, qualquer pessoa com acesso ao serviço pode criar a própria conta na tela de login.</div></div><label class="switch"><input type="checkbox" id="so"' + (U.signup_open ? ' checked' : '') + ' aria-label="Cadastro aberto"></label></div></div></section>' +
        '<section><h2 style="margin-bottom:.8rem">Biblioteca e PICO-8</h2><div class="list glass">' +
        '<div class="li"><span>Binário <code>pico8</code>' + (st.pico8_versions || []).map(function (v) { return ' <span class="pill' + (v.pronto ? '' : ' bad') + '" title="' + (v.arq === 'armhf' ? 'Versão de ARM: roda pelo tradutor qemu-arm' : 'Versão para PC') + '">' + esc(v.ver) + (v.arq === 'armhf' ? ' · ARM' : '') + (v.pronto ? '' : ' · sem tradutor') + '</span>'; }).join('') + '</span>' + ok(st.pico8) + '</div><div class="li"><span><code>pico8.dat</code></span>' + ok(st.pico8_dat) + '</div>' +
        '<div class="li"><span>Pasta de cartuchos</span>' + ok(st.carts_dir_ok) + '</div><div class="li"><span>Jogos na biblioteca</span><b>' + st.games + '</b></div>' +
        '<div class="li"><span>Jogos exportados (cache)</span><b>' + st.exports + ' · ' + (st.exports_bytes / 1048576).toFixed(1) + ' MB</b></div></div>' +
        '<div class="actions" style="margin-top:12px"><button class="btn" id="scan">Atualizar biblioteca</button><button class="btn" id="clear">Limpar cache de exportação</button></div></section>' +
        '<section id="peq"></section>';
      pequenosBox(page.querySelector('#peq'));
    }).catch(function (e) { page.innerHTML = emptyMsg(esc(e.message)); });
  }

  /* ---------- cartuchos pequenos demais para ser jogo (rascunho, desenho, tweetcart, quebrado) ----------
     O admin escolhe o minimo em tokens vendo na hora quantos ficam abaixo; abaixo do minimo some da biblioteca.
     Descartar tira os arquivos da pasta de cartuchos (vao para "descartados", da para devolver); Apagar de vez apaga. */
  function num(n) { return Number(n).toLocaleString('pt-BR'); }
  function pequenosBox(box) {
    var R = null, timer = 0, poll = 0;
    function faixa(f) { return f.ate === null ? num(f.de) + '+' : num(f.de) + '–' + num(f.ate - 1); }
    function draw() {
      if (!box.isConnected) return;
      var mx = Math.max.apply(null, R.faixas.map(function (f) { return f.n; }).concat([1])), livres = R.pequenos - R.protegidos;
      var mudou = R.preview_min !== R.min;
      box.innerHTML = '<h2 style="margin-bottom:.4rem">Cartuchos pequenos</h2><p class="small muted peq-intro">Rascunhos, desenhos, tweetcarts e cartuchos quebrados não são jogos. Abaixo do mínimo, somem da biblioteca de todo mundo, menos de quem já jogou, favoritou, salvou ou pôs numa coleção.</p>' +
        '<div class="list glass">' +
        '<div class="li"><div><b>Mínimo para ser jogo</b><div class="small">Em tokens, a conta que o editor do PICO-8 mostra (até 8.192). Jogos de verdade costumam ter mais de 1.000.</div></div>' +
        '<div class="actions peq-min"><input type="number" id="peq-in" min="0" max="8192" step="50" inputmode="numeric" value="' + R.preview_min + '" aria-label="Mínimo em tokens"><button class="btn sm primary" id="peq-save"' + (mudou ? '' : ' disabled') + '>Salvar</button></div></div>' +
        (R.lendo || R.lidos < R.total ? '<div class="li"><span class="small"><span class="spin peq-spin" aria-hidden="true"></span>Lendo o tamanho dos cartuchos… ' + num(R.lidos) + ' de ' + num(R.total) + '</span></div>' : '') +
        '<div class="li peq-faixas" role="img" aria-label="Quantos cartuchos em cada tamanho">' + R.faixas.map(function (f) {
          var abaixo = f.ate !== null && f.ate <= R.preview_min;
          return '<div class="pf' + (abaixo ? ' abaixo' : '') + '"><span class="pf-l">' + faixa(f) + '</span><span class="pf-b"><i style="width:' + (f.n ? Math.max(2, Math.round(f.n / mx * 100)) : 0) + '%"></i></span><span class="pf-n">' + num(f.n) + '</span></div>';
        }).join('') + '</div>' +
        '<div class="li"><span>Abaixo do mínimo' + (mudou ? ' <span class="small">(prévia, ainda não salvo)</span>' : '') + '</span><b>' + num(R.pequenos) + (R.protegidos ? ' <span class="small muted">· ' + num(R.protegidos) + ' ficam (alguém usou)</span>' : '') + '</b></div>' +
        (R.exemplos.length ? '<div class="li peq-ex">' + R.exemplos.map(function (e) { return '<span class="pill" title="' + esc(e.author || '') + '">' + esc(e.title) + ' · ' + num(e.tokens) + '</span>'; }).join('') + (livres > R.exemplos.length ? '<span class="small muted">e mais ' + num(livres - R.exemplos.length) + '</span>' : '') + '</div>' : '') +
        '</div>' +
        '<div class="actions" style="margin-top:12px"><button class="btn danger" id="peq-desc"' + (livres ? '' : ' disabled') + '>Descartar ' + num(livres) + ' cartucho(s)</button>' +
        '<button class="btn" id="peq-dev"' + (R.descartados ? '' : ' disabled') + '>Devolver descartados (' + num(R.descartados) + ')</button>' +
        '<button class="btn" id="peq-del"' + (R.descartados ? '' : ' disabled') + '>Apagar de vez (' + num(R.descartados) + ')</button></div>' +
        '<p class="small muted" style="margin-top:.6rem">Descartar tira os arquivos da pasta de cartuchos e guarda em <code>descartados</code>, na pasta de dados do PicoCluster. Devolver traz tudo de volta como estava; Apagar de vez não tem volta.</p>';
      var inp = $('#peq-in', box);
      inp.oninput = function () {
        clearTimeout(timer);
        var v = parseInt(inp.value, 10); if (!(v >= 0 && v <= 8192)) return;
        timer = setTimeout(function () { load(v, true); }, 220);
      };
      inp.onkeydown = function (e) { if (e.key === 'Enter') { e.preventDefault(); save(); } };
      $('#peq-save', box).onclick = save;
      $('#peq-desc', box).onclick = descartar;
      $('#peq-dev', box).onclick = function () { act('/api/admin/descartados/devolver', function (r) { return num(r.devolvidos) + ' cartucho(s) de volta na biblioteca.'; }); };
      $('#peq-del', box).onclick = function () {
        PC.confirmBox('Apagar de vez?', 'Os ' + num(R.descartados) + ' cartuchos descartados serão apagados. Não dá para desfazer.', 'Apagar').then(function (ok) {
          if (ok) act('/api/admin/descartados/apagar', function (r) { return num(r.apagados) + ' cartucho(s) apagado(s).'; });
        });
      };
    }
    function keepFocus(fn) { var id = document.activeElement && box.contains(document.activeElement) ? document.activeElement.id : null; fn(); if (id && $('#' + id, box)) { var el = $('#' + id, box); el.focus(); if (el.id === 'peq-in') { var n = el.value.length; try { el.setSelectionRange(n, n); } catch (e) {} } } }
    function load(v, preview) {
      return api('/api/admin/pequenos' + (v !== undefined ? '?min=' + v : '')).then(function (r) {
        if (preview && R && $('#peq-in', box) && parseInt($('#peq-in', box).value, 10) !== v) return;   // ja digitou outro numero
        R = r; keepFocus(draw);
        clearTimeout(poll); if (r.lendo || r.lidos < r.total) poll = setTimeout(function () { if (box.isConnected) load(R.preview_min, true); }, 3000);
      }).catch(function (e) { box.innerHTML = '<p class="err">' + esc(e.message) + '</p>'; });
    }
    function save() {
      var v = parseInt($('#peq-in', box).value, 10);
      if (!(v >= 0 && v <= 8192)) { toast('O mínimo vai de 0 a 8.192 tokens.'); return Promise.resolve(false); }
      return api('/api/admin/pequenos', { method: 'PUT', body: { min: v } }).then(function (r) {
        R = r; keepFocus(draw); toast('Mínimo salvo: ' + num(v) + ' tokens.'); return loadGames().then(function () { return true; });
      }).catch(function (x) { toast(x.message); return false; });
    }
    function descartar() {
      var go2 = R.preview_min !== R.min ? save() : Promise.resolve(true);
      go2.then(function (ok) {
        if (!ok) return;
        var n = R.pequenos - R.protegidos;
        PC.confirmBox('Descartar ' + num(n) + ' cartucho(s)?', 'Eles saem da pasta de cartuchos e ficam guardados em "descartados". Dá para devolver depois.', 'Descartar').then(function (yes) {
          if (yes) act('/api/admin/pequenos/descartar', function (r) { return num(r.movidos) + ' cartucho(s) descartado(s)' + (r.falhas ? ', ' + r.falhas + ' não deu para mover' : '') + '.'; });
        });
      });
    }
    function act(url, msg) {
      $$('button', box).forEach(function (b) { b.disabled = true; });
      return api(url, { method: 'POST' }).then(function (r) { R = r; draw(); toast(msg(r)); return loadGames(); }).catch(function (x) { toast(x.message); draw(); });
    }
    box.innerHTML = '<h2 style="margin-bottom:.8rem">Cartuchos pequenos</h2><div class="muted">Carregando…</div>';
    load();
  }

  function confirmBox(title, text, ok) {
    return new Promise(function (res) {
      var m = document.createElement('div'); m.className = 'modal';
      m.innerHTML = '<div class="box glass glass-thick" role="alertdialog" aria-modal="true"><h2>' + esc(title) + '</h2><p class="muted">' + esc(text) + '</p><div class="actions"><button class="btn danger" id="cf-ok">' + esc(ok) + '</button><button class="btn" id="ask-c">Cancelar</button></div></div>';
      document.body.appendChild(m); $('#ask-c', m).focus();
      $('#cf-ok', m).onclick = function () { m.remove(); res(true); };
      $('#ask-c', m).onclick = function () { m.remove(); res(false); };
    });
  }
  function askText(title, type, ok) {
    return new Promise(function (res) {
      var m = document.createElement('div'); m.className = 'modal';
      m.innerHTML = '<form class="box glass glass-thick"><h2>' + esc(title) + '</h2><div class="field" style="margin-top:1rem"><input type="' + type + '" id="ask" autocomplete="new-password" required></div><div class="actions"><button class="btn primary" type="submit">' + esc(ok || 'OK') + '</button><button class="btn" type="button" id="ask-c">Cancelar</button></div></form>';
      document.body.appendChild(m); $('#ask', m).focus();
      $('form', m).onsubmit = function (e) { e.preventDefault(); var v = $('#ask', m).value; m.remove(); res(v); };
      $('#ask-c', m).onclick = function () { m.remove(); res(null); };
    });
  }

  /* usado pelos outros arquivos */
  PC.askText = askText; PC.closeUpload = closeUpload; PC.confirmBox = confirmBox; PC.openUpload = openUpload; PC.viewAdmin = viewAdmin;
})(window.PC = window.PC || {});
