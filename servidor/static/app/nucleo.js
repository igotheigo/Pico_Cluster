/* PicoCluster - nucleo: atalhos ($, api, avisos), estado da conta (S), temas e preferencias */
/* Parte da interface (antes tudo num app.js so). Segue PICOCLUSTER_CHECKLIST.md e APPLE.md.
   Topo: o que usa dos arquivos carregados antes. PC.nome: algo de um arquivo carregado depois (resolvido na hora). */
(function (PC) {
  'use strict';
  var $ = function (s, e) { return (e || document).querySelector(s); };
  var $$ = function (s, e) { return Array.prototype.slice.call((e || document).querySelectorAll(s)); };
  var esc = function (s) { return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]; }); };
  var S = { user: null, prefs: {}, games: [], colls: [], filt: {}, qs: {}, pag: {}, surp: null, setup: false, signup: false, mode: 'login', lobby: null, sheetId: null, parcial: false, velha: false };
  var THEMES = [['branco', 'Branco'], ['preto', 'Preto'], ['picocluster', 'PicoCluster'], ['candy', 'Candy'], ['sun', 'Sun'], ['aurora', 'Aurora'], ['1996', '1996']];
  var ICONS = {
    lobby: '<path d="M4 11l8-7 8 7v9a1 1 0 0 1-1 1h-5v-6h-4v6H5a1 1 0 0 1-1-1z"/>',
    biblioteca: '<rect x="4" y="4" width="7" height="7" rx="1.5"/><rect x="13" y="4" width="7" height="7" rx="1.5"/><rect x="4" y="13" width="7" height="7" rx="1.5"/><rect x="13" y="13" width="7" height="7" rx="1.5"/>',
    loja: '<path d="M5 8h14l-1.2 11.1a2 2 0 0 1-2 1.9H8.2a2 2 0 0 1-2-1.9z"/><path d="M9 10V7a3 3 0 0 1 6 0v3"/>',
    favoritos: '<path d="M12 3.8l2.5 5.2 5.6.7-4.1 3.9 1 5.6L12 16.5 7 19.2l1-5.6-4.1-3.9 5.6-.7z"/>',
    admin: '<circle cx="12" cy="8" r="3.6"/><path d="M5 20c.8-3.8 3.6-5.6 7-5.6s6.2 1.8 7 5.6"/>',
    ajustes: '<circle cx="12" cy="12" r="3"/><path d="M12 2.8v2.6M12 18.6v2.6M2.8 12h2.6M18.6 12h2.6M5.5 5.5l1.8 1.8M16.7 16.7l1.8 1.8M5.5 18.5l1.8-1.8M16.7 7.3l1.8-1.8"/>'
  };
  var STATUS = [['jogando', 'Jogando'], ['concluido', 'Concluído'], ['quero_jogar', 'Quero jogar']];

  function api(path, o) {
    o = o || {};
    var init = { method: o.method || 'GET', headers: { 'X-PC': '1' }, credentials: 'same-origin' };
    if (o.body !== undefined) { init.headers['Content-Type'] = 'application/json'; init.body = JSON.stringify(o.body); }
    return fetch(path, init).then(function (r) {
      return r.json().catch(function () { return null; }).then(function (j) {
        if (!r.ok) { var e = new Error((j && j.error) || ('Erro ' + r.status)); e.status = r.status; e.data = j; throw e; }
        return j;
      });
    });
  }
  var toastT;
  function toast(m) { var t = $('#toast'); t.textContent = m; t.classList.add('on'); clearTimeout(toastT); toastT = setTimeout(function () { t.classList.remove('on'); }, 3200); }
  function fmtTime(s) { s = Math.round(s || 0); if (s < 60) return s + ' s'; var m = Math.floor(s / 60); if (m < 60) return m + ' min'; return Math.floor(m / 60) + ' h ' + ('0' + (m % 60)).slice(-2) + ' min'; }
  function fmtDate(ts) { return new Date(ts * 1000).toLocaleString('pt-BR', { dateStyle: 'short', timeStyle: 'short' }); }

  /* ---------- tema, preferencias da conta ---------- */
  function applyPrefs() {
    var p = S.prefs || {}, h = document.documentElement;
    h.dataset.theme = p.theme || 'preto';
    h.classList.toggle('rt', !!p.reduce_transparency);
    h.classList.toggle('rm', !!p.reduce_motion);
    var m = document.querySelector('meta[name=theme-color]'); if (m) m.content = { branco: '#eef1f7', preto: '#000000', picocluster: '#03040a', candy: '#ffe6f0', sun: '#120a2a', aurora: '#000000', '1996': '#008080' }[h.dataset.theme] || '#000';
    try { localStorage.setItem('pc.prefs', JSON.stringify(p)); } catch (e) { /* ok */ }
    PC.stars.sync(); PC.scene.sync();
  }
  function savePref(k, v) {
    var b = {}; b[k] = v; S.prefs[k] = v; applyPrefs();
    return api('/api/me/prefs', { method: 'PUT', body: b }).catch(function (e) { toast(e.message); });
  }
  /* ---------- layout da TV (pedido do Igor 25/12: "um padrao diferente e mais simples e otimizado para a TV") ----------
     Liga sozinho no app Android rodando numa TV (Android TV / TV box); em Ajustes > Este aparelho da para ligar ou desligar
     em qualquer aparelho (ex.: um PC ligado na TV). Fica salvo so neste aparelho (P.dev.tvui: auto, on, off). */
  function tvAuto() { try { var A = window.PicoApp; return !!(A && A.tv && A.tv()); } catch (e) { return false; } }
  function tvOn() { var d = (window.PicoPlayer && window.PicoPlayer.dev) || {}, m = d.tvui || 'auto'; return m === 'on' || (m === 'auto' && tvAuto()); }
  function applyTV() {   // true se mudou
    var h = document.documentElement, on = tvOn();
    if (h.classList.contains('tv') === on) return false;
    h.classList.toggle('tv', on); return true;
  }
  applyTV();
  (function early() { try { S.prefs = JSON.parse(localStorage.getItem('pc.prefs') || '{}') || {}; } catch (e) { S.prefs = {}; } })();

  /* usado pelos outros arquivos */
  PC.$ = $; PC.$$ = $$; PC.ICONS = ICONS; PC.S = S; PC.STATUS = STATUS; PC.THEMES = THEMES; PC.api = api; PC.applyPrefs = applyPrefs; PC.esc = esc;
  PC.fmtDate = fmtDate; PC.fmtTime = fmtTime; PC.savePref = savePref; PC.toast = toast; PC.tvOn = tvOn; PC.tvAuto = tvAuto; PC.applyTV = applyTV;
})(window.PC = window.PC || {});
