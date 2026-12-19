/* PicoCluster - filtros de imagem (WebGL): CRT e Suave (Scale2x/EPX duas vezes = 4x).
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
    var b = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, b);
    gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 1, -1, -1, 1, 1, 1]), gl.STATIC_DRAW);
    gl.enableVertexAttribArray(0); gl.vertexAttribPointer(0, 2, gl.FLOAT, false, 0, 0);
    F.tex = mkTex(gl); F.fboTex = mkTex(gl);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, 256, 256, 0, gl.RGBA, gl.UNSIGNED_BYTE, null);
    F.fbo = gl.createFramebuffer(); gl.bindFramebuffer(gl.FRAMEBUFFER, F.fbo);
    gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, F.fboTex, 0);
    gl.bindFramebuffer(gl.FRAMEBUFFER, null);
    return true;
  }
  function source() {
    var P = window.PicoPlayer, f = P && P.frame;
    try { return f && f.contentDocument && f.contentDocument.getElementById('canvas'); } catch (e) { return null; }
  }
  function blank(src) {   // a cada ~2 s confere se da para ler a imagem do jogo (nao fica tudo transparente)
    if (!F.probe) { F.probe = document.createElement('canvas'); F.probe.width = F.probe.height = 16; }
    var cx = F.probe.getContext('2d'); cx.clearRect(0, 0, 16, 16);
    try { cx.drawImage(src, 0, 0, 16, 16); } catch (e) { return true; }
    var d = cx.getImageData(0, 0, 16, 16).data;
    for (var i = 3; i < d.length; i += 4) if (d[i] > 0) return false;
    return true;
  }
  function frame() {
    F.raf = 0;
    if (F.mode === 'none') return;
    var gl = F.gl, src = source();
    if (src && src.width) {
      F.frames++;
      if (F.frames % 120 === 0 && blank(src)) { F.blanks = (F.blanks || 0) + 1; if (F.blanks >= 2) return fail('Este jogo não deixa ler a imagem; filtro desligado.'); }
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
  function size() {
    if (!F.cv) return;
    if (F.mode === 'smooth') { F.cv.width = F.cv.height = 512; }
    else { var r = F.cv.getBoundingClientRect(), d = Math.min(window.devicePixelRatio || 1, 2); var s = Math.round(Math.min(1536, Math.max(256, r.width * d))); F.cv.width = F.cv.height = s; }
  }
  /** mode: 'none' | 'crt' | 'smooth' */
  function set(mode, cv, onFail) {
    F.onFail = onFail || F.onFail;
    cancelAnimationFrame(F.raf); F.raf = 0; F.frames = 0; F.blanks = 0;
    F.mode = mode || 'none';
    if (cv && !F.cv) {
      try { if (!init(cv)) { F.mode = 'none'; if (F.onFail) F.onFail('Este aparelho não tem WebGL; filtro desligado.'); return 'none'; } }
      catch (e) { F.mode = 'none'; if (F.onFail) F.onFail('Não consegui ligar o filtro (' + e.message + ').'); return 'none'; }
    }
    if (!F.cv) return F.mode;
    F.cv.classList.toggle('on', F.mode !== 'none');
    F.cv.classList.toggle('smooth', F.mode === 'smooth');
    if (F.mode !== 'none') { size(); F.raf = requestAnimationFrame(frame); }
    return F.mode;
  }
  addEventListener('resize', function () { if (F.mode !== 'none') size(); });
  window.PicoFilters = { set: set, mode: function () { return F.mode; } };
})();
