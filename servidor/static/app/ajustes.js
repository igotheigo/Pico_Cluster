/* PicoCluster - Ajustes e controles fisicos (lista, assistente de botoes, jogadores) */
/* Parte da interface (antes tudo num app.js so). Segue PICOCLUSTER_CHECKLIST.md e APPLE.md.
   Topo: o que usa dos arquivos carregados antes. PC.nome: algo de um arquivo carregado depois (resolvido na hora). */
(function (PC) {
  'use strict';
  var $ = PC.$, $$ = PC.$$, S = PC.S, THEMES = PC.THEMES, esc = PC.esc, toast = PC.toast;

  /* ---------- ajustes ---------- */
  function fundoTxt() {      // TV: o que o Automatico decidiu aqui (cenas.js mede)
    var d = window.PicoPlayer.dev.fundo || 'auto', l = PC.fundo.lento(), tema = document.documentElement.dataset.theme, tem = ['picocluster', 'candy', 'sun', 'aurora'].indexOf(tema) >= 0;
    if (!tem) return 'Vale para os temas PicoCluster, Candy, Sun e Aurora. O tema escolhido agora não tem fundo animado.';
    if (d === 'on') return 'Sempre animado. Se os menus ficarem lentos, volte para o Automático.';
    if (d === 'off') return 'Parado nesta TV. Deixa os menus mais leves.';
    return l ? 'Parado: esta TV não acompanhou a animação (' + l.q + ' imagens por segundo). Assim os menus ficam mais leves.' : 'Animado enquanto esta TV acompanhar; se os menus ficarem lentos, o fundo para sozinho.';
  }
  PC.fundoTxt = fundoTxt;
  function viewSettings(page) {
    var P = window.PicoPlayer, d = P.dev, p = S.prefs || {};
    var seg = function (key, opts, cur) { return '<div class="seg" data-dev="' + key + '">' + opts.map(function (o) { return '<button data-v="' + o[0] + '" aria-pressed="' + (String(cur) === String(o[0])) + '">' + o[1] + '</button>'; }).join('') + '</div>'; };
    page.innerHTML = '<div class="page-head"><div><div class="eyebrow">' + esc(S.user.username) + '</div><h1>Ajustes</h1></div></div>' +
      '<section><h2 style="margin-bottom:.8rem">Aparência <span class="small">(da sua conta)</span></h2><div class="swatches" id="themes">' + THEMES.map(function (t) { return '<button class="swatch sw-' + t[0] + '" data-pick="' + t[0] + '" aria-pressed="' + ((p.theme || 'preto') === t[0]) + '"><i></i>' + t[1] + '</button>'; }).join('') + '</div>' +
      '<div class="list glass" style="margin-top:14px"><div class="li"><span>Reduzir transparência</span><label class="switch"><input type="checkbox" id="rt"' + (p.reduce_transparency ? ' checked' : '') + ' aria-label="Reduzir transparência"></label></div>' +
      '<div class="li"><span>Reduzir movimento (pausa as estrelas e animações)</span><label class="switch"><input type="checkbox" id="rm"' + (p.reduce_motion ? ' checked' : '') + ' aria-label="Reduzir movimento"></label></div></div></section>' +
      '<section><h2 style="margin-bottom:.8rem">Tela <span class="small">(só neste aparelho)</span></h2><div class="list glass"><div class="li"><div><span>Layout da TV</span><div class="small">' +
        (PC.tvAuto() ? 'Telas grandes e simples para usar com controle. No Automático já liga aqui, porque este aparelho é uma TV.' : 'Telas grandes e simples para usar com controle. No Automático liga sozinho no app do PicoCluster na TV; ligue aqui se este aparelho estiver numa TV.') +
        '</div></div>' + seg('tvui', [['auto', 'Automático'], ['on', 'Ligado'], ['off', 'Desligado']], d.tvui || 'auto') + '</div>' + (PC.tvOn() ? '<div class="li"><div><span>Fundo animado</span><div class="small" id="fundo-info">' + fundoTxt() + '</div></div>' + seg('fundo', [['auto', 'Automático'], ['on', 'Ligado'], ['off', 'Parado']], d.fundo || 'auto') + '</div>' : '') + '</div></section>' +
      (window.PicoApp ? '<section><h2 style="margin-bottom:.8rem">App Android</h2><div class="list glass"><div class="li"><div><span>Servidor</span><div class="small">' + esc(String(window.PicoApp.endereco() || '')) + '</div></div>' +
        '<button class="btn sm" data-appserver="1">Trocar</button></div>' + appVersaoHtml() + somTvHtml() + '</div></section>' : '') +
      '<section><h2 style="margin-bottom:.8rem">Música <span class="small">(da sua conta)</span></h2><div class="list glass">' +
      '<div class="li"><div><span>Música dos cartuchos no fundo</span><div class="small">Toca músicas dos jogos da biblioteca; começa no primeiro toque. Tocar no nome da música abre o jogo.</div></div><label class="switch"><input type="checkbox" id="mus"' + (p.music === false ? '' : ' checked') + ' aria-label="Música dos cartuchos no fundo"></label></div>' +
      '<div class="li"><div><span>Repetir cada música</span><div class="small">Quantas vezes a música toca antes de trocar sozinha. Música que não repete troca quando acaba.</div></div>' +
      '<div class="seg" id="mrep" role="group" aria-label="Repetir cada música">' + [[1, '1×'], [2, '2×'], [3, '3×'], [5, '5×'], [0, 'Sem parar']].map(function (o) {
        var cur = p.music_repeat === undefined ? 2 : p.music_repeat;
        return '<button data-mrep="' + o[0] + '" aria-pressed="' + (cur === o[0]) + '">' + o[1] + '</button>';
      }).join('') + '</div></div></div></section>' +
      '<section><h2 style="margin-bottom:.2rem">Controles na tela <span class="small">(só neste aparelho)</span></h2><p class="muted" style="margin:0 0 .8rem">Cada aparelho guarda o próprio estilo, tamanho e opacidade.</p><div class="list glass">' +
      '<div class="li"><span>Mostrar controles</span>' + seg('ctl', [['auto', 'Automático'], ['on', 'Ligado'], ['off', 'Desligado']], d.ctl) + '</div>' +
      '<div class="li"><span>Direcional</span>' + seg('stick', [['dpad', 'D-pad'], ['analog', 'Analógico']], d.stick) + '</div>' +
      '<div class="li"><div><span>Botões turbo</span><div class="small">Oᵗ e Xᵗ apertam sozinhos ~10 vezes por segundo enquanto você segura.</div></div>' + seg('turbo', [['off', 'Desligado'], ['add', 'O, X + turbo'], ['only', 'Só turbo']], d.turbo) + '</div>' +
      '<div class="li quebra"><div><span>Filtro de imagem</span><div class="small">Muda o visual do jogo: TV, só as linhas da TV, TV antiga com cor borrada e chuvisco, pixels arredondados (Suave HD capricha mais e pesa mais no celular), tela de portátil, Game Boy verde ou brilho nas partes claras.</div></div>' + seg('filter', [['none', 'Nenhum'], ['crt', 'CRT'], ['lines', 'Só linhas'], ['ntsc', 'TV antiga'], ['smooth', 'Suave'], ['xbr', 'Suave HD'], ['lcd', 'LCD'], ['gb', 'Game Boy'], ['bloom', 'Brilho']], d.filter) + '</div>' +
      '<div class="li"><span>Estilo</span>' + seg('style', [['transparente', 'Vidro transparente'], ['translucido', 'Vidro translúcido']], d.style) + '</div>' +
      '<div class="li"><span>Tamanho</span><input type="range" min="0.7" max="1.5" step="0.05" value="' + d.scale + '" data-range="scale" aria-label="Tamanho dos controles"></div>' +
      '<div class="li"><span>Opacidade</span><input type="range" min="0.3" max="1" step="0.05" value="' + d.opacity + '" data-range="opacity" aria-label="Opacidade dos controles"></div>' +
      '<div class="li"><div><span>Inverter O e X</span><div class="small">Troca os dois botões de lugar na tela.</div></div><label class="switch"><input type="checkbox" data-chk="swap"' + (d.swap ? ' checked' : '') + ' aria-label="Inverter O e X"></label></div>' +
      '<div class="li"><span>Vibração ao tocar</span><label class="switch"><input type="checkbox" data-chk="haptic"' + (d.haptic ? ' checked' : '') + ' aria-label="Vibração ao tocar"></label></div>' +
      '<div class="li"><div><span>Força da vibração</span><div class="small">Alguns celulares não sentem toques muito curtos.</div></div>' + seg('hapticMs', [['15', 'Leve'], ['30', 'Média'], ['60', 'Forte']], d.hapticMs) + '</div>' +
      '<div class="li"><div><span>Testar vibração</span><div class="small" id="hapt-res" role="status">Toque para o celular vibrar 3 vezes.</div></div><button class="btn" data-haptest>Testar</button></div>' +
      '<div class="li"><div><span>Atalho do controle para abrir o menu no jogo</span><div class="small">Fora do jogo: direcional move, A escolhe, B volta, LB e RB trocam de aba.</div></div>' +
      seg('menuKey', [['select_start', 'Select + Start'], ['home', 'Botão Home'], ['hold_select', 'Segurar Select']], d.menuKey) + '</div>' +
      '<div class="li"><div><span>Tela cheia no app instalado</span><div class="small">' + (P.installed() ? 'Entra sozinha no primeiro toque, sem a barra do celular.' : 'Vale quando o PicoCluster está instalado como app (agora está no navegador).') + '</div></div><label class="switch"><input type="checkbox" data-chk="autoFull"' + (d.autoFull !== false ? ' checked' : '') + ' aria-label="Tela cheia no app instalado"></label></div>' +
      '<div class="li"><div><span>Manter a tela acesa durante o jogo</span><div class="small">Útil jogando com controle, sem tocar na tela.</div></div><label class="switch"><input type="checkbox" data-chk="awake"' + (d.awake ? ' checked' : '') + ' aria-label="Manter a tela acesa durante o jogo"></label></div></div></section>' +
      '<section><h2 style="margin-bottom:.2rem">Controles físicos <span class="small">(só neste aparelho)</span></h2><p class="muted" style="margin:0 0 .8rem">O 1º controle é o jogador 1 e o 2º é o jogador 2. Se algum botão estiver trocado, configure os botões: fica salvo para esse modelo de controle.</p><div id="padlist"></div></section>' +
      '<section><h2 style="margin-bottom:.8rem">Minhas coleções</h2>' + (S.colls.length ? '<div class="list glass">' + S.colls.map(function (c) {
        return '<div class="li"><div><b>' + esc(c.name) + '</b> <span class="small">' + c.games.length + ' jogo(s)</span></div><div class="actions"><button class="btn sm" data-colren="' + c.id + '">Renomear</button><button class="btn sm" data-coldel="' + c.id + '">Apagar</button></div></div>';
      }).join('') + '</div>' : '<div class="empty glass">Nenhuma coleção ainda. Crie na aba Jogos ou na tela de um jogo.</div>') + '</section>' +
      '<section><h2 style="margin-bottom:.8rem">Conta</h2><form class="glass" id="pw" style="padding:16px;border-radius:var(--r-md)"><h3 style="margin-bottom:.7rem">Trocar senha</h3><div class="field"><label for="po">Senha atual</label><input id="po" type="password" autocomplete="current-password" required></div><div class="field"><label for="pn">Nova senha</label><input id="pn" type="password" autocomplete="new-password" required></div><div class="err" id="pe"></div><button class="btn primary" type="submit">Trocar senha</button></form>' +
      '<div class="actions" style="margin-top:12px"><a class="btn" href="/api/me/saves.zip">Baixar meus saves (ZIP)</a><button class="btn danger" id="out">Sair</button></div></section>';
    refreshPads();
  }

  /* ---------- controles fisicos: lista em Ajustes, assistente para configurar botoes, jogadores ---------- */
  /* botoes do PICO-8 sao O (bolinha) e X, nao A e B: desenhados em SVG para ficarem iguais em qualquer aparelho */
  var PICO_GLYPH = window.PICO_GLYPH = { o: '<svg class="pg" viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="7.2"/></svg>',
    x: '<svg class="pg" viewBox="0 0 24 24" aria-hidden="true"><path d="M6.6 6.6l10.8 10.8M17.4 6.6L6.6 17.4"/></svg>' };
  var PAD_STEPS = [['up', 'Cima', '▲'], ['down', 'Baixo', '▼'], ['left', 'Esquerda', '◀'], ['right', 'Direita', '▶'],
    ['o', 'Botão 🅾️ (O do PICO-8; confirma nos menus)', 'O'], ['x', 'Botão ❎ (X do PICO-8; volta nos menus)', 'X'],
    ['ot', 'Turbo 🅾️ (aperta sozinho; LT no padrão)', 'Oᵗ', 1], ['xt', 'Turbo ❎ (aperta sozinho; RT no padrão)', 'Xᵗ', 1],
    ['start', 'Start (pausa)', '▶︎'], ['select', 'Select', '⧉', 1], ['lb', 'LB (aba anterior)', 'LB', 1], ['rb', 'RB (próxima aba)', 'RB', 1], ['home', 'Home', '⌂', 1]];
  function padListHtml() {
    var pads = window.PicoPads.list(), P = window.PicoPlayer;
    if (!pads.length) return '<div class="empty glass small">Nenhum controle conectado. Ligue o controle e aperte qualquer botão nele (o navegador só mostra o controle depois de um botão apertado).</div>';
    return '<div class="list glass">' + pads.map(function (gp, i) {
      var cus = window.PicoPads.custom(gp);
      return '<div class="li"><div><span class="pl-tag">J' + (i + 1) + '</span> <b>' + esc(window.PicoPads.name(gp)) + '</b><div class="small">' + (cus ? 'Botões configurados neste aparelho' : 'Botões no padrão') + '</div></div>' +
        '<div class="actions"><button class="btn sm primary" data-padcfg="' + gp.index + '">Configurar botões</button><button class="btn sm" data-padtest="' + gp.index + '">Testar</button>' + (cus ? '<button class="btn sm" data-padreset="' + gp.index + '">Voltar ao padrão</button>' : '') + '</div></div>';
    }).join('') + (pads.length >= 2 ? '<div class="li"><span>Trocar jogador 1 e jogador 2</span><label class="switch"><input type="checkbox" id="padswap"' + (P.dev.swapPlayers ? ' checked' : '') + ' aria-label="Trocar jogador 1 e jogador 2"></label></div>' : '') + '</div>';
  }
  function refreshPads() { var el = $('#padlist'); if (el) el.innerHTML = padListHtml(); if (PC.hmOpen()) { if (PC.HM.page === 'main') PC.tilesMenu(); else if (PC.HM.page === 'players') $('#hm-body').innerHTML = PC.pageHtml('players'); } }
  ['gamepadconnected', 'gamepaddisconnected'].forEach(function (ev) { window.addEventListener(ev, function () { setTimeout(refreshPads, 50); }); });
  function gpByIndex(ix) { var gps = navigator.getGamepads ? navigator.getGamepads() : []; for (var i = 0; i < gps.length; i++) if (gps[i] && gps[i].index === ix) return gps[i]; return null; }
  /* Assistente: pede um botao por vez. Le o controle escolhido; vale o que MUDOU em relacao a como ele estava parado (alguns
     gatilhos ficam em -1 parados). Espera soltar antes do proximo. Os opcionais tem "Pular" (fica o padrao). */
  function padWizard(ix) {
    var gp0 = gpByIndex(ix); if (!gp0) return;
    var id = gp0.id, rec = {}, step = 0, base = null, waitRelease = true, raf = 0;
    window.__padWizard = true;
    var md = document.createElement('div'); md.className = 'modal'; md.id = 'padwiz';
    md.innerHTML = '<div class="box glass glass-thick" role="dialog" aria-label="Configurar botões"><div class="eyebrow">' + esc(window.PicoPads.name(gp0)) + '</div><h2 style="margin:.2rem 0 .8rem">Configurar botões</h2>' +
      '<div class="pw-dots" aria-hidden="true">' + PAD_STEPS.map(function () { return '<i></i>'; }).join('') + '</div>' +
      '<div class="pw-ask"><span class="pw-key"></span><div><div class="small">Aperte no controle:</div><div class="pw-name"></div></div></div>' +
      '<div class="actions" style="margin-top:1rem"><button class="btn" id="pw-skip">Pular</button><button class="btn" id="pw-cancel" data-navback>Cancelar</button></div></div>';
    document.body.appendChild(md);
    var keyWait = 0;
    function snap(gp) { return { b: gp.buttons.map(function (x) { return x.pressed || x.value > 0.5; }), a: gp.axes.slice(), k: Object.assign({}, window.PicoPads.keys()) }; }
    function show() {
      var st = PAD_STEPS[step];
      $('.pw-key', md).textContent = st[2]; $('.pw-name', md).textContent = st[1] + (st[3] ? ' (opcional)' : '');
      $('#pw-skip', md).style.display = st[3] ? '' : 'none';
      $$('.pw-dots i', md).forEach(function (d, i) { d.className = i < step ? 'done' : i === step ? 'cur' : ''; });
    }
    function finish(save) {
      cancelAnimationFrame(raf); md.remove(); setTimeout(function () { window.__padWizard = false; }, 300);
      if (save) { window.PicoPads.saveMap(id, rec); toast('Botões configurados para este controle.'); }
      refreshPads();
    }
    function next() { step++; waitRelease = true; if (step >= PAD_STEPS.length) return finish(true); show(); }
    function tick() {
      var gp = gpByIndex(ix); if (!gp) { toast('O controle desconectou.'); return finish(false); }
      var now = snap(gp);
      if (!base) base = now;
      var changed = null;
      now.b.forEach(function (p, i) { if (p && !base.b[i] && !changed) changed = { b: i }; });
      if (!changed) now.a.forEach(function (v, i) { var d = v - (base.a[i] || 0); if (Math.abs(d) > 0.6 && !changed) changed = { a: i, s: d > 0 ? 1 : -1 }; });
      // botao que so chega pelo app Android (o navegador nao ve): vale se o navegador continuar sem ver nada por uns quadros
      if (!changed) Object.keys(now.k).forEach(function (k) { if (!base.k[k] && !changed) changed = { k: k }; });
      if (changed && changed.k && !waitRelease) { if (++keyWait < 4) changed = null; } else keyWait = 0;
      if (waitRelease) { if (!changed) waitRelease = false; }
      else if (changed) { rec[PAD_STEPS[step][0]] = [changed]; window.PicoPlayer.buzzTap && window.PicoPlayer.buzzTap(); next(); }
      raf = requestAnimationFrame(tick);
    }
    $('#pw-skip', md).onclick = function () { next(); };
    $('#pw-cancel', md).onclick = function () { finish(false); };
    show(); raf = requestAnimationFrame(tick);
  }

  /* Testar controle: mostra ao vivo o que chega de cada botao (pelo navegador e pelo app Android). Serve para achar botao que
     nao chega ou que fica apertado sozinho. O controle nao navega aqui (todo botao e teste): sair segurando B ou em Fechar. */
  var APP_ULTIMA = '2.1';   // versao do APK que o servidor entrega em /app.apk
  function appVersaoHtml() {
    var v = window.PicoApp.versao ? String(window.PicoApp.versao()) : '1.0', velho = verMenor(v, APP_ULTIMA);
    return '<div class="li" id="appver"><div><span>Versão do app</span><div class="small">' + esc(v) + (velho ? ' · tem versão nova (' + APP_ULTIMA +
      '): instale de novo pelo Downloader com o endereço ' + esc(location.origin) + '/app.apk' : ' (a mais nova)') + '</div></div></div>' +
      (window.PicoApp.tv && window.PicoApp.tv() ? '<div class="li" id="apptv"><div><span>App novo para TV</span><div class="small">Mais leve, sem navegador. Instale pelo Downloader com o endereço ' + esc(location.origin) + '/tv.apk. Os dois podem ficar instalados.</div></div></div>' : '');
  }
  /* Som dos jogos na TV (somfila.js): Fila (padrao) ou Normal. Mostra o que aconteceu no ultimo jogo, para comparar. */
  function somTvHtml() {
    var A = window.PicoApp; if (!(A.tv && A.tv())) return '';
    var m = localStorage.getItem('pc.tvsom') === 'normal' ? 'normal' : 'fila', inf = null;
    try { inf = JSON.parse(localStorage.getItem('pc.tvsom.info') || 'null'); } catch (e) { inf = null; }
    var txt = m === 'fila' ? 'Fila: o som fica pronto um pouco antes, para não picotar (sai uma fração de segundo atrasado).' : 'Normal: como no celular e no PC.';
    var N = window.PicoPlayer.nativo, nat = '';
    if (N.existe()) nat = '<div class="li"><div><span>Emulador na TV</span><div class="small">Nativo: o jogo roda direto na TV, sem o navegador no meio, no FAKE-08 (ou no PICO-8 oficial, se você escolher na ficha). Página: como no PC, no emulador escolhido na ficha.</div></div>' +
      '<div class="seg" role="group" aria-label="Emulador na TV">' + [['on', 'Nativo'], ['off', 'Página']].map(function (o) { return '<button data-natseg="' + o[0] + '" aria-pressed="' + (N.ligado() === (o[0] === 'on')) + '">' + o[1] + '</button>'; }).join('') + '</div></div>';
    if (inf && inf.modo === 'oficial') txt = 'Fila ou Normal só valem para jogos abertos pela página. Último jogo (PICO-8 ' + inf.ver + ' nativo): ' + inf.fps + ' imagens por segundo · ' + (inf.faltas ? 'o som faltou ' + inf.faltas + (inf.faltas > 1 ? ' vezes' : ' vez') : 'nenhuma falha no som') +
      ' · processador ' + inf.carga + '% ocupado.';
    else if (inf && inf.modo === 'nativo') txt = 'Fila ou Normal só valem para jogos abertos pela página. Último jogo (emulador nativo): velocidade ' + inf.vel + '% · ' + (inf.faltas ? 'o som faltou ' + inf.faltas + (inf.faltas > 1 ? ' vezes' : ' vez') : 'nenhuma falha no som') +
      ' · emulador ocupado ' + inf.carga + '% do tempo · quadro mais pesado ' + inf.pior + ' ms.';
    else if (inf && inf.nucleo) txt += ' Último jogo (emulador aberto): velocidade ' + inf.vel + '% · ' + (inf.faltas ? 'o som faltou ' + inf.faltas + (inf.faltas > 1 ? ' vezes' : ' vez') : 'nenhuma falha no som') +
      ' · emulador ocupado ' + inf.carga + '% do tempo' + (inf.modo === 'separado' ? '' : ' · sem linha separada') + '.';
    else if (inf && m === 'fila') txt += ' Último jogo: ' + (inf.faltas ? 'o som faltou ' + inf.faltas + (inf.faltas > 1 ? ' vezes' : ' vez') : 'nenhuma falha no som') + ' · folga de ' + inf.folga + ' ms' +
      (inf.fps ? ' · ' + inf.fps + ' quadros por segundo' : '') + (inf.espera ? ' · maior travada de ' + inf.espera + ' ms' : '') + ' · som usa ' + (inf.carga || 0) + '% do tempo' + (inf.leve ? ' · modo leve' : ' · modo normal') + '.';
    return nat + '<div class="li"><div><span>Som dos jogos</span><div class="small" id="tvsom-info">' + esc(txt) + '</div></div>' +
      '<div class="seg" id="tvsom" role="group" aria-label="Som dos jogos">' + [['fila', 'Fila'], ['normal', 'Normal']].map(function (o) {
        return '<button data-tvsom="' + o[0] + '" aria-pressed="' + (m === o[0]) + '">' + o[1] + '</button>'; }).join('') + '</div></div>';
  }
  function verMenor(a, b) { a = String(a).split('.').map(Number); b = b.split('.').map(Number);
    for (var i = 0; i < 3; i++) { var x = a[i] || 0, y = b[i] || 0; if (x !== y) return x < y; } return false; }
  var PT_NAMES = ['A', 'B', 'X', 'Y', 'LB', 'RB', 'LT', 'RT', 'Select', 'Start', 'L3', 'R3', '▲', '▼', '◀', '▶', 'Home'];
  function padTest(ix) {
    var gp0 = gpByIndex(ix); if (!gp0) return;
    window.__padWizard = true;
    var A = window.PicoApp, appV = A && A.versao ? String(A.versao()) : '', raf = 0, holdB = 0;
    var md = document.createElement('div'); md.className = 'modal'; md.id = 'padtest';
    md.innerHTML = '<div class="box glass glass-thick" role="dialog" aria-label="Testar controle"><div class="eyebrow">' + esc(window.PicoPads.name(gp0)) + '</div>' +
      '<h2 style="margin:.2rem 0 .3rem">Testar controle</h2><p class="small muted" style="margin:0 0 .8rem">Aperte cada botão: ele acende quando chega. Para sair, segure B ou toque em Fechar.</p>' +
      '<div class="pt-grid" id="pt-b"></div><div class="pt-ax small" id="pt-a"></div><div class="pt-n small" id="pt-n"></div>' +
      '<div class="actions" style="margin-top:1rem"><button class="btn" id="pt-close" data-navback>Fechar</button></div></div>';
    document.body.appendChild(md);
    function close() { cancelAnimationFrame(raf); md.remove(); setTimeout(function () { window.__padWizard = false; }, 300); }
    $('#pt-close', md).onclick = close;
    function tick() {
      if (!md.isConnected) return;
      var gp = gpByIndex(ix); if (!gp) { toast('O controle desconectou.'); return close(); }
      var n = Math.max(17, gp.buttons.length), h = '';
      for (var i = 0; i < n; i++) {
        var bt = gp.buttons[i], v = bt ? (bt.pressed ? 1 : bt.value) : -1;
        h += '<span class="pt-b' + (v < 0 ? ' off' : v > 0.5 ? ' on' : v > 0.05 ? ' half' : '') + '">' + (PT_NAMES[i] || '#' + i) + '<i>' + i + '</i></span>';
      }
      $('#pt-b', md).innerHTML = h;
      $('#pt-a', md).textContent = 'Eixos: ' + (gp.axes.length ? gp.axes.map(function (a, i) { return i + ': ' + a.toFixed(2); }).join(' · ') : 'nenhum') +
        ' · mapa: ' + (gp.mapping || 'próprio do controle');
      var NL = window.PicoPads.lastKey(), down = Object.keys(window.PicoPads.keys());
      $('#pt-n', md).textContent = !A ? 'Fora do app Android: aqui só aparece o que o navegador vê.' :
        (verMenor(appV, '1.3') ? 'App Android ' + appV + ': atualize para o 1.3 (Ajustes > App Android) para ver as teclas que o Android manda.' :
        'Pelo app Android: ' + (NL.code ? 'último ' + NL.name + ' (' + NL.code + ')' : 'nada ainda') + (down.length ? ' · apertados: ' + down.map(function (k) { return k.slice(1); }).join(', ') : ''));
      var b1 = gp.buttons[1]; holdB = b1 && b1.pressed ? holdB + 1 : 0;
      if (holdB > 90) return close();
      raf = requestAnimationFrame(tick);
    }
    raf = requestAnimationFrame(tick);
  }

  /* usado pelos outros arquivos */
  PC.PICO_GLYPH = PICO_GLYPH; PC.gpByIndex = gpByIndex; PC.padWizard = padWizard; PC.padTest = padTest; PC.refreshPads = refreshPads; PC.viewSettings = viewSettings;
})(window.PC = window.PC || {});
