/* PicoCluster - player: jogo (iframe com o HTML exportado pelo PICO-8), saves no servidor e controles de vidro.
   Visual segue PICOCLUSTER_CHECKLIST.md e APPLE.md. */
(function () {
  'use strict';
  var BTN = { L: 1, R: 2, U: 4, D: 8, O: 16, X: 32, MENU: 64 };
  var DEV_KEY = 'pc.dev';
  var DEFAULT_DEV = { ctl: 'auto', style: 'transparente', scale: 1, opacity: 0.9, swap: false, haptic: true, hapticMs: 30, awake: true, autoFull: true, stick: 'dpad', turbo: 'off', menuKey: 'select_start', filter: 'none', swapPlayers: false, tvui: 'auto', fundo: 'auto' };

  function loadDev() {
    try { return Object.assign({}, DEFAULT_DEV, JSON.parse(localStorage.getItem(DEV_KEY) || '{}')); } catch (e) { return Object.assign({}, DEFAULT_DEV); }
  }
  function saveDev(d) { try { localStorage.setItem(DEV_KEY, JSON.stringify(d)); } catch (e) { /* sem armazenamento: so nesta sessao */ } }

  /* ---------- IndexedDB (IDBFS do Emscripten, montado em /user_data) ---------- */
  function b64enc(u8) {
    var s = '', CH = 0x8000;
    for (var i = 0; i < u8.length; i += CH) s += String.fromCharCode.apply(null, u8.subarray(i, i + CH));
    return btoa(s);
  }
  function b64dec(b) {
    var s = atob(b), u = new Uint8Array(s.length);
    for (var i = 0; i < s.length; i++) u[i] = s.charCodeAt(i);
    return u;
  }
  function reqP(r) { return new Promise(function (ok, no) { r.onsuccess = function () { ok(r.result); }; r.onerror = function () { no(r.error); }; }); }
  function listDbs() {
    if (!indexedDB.databases) return Promise.resolve(null);
    return indexedDB.databases().then(function (l) { return l.map(function (d) { return d.name; }); });
  }
  function openDb(name, version) {
    return new Promise(function (ok, no) {
      var r = version ? indexedDB.open(name, version) : indexedDB.open(name);
      r.onupgradeneeded = function () {
        var db = r.result;
        if (!db.objectStoreNames.contains('FILE_DATA')) {
          var st = db.createObjectStore('FILE_DATA');
          st.createIndex('timestamp', 'timestamp', { unique: false });
        }
      };
      r.onsuccess = function () { ok(r.result); };
      r.onerror = function () { no(r.error); };
      r.onblocked = function () { no(new Error('bloqueado')); };
    });
  }
  function snapshotDb(name) {
    return openDb(name).then(function (db) {
      if (!db.objectStoreNames.contains('FILE_DATA')) { db.close(); return null; }
      return new Promise(function (ok, no) {
        var out = [], tx = db.transaction('FILE_DATA', 'readonly'), st = tx.objectStore('FILE_DATA');
        var c = st.openCursor();
        c.onsuccess = function () {
          var cur = c.result;
          if (!cur) return;
          var v = cur.value || {};
          out.push({ path: String(cur.key), mode: v.mode, timestamp: v.timestamp instanceof Date ? v.timestamp.getTime() : (v.timestamp || 0),
            b64: v.contents ? b64enc(new Uint8Array(v.contents.buffer ? v.contents.buffer.slice(v.contents.byteOffset, v.contents.byteOffset + v.contents.byteLength) : v.contents)) : null });
          cur.continue();
        };
        tx.oncomplete = function () { db.close(); ok(out); };
        tx.onerror = function () { db.close(); no(tx.error); };
      });
    });
  }
  /** Le todos os bancos com FILE_DATA. Devolve {db, files} ou null se nao houver nada. */
  function snapshotAll() {
    return listDbs().then(function (names) {
      if (!names) return null;
      var chain = Promise.resolve({ db: '', files: [] });
      names.forEach(function (n) {
        chain = chain.then(function (acc) {
          return snapshotDb(n).then(function (files) {
            if (files && files.length) { if (!acc.db) acc.db = n; files.forEach(function (f) { f.db = n; acc.files.push(f); }); }
            return acc;
          }).catch(function () { return acc; });
        });
      });
      return chain.then(function (acc) { return acc.files.length ? acc : null; });
    });
  }
  /** Apaga os bancos FILE_DATA (isola um jogo do outro) e restaura o save do servidor. */
  function wipeAndRestore(save) {
    return listDbs().then(function (names) {
      names = names || [];
      return Promise.all(names.map(function (n) {
        return openDb(n).then(function (db) {
          var has = db.objectStoreNames.contains('FILE_DATA');
          db.close();
          if (!has) return;
          return new Promise(function (ok) {
            var r = indexedDB.deleteDatabase(n);
            r.onsuccess = r.onerror = r.onblocked = function () { ok(); };
          });
        }).catch(function () {});
      }));
    }).then(function () {
      if (!save || !save.files || !save.files.length) return;
      var byDb = {};
      save.files.forEach(function (f) { var n = f.db || save.db || '/user_data'; (byDb[n] = byDb[n] || []).push(f); });
      return Promise.all(Object.keys(byDb).map(function (n) {
        return openDb(n, 21).then(function (db) {
          return new Promise(function (ok, no) {
            var tx = db.transaction('FILE_DATA', 'readwrite'), st = tx.objectStore('FILE_DATA');
            byDb[n].forEach(function (f) {
              var v = { timestamp: new Date(f.timestamp || Date.now()), mode: f.mode };
              if (f.b64 !== null && f.b64 !== undefined) v.contents = b64dec(f.b64);
              st.put(v, f.path);
            });
            tx.oncomplete = function () { db.close(); ok(); };
            tx.onerror = function () { db.close(); no(tx.error); };
          });
        });
      }));
    });
  }

  /* ---------- tela sempre acesa durante o jogo ----------
     Wake Lock (so em https/localhost). Em http (caso do PicoCluster no Tailscale) usa um video mudo de 2x2 px em loop,
     a mesma tecnica do NoSleep.js: navegadores nao apagam a tela enquanto um video toca. */
  var Awake = { want: false, lock: null, vid: null, mode: '' };
  Awake.video = function () {
    var el = document.getElementById('player');
    if (!Awake.vid) {
      var v = document.createElement('video');
      v.muted = true; v.loop = true; v.playsInline = true; v.setAttribute('playsinline', ''); v.setAttribute('muted', '');
      v.setAttribute('aria-hidden', 'true'); v.className = 'awake';
      v.innerHTML = '<source src="/static/awake.webm" type="video/webm"><source src="/static/awake.mp4" type="video/mp4">';
      el.appendChild(v); Awake.vid = v;
    }
    var pr = Awake.vid.play();
    if (pr && pr.then) pr.then(function () { if (Awake.want) Awake.mode = 'video'; }).catch(function () { Awake.mode = 'indisponivel'; });
  };
  Awake.acquire = function () {
    if (!Awake.want || document.visibilityState !== 'visible') return;
    if (navigator.wakeLock && window.isSecureContext) {
      if (Awake.lock) return;
      navigator.wakeLock.request('screen').then(function (l) {
        if (!Awake.want) { l.release(); return; }
        Awake.lock = l; Awake.mode = 'wakelock';
        l.addEventListener('release', function () { Awake.lock = null; });
      }).catch(function () { Awake.video(); });
    } else {
      Awake.video();
    }
  };
  Awake.start = function () { Awake.want = !!P.dev.awake; if (Awake.want) Awake.acquire(); };
  Awake.stop = function () {
    Awake.want = false; Awake.mode = '';
    if (Awake.lock) { try { Awake.lock.release(); } catch (e) { /* ok */ } Awake.lock = null; }
    if (Awake.vid) { Awake.vid.pause(); Awake.vid.remove(); Awake.vid = null; }
  };
  document.addEventListener('visibilitychange', function () { if (document.visibilityState === 'visible' && P.on) Awake.acquire(); });

  /* ---------- o player ---------- */
  var P = {
    dev: loadDev(), game: null, api: null, frame: null, on: false, timers: [], lastHash: '', serverStamp: 0,
    mask: 0, pad: { dir: 0, a: false, b: false }, padActive: false, menuOpen: false, lastSeen: 0, onExit: null
  };

  P.init = function (api, toast) {
    P.api = api;
    P.toast = function (m) { if (P.nat && P.on && !P.paused && window.PicoNativo) window.PicoNativo.aviso(String(m)); else toast(m); };   // jogando no nativo a pagina nao aparece
  };

  /* ---------- emulador nativo do app Android (TV box) ----------
     O jogo roda no app, fora do navegador (static/nativo.js). Na TV e o padrao de todos os jogos; quem escolhe outro emulador na
     ficha muda so NESTA TV (pc.nat.jogos), sem mexer na escolha da conta para o PC e o celular. */
  var NAT = { info: null };
  function natInfo() {
    if (NAT.info) return NAT.info;
    try { NAT.info = window.PicoNativo && naTV() ? JSON.parse(window.PicoNativo.info()) : { ok: false }; } catch (e) { NAT.info = { ok: false }; }
    return NAT.info;
  }
  function natJogos(id, core) {
    var j = {}; try { j = JSON.parse(localStorage.getItem('pc.nat.jogos') || '{}') || {}; } catch (e) { j = {}; }
    if (id) { if (core) j[id] = core; else delete j[id]; try { localStorage.setItem('pc.nat.jogos', JSON.stringify(j)); } catch (e) { /* ok */ } }
    return j;
  }
  P.nativo = {
    existe: function () { return !!natInfo().ok; },
    ligado: function () { return !!natInfo().ok && localStorage.getItem('pc.nat') !== 'off'; },
    liga: function (on) { try { localStorage.setItem('pc.nat', on ? 'on' : 'off'); } catch (e) { /* ok */ } },
    /* o PICO-8 oficial de ARM (como o do PocketCHIP) roda no app; devolve a versao, ou '' se este emulador abre pela pagina */
    oficial: function (core) { return core && natInfo().ok && natInfo().oficial && !NAT.ruim && P.p8arm && P.p8arm[core] || ''; },
    core: function (id) { return natJogos()[id] || 'fake08'; },               // o emulador deste jogo nesta TV
    escolhe: function (id, core) { natJogos(id, core === 'fake08' ? '' : core); },
    caiu: function () { var c = natInfo().caiu || ''; natInfo().caiu = ''; return c; }
  };
  P.natFalhou = function (msg) {   // o app nao conseguiu: abre pela pagina, como antes
    if (!P.on || !P.nat) return;
    if (P.oficial) {      // o oficial nao abriu aqui: ate fechar o app, ele abre pela pagina
      NAT.ruim = msg; var jogo = P.game, volta = P.onExit; if (window.PicoNativo) window.PicoNativo.fecha();
      if (P.toast) P.toast('O PICO-8 nativo não abriu (' + msg + '); abrindo pela página.');
      return P.stop(true).then(function () { P.start(jogo, volta); });
    }
    P.nat = false; P.frame.src = '/frame/core.html?core=' + encodeURIComponent(P.core) + '&g=' + encodeURIComponent(P.game.id);
    requestAnimationFrame(pollPads); if (P.toast) P.toast('O emulador nativo não abriu este jogo (' + msg + '); abrindo pela página.');
  };
  /* recados do app: 'menu' = apertou o atalho ou Voltar no jogo; 'saiu' = foi para outro app (Home da TV) */
  window.__pcNat = function (ev, codigo, viu, queixa) {
    if (!P.on || !P.nat) return;
    if (ev === 'acabou') {      // o PICO-8 oficial fechou: por conta propria (1000, "SHUTDOWN" no menu dele) ou caiu
      if (codigo !== 1000 && !viu) return P.natFalhou('código ' + codigo + (queixa ? ': ' + String(queixa).slice(-160) : ''));
      P.saindo = true; P.paused = true;
      return P.stop(false).then(function () { if (codigo !== 1000) P.toast('O PICO-8 nativo fechou sozinho (código ' + codigo + '). O save do jogo foi guardado.'); });
    }
    var c = coreApi(); if (c) c.parou();
    window.__navEspera = true;      // o botao que abriu o menu ainda esta apertado: so vale depois de solto
    if (P.natMenu) P.natMenu();
    if (ev === 'saiu') (P.hasStates() ? P.saveState('auto') : Promise.resolve()).catch(function () {}).then(function () { return flushSave(false); });
  };

  P.diz = function (t) { status(t, true); };      // nativo.js: "Baixando o PICO-8..."

  P.applyDev = function () {
    var d = P.dev, el = document.getElementById('player');
    if (!el) return;
    el.style.setProperty('--scale', d.scale);
    el.style.setProperty('--op', d.opacity);
    el.classList.remove('st-transparente', 'st-translucido');
    el.classList.add('st-' + d.style);
    el.classList.toggle('pad-analog', d.stick === 'analog');
    var show = d.ctl === 'on' || (d.ctl === 'auto' && !P.padActive && (('ontouchstart' in window) || navigator.maxTouchPoints > 0));
    document.documentElement.classList.toggle('nopad', !show);
    // como no teclado do PICO-8 (Z = O fica a esquerda do X): botao da direita = X, da esquerda = O (bolinha) - pedido do Igor 21/12.
    // "Inverter O e X" troca.
    var G = window.PICO_GLYPH, A = el.querySelector('.btnab.A'), B = el.querySelector('.btnab.B');
    if (G && A && B) { A.innerHTML = d.swap ? G.o : G.x; B.innerHTML = d.swap ? G.x : G.o; A.setAttribute('aria-label', d.swap ? 'Botão O' : 'Botão X'); B.setAttribute('aria-label', d.swap ? 'Botão X' : 'Botão O'); }
    var At = el.querySelector('.btnab.At'), Bt = el.querySelector('.btnab.Bt');
    if (G && At && Bt) { At.innerHTML = (d.swap ? G.o : G.x) + '<sup>t</sup>'; Bt.innerHTML = (d.swap ? G.x : G.o) + '<sup>t</sup>'; }
    el.classList.toggle('turbo-add', d.turbo === 'add');
    el.classList.toggle('turbo-only', d.turbo === 'only');
    saveDev(d);
    if (P.on) { if (d.awake && !Awake.want) Awake.start(); else if (!d.awake && Awake.want) Awake.stop(); }
    if (P.on && window.PicoFilters && window.PicoFilters.mode() !== d.filter) P.applyFilter();
  };

  function win() { try { return P.frame && P.frame.contentWindow; } catch (e) { return null; } }

  function writeButtons() {
    var w = win(); if (!w || !w.pico8_buttons) return;
    var d = P.dev, bits = 0;
    bits |= P.pad.dir;
    // botao da direita (vermelho) = X, da esquerda (azul) = O, como no teclado do PICO-8; "Inverter O e X" troca
    if (P.pad.a) bits |= d.swap ? BTN.O : BTN.X;
    if (P.pad.b) bits |= d.swap ? BTN.X : BTN.O;
    // turbo: enquanto segura, liga e desliga sozinho (~10 vezes por segundo)
    if (P.pad.at && P.turboPhase) bits |= d.swap ? BTN.O : BTN.X;
    if (P.pad.bt && P.turboPhase) bits |= d.swap ? BTN.X : BTN.O;
    if (P.pad.st) bits |= BTN.MENU;   // Start: segura enquanto o dedo esta no botao (jogos que leem btn(6) e o menu de pausa)
    P.touchBits = bits;
    flushBits();
  }
  /* Junta toque (jogador 1) e controles fisicos (jogador 1, 2...) e escreve em pico8_buttons[jogador]. Cada fonte guarda o que
     escreveu da ultima vez (P.written) para soltar so o que era dela. */
  function flushBits() {
    if (P.nat) return;   // no nativo quem le o controle e o app
    var w = win(); if (!w || !w.pico8_buttons) return;
    var n = Math.max(1, P.padBits.length);
    for (var s = 0; s < Math.max(n, P.written.length); s++) {
      var bits = (s === 0 ? P.touchBits : 0) | (P.padsBlocked ? 0 : (P.padBits[s] || 0));
      var cur = w.pico8_buttons[s] | 0;
      w.pico8_buttons[s] = (cur & ~(P.written[s] || 0)) | bits;
      P.written[s] = bits;
    }
  }
  /* vibracao curta ao tocar (checklist: 10-15 ms). Android: Vibration API. iPhone (Safari nao tem Vibration API): no iOS 18+ tocar
     num <input type=checkbox switch> gera um toque haptico do sistema; usamos um escondido. Se o aparelho bloquear, avisa uma vez. */
  var hapticWarned = false, iosSwitch = null;
  function isIOS() { return /iPad|iPhone|iPod/.test(navigator.userAgent) || (navigator.platform === 'MacIntel' && navigator.maxTouchPoints > 1); }
  function warnHaptic(msg) { if (!hapticWarned) { hapticWarned = true; if (P.toast) P.toast(msg); } }
  function iosTick() {
    if (!iosSwitch) {
      var l = document.createElement('label'), i = document.createElement('input');
      l.setAttribute('aria-hidden', 'true'); l.className = 'ios-haptic';
      i.type = 'checkbox'; i.setAttribute('switch', ''); i.tabIndex = -1;
      l.appendChild(i); document.body.appendChild(l); iosSwitch = l;
    }
    iosSwitch.click();
  }
  function buzz() {
    if (!P.dev.haptic) return;
    if (navigator.vibrate) {
      var ok = false;
      try { ok = navigator.vibrate(+P.dev.hapticMs || 30); } catch (e) { ok = false; }   // 12 ms era curto demais para alguns motores (Moto G56)
      if (ok === false) warnHaptic('A vibração foi bloqueada pelo celular ou navegador (modo silencioso, economia de bateria ou "vibração ao tocar" desligada).');
      return;
    }
    if (isIOS()) { iosTick(); return; }
    warnHaptic('Este navegador não tem vibração.');
  }
  /* D-pad de verdade nao afunda inteiro: inclina so para o lado (ou canto) apertado, e esse braco escurece */
  function tiltDpad(dp, dir) {
    var core = dp.querySelector('.dp-core'), x = (dir & BTN.R ? 1 : 0) - (dir & BTN.L ? 1 : 0), y = (dir & BTN.D ? 1 : 0) - (dir & BTN.U ? 1 : 0);
    core.style.transform = dir ? 'perspective(420px) rotateX(' + (-y * 11) + 'deg) rotateY(' + (x * 11) + 'deg)' : '';
    dp.style.setProperty('--sx', (50 + x * 36) + '%'); dp.style.setProperty('--sy', (50 + y * 36) + '%');
    dp.classList.toggle('pressed', !!dir);
  }
  P.tiltDpad = tiltDpad;
  function tap(bit) {
    P.touchBits |= bit; flushBits();
    setTimeout(function () { P.touchBits &= ~bit; flushBits(); }, 120);
  }

  function dirFromPoint(el, x, y) {
    var r = el.getBoundingClientRect();
    return dirFromVector(x - (r.left + r.width / 2), y - (r.top + r.height / 2), r.width * 0.12);
  }
  /* 8 direcoes a partir de um vetor (dx, dy), com zona morta; diagonais em faixas de 45 graus */
  function dirFromVector(dx, dy, dead) {
    var dist = Math.sqrt(dx * dx + dy * dy), bits = 0;
    if (dist < dead) return 0;
    var ang = Math.atan2(dy, dx) * 180 / Math.PI; // 0 = direita, 90 = baixo
    if (ang > -67.5 && ang < 67.5) bits |= BTN.R;
    if (ang > 112.5 || ang < -112.5) bits |= BTN.L;
    if (ang > 22.5 && ang < 157.5) bits |= BTN.D;
    if (ang < -22.5 && ang > -157.5) bits |= BTN.U;
    return bits;
  }

  /* turbo ~10 Hz: 50 ms apertado, 50 ms solto (o PICO-8 roda a 30/60 quadros, entao cada toque e visto como um aperto novo) */
  var turboTimer = 0;
  function turboStart() {
    if (turboTimer) return;
    P.turboPhase = true;
    turboTimer = setInterval(function () { P.turboPhase = !P.turboPhase; writeButtons(); }, 50);
  }
  function turboStop() {
    if (P.pad.at || P.pad.bt) return;
    clearInterval(turboTimer); turboTimer = 0; P.turboPhase = false;
  }
  function wireControls(root) {
    var dp = root.querySelector('.dpad'), ptrs = {};
    function dpMove(e) {
      if (!(e.pointerId in ptrs)) return;
      var nd = dirFromPoint(dp, e.clientX, e.clientY);
      if (nd !== P.pad.dir) { if (nd) buzz(); P.pad.dir = nd; writeButtons(); tiltDpad(dp, nd); }
    }
    dp.addEventListener('pointerdown', function (e) { e.preventDefault(); dp.setPointerCapture(e.pointerId); ptrs[e.pointerId] = 1; dp.classList.add('on'); dpMove(e); });
    dp.addEventListener('pointermove', dpMove);
    function dpUp(e) { delete ptrs[e.pointerId]; dp.classList.remove('on'); P.pad.dir = 0; writeButtons(); tiltDpad(dp, 0); }
    dp.addEventListener('pointerup', dpUp); dp.addEventListener('pointercancel', dpUp);
    /* analogico: o botao segue o dedo 1:1 (limitado ao raio) e volta ao centro com mola ao soltar (APPLE.md 2, 3 e 4) */
    var st = root.querySelector('.stick'), knob = st.querySelector('.st-knob'), sp = null, back = null;
    function stMove(e) {
      if (!sp || e.pointerId !== sp.id) return;
      var dx = e.clientX - sp.cx, dy = e.clientY - sp.cy, d = Math.sqrt(dx * dx + dy * dy), max = sp.r * 0.48;
      if (d > max) { dx = dx * max / d; dy = dy * max / d; }
      knob.style.transform = 'translate(' + dx + 'px,' + dy + 'px)';
      var nd = dirFromVector(dx, dy, max * 0.35);
      if (nd !== P.pad.dir) { if (nd) buzz(); P.pad.dir = nd; writeButtons(); }
    }
    st.addEventListener('pointerdown', function (e) {
      e.preventDefault(); if (sp) return;
      if (back) { back.cancel(); back = null; }
      st.setPointerCapture(e.pointerId);
      var r = st.getBoundingClientRect();
      sp = { id: e.pointerId, cx: r.left + r.width / 2, cy: r.top + r.height / 2, r: r.width / 2 };
      st.classList.add('on'); stMove(e);
    });
    st.addEventListener('pointermove', stMove);
    function stUp(e) {
      if (!sp || e.pointerId !== sp.id) return;
      sp = null; st.classList.remove('on'); P.pad.dir = 0; writeButtons();
      var from = knob.style.transform || 'translate(0px,0px)';
      knob.style.transform = '';
      if (knob.animate && !document.documentElement.classList.contains('rm')) {
        back = knob.animate([{ transform: from }, { transform: 'translate(0px,0px)' }], { duration: 260, easing: 'cubic-bezier(.22,1,.36,1)' });
        back.onfinish = function () { back = null; };
      }
    }
    st.addEventListener('pointerup', stUp); st.addEventListener('pointercancel', stUp);
    ['A', 'B', 'At', 'Bt'].forEach(function (k) {
      var b = root.querySelector('.btnab.' + k), key = k.toLowerCase();
      b.addEventListener('pointerdown', function (e) {
        e.preventDefault(); b.setPointerCapture(e.pointerId); b.classList.add('on'); buzz(); P.pad[key] = true;
        if (key.length === 2) turboStart();
        writeButtons();
      });
      function up() { b.classList.remove('on'); P.pad[key] = false; if (key.length === 2) turboStop(); writeButtons(); }
      b.addEventListener('pointerup', up); b.addEventListener('pointercancel', up);
    });
    // Start (como o da PlayStation): botao de verdade perto de O e X, para a mao direita. Antes era o "pausar" do canto da tela,
    // mas alguns jogos precisam dele para passar do menu (pedido do Igor).
    var sb = root.querySelector('.btnst');
    sb.addEventListener('pointerdown', function (e) { e.preventDefault(); sb.setPointerCapture(e.pointerId); sb.classList.add('on'); buzz(); P.pad.st = true; writeButtons(); });
    function stUp2() { sb.classList.remove('on'); P.pad.st = false; writeButtons(); }
    sb.addEventListener('pointerup', stUp2); sb.addEventListener('pointercancel', stUp2);
    // tocar na tela volta a mostrar os botoes (modo Automatico) mesmo depois de usar um controle fisico
    root.addEventListener('touchstart', function () { if (P.padActive) { P.padActive = false; P.applyDev(); } }, { passive: true });
  }

  /* ---------- controles fisicos: remapear e 2 jogadores ----------
     O jogo (iframe) NAO le mais o controle sozinho: o /frame/game.html devolve lista vazia em navigator.getGamepads() e quem le e o
     PicoCluster, aqui. Assim cada controle pode ter os botoes trocados (mapa salvo NESTE aparelho, por modelo de controle) e cada
     controle vira um jogador: o 1o conectado e o jogador 1, o 2o e o jogador 2 (da para trocar). O toque e sempre o jogador 1. */
  var MAP_KEY = 'pc.padmaps';
  /* Botoes que chegam pelo app Android (1.3+): o app repassa cada tecla do controle como o Android ve (KEYCODE_BUTTON_START
     = 108...). Na TV box alguns botoes (Start, Select, L/R) nao chegavam pelo navegador (Gamepad API); por aqui chegam. */
  var NKEYS = {}, NLAST = { code: 0, t: 0, name: '' };
  window.__pcNKey = function (code, down, name) {
    var k = 'n' + code;
    if (down) NKEYS[k] = 1; else delete NKEYS[k];
    NLAST = { code: code, t: performance.now(), name: String(name || '').replace('KEYCODE_', ''), down: !!down };
  };
  var Pads = {
    KEYS: ['up', 'down', 'left', 'right', 'o', 'x', 'ot', 'xt', 'start', 'select', 'lb', 'rb', 'home'],
    DEFAULT: { up: [{ b: 12 }, { a: 1, s: -1 }], down: [{ b: 13 }, { a: 1, s: 1 }], left: [{ b: 14 }, { a: 0, s: -1 }], right: [{ b: 15 }, { a: 0, s: 1 }],
      o: [{ b: 0 }, { b: 3 }], x: [{ b: 1 }, { b: 2 }], ot: [{ b: 6 }, { k: 'n104' }], xt: [{ b: 7 }, { k: 'n105' }], start: [{ b: 9 }, { k: 'n108' }],
      select: [{ b: 8 }, { k: 'n109' }], lb: [{ b: 4 }, { k: 'n102' }], rb: [{ b: 5 }, { k: 'n103' }], home: [{ b: 16 }, { k: 'n110' }] },
    keys: function () { return NKEYS; }, lastKey: function () { return NLAST; },
    maps: function () { try { return JSON.parse(localStorage.getItem(MAP_KEY) || '{}') || {}; } catch (e) { return {}; } },
    saveMap: function (id, m) { var all = Pads.maps(); if (m) all[id] = m; else delete all[id]; try { localStorage.setItem(MAP_KEY, JSON.stringify(all)); } catch (e) { /* ok */ } },
    custom: function (gp) { return !!Pads.maps()[gp.id]; },
    usesKey: function (k) { var all = Pads.maps(); return Object.keys(all).some(function (id) { return Object.keys(all[id]).some(function (n) {
      return (all[id][n] || []).some(function (inp) { return inp.k === k; }); }); }); },
    on: function (gp, inp) {
      if (inp.k) return !!NKEYS[inp.k];
      if (inp.b !== undefined) { var bt = gp.buttons[inp.b]; return !!bt && (bt.pressed || bt.value > 0.5); }
      return ((gp.axes[inp.a] || 0) * inp.s) > 0.55;
    },
    read: function (gp) {   // {up, down, ..., home} ja com o mapa deste controle
      var m = Pads.maps()[gp.id] || {}, st = {};
      Pads.KEYS.forEach(function (k) { st[k] = (m[k] || Pads.DEFAULT[k]).some(function (inp) { return Pads.on(gp, inp); }); });
      return st;
    },
    list: function () {     // controles conectados, na ordem dos jogadores
      var gps = navigator.getGamepads ? navigator.getGamepads() : [], out = [];
      for (var i = 0; i < gps.length; i++) if (gps[i] && gps[i].connected !== false) out.push(gps[i]);
      out.sort(function (a, b) { return a.index - b.index; });
      if (P.dev.swapPlayers && out.length >= 2) { var t = out[0]; out[0] = out[1]; out[1] = t; }
      return out;
    },
    name: function (gp) { return String(gp.id || 'Controle').replace(/\s*\(.*?\)\s*/g, ' ').replace(/\s+/g, ' ').trim().slice(0, 40) || 'Controle'; }
  };
  window.PicoPads = Pads;
  P.padBits = []; P.written = []; P.touchBits = 0; P.padsBlocked = false; P.latch = {};
  function pollPads() {
    if (!P.on || P.nat) return;
    var pads = Pads.list(), used = false, bits = [], combo = (P.dev.menuKey || 'select_start') === 'select_start';
    pads.slice(0, 8).forEach(function (gp, slot) {
      for (var b = 0; b < gp.buttons.length; b++) if (gp.buttons[b].pressed) used = true;
      for (var a = 0; a < gp.axes.length; a++) if (Math.abs(gp.axes[a]) > 0.6 && Math.abs(gp.axes[a]) < 0.99) used = true;
      var st = Pads.read(gp), v = 0;
      /* botao que ja estava apertado quando o jogo abriu (o A que abriu o jogo, ou um gatilho que a TV box le como
         apertado parado) so vale depois de ser solto uma vez: sem isso o jogo via um botao preso / turbo sem fim */
      var lt = P.latch[gp.index];
      if (!lt) { lt = P.latch[gp.index] = {}; Pads.KEYS.forEach(function (k) { if (st[k]) lt[k] = 1; }); }
      Object.keys(lt).forEach(function (k) { if (st[k]) st[k] = false; else delete lt[k]; });
      if (st.left) v |= BTN.L; if (st.right) v |= BTN.R; if (st.up) v |= BTN.U; if (st.down) v |= BTN.D;
      if (st.o) v |= BTN.O; if (st.x) v |= BTN.X;
      var ph = Math.floor(performance.now() / 50) % 2 === 0;   // turbo no controle (LT/RT no padrao): ~10 vezes por segundo
      if (st.ot && ph) v |= BTN.O; if (st.xt && ph) v |= BTN.X;
      if (st.start && !(combo && st.select)) v |= BTN.MENU;   // Select+Start e o atalho do menu Home: nao pausa o jogo junto
      bits[slot] = v;
    });
    P.padBits = bits;
    flushBits();
    if (used && !P.padActive) { P.padActive = true; P.applyDev(); }
    requestAnimationFrame(pollPads);
  }

  /* ---------- saves ---------- */
  function sendPlay(gid, secs) {   // tempo de jogo; sem internet fica na fila do aparelho
    return P.api('/api/games/' + gid + '/playtime', { method: 'POST', body: { seconds: secs } }).catch(function (e) {
      var O = window.PicoOffline; if (O && O.isNetErr(e)) O.queuePlay(gid, secs);
    });
  }
  function coreApi() { var w = win(); return w && w.__pcCore && w.__pcCore.ready ? w.__pcCore : null; }
  function flushSave(force) {
    if (!P.game) return Promise.resolve();
    var c = coreApi();   // nucleo aberto: grava o cartdata no IndexedDB antes de ler
    return (c ? c.flushSaves().catch(function () {}) : Promise.resolve()).then(snapshotAll).then(function (snap) {
      if (!snap) return;
      var raw = JSON.stringify(snap.files);
      if (raw === P.lastHash && !force) return;
      return P.api('/api/games/' + P.game.id + '/save', { method: 'PUT', body: { db: snap.db, files: snap.files, base_updated_at: P.serverStamp, force: !!force } })
        .then(function (r) { P.lastHash = raw; P.serverStamp = r.updated_at; })
        .catch(function (e) {
          if (e.status === 409) return P.conflict(snap, raw);
          var O = window.PicoOffline;
          if (O && O.isNetErr(e)) {   // sem internet: guarda neste aparelho e sobe quando a conexao voltar
            O.queueSave(P.game.id, snap, P.serverStamp); P.lastHash = raw;
            if (!P.offWarned) { P.offWarned = true; P.toast('Sem internet: o save ficou guardado neste aparelho e sobe quando a conexão voltar.'); }
            return;
          }
          P.toast('Nao consegui salvar no servidor (' + e.message + ')');
        });
    }).catch(function () {});
  }
  P.conflict = function (snap, raw) {
    return new Promise(function (done) {
      var m = document.createElement('div'); m.className = 'modal';
      m.innerHTML = '<div class="box glass glass-thick"><h2>Save em conflito</h2><p class="muted">Outro aparelho salvou este jogo depois de voce abrir. Qual save manter?</p>' +
        '<div class="stack"><button class="btn primary" data-k="local">Manter o deste aparelho</button><button class="btn" data-k="server">Usar o do servidor</button></div></div>';
      document.body.appendChild(m);
      var volta = P.nat && !P.paused; if (volta) P.setPaused(true);   // no nativo a pagina esta escondida: para o jogo e mostra a pergunta
      m.addEventListener('click', function (e) {
        var k = e.target.getAttribute && e.target.getAttribute('data-k'); if (!k) return;
        m.remove(); if (volta && k === 'local') P.setPaused(false);
        if (k === 'local') { P.serverStamp = 0; flushSave(true).then(done); }
        else { P.stop(true).then(function () { P.toast('Reabra o jogo para carregar o save do servidor.'); done(); }); }
      });
    });
  };

  /* ---------- ciclo de vida ---------- */
  function stage() { return document.getElementById('player'); }
  function status(msg, spin) {
    var l = stage().querySelector('.loading');
    l.style.display = msg ? 'grid' : 'none';
    l.innerHTML = msg ? '<div>' + (spin ? '<div class="spin"></div>' : '') + '<div>' + msg + '</div></div>' : '';
  }

  /* TV box (app Android na TV): o PICO-8 oficial abre na exportacao em WebAssembly (modo leve), que pesa menos no processador.
     Jogo guardado para usar sem internet continua na exportacao normal (e a que esta no aparelho). Se o navegador da TV recusar
     o WebAssembly de um jogo, ele abre pela exportacao normal e isso fica lembrado neste aparelho. */
  function naTV() { try { var A = window.PicoApp; return !!(A && A.tv && A.tv()); } catch (e) { return false; } }
  function semLeve(id, marca) {
    var l = []; try { l = JSON.parse(localStorage.getItem('pc.tvwasm.off') || '[]'); } catch (e) { l = []; }
    if (marca && l.indexOf(id) < 0) { l.push(id); try { localStorage.setItem('pc.tvwasm.off', JSON.stringify(l.slice(-200))); } catch (e) { /* ok */ } }
    return l.indexOf(id) >= 0;
  }
  function vigiaLeve(game, base) {
    var t0 = Date.now(), tm = setInterval(function () {
      var w = win(), st = w && w.__pcWasm;
      if (!P.on || P.game !== game || !P.leve || st === 'ok') return clearInterval(tm);
      if (st !== 'erro' && (Date.now() - t0 < 45000 || P.snapshot())) return;
      clearInterval(tm); P.leve = false; semLeve(game.id, true); status('Preparando o jogo…', true);
      P.api(base + '/export', { method: 'POST' }).then(function () { if (P.on && P.game === game) P.frame.src = '/frame/game.html?g=' + encodeURIComponent(game.id); })
        .catch(function (e) { status('Nao foi possivel abrir o jogo: ' + (e.message || e)); });
    }, 500);
    P.timers.push(tm);
  }

  P.start = function (game, onExit) {
    var el = stage();
    P.game = game; P.onExit = onExit; P.on = true; P.saindo = false; P.muted = false; P.paused = false; P.suspended = []; P.padActive = false; P.menuOpen = false; P.touchBits = 0; P.padBits = []; P.written = []; P.padsBlocked = false; P.latch = {}; P.pad = { dir: 0, a: false, b: false, at: false, bt: false, st: false }; turboStop();
    document.documentElement.classList.add('playing');
    el.classList.add('on');
    el.querySelector('.homemenu').classList.remove('on'); el.classList.remove('menu-on', 'menu-ctl');
    var sw = el.querySelector('.stagewrap'); if (sw) sw.style.transform = '';
    var touch = ('ontouchstart' in window) || navigator.maxTouchPoints > 0;
    P.setMouse(touch && (game.tags || []).indexOf('mouse') >= 0);   // liga sozinho em jogo de mouse no celular
    P.applyDev();
    var coreTv = P.nativo.ligado() ? P.nativo.core(game.id) : null;       // TV com o app 2.0: vale a escolha desta TV
    var ofi = P.nativo.oficial(coreTv);                                    // versao de ARM do PICO-8 oficial: roda no app
    P.nat = coreTv === 'fake08' || !!ofi; P.oficial = ofi;
    if (!P.nat) Awake.start();
    status('Preparando o jogo…', true);
    var base = '/api/games/' + game.id;
    // emulador escolhido para este jogo: '' = PICO-8 nativo (exportado); 'fake08' = nucleo aberto em WebAssembly (sem exportar)
    var gc = coreTv || game.core;
    P.core = ofi ? 'pico8' : gc && gc !== 'nativo' && gc.indexOf('p8-') !== 0 ? gc : '';   // p8-<versao> = PICO-8 oficial (outra versao)
    var O = window.PicoOffline, pend0 = O && O.pendingSave(game.id);
    P.offWarned = false;
    P.leve = !P.core && naTV() && !(O && O.isOn(game.id)) && !semLeve(game.id);
    (pend0 && O.online() ? O.flush() : Promise.resolve()).then(function () { return P.api(base); }).then(function (g) {
      if (P.core || (g.exported && !P.leve)) return null;
      status(g.exported ? 'Preparando o jogo…' : 'Exportando pela primeira vez. Isso pode levar alguns segundos…', true);
      return P.api(base + '/export' + (P.leve ? '?w=1' : ''), { method: 'POST' }).then(function (r) { P.leve = !!(P.leve && r && r.wasm); }, function (e) {
        if (!(P.leve && g.exported)) throw e;   // o modo leve falhou, mas a exportacao normal ja existe
        P.leve = false;
      });
    })
      .then(function () { status('Carregando seu save…', true); return P.api(base + '/save'); })
      .then(function (save) {
        var pend = O && O.pendingSave(game.id);   // jogou sem internet e ainda nao subiu: o deste aparelho e o mais novo
        if (pend) save = { exists: true, updated_at: pend.base, db: pend.db, files: pend.files };
        P.serverStamp = save.exists ? save.updated_at : 0;
        return wipeAndRestore(save.exists ? save : null).then(function () { P.lastHash = save.exists ? JSON.stringify(save.files) : ''; });
      })
      .then(function () {
        var f = el.querySelector('iframe'); P.frame = f;
        f.allow = 'autoplay; gamepad; fullscreen';
        f.onload = function () {
          if (!P.on) return;
          if (P.nat) { whenCoreReady(function () { natComeca(true); }); return; }
          status(''); setTimeout(kick, 400); P.applyFilter(); if (P.core) whenCoreReady(offerResume);
        };
        f.src = P.core ? '/frame/core.html?core=' + encodeURIComponent(P.core) + '&g=' + encodeURIComponent(game.id) + (P.nat ? '&nat=1' : '') : '/frame/game.html?g=' + encodeURIComponent(game.id) + (P.leve ? '&w=1' : '');
        if (P.leve) vigiaLeve(game, base);
        var vivo = function () { return P.nat ? !P.paused : document.visibilityState === 'visible'; };   // no nativo a pagina fica escondida de proposito
        P.timers.push(setInterval(function () { if (vivo()) flushSave(false); }, 15000));
        P.timers.push(setInterval(function () { if (vivo()) sendPlay(game.id, 30); P.lastSeen = Date.now(); }, 30000));
        P.lastSeen = Date.now();
        requestAnimationFrame(pollPads);
      })
      .catch(function (e) {
        var off = O && O.isNetErr(e);
        status((off ? (O.isOn(game.id) ? 'Sem internet e a cópia deste jogo no aparelho está incompleta. Quando a conexão voltar, desligue e ligue "Disponível offline" de novo.'
          : 'Sem internet. Este jogo não está guardado neste aparelho: quando a conexão voltar, ligue "Disponível offline" na página dele.') : 'Nao foi possivel abrir o jogo: ' + (e.message || e)) + '<br><br><button class="btn" id="pl-back">Voltar</button>'); var b = document.getElementById('pl-back'); if (b) b.onclick = function () { P.stop(false); }; });
  };
  /* nativo: o jogo abre parado. Se ha estado salvo ao sair, a pergunta aparece ANTES de comecar (depois a pagina some). */
  function natComeca(pergunta) {
    var g = P.game, comeca = function () { if (!P.on || P.game !== g) return; status(''); P.applyFilter(); P.paused = true; P.setPaused(false); };
    P.paused = true;
    if (!pergunta) return comeca();
    (P.hasStates() ? P.listStates() : Promise.resolve({})).then(function (sl) { return !!sl.auto; }, function () { return false; }).then(function (tem) {
      if (!P.on || P.game !== g) return;
      if (!tem) return comeca();
      status(''); offerResume(comeca);
    });
  }
  function kick() { // tenta liberar o audio e iniciar (o toque em "Jogar" vale como gesto do usuario)
    var w = win(); if (!w) return;
    try { var s = w.document.getElementById('p8_start_button'); if (s) s.click(); } catch (e) { /* ok */ }
    try { if (w.p8_create_audio_context) w.p8_create_audio_context(); } catch (e) { /* ok */ }
    try { w.focus(); } catch (e) { /* ok */ }
  }
  P.stop = function (skipSave) {
    var secs = Math.round((Date.now() - P.lastSeen) / 1000);
    var g = P.game, auto = !skipSave && coreApi() && P.hasStates() ? P.saveState('auto').catch(function () {}) : Promise.resolve();   // save state automatico ao sair
    var done = skipSave ? Promise.resolve() : auto.then(function () { var c = P.nat && coreApi(); if (c && c.encerra) c.encerra(); return flushSave(false); });      // oficial: so termina de gravar o save ao fechar
    hideResume();
    P.timers.forEach(clearInterval); P.timers = [];
    return done.then(function () {
      var cn = P.nat && win() && win().__pcCore; if (cn && cn.fecha) cn.fecha();
      if (g && secs > 3 && secs <= 600 && !skipSave) sendPlay(g.id, secs);
      P.on = false; P.game = null; Awake.stop(); P.applyFilter();
      var el = stage(); el.classList.remove('on');
      var f = el.querySelector('iframe'); f.onload = null; f.src = 'about:blank';
      document.documentElement.classList.remove('playing', 'nopad');
      if (document.fullscreenElement && document.exitFullscreen && !FS.want()) document.exitFullscreen().catch(function () {});   // app instalado: continua em tela cheia
      if (P.onExit) P.onExit();
    });
  };
  P.restart = function () { P.muted = false; P.paused = false; flushSave(false).then(function () { var f = P.frame; if (f) { f.onload = function () { if (P.nat) return whenCoreReady(function () { natComeca(false); }); status(''); setTimeout(kick, 400); }; f.src = f.src; } }); };
  P.pause = function () { buzz(); tap(BTN.MENU); };
  P.toggleSound = function () {   // devolve true se ficou mudo (o menu Home mostra o estado)
    var w = win(); if (!w) return P.muted;
    if (w.__pcCore && w.__pcCore.toggleSound) { P.muted = w.__pcCore.toggleSound(); return P.muted; }
    var done = false;
    try { var b = w.document.getElementById('p8b_sound'); if (b) { b.click(); done = true; } } catch (e) { /* ok */ }
    try { if (!done && w.Module && w.Module.pico8ToggleSound) { w.Module.pico8ToggleSound(); done = true; } } catch (e) { /* ok */ }
    if (done) P.muted = !P.muted;
    return P.muted;
  };
  /* menu Home aberto = jogo parado. FAKE-08: o nosso laco para. Nativo: pausa o laco do Emscripten (se o export tiver)
     e suspende o som; ao fechar, so volta o que NOS paramos. */
  P.setPaused = function (on) {
    var w = win(); on = !!on;
    if (P.nat && P.saindo) return P.pausedOk;      // saindo pelo menu: o jogo nao volta a aparecer
    if (!w || P.paused === on) { P.paused = on; return P.pausedOk; }
    P.paused = on; P.pausedOk = false;
    try {
      if (w.__pcCore && w.__pcCore.pause) { w.__pcCore.pause(on); P.pausedOk = on; return P.pausedOk; }
      var M = w.Module;
      if (M) { if (on && M.pauseMainLoop) { M.pauseMainLoop(); P.pausedOk = true; } else if (!on && M.resumeMainLoop) M.resumeMainLoop(); }
    } catch (e) { /* ok */ }
    try {
      var ctxs = [w.pico8_audio_context, w.Module && w.Module.SDL2 && w.Module.SDL2.audioContext].filter(function (c) { return c && c.suspend; });
      if (on) { P.suspended = ctxs.filter(function (c) { return c.state === 'running'; }); P.suspended.forEach(function (c) { c.suspend(); }); }
      else { (P.suspended || []).forEach(function (c) { c.resume(); }); P.suspended = []; }
    } catch (e) { /* ok */ }
    return P.pausedOk;   // true = o jogo parou de verdade (o menu so diz "pausado" quando e verdade)
  };
  /* foto 128x128 da tela do jogo agora (para as miniaturas dos filtros); null se o jogo nao deixa ler a imagem */
  P.snapshot = function () {
    var src = null;
    try { src = P.frame && P.frame.contentDocument && P.frame.contentDocument.getElementById('canvas'); } catch (e) { return null; }
    if (!src || !src.width) return null;
    var c = document.createElement('canvas'); c.width = c.height = 128;
    var cx = c.getContext('2d', { willReadFrequently: true }); cx.imageSmoothingEnabled = false;
    try { cx.drawImage(src, 0, 0, 128, 128); var d = cx.getImageData(0, 0, 128, 128).data; for (var i = 3; i < d.length; i += 64) if (d[i] > 0) return c; } catch (e) { /* ok */ }
    return null;
  };
  /* ---------- save state (emuladores que tem: FAKE-08) ----------
     4 espacos + "auto" (ao sair), na conta do usuario. O estado vai comprimido (gzip, CompressionStream) com uma miniatura. */
  function gz(u8, dir) {
    if (!window.CompressionStream) return Promise.resolve(null);
    var cs = dir === 'in' ? new DecompressionStream('gzip') : new CompressionStream('gzip');
    return new Response(new Blob([u8]).stream().pipeThrough(cs)).arrayBuffer().then(function (b) { return new Uint8Array(b); });
  }
  function whenCoreReady(cb, n) {
    n = n || 0; var w = win(); if (w && w.__pcCore && w.__pcCore.baixando) n = 0;      // baixando o PICO-8 para a TV: sem prazo
    if (!P.on || n > 200) return;
    if (w && w.__pcCore && w.__pcCore.ready) return cb();
    if (w && w.__pcCore && w.__pcCore.error) return;
    setTimeout(function () { whenCoreReady(cb, n + 1); }, 100);
  }
  P.hasStates = function () { return P.core === 'fake08'; };   // o Retro8 nao tem save state
  P.listStates = function () { return P.api('/api/games/' + P.game.id + '/states?core=' + P.core).then(function (r) { return r.slots; }); };
  P.saveState = function (slot) {
    var c = coreApi(); if (!c) return Promise.reject(new Error('o jogo ainda nao comecou'));
    var thumb = '', raw; if (c.foto) c.foto();
    try { thumb = win().document.getElementById('canvas').toDataURL('image/png'); } catch (e) { /* ok */ }
    return Promise.resolve(c.saveState()).then(function (r) { raw = r; return gz(raw); }).then(function (z) {   // o emulador roda em outra linha: responde depois
      return P.api('/api/games/' + P.game.id + '/states/' + slot + '?core=' + P.core, { method: 'PUT', body: { data: b64enc(z || raw), gz: !!z, thumb: thumb } });
    });
  };
  P.loadState = function (slot) {
    var c = coreApi(); if (!c) return Promise.reject(new Error('o jogo ainda nao comecou'));
    return P.api('/api/games/' + P.game.id + '/states/' + slot + '?core=' + P.core).then(function (r) {
      var u8 = b64dec(r.data);
      return (r.gz ? gz(u8, 'in') : Promise.resolve(u8)).then(function (raw) { return c.loadState(raw); }).then(function () { return r; });
    });
  };
  /* ao abrir: se houver estado automatico, oferece continuar de onde parou */
  function hideResume() { var r = document.querySelector('#player .resume'); if (r) r.remove(); stage().classList.remove('espera'); }
  function offerResume(comeca) {   // comeca (so no nativo): o jogo espera a resposta, sem prazo
    P.listStates().then(function (sl) {
      if (!sl.auto || !P.on) { if (comeca) comeca(); return; }
      hideResume();
      var d = document.createElement('div'); d.className = 'resume glass glass-thick' + (comeca ? ' nat' : ''); d.setAttribute('role', 'dialog'); d.setAttribute('aria-label', 'Continuar de onde parou');
      d.innerHTML = (sl.auto.thumb ? '<img alt="" src="' + sl.auto.thumb + '">' : '') + '<div><b>Continuar de onde parou?</b><div class="small">Estado salvo ao sair em ' +
        new Date(sl.auto.at * 1000).toLocaleString('pt-BR', { dateStyle: 'short', timeStyle: 'short' }) + '</div></div>' +
        '<div class="rs-b"><button class="btn' + (comeca ? '' : ' sm') + ' primary" data-rs="yes">Continuar</button><button class="btn' + (comeca ? '' : ' sm') + '" data-rs="no">Do começo</button></div>';
      stage().appendChild(d);
      d.onclick = function (e) {
        var b = e.target.closest('[data-rs]'); if (!b) return;
        hideResume(); focaJogo();
        if (b.dataset.rs === 'yes') P.loadState('auto').then(function () { if (P.toast) P.toast('Continuando de onde parou.'); }).catch(function (x) { if (P.toast) P.toast(x.message); }).then(function () { if (comeca) comeca(); });
        else if (comeca) comeca();
      };
      if (!comeca) setTimeout(hideResume, 12000);
      else { stage().classList.add('espera'); document.documentElement.classList.add('padnav'); d.querySelector('[data-rs=yes]').focus({ preventScroll: true }); }
    }).catch(function () { if (comeca) comeca(); });
  }

  function focaJogo() { var w = win(); if (P.on && !P.nat && w) try { w.focus(); } catch (e) { /* ok */ } }      // o teclado volta a ser do jogo
  /* com o menu Home aberto o jogo nao deve receber o controle: os controles fisicos param de escrever e tudo e solto */
  P.blockPads = function (on) {
    P.padsBlocked = !!on;
    if (on && !P.nat) { P.padBits = []; var w = win(); if (w && w.pico8_buttons) for (var i = 0; i < w.pico8_buttons.length; i++) w.pico8_buttons[i] = 0; P.written = []; P.touchBits = 0; }
    if (!on) focaJogo();
    flushBits();
  };
  P.buzzTap = function () { buzz(); };
  /* "Testar vibracao" (Ajustes): diz se o navegador aceitou o pedido. Aceitou e nao sentiu = o celular esta segurando. */
  P.testHaptic = function () {
    if (!window.isSecureContext) return 'http';
    if (!navigator.vibrate) return isIOS() ? 'ios' : 'sem';
    var ok = false; try { ok = navigator.vibrate([+P.dev.hapticMs || 30, 120, 60, 120, 250]); } catch (e) { ok = false; }
    return ok ? 'aceitou' : 'recusou';
  };
  P.swapPlayers = function () { P.dev.swapPlayers = !P.dev.swapPlayers; saveDev(P.dev); var c = P.nat && coreApi(); if (c) c.teclas(); };
  /* ---------- toque como mouse (jogos com mouse no celular) ----------
     Uma camada transparente sobre a tela do jogo recebe o toque e escreve pico8_mouse = [x, y, botoes] no iframe
     (x, y de 0 a 127 na tela do PICO-8; botoes: 1 = esquerdo, 2 = direito). Tocar = clique; arrastar = segurando;
     segurar parado 500 ms = clique direito. */
  var Mouse = { on: false, id: null, timer: 0, x0: 0, y0: 0 };
  function mouseWrite(x, y, b) {
    var w = win(); if (!w) return;
    try { w.pico8_mouse = [x, y, b]; } catch (e) { /* ok */ }
  }
  function mousePos(e) {
    var r = Mouse.layer.getBoundingClientRect();
    var x = Math.floor((e.clientX - r.left) / r.width * 128), y = Math.floor((e.clientY - r.top) / r.height * 128);
    return [Math.max(0, Math.min(127, x)), Math.max(0, Math.min(127, y))];
  }
  function wireMouse(root) {
    var L = Mouse.layer = root.querySelector('.mouse-layer');
    L.addEventListener('contextmenu', function (e) { e.preventDefault(); });
    L.addEventListener('pointerdown', function (e) {
      e.preventDefault(); if (Mouse.id !== null) return;
      L.setPointerCapture(e.pointerId); Mouse.id = e.pointerId; Mouse.x0 = e.clientX; Mouse.y0 = e.clientY;
      var q = mousePos(e), btn = e.pointerType === 'mouse' && e.button === 2 ? 2 : 1;
      Mouse.btn = btn; mouseWrite(q[0], q[1], btn); buzz();
      clearTimeout(Mouse.timer);
      if (e.pointerType !== 'mouse') Mouse.timer = setTimeout(function () { Mouse.btn = 2; var p = Mouse.last || q; mouseWrite(p[0], p[1], 2); buzz(); }, 500);
    });
    L.addEventListener('pointermove', function (e) {
      var q = mousePos(e); Mouse.last = q;
      if (Mouse.id === null) { mouseWrite(q[0], q[1], 0); return; }   // mouse de verdade passando por cima
      if (e.pointerId !== Mouse.id) return;
      if (Math.abs(e.clientX - Mouse.x0) + Math.abs(e.clientY - Mouse.y0) > 10) clearTimeout(Mouse.timer);   // arrastando: nao vira clique direito
      mouseWrite(q[0], q[1], Mouse.btn);
    });
    function up(e) {
      if (e.pointerId !== Mouse.id) return;
      clearTimeout(Mouse.timer); Mouse.id = null;
      var q = mousePos(e); mouseWrite(q[0], q[1], 0);
    }
    L.addEventListener('pointerup', up); L.addEventListener('pointercancel', up);
  }
  P.setMouse = function (on) {
    Mouse.on = !!on;
    var el = stage(); el.classList.toggle('mousemode', Mouse.on);
    if (!Mouse.on) { clearTimeout(Mouse.timer); Mouse.id = null; }
  };
  P.mouseOn = function () { return Mouse.on; };

  /* ---------- teclado virtual: abre o teclado do aparelho e manda as teclas para o jogo ---------- */
  var KEYS = { Enter: 13, Backspace: 8, Tab: 9, Escape: 27, ArrowLeft: 37, ArrowUp: 38, ArrowRight: 39, ArrowDown: 40, Delete: 46 };
  function sendKey(key, code, ch) {
    var w = win(); if (!w) return;
    var doc = w.document;
    function fire(type, extra) {
      var ev = new w.KeyboardEvent(type, { key: key, bubbles: true, cancelable: true });
      Object.defineProperty(ev, 'keyCode', { get: function () { return extra.keyCode; } });
      Object.defineProperty(ev, 'which', { get: function () { return extra.keyCode || extra.charCode; } });
      Object.defineProperty(ev, 'charCode', { get: function () { return extra.charCode || 0; } });
      doc.dispatchEvent(ev);
    }
    fire('keydown', { keyCode: code });
    if (ch) fire('keypress', { keyCode: ch, charCode: ch });
    fire('keyup', { keyCode: code });
  }
  function wireKeyboard(root) {
    var inp = root.querySelector('.kb-input');
    inp.addEventListener('keydown', function (e) {
      if (KEYS[e.key]) { e.preventDefault(); sendKey(e.key, KEYS[e.key], e.key === 'Enter' ? 13 : 0); }
    });
    inp.addEventListener('input', function () {
      var t = inp.value; inp.value = '';
      for (var i = 0; i < t.length; i++) {
        var c = t[i], up = c.toUpperCase().charCodeAt(0);
        sendKey(c, (up >= 65 && up <= 90) || (up >= 48 && up <= 57) ? up : c.charCodeAt(0), c.charCodeAt(0));
      }
    });
    inp.addEventListener('blur', function () { stage().classList.remove('kbopen'); });
  }
  P.openKeyboard = function () {
    var el = stage(), inp = el.querySelector('.kb-input');
    el.classList.add('kbopen'); inp.value = ''; inp.focus({ preventScroll: true });
  };
  P.closeKeyboard = function () { var inp = stage().querySelector('.kb-input'); inp.blur(); };
  P.sendKey = sendKey;

  /* filtros de imagem (filters.js) */
  P.applyFilter = function () {
    var el = stage(); if (!window.PicoFilters) return;
    var got = window.PicoFilters.set(P.on ? P.dev.filter : 'none', el.querySelector('canvas.fx'), function (msg) { if (P.toast) P.toast(msg); });
    if (P.on && got !== P.dev.filter) { P.dev.filter = got; saveDev(P.dev); }
    var c = P.on && P.nat && coreApi(); if (c) c.filtro();
  };
  /* Tela cheia: no app instalado entra sozinha no 1o toque (pedido do Igor), sem a barra do celular. O navegador so deixa
     entrar em tela cheia depois de um toque, por isso nao da para ser ja na abertura. Sair pelo botao "Tela cheia" do menu
     Home vale ate fechar o app; o gesto de voltar do Android tambem sai, e o proximo toque volta. */
  var FS = {
    installed: ['standalone', 'minimal-ui', 'fullscreen'].some(function (m) { return matchMedia('(display-mode: ' + m + ')').matches; }) || navigator.standalone === true,
    off: false,
    want: function () { return FS.installed && P.dev.autoFull !== false && !FS.off; },
    enter: function () {
      var d = document.documentElement;
      if (document.fullscreenElement || !d.requestFullscreen) return;
      if (matchMedia('(display-mode: fullscreen)').matches) return;   // o sistema ja abriu em tela cheia (manifesto)
      d.requestFullscreen({ navigationUI: 'hide' }).catch(function () { /* navegador recusou: segue normal */ });
    }
  };
  document.addEventListener('pointerdown', function () { if (FS.want()) FS.enter(); }, true);
  P.installed = function () { return FS.installed; };
  P.fullscreen = function () {
    if (document.fullscreenElement) { FS.off = true; document.exitFullscreen().catch(function () {}); return; }
    FS.off = false;
    var d = document.documentElement;
    if (d.requestFullscreen) d.requestFullscreen({ navigationUI: 'hide' }).catch(function () {});
  };
  P.wire = function () { wireControls(stage()); wireMouse(stage()); wireKeyboard(stage()); };
  P.awakeMode = function () { return Awake.mode; };
  P.snapshotAll = snapshotAll; P.wipeAndRestore = wipeAndRestore; P.BTN = BTN;
  P.hidePageSave = function () { if (P.on) flushSave(false); };
  document.addEventListener('visibilitychange', function () { if (document.visibilityState === 'hidden') P.hidePageSave(); });
  window.addEventListener('pagehide', function () { P.hidePageSave(); });
  window.PicoPlayer = P;
})();
