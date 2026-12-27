/* PicoCluster - filtros de imagem (WebGL): CRT, Suave (Scale2x/EPX duas vezes = 4x), LCD de portatil, Game Boy verde,
   Brilho (bloom), So linhas, Suave HD (xBR nivel 2) e TV antiga (NTSC: cor borrada, chuvisco).
   Le o #canvas do jogo (iframe da mesma origem) a cada quadro e desenha por cima.
   Visual segue PICOCLUSTER_CHECKLIST.md (filtros CRT e suavizacao) e APPLE.md. */
(function () {
  'use strict';
  var VS = 'attribute vec2 p; varying vec2 uv; void main(){ uv = p * 0.5 + 0.5; gl_Position = vec4(p, 0.0, 1.0); }';
  // Scale2x/EPX com y para cima (textura enviada com FLIP_Y): A = acima, D = abaixo, C = esquerda, B = direita
  var FS_EPX = [
    'precision mediump float; varying vec2 uv; uniform sampler2D t; uniform float n;',
    'vec3 px(vec2 q){ return texture2D(t, (q + 0.5) / n).rgb; }',
    'bool eq(vec3 a, vec3 b){ return all(lessThan(abs(a - b), vec3(0.004))); }',
    'void main(){',
    '  vec2 o = floor(uv * n * 2.0); vec2 q = floor(o / 2.0); vec2 f = o - q * 2.0;',
    '  vec3 P = px(q), A = px(q + vec2(0.0, 1.0)), D = px(q - vec2(0.0, 1.0)), C = px(q - vec2(1.0, 0.0)), B = px(q + vec2(1.0, 0.0));',
    '  vec3 r = P;',
    '  if (f.x < 0.5 && f.y > 0.5) { if (eq(C, A) && !eq(C, D) && !eq(A, B)) r = A; }',
    '  else if (f.x > 0.5 && f.y > 0.5) { if (eq(A, B) && !eq(A, C) && !eq(B, D)) r = B; }',
    '  else if (f.x < 0.5 && f.y < 0.5) { if (eq(D, C) && !eq(D, B) && !eq(C, A)) r = C; }',
    '  else { if (eq(B, D) && !eq(B, A) && !eq(D, C)) r = D; }',
    '  gl_FragColor = vec4(r, 1.0);',
    '}'].join('\n');
  // CRT: curvatura, linha de varredura por linha do PICO-8, mascara RGB, vinheta
  var FS_CRT = [
    'precision mediump float; varying vec2 uv; uniform sampler2D t; uniform vec2 res;',
    'vec2 warp(vec2 u){ u = u * 2.0 - 1.0; u *= 1.0 + vec2(u.y * u.y, u.x * u.x) * 0.045; return u * 0.5 + 0.5; }',
    'void main(){',
    '  vec2 w = warp(uv);',
    '  if (w.x < 0.0 || w.x > 1.0 || w.y < 0.0 || w.y > 1.0) { gl_FragColor = vec4(0.0, 0.0, 0.0, 1.0); return; }',
    '  vec3 c = texture2D(t, (floor(w * 128.0) + 0.5) / 128.0).rgb;',
    '  float row = fract(w.y * 128.0);',
    '  c *= 0.62 + 0.48 * sin(row * 3.14159);',
    '  float m = mod(floor(gl_FragCoord.x), 3.0);',
    '  c *= (m < 1.0 ? vec3(1.08, 0.86, 0.86) : (m < 2.0 ? vec3(0.86, 1.08, 0.86) : vec3(0.86, 0.86, 1.08)));',
    '  vec2 v = w * (1.0 - w); c *= clamp(pow(v.x * v.y * 18.0, 0.22), 0.0, 1.0);',
    '  c = pow(c * 1.12, vec3(0.92));',
    '  gl_FragColor = vec4(c, 1.0);',
    '}'].join('\n');

  // LCD de portatil, passo 1 (128x128): rastro = mistura com o quadro anterior (a tela de cristal liquido demora a trocar)
  var FS_GHOST = [
    'precision mediump float; varying vec2 uv; uniform sampler2D t; uniform sampler2D prev; uniform float keep;',
    'void main(){ vec3 c = texture2D(t, (floor(uv * 128.0) + 0.5) / 128.0).rgb; vec3 p = texture2D(prev, uv).rgb;',
    '  gl_FragColor = vec4(mix(c, p, keep), 1.0); }'].join('\n');
  // LCD de portatil, passo 2 (tela): grade fina escura entre os pixels e um tom levemente quente; o preto continua preto
  var FS_LCD = [
    'precision mediump float; varying vec2 uv; uniform sampler2D t; uniform float grid;',
    'void main(){',
    '  vec3 c = texture2D(t, (floor(uv * 128.0) + 0.5) / 128.0).rgb;',
    '  vec2 f = fract(uv * 128.0); float g = step(grid, f.x) * step(grid, f.y) * step(f.x, 1.0 - grid * 0.35) * step(f.y, 1.0 - grid * 0.35);',
    '  c *= vec3(1.0, 0.98, 0.94);',   // leve tom quente de tela com luz de fundo, sem clarear o preto (pedido do Igor)
    '  c *= mix(0.58, 1.0, g);',
    '  gl_FragColor = vec4(c, 1.0);',
    '}'].join('\n');
  // Game Boy verde: cada cor do PICO-8 (16 normais + 16 secretas) vira um de 8 tons de verde. A cor mais proxima da tabela decide.
  var FS_GB = [
    'precision mediump float; varying vec2 uv; uniform sampler2D t; uniform vec3 pal[32]; uniform vec3 outc[32]; uniform float grid;',
    'void main(){',
    '  vec3 c = texture2D(t, (floor(uv * 128.0) + 0.5) / 128.0).rgb; vec3 r = outc[0]; float best = 9.0;',
    '  for (int i = 0; i < 32; i++) { vec3 d = c - pal[i]; float e = dot(d, d); if (e < best) { best = e; r = outc[i]; } }',
    '  vec2 f = fract(uv * 128.0); float g = step(grid, f.x) * step(grid, f.y);',
    '  r *= mix(0.9, 1.0, g);',
    '  gl_FragColor = vec4(r, 1.0);',
    '}'].join('\n');
  // So linhas: as linhas horizontais do CRT, sem curvatura, mascara nem cantos escuros (o visual retro mais limpo)
  var FS_LINES = [
    'precision mediump float; varying vec2 uv; uniform sampler2D t;',
    'void main(){',
    '  vec3 c = texture2D(t, (floor(uv * 128.0) + 0.5) / 128.0).rgb;',
    '  float row = fract(uv.y * 128.0);',
    '  c *= 0.5 + 0.56 * sin(row * 3.14159);',
    '  gl_FragColor = vec4(pow(c * 1.1, vec3(0.94)), 1.0);',
    '}'].join('\n');
  // Brilho (bloom), passo 1 (64x64): so o que e claro passa (com transicao suave), o resto fica preto
  var FS_BRIGHT = [
    'precision mediump float; varying vec2 uv; uniform sampler2D t;',
    'void main(){ vec3 a = texture2D(t, (floor(uv * 128.0) + 0.5) / 128.0).rgb, b = texture2D(t, (floor(uv * 128.0) + vec2(1.5, 0.5)) / 128.0).rgb;',
    '  vec3 c = max(a, b); float l = dot(c, vec3(0.299, 0.587, 0.114));',
    '  gl_FragColor = vec4(c * smoothstep(0.45, 0.85, l), 1.0); }'].join('\n');
  // Brilho, passos 2 e 3: desfoque gaussiano separado (horizontal e depois vertical) na imagem pequena
  var FS_BLUR = [
    'precision mediump float; varying vec2 uv; uniform sampler2D t; uniform vec2 dir;',
    'void main(){ vec3 c = texture2D(t, uv).rgb * 0.2;',
    '  c += (texture2D(t, uv + dir * 1.4).rgb + texture2D(t, uv - dir * 1.4).rgb) * 0.18;',
    '  c += (texture2D(t, uv + dir * 3.3).rgb + texture2D(t, uv - dir * 3.3).rgb) * 0.13;',
    '  c += (texture2D(t, uv + dir * 5.3).rgb + texture2D(t, uv - dir * 5.3).rgb) * 0.07;',
    '  c += (texture2D(t, uv + dir * 7.4).rgb + texture2D(t, uv - dir * 7.4).rgb) * 0.04;',
    '  gl_FragColor = vec4(c * 1.0, 1.0); }'].join('\n');
  // Brilho, passo 4 (tela): o jogo nitido + o brilho suave somado por cima (sem passar do branco)
  var FS_BLOOM = [
    'precision mediump float; varying vec2 uv; uniform sampler2D t; uniform sampler2D glow; uniform float k;',
    'void main(){ vec3 c = texture2D(t, (floor(uv * 128.0) + 0.5) / 128.0).rgb; vec3 g = texture2D(glow, uv).rgb;',
    '  gl_FragColor = vec4(1.0 - (1.0 - c) * (1.0 - g * k), 1.0); }'].join('\n');
  var FS_COPIA = 'precision mediump float; varying vec2 uv; uniform sampler2D t; void main(){ gl_FragColor = vec4(texture2D(t, uv).rgb, 1.0); }';
  /* Suave HD: xBR nivel 2 (algoritmo do Hyllian, reescrito para WebGL 1). Para cada ponto da tela olha uma vizinhanca 5x5 do PICO-8,
     decide se ha uma borda diagonal (45, 30 ou 60 graus) em cada um dos 4 cantos do pixel e mistura com o vizinho ao longo dela,
     com a borda suavizada em ~1 pixel da tela. Feito direto na resolucao da tela (nao tem tamanho fixo como o Suave/EPX).
     "Booleanos" sao vec4 de 0/1 porque o WebGL 1 nao faz && em bvec4. As 4 componentes = os 4 cantos (girando 90 graus). */
  var FS_XBR = [
    '#ifdef GL_FRAGMENT_PRECISION_HIGH\nprecision highp float;\n#else\nprecision mediump float;\n#endif',
    'varying vec2 uv; uniform sampler2D t; uniform float delta;',
    'const vec3 Yw = 48.0 * vec3(0.2126, 0.7152, 0.0722);',
    'vec3 P(vec2 q){ return texture2D(t, (q + 0.5) / 128.0).rgb; }',
    'vec4 df(vec4 a, vec4 b){ return abs(a - b); }',
    'vec4 eq(vec4 a, vec4 b){ return vec4(lessThan(df(a, b), vec4(10.0))); }',
    'vec4 ne(vec4 a, vec4 b){ return vec4(notEqual(a, b)); }',
    'vec4 wd(vec4 a, vec4 b, vec4 c, vec4 d, vec4 e, vec4 f, vec4 g, vec4 h){ return df(a,b) + df(a,c) + df(d,e) + df(d,f) + 4.0 * df(g,h); }',
    'vec4 lum4(vec3 a, vec3 b, vec3 c, vec3 d){ return vec4(dot(a, Yw), dot(b, Yw), dot(c, Yw), dot(d, Yw)); }',
    'float cdf(vec3 a, vec3 b){ vec3 d = abs(a - b); return d.r + d.g + d.b; }',
    'void main(){',
    '  vec2 pos = uv * 128.0, q = floor(pos), fp = fract(pos);',
    '  vec2 X = vec2(1.0, 0.0), Yv = vec2(0.0, 1.0);',   // y para cima: B fica acima de E
    '  vec3 A1 = P(q - X + 2.0*Yv), B1 = P(q + 2.0*Yv), C1 = P(q + X + 2.0*Yv);',
    '  vec3 A0 = P(q - 2.0*X + Yv), A = P(q - X + Yv), B = P(q + Yv), C = P(q + X + Yv), C4 = P(q + 2.0*X + Yv);',
    '  vec3 D0 = P(q - 2.0*X), D = P(q - X), E = P(q), F = P(q + X), F4 = P(q + 2.0*X);',
    '  vec3 G0 = P(q - 2.0*X - Yv), G = P(q - X - Yv), H = P(q - Yv), I = P(q + X - Yv), I4 = P(q + 2.0*X - Yv);',
    '  vec3 G5 = P(q - X - 2.0*Yv), H5 = P(q - 2.0*Yv), I5 = P(q + X - 2.0*Yv);',
    '  fp.y = 1.0 - fp.y;',                               // as formulas do xBR contam y para baixo
    '  vec4 b = lum4(B, D, H, F), c = lum4(C, A, G, I), e = lum4(E, E, E, E);',
    '  vec4 d = b.yzwx, f = b.wxyz, g = c.zwxy, h = b.zwxy, i = c.wxyz;',
    '  vec4 i4 = lum4(I4, C1, A0, G5), i5 = lum4(I5, C4, A1, G0), h5 = lum4(H5, F4, B1, D0), f4 = h5.yzwx;',
    '  vec4 Ao = vec4(1.0, -1.0, -1.0, 1.0), Bo = vec4(1.0, 1.0, -1.0, -1.0), Co = vec4(1.5, 0.5, -0.5, 0.5);',
    '  vec4 Bx = vec4(0.5, 2.0, -0.5, -2.0), Cx = vec4(1.0, 1.0, -0.5, 0.0);',
    '  vec4 By = vec4(2.0, 0.5, -2.0, -0.5), Cy = vec4(2.0, 0.0, -1.0, 0.5), Ci = vec4(0.25);',
    '  vec4 fx = Ao * fp.y + Bo * fp.x, fxl = Ao * fp.y + Bx * fp.x, fxu = Ao * fp.y + By * fp.x;',
    '  vec4 r0 = ne(e, f) * ne(e, h);',
    '  vec4 r1 = r0 * max(max((1.0 - eq(f, b)) * (1.0 - eq(h, d)), eq(e, i) * (1.0 - eq(f, i4)) * (1.0 - eq(h, i5))), max(eq(e, g), eq(e, c)));',
    '  vec4 rl = ne(e, g) * ne(d, g), ru = ne(e, c) * ne(b, c);',
    '  vec4 dl = vec4(delta);',
    '  vec4 fx45i = clamp((fx + dl - Co - Ci) / (2.0 * dl), 0.0, 1.0), fx45 = clamp((fx + dl - Co) / (2.0 * dl), 0.0, 1.0);',
    '  vec4 fx30 = clamp((fxl + dl - Cx) / (2.0 * dl), 0.0, 1.0), fx60 = clamp((fxu + dl - Cy) / (2.0 * dl), 0.0, 1.0);',
    '  vec4 edr = vec4(lessThan(wd(e, c, g, i, h5, f4, h, f), wd(h, d, i5, f, i4, b, e, i))) * r1;',
    '  vec4 edrl = vec4(lessThanEqual(2.0 * df(f, g), df(h, c))) * rl * edr, edru = vec4(greaterThanEqual(df(f, g), 2.0 * df(h, c))) * ru * edr;',
    '  fx45 *= edr; fx30 *= edrl; fx60 *= edru; fx45i *= edr;',
    '  vec4 px = vec4(lessThanEqual(df(e, f), df(e, h)));',
    '  vec4 mx = max(max(fx30, fx60), max(fx45, fx45i));',
    '  vec3 r1c = mix(E, mix(H, F, px.x), mx.x); r1c = mix(r1c, mix(B, D, px.z), mx.z);',
    '  vec3 r2c = mix(E, mix(F, B, px.y), mx.y); r2c = mix(r2c, mix(D, H, px.w), mx.w);',
    '  gl_FragColor = vec4(mix(r1c, r2c, step(cdf(E, r1c), cdf(E, r2c))), 1.0);',
    '}'].join('\n');
  /* TV antiga (NTSC / fliperama): a cor "escorre" para os lados (cor borrada bem mais que o brilho, como no cabo de video
     composto), linhas de varredura, curvatura leve, chuvisco que se mexe e uma faixa clara rolando devagar. Com "Reduzir
     movimento" o chuvisco e a faixa param. */
  var FS_NTSC = [
    'precision mediump float; varying vec2 uv; uniform sampler2D t; uniform float time; uniform float anim;',
    'const mat3 toYIQ = mat3(0.299, 0.596, 0.211, 0.587, -0.274, -0.523, 0.114, -0.322, 0.312);',
    'const mat3 toRGB = mat3(1.0, 1.0, 1.0, 0.956, -0.272, -1.106, 0.621, -0.647, 1.703);',
    'vec2 warp(vec2 u){ u = u * 2.0 - 1.0; u *= 1.0 + vec2(u.y * u.y, u.x * u.x) * 0.025; return u * 0.5 + 0.5; }',
    'vec3 S(vec2 w, float dx){ return toYIQ * texture2D(t, vec2(floor(w.x * 128.0 + dx) + 0.5, floor(w.y * 128.0) + 0.5) / 128.0).rgb; }',
    'float rnd(vec2 p){ return fract(sin(dot(p, vec2(12.9898, 78.233))) * 43758.5453); }',
    'void main(){',
    '  vec2 w = warp(uv);',
    '  if (w.x < 0.0 || w.x > 1.0 || w.y < 0.0 || w.y > 1.0) { gl_FragColor = vec4(0.0, 0.0, 0.0, 1.0); return; }',
    '  float fx = fract(w.x * 128.0) - 0.5;',
    '  vec3 s0 = S(w, 0.0), sl = S(w, -1.0), sr = S(w, 1.0), sl2 = S(w, -2.0), sr2 = S(w, 2.0);',
    '  float yv = s0.x * 0.7 + (fx < 0.0 ? sl.x : sr.x) * 0.3 * abs(fx) * 2.0 + s0.x * 0.3 * (1.0 - abs(fx) * 2.0);',   // brilho: borra pouco
    '  vec2 iq = s0.yz * 0.36 + (sl.yz + sr.yz) * 0.22 + (sl2.yz + sr2.yz) * 0.1;',                                         // cor: borra bastante
    '  vec3 c = clamp(toRGB * vec3(yv, iq), 0.0, 1.0);',
    '  c *= 0.66 + 0.42 * sin(fract(w.y * 128.0) * 3.14159);',                                                             // linhas
    '  float n = rnd(floor(gl_FragCoord.xy / 2.0) + vec2(floor(time * 24.0) * anim * 7.0, 0.0)) - 0.5;',                    // chuvisco
    '  c += n * 0.07;',
    '  c *= 1.0 + 0.035 * anim * sin((w.y + time * 0.12) * 6.2832);',                                                      // faixa rolando
    '  vec2 v = w * (1.0 - w); c *= clamp(pow(v.x * v.y * 22.0, 0.18), 0.0, 1.0);',
    '  gl_FragColor = vec4(pow(clamp(c * 1.08, 0.0, 1.0), vec3(0.95)), 1.0);',
    '}'].join('\n');
  /* Por que 8 tons e nao 4 (conversa com o Igor): com 4 tons, 4 cores do PICO-8 cairiam em cada tom e muita coisa sumiria
     (vermelho, verde-escuro, marrom e lilas ficariam iguais). Com 8, cada tom recebe exatamente 2 cores, as duas de brilho mais
     parecido (L* do CIELAB): preto+azul-escuro, roxo+cinza, marrom+verde-escuro, lilas+vermelho, rosa+azul, laranja+cinza-claro,
     verde+pessego, amarelo+branco. As 16 cores secretas vao para o tom de brilho mais proximo. */
  var P8 = ['000000', '1d2b53', '7e2553', '008751', 'ab5236', '5f574f', 'c2c3c7', 'fff1e8', 'ff004d', 'ffa300', 'ffec27', '00e436', '29adff', '83769c', 'ff77a8', 'ffccaa',
            '291814', '111d35', '422136', '125359', '742f29', '49333b', 'a28879', 'f3ef7d', 'be1250', 'ff6c24', 'a8e72e', '00b543', '065ab5', '754665', 'ff6e59', 'ff9d81'];
  var GB = ['0f380f', '1f4d1f', '306230', '4e7a25', '6d931a', '8bac0f', 'aac457', 'cadc9f'];
  var GB_TONE = { 0: 0, 1: 0, 2: 1, 5: 1, 4: 2, 3: 2, 13: 3, 8: 3, 14: 4, 12: 4, 9: 5, 6: 5, 11: 6, 15: 6, 10: 7, 7: 7 };
  function hex3(h) { return [parseInt(h.slice(0, 2), 16) / 255, parseInt(h.slice(2, 4), 16) / 255, parseInt(h.slice(4, 6), 16) / 255]; }
  function lstar(h) {
    var c = hex3(h).map(function (v) { return v <= 0.04045 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); });
    var y = 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2];
    return y > 0.008856 ? 116 * Math.cbrt(y) - 16 : 903.3 * y;
  }
  function gbTables() {
    var toneL = [0, 0, 0, 0, 0, 0, 0, 0], cnt = [0, 0, 0, 0, 0, 0, 0, 0], pal = [], out = [], tone = [];
    for (var i = 0; i < 16; i++) { toneL[GB_TONE[i]] += lstar(P8[i]); cnt[GB_TONE[i]]++; }
    toneL = toneL.map(function (v, k) { return v / cnt[k]; });
    P8.forEach(function (h, i) {
      var k = GB_TONE[i];
      if (k === undefined) { var l = lstar(h); k = 0; toneL.forEach(function (v, j) { if (Math.abs(v - l) < Math.abs(toneL[k] - l)) k = j; }); }
      tone.push(k); pal = pal.concat(hex3(h)); out = out.concat(hex3(GB[k]));
    });
    return { pal: new Float32Array(pal), out: new Float32Array(out), tone: tone };
  }

  var F = { mode: 'none', gl: null, cv: null, raf: 0, prog: {}, tex: null, fbo: null, fboTex: null, frames: 0, warned: false, probe: null, onFail: null };

  function compile(gl, vs, fs) {
    function sh(type, src) { var s = gl.createShader(type); gl.shaderSource(s, src); gl.compileShader(s); if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(s)); return s; }
    var p = gl.createProgram(); gl.attachShader(p, sh(gl.VERTEX_SHADER, vs)); gl.attachShader(p, sh(gl.FRAGMENT_SHADER, fs));
    gl.bindAttribLocation(p, 0, 'p'); gl.linkProgram(p);
    if (!gl.getProgramParameter(p, gl.LINK_STATUS)) throw new Error(gl.getProgramInfoLog(p));
    return p;
  }
  function mkTex(gl) {
    var t = gl.createTexture(); gl.bindTexture(gl.TEXTURE_2D, t);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.NEAREST); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.NEAREST);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
    return t;
  }
  function init(cv) {
    var gl = cv.getContext('webgl', { preserveDrawingBuffer: true, antialias: false, alpha: false });
    if (!gl) return false;
    F.gl = gl; F.cv = cv;
    F.prog.epx = compile(gl, VS, FS_EPX); F.prog.crt = compile(gl, VS, FS_CRT);
    F.prog.ghost = compile(gl, VS, FS_GHOST); F.prog.lcd = compile(gl, VS, FS_LCD); F.prog.gb = compile(gl, VS, FS_GB);
    F.prog.xbr = compile(gl, VS, FS_XBR); F.prog.ntsc = compile(gl, VS, FS_NTSC);
    F.prog.lines = compile(gl, VS, FS_LINES); F.prog.bright = compile(gl, VS, FS_BRIGHT); F.prog.blur = compile(gl, VS, FS_BLUR); F.prog.bloom = compile(gl, VS, FS_BLOOM);
    var tb = gbTables(); gl.useProgram(F.prog.gb);
    gl.uniform3fv(gl.getUniformLocation(F.prog.gb, 'pal'), tb.pal); gl.uniform3fv(gl.getUniformLocation(F.prog.gb, 'outc'), tb.out);
    var b = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, b);
    gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 1, -1, -1, 1, 1, 1]), gl.STATIC_DRAW);
    gl.enableVertexAttribArray(0); gl.vertexAttribPointer(0, 2, gl.FLOAT, false, 0, 0);
    F.tex = mkTex(gl); F.fboTex = mkTex(gl);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, 256, 256, 0, gl.RGBA, gl.UNSIGNED_BYTE, null);
    F.fbo = gl.createFramebuffer(); gl.bindFramebuffer(gl.FRAMEBUFFER, F.fbo);
    gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, F.fboTex, 0);
    gl.bindFramebuffer(gl.FRAMEBUFFER, null);
    F.acc = [0, 1].map(function () {     // duas imagens 128x128 que se revezam (rastro do LCD)
      var tx = mkTex(gl); gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, 128, 128, 0, gl.RGBA, gl.UNSIGNED_BYTE, null);
      var fb = gl.createFramebuffer(); gl.bindFramebuffer(gl.FRAMEBUFFER, fb); gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, tx, 0);
      return { tex: tx, fb: fb };
    });
    gl.bindFramebuffer(gl.FRAMEBUFFER, null); F.accI = 0;
    F.blm = [0, 1].map(function () {     // duas imagens 64x64 com filtro linear (o brilho e macio de proposito)
      var tx = mkTex(gl); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
      gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, 64, 64, 0, gl.RGBA, gl.UNSIGNED_BYTE, null);
      var fb = gl.createFramebuffer(); gl.bindFramebuffer(gl.FRAMEBUFFER, fb); gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, tx, 0);
      return { tex: tx, fb: fb };
    });
    gl.bindFramebuffer(gl.FRAMEBUFFER, null);
    return true;
  }
  function gridSize() {      // grade de ~1 px de tela, qualquer que seja o tamanho do jogo na tela
    var cell = F.cv.width / 128; return Math.min(0.3, Math.max(0.06, 1 / cell));
  }
  function source() {
    var P = window.PicoPlayer, f = P && P.frame;
    try { return f && f.contentDocument && f.contentDocument.getElementById('canvas'); } catch (e) { return null; }
  }
  function blank(src) {   // confere se da para ler a imagem do jogo: true = tudo transparente; 'erro' = o navegador nao deixa ler
    if (!F.probe) { F.probe = document.createElement('canvas'); F.probe.width = F.probe.height = 16; }
    var cx = F.probe.getContext('2d'), d; cx.clearRect(0, 0, 16, 16);
    try { cx.drawImage(src, 0, 0, 16, 16); d = cx.getImageData(0, 0, 16, 16).data; } catch (e) { return 'erro'; }
    for (var i = 3; i < d.length; i += 4) if (d[i] > 0) return false;
    return true;
  }
  /* Bug que o Igor achou: jogo que demora a carregar (cartucho grande, rede lenta) fica com a tela vazia nos primeiros
     segundos; o teste antigo achava que o jogo "nao deixava ler a imagem" e desligava o filtro. Agora o filtro so aparece
     quando o jogo desenha a 1a imagem (ate la o jogo aparece normal por baixo) e so desiste depois de ESPERA sem imagem. */
  var ESPERA = 25000;
  function frame() {
    F.raf = 0;
    if (F.mode === 'none') return;
    var gl = F.gl, src = source();
    if (src && src.width) {
      F.frames++;
      if (!F.seen) {                                   // ainda carregando: confere a cada ~0,5 s se o jogo ja desenhou
        if (F.frames % 30 === 1) {
          var b0 = blank(src), now = performance.now();
          if (b0 === 'erro') return fail('Este jogo não deixa ler a imagem; filtro desligado.');
          if (!b0) { F.seen = true; F.blanks = 0; F.cv.classList.add('on'); size(); }   // tamanho so agora: escondido o canvas mede 0
          else if (!F.t0) F.t0 = now;
          else if (now - F.t0 > (window.__fxEspera || ESPERA)) return fail('Este jogo não deixa ler a imagem; filtro desligado.');
        }
        if (!F.seen) { F.raf = requestAnimationFrame(frame); return; }
      } else if (F.frames % 120 === 0) {               // ja rodando: 2 vezes seguidas sem imagem = desiste
        var b1 = blank(src);
        if (b1 === 'erro') return fail('Este jogo não deixa ler a imagem; filtro desligado.');
        F.blanks = b1 ? (F.blanks || 0) + 1 : 0;
        if (F.blanks >= 2) return fail('Este jogo não deixa ler a imagem; filtro desligado.');
      }
      gl.bindTexture(gl.TEXTURE_2D, F.tex);
      gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL, true);
      gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, src);
      if (F.mode === 'smooth') {
        gl.useProgram(F.prog.epx);
        gl.bindFramebuffer(gl.FRAMEBUFFER, F.fbo); gl.viewport(0, 0, 256, 256);
        gl.uniform1f(gl.getUniformLocation(F.prog.epx, 'n'), 128.0);
        gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);
        gl.bindFramebuffer(gl.FRAMEBUFFER, null); gl.viewport(0, 0, F.cv.width, F.cv.height);
        gl.bindTexture(gl.TEXTURE_2D, F.fboTex);
        gl.uniform1f(gl.getUniformLocation(F.prog.epx, 'n'), 256.0);
        gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);
      } else if (F.mode === 'lcd') {
        var a = F.acc[F.accI], b = F.acc[1 - F.accI];
        gl.useProgram(F.prog.ghost);
        gl.bindFramebuffer(gl.FRAMEBUFFER, a.fb); gl.viewport(0, 0, 128, 128);
        gl.uniform1i(gl.getUniformLocation(F.prog.ghost, 't'), 0); gl.uniform1i(gl.getUniformLocation(F.prog.ghost, 'prev'), 1);
        gl.uniform1f(gl.getUniformLocation(F.prog.ghost, 'keep'), F.frames < 2 ? 0.0 : 0.42);
        gl.activeTexture(gl.TEXTURE1); gl.bindTexture(gl.TEXTURE_2D, b.tex); gl.activeTexture(gl.TEXTURE0);
        gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);
        gl.bindFramebuffer(gl.FRAMEBUFFER, null); gl.viewport(0, 0, F.cv.width, F.cv.height);
        gl.useProgram(F.prog.lcd); gl.bindTexture(gl.TEXTURE_2D, a.tex);
        gl.uniform1f(gl.getUniformLocation(F.prog.lcd, 'grid'), gridSize());
        gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);
        F.accI = 1 - F.accI;
      } else if (F.mode === 'bloom') {
        var A = F.blm[0], B = F.blm[1];
        gl.viewport(0, 0, 64, 64);
        gl.useProgram(F.prog.bright); gl.bindFramebuffer(gl.FRAMEBUFFER, A.fb); gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);
        gl.useProgram(F.prog.blur);
        gl.bindFramebuffer(gl.FRAMEBUFFER, B.fb); gl.bindTexture(gl.TEXTURE_2D, A.tex); gl.uniform2f(gl.getUniformLocation(F.prog.blur, 'dir'), 1 / 64, 0); gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);
        gl.bindFramebuffer(gl.FRAMEBUFFER, A.fb); gl.bindTexture(gl.TEXTURE_2D, B.tex); gl.uniform2f(gl.getUniformLocation(F.prog.blur, 'dir'), 0, 1 / 64); gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);
        gl.bindFramebuffer(gl.FRAMEBUFFER, null); gl.viewport(0, 0, F.cv.width, F.cv.height);
        gl.useProgram(F.prog.bloom);
        gl.uniform1i(gl.getUniformLocation(F.prog.bloom, 't'), 0); gl.uniform1i(gl.getUniformLocation(F.prog.bloom, 'glow'), 1);
        gl.uniform1f(gl.getUniformLocation(F.prog.bloom, 'k'), 1.15);
        gl.activeTexture(gl.TEXTURE1); gl.bindTexture(gl.TEXTURE_2D, A.tex); gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, F.tex);
        gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);
      } else if (F.mode === 'xbr') {
        gl.useProgram(F.prog.xbr);
        gl.viewport(0, 0, F.cv.width, F.cv.height);
        gl.uniform1f(gl.getUniformLocation(F.prog.xbr, 'delta'), Math.max(0.04, Math.min(0.5, 64 / F.cv.width)));   // borda macia de ~1 px da tela
        gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);
      } else if (F.mode === 'ntsc') {
        gl.useProgram(F.prog.ntsc);
        gl.viewport(0, 0, F.cv.width, F.cv.height);
        var still = document.documentElement.classList.contains('rm');
        gl.uniform1f(gl.getUniformLocation(F.prog.ntsc, 'time'), still ? 0 : performance.now() / 1000);
        gl.uniform1f(gl.getUniformLocation(F.prog.ntsc, 'anim'), still ? 0 : 1);
        gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);
      } else if (F.mode === 'lines') {
        gl.useProgram(F.prog.lines);
        gl.viewport(0, 0, F.cv.width, F.cv.height);
        gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);
      } else if (F.mode === 'gb') {
        gl.useProgram(F.prog.gb);
        gl.viewport(0, 0, F.cv.width, F.cv.height);
        gl.uniform1f(gl.getUniformLocation(F.prog.gb, 'grid'), gridSize() * 0.8);
        gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);
      } else {
        gl.useProgram(F.prog.crt);
        gl.viewport(0, 0, F.cv.width, F.cv.height);
        gl.uniform2f(gl.getUniformLocation(F.prog.crt, 'res'), F.cv.width, F.cv.height);
        gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);
      }
    }
    F.raf = requestAnimationFrame(frame);
  }
  function fail(msg) {
    F.mode = 'none'; F.cv.classList.remove('on');
    if (F.onFail) F.onFail(msg);
  }
  function size() {   // offsetWidth: o tamanho de verdade, sem o encolher do menu Home
    if (!F.cv) return;
    if (F.mode === 'smooth') { F.cv.width = F.cv.height = 512; }
    else { var r = F.cv.offsetWidth || F.cv.getBoundingClientRect().width, d = Math.min(window.devicePixelRatio || 1, 2); var s = Math.round(Math.min(1536, Math.max(256, r * d))); F.cv.width = F.cv.height = s; }
  }
  /** mode: 'none' | 'crt' | 'smooth' | 'lcd' | 'gb' | 'bloom' | 'lines' | 'xbr' | 'ntsc' */
  function set(mode, cv, onFail) {
    F.onFail = onFail || F.onFail;
    cancelAnimationFrame(F.raf); F.raf = 0; F.frames = 0; F.blanks = 0; F.seen = false; F.t0 = 0;
    F.mode = mode || 'none';
    if (cv && !F.cv) {
      try { if (!init(cv)) { F.mode = 'none'; if (F.onFail) F.onFail('Este aparelho não tem WebGL; filtro desligado.'); return 'none'; } }
      catch (e) { F.mode = 'none'; if (F.onFail) F.onFail('Não consegui ligar o filtro (' + e.message + ').'); return 'none'; }
    }
    if (!F.cv) return F.mode;
    F.cv.classList.remove('on');   // aparece no 1o quadro com imagem do jogo (frame)
    F.cv.classList.toggle('smooth', F.mode === 'smooth');
    if (F.mode !== 'none') { size(); F.raf = requestAnimationFrame(frame); }
    return F.mode;
  }
  /* o mesmo filtro para o jogo nativo do app Android: a lista de passos com os shaders daqui (o motor compila igual: GLSL do WebGL 1).
     Cada passo: [shader, "largura altura macio guarda-o-anterior anima" (0 0 = a tela), "sampler entrada ..." (-1 = o jogo, -2 = este
     passo no quadro anterior, n = saida do passo n), "uniforme valores", ...]. lado = tamanho do jogo na tela, em pixels. */
  function nativo(mode, lado) {
    lado = Math.round(lado) || 720;
    var grade = Math.min(0.3, Math.max(0.06, 128 / lado)), T = '0 0 0 0 0', still = document.documentElement.classList.contains('rm'), g;
    if (mode === 'smooth') return [[FS_EPX, '256 256 0 0 0', 't -1', 'n 128'], [FS_EPX, '512 512 1 0 0', 't 0', 'n 256'], [FS_COPIA, T, 't 1']];
    if (mode === 'crt') return [[FS_CRT, T, 't -1', 'res ' + lado + ' ' + lado]];
    if (mode === 'lines') return [[FS_LINES, T, 't -1']];
    if (mode === 'xbr') return [[FS_XBR, T, 't -1', 'delta ' + Math.max(0.04, Math.min(0.5, 64 / lado))]];
    if (mode === 'ntsc') return [[FS_NTSC, '0 0 0 0 ' + (still ? 0 : 1), 't -1', 'anim ' + (still ? 0 : 1)]];
    if (mode === 'lcd') return [[FS_GHOST, '128 128 0 1 0', 't -1 prev -2', 'keep 0.42'], [FS_LCD, T, 't 0', 'grid ' + grade]];
    if (mode === 'gb') { g = gbTables(); return [[FS_GB, T, 't -1', 'pal ' + Array.prototype.join.call(g.pal, ' '), 'outc ' + Array.prototype.join.call(g.out, ' '), 'grid ' + grade * 0.8]]; }
    if (mode === 'bloom') return [[FS_BRIGHT, '64 64 1 0 0', 't -1'], [FS_BLUR, '64 64 1 0 0', 't 0', 'dir ' + 1 / 64 + ' 0'], [FS_BLUR, '64 64 1 0 0', 't 1', 'dir 0 ' + 1 / 64], [FS_BLOOM, T, 't -1 glow 2', 'k 1.15']];
    return [];
  }
  addEventListener('resize', function () { if (F.mode !== 'none') size(); });
  window.PicoFilters = { nativo: nativo, set: set, mode: function () { return F.mode; }, gbTones: function () { return gbTables().tone; }, gbPalette: function () { var t = gbTables(); return { pal: t.pal, out: t.out }; }, GB: GB };
})();
