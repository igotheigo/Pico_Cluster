// Tira os filtros de imagem do site (servidor/static/filters.js) para o app da TV: node ferramentas/filtros.js  -> assets/filtros.json
const fs = require('fs'), path = require('path'), A = path.join(__dirname, '..');
const el = { classList: { contains: () => false, toggle() {}, add() {}, remove() {} }, getContext: () => null, style: {} };
global.window = global; global.document = { documentElement: el, querySelector: () => null, createElement: () => el, addEventListener() {} };
global.addEventListener = () => {}; global.requestAnimationFrame = () => 0; global.cancelAnimationFrame = () => {};
(0, eval)(fs.readFileSync(path.join(A, '../servidor/static/filters.js'), 'utf8'));
const o = {};
for (const lado of [720, 1080, 2160]) { o[lado] = {}; for (const m of ['crt', 'lines', 'ntsc', 'smooth', 'xbr', 'lcd', 'gb', 'bloom']) o[lado][m] = window.PicoFilters.nativo(m, lado); }
fs.writeFileSync(path.join(A, 'assets/filtros.json'), JSON.stringify(o)); console.log('assets/filtros.json');
