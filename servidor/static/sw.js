/* PicoCluster - service worker (modo offline).
   Passo 2: a "casca" do app (pagina, estilos, scripts, icones) e guardada para abrir sem internet.
   Passo 3: os jogos marcados como "Disponivel offline" (caches "pc-jogo-<id>", baixados pelo offline.js) e a lista de jogos.
   Regra unica: SEMPRE tenta a rede primeiro (um bloco novo na VM aparece na hora); a copia guardada so entra quando a rede falha.
   So funciona no endereco https (o navegador exige). */
var CACHE = 'pc-casca-v7', API = 'pc-api-v1';
var CASCA = ['/', '/static/css/base.css', '/static/css/biblioteca.css', '/static/css/jogo.css', '/static/css/ajustes.css', '/static/css/jogador.css', '/static/css/menu-home.css', '/static/css/loja.css', '/static/css/temas.css', '/static/css/tv.css', '/static/css/antigo.css', '/static/css/movimento.css', '/static/app/nucleo.js', '/static/app/cenas.js', '/static/app/casca.js', '/static/app/biblioteca.js', '/static/app/filtros.js', '/static/app/loja.js', '/static/app/jogo.js', '/static/app/admin.js', '/static/app/ajustes.js', '/static/app/cliques.js', '/static/app/menu-home.js', '/static/app/modo-tv.js', '/static/app/tv.js', '/static/app/inicio.js', '/static/player.js', '/static/filters.js', '/static/music.js', '/static/offline.js', '/static/somfila.js',
  '/manifest.webmanifest', '/static/icons/icon-192.png', '/static/icons/icon-512.png', '/static/icons/apple-touch-icon.png'];
var LISTAS = ['/api/state', '/api/games', '/api/collections', '/api/lobby', '/api/games?leve=1', '/api/lobby?tv=1'];   // para o app abrir sem internet ja com a biblioteca
self.addEventListener('install', function (e) {
  e.waitUntil(caches.open(CACHE).then(function (c) { return c.addAll(CASCA); }).then(function () { return self.skipWaiting(); }));
});
self.addEventListener('activate', function (e) {
  e.waitUntil(caches.keys().then(function (ks) {
    return Promise.all(ks.filter(function (k) { return (k.indexOf('pc-casca-') === 0 && k !== CACHE) || (k.indexOf('pc-api-') === 0 && k !== API); })
      .map(function (k) { return caches.delete(k); }));
  }).then(function () { return self.clients.claim(); }));
});
function guarda(nome, chave, res) { var cp = res.clone(); caches.open(nome).then(function (c) { c.put(chave, cp); }); }
/* procura a copia em algum jogo baixado (e diz em qual cache esta, para atualizar quando a rede responde) */
function emJogo(req) {
  return caches.keys().then(function (ks) {
    ks = ks.filter(function (k) { return k.indexOf('pc-jogo-') === 0 || k === 'pc-nucleos'; });
    return ks.reduce(function (p, k) {
      return p.then(function (achou) { return achou || caches.open(k).then(function (c) { return c.match(req, { ignoreVary: true }).then(function (m) { return m ? { cache: k, res: m } : null; }); }); });
    }, Promise.resolve(null));
  });
}
self.addEventListener('fetch', function (e) {
  var r = e.request; if (r.method !== 'GET') return;
  var u = new URL(r.url); if (u.origin !== location.origin) return;
  var shell = r.mode === 'navigate' && u.pathname === '/' ? '/' : (CASCA.indexOf(u.pathname) >= 0 && u.pathname !== '/' ? u.pathname : '');
  if (shell) {
    return e.respondWith(fetch(r).then(function (res) { if (res.ok) guarda(CACHE, shell, res); return res; })
      .catch(function () { return caches.match(shell, { ignoreVary: true }).then(function (m) { return m || Response.error(); }); }));
  }
  var lista = u.pathname + u.search;
  if (LISTAS.indexOf(lista) >= 0) {
    return e.respondWith(fetch(r).then(function (res) { if (res.ok) guarda(API, lista, res); return res; })
      .catch(function () { return caches.match(lista, { cacheName: API, ignoreVary: true }).then(function (m) { return m || Response.error(); }); }));
  }
  // o que pode estar num jogo guardado: rede; se falhar, a copia (pagina do jogo, cartucho, emulador, capa, save...)
  var p = u.pathname;
  if (p.indexOf('/api/games/') && p.indexOf('/frame/') && p.indexOf('/static/cores/') && p !== '/static/corehost.js') return;   // o resto nem passa por aqui
  e.respondWith(fetch(r).then(function (res) {
    if (res.ok && (u.pathname.indexOf('/api/games/') === 0 || u.pathname.indexOf('/frame/') === 0)) {
      emJogo(r).then(function (a) { if (a) guarda(a.cache, r, res); });   // jogo baixado: mantem a copia em dia
    }
    return res;
  }).catch(function () { return emJogo(r).then(function (a) { return a ? a.res : Response.error(); }); }));
});
