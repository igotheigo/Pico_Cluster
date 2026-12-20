/* PicoCluster - Admin e enviar cartuchos */
/* Parte da interface (antes tudo num app.js so). Segue PICOCLUSTER_CHECKLIST.md e APPLE.md.
   Topo: o que usa dos arquivos carregados antes. PC.nome: algo de um arquivo carregado depois (resolvido na hora). */
(function (PC) {
  'use strict';
  var $ = PC.$, S = PC.S, api = PC.api, emptyMsg = PC.emptyMsg, esc = PC.esc, go = PC.go, loadGames = PC.loadGames, onRoute = PC.onRoute,
      route = PC.route, toast = PC.toast;

  /* ---------- enviar cartuchos (so admin) ---------- */
  var ST_LABEL = { adicionado: ['ok', 'adicionado'], repetido: ['', 'já estava na biblioteca'], invalido: ['bad', 'não é cartucho'] };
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
        '<div class="actions" style="margin-top:12px"><button class="btn" id="scan">Atualizar biblioteca</button><button class="btn" id="clear">Limpar cache de exportação</button></div></section>';
    }).catch(function (e) { page.innerHTML = emptyMsg(esc(e.message)); });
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
