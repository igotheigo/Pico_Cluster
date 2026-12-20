/* PicoCluster - service worker (modo offline, passo 2: instalar como app).
   Sempre tenta a rede primeiro (assim um bloco novo na VM aparece na hora); sem rede, usa a ultima copia guardada da
   "casca" do app (pagina, estilos e scripts). API e jogos ficam so na rede por enquanto: o passo 3 cuida dos jogos offline.
   So funciona no endereco https (o navegador exige). */
var CACHE = 'pc-casca-v1';
var CASCA = ['/', '/static/app.css', '/static/app.js', '/static/player.js', '/static/filters.js', '/static/music.js',
  '/manifest.webmanifest', '/static/icons/icon-192.png', '/static/icons/icon-512.png', '/static/icons/apple-touch-icon.png'];
self.addEventListener('install', function (e) {
  e.waitUntil(caches.open(CACHE).then(function (c) { return c.addAll(CASCA); }).then(function () { return self.skipWaiting(); }));
});
self.addEventListener('activate', function (e) {
  e.waitUntil(caches.keys().then(function (ks) {
    return Promise.all(ks.filter(function (k) { return k.indexOf('pc-casca-') === 0 && k !== CACHE; }).map(function (k) { return caches.delete(k); }));
  }).then(function () { return self.clients.claim(); }));
});
self.addEventListener('fetch', function (e) {
  var r = e.request; if (r.method !== 'GET') return;
  var u = new URL(r.url); if (u.origin !== location.origin) return;
  var key = r.mode === 'navigate' ? '/' : u.pathname;
  if (CASCA.indexOf(key) < 0) return;                         // o resto (API, jogos, capas) vai direto para a rede
  e.respondWith(fetch(r).then(function (res) {
    if (res.ok) { var cp = res.clone(); caches.open(CACHE).then(function (c) { c.put(key, cp); }); }
    return res;
  }).catch(function () { return caches.match(key).then(function (m) { return m || Response.error(); }); }));
});
