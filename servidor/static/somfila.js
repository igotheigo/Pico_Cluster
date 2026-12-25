/* Som em fila, so na TV box (app Android na TV).
   O PICO-8 oficial (e o corehost dos nucleos) toca o som por um ScriptProcessor: o navegador pede o proximo pedaco de som
   na hora e, se a pagina atrasa um pouco, sai um estalo. Na Mi Box S isso craquelava mesmo com o pedaco 4x maior (1.11.0),
   enquanto a musica do menu (pedacos ja prontos, AudioBufferSource) tocava limpa. Entao, na TV, o ScriptProcessor vira uma
   FILA: a pagina gera o som um pouco adiantado e entrega pedacos prontos com hora marcada para tocar. Se mesmo assim faltar
   som (a fila esvaziou), a folga aumenta sozinha (de 200 ms ate 600 ms). Fora da TV nada muda.
   Ajustes > App Android > "Som dos jogos": Fila (padrao) ou Normal (como antes), salvo neste aparelho (pc.tvsom). */
(function () {
  'use strict';
  var TOP = window;
  try { if (window.parent !== window && window.parent.PicoApp) TOP = window.parent; } catch (e) { /* ok */ }
  function ehTV() { try { var P = TOP.PicoApp; return !!(P && P.tv && P.tv()); } catch (e) { return false; } }
  function modo() { try { return TOP.localStorage.getItem('pc.tvsom') === 'normal' ? 'normal' : 'fila'; } catch (e) { return 'fila'; } }

  /* folga = quanto som fica pronto na frente. Comeca em 200 ms e cresce sozinha quando falta som; o valor que deu certo fica
     guardado neste aparelho (pc.tvsom.folga2), para o proximo jogo ja comecar com ele. */
  var MIN = 0.2, MAX = 0.6, PASSO = 0.06, ABERTURA = 4;   // segundos; ABERTURA: o jogo carregando trava a pagina, nao conta como falha
  function folgaSalva() { var v = 0; try { v = parseFloat(TOP.localStorage.getItem('pc.tvsom.folga2')); } catch (e) { /* ok */ } return v >= MIN && v <= MAX ? v : MIN; }
  function guardaFolga(v) { try { TOP.localStorage.setItem('pc.tvsom.folga2', v.toFixed(2)); } catch (e) { /* ok */ } }
  var info = { faltas: 0, folga: 0, pedacos: 0, espera: 0, carga: 0, fps: 0 };
  var custo = 0, desde = 0, quadros = 0;   // quanto do tempo vai em preparar o som e quantos quadros por segundo a pagina faz
  function guardaInfo() {
    var agora = performance.now(), dt = agora - desde;
    if (!info.pedacos || !dt) return;
    info.carga = custo / dt; info.fps = quadros / dt * 1000; custo = 0; quadros = 0; desde = agora;
    try { TOP.localStorage.setItem('pc.tvsom.info', JSON.stringify({ faltas: info.faltas, folga: Math.round(info.folga * 1000), espera: Math.round(info.espera),
      carga: Math.round(info.carga * 100), fps: Math.round(info.fps), leve: window.__pcWasm === 'ok', nucleo: !!window.__pcCore, t: Date.now() })); } catch (e) { /* ok */ }
  }

  /* o evento que o onaudioprocess recebe: um pedaco de n quadros de um AudioBuffer maior */
  function evento(buf, off, n, t) {
    return { playbackTime: t, inputBuffer: null, outputBuffer: { length: n, numberOfChannels: buf.numberOfChannels, sampleRate: buf.sampleRate,
      duration: n / buf.sampleRate, getChannelData: function (c) { return buf.getChannelData(c).subarray(off, off + n); } } };
  }

  /* imita um ScriptProcessorNode: quem usa so define onaudioprocess e chama connect(destino) */
  function fila(ctx, n, canais) {
    n = n || 1024; canais = canais || 1;
    var Q = Math.max(1, Math.round(1024 / n)) * n;   // quadros por pedaco entregue (~21 ms a 48 kHz): efeito que muda a cada quadro do jogo sai liso
    // o relogio do som anda em saltos do tamanho do buffer do aparelho (baseLatency): a folga tem de cobrir pelo menos 2 deles
    var quadro = -1, folga = Math.min(MAX, Math.max(folgaSalva(), 2 * (ctx.baseLatency || 0) + 0.1)), timer = 0, raf = 0, inicio = 0, ult = 0, limpo = 0;
    var no = { bufferSize: n, numberOfInputs: 0, numberOfOutputs: 1, channelCount: canais, context: ctx, onaudioprocess: null, _dst: null,
      connect: function (d) { no._dst = d; liga(); return d; },
      disconnect: function () { no._dst = null; desliga(); },
      addEventListener: function (tipo, f) { if (tipo === 'audioprocess') no.onaudioprocess = f; },
      removeEventListener: function (tipo, f) { if (tipo === 'audioprocess' && no.onaudioprocess === f) no.onaudioprocess = null; } };
    function enche() {
      if (!no._dst || !no.onaudioprocess) return;
      if (ctx.state !== 'running') { ult = 0; return; }   // pausado: o relogio do som para junto, a fila continua valendo
      var sr = ctx.sampleRate, agora = ctx.currentTime, t0 = performance.now(), emenda = false;
      if (!inicio) { inicio = agora; desde = t0; custo = 0; quadros = 0; }
      if (ult && agora - inicio > ABERTURA) info.espera = Math.max(info.espera, t0 - ult);   // maior tempo que a pagina ficou travada
      ult = t0;
      if (!limpo) limpo = agora;
      if (agora - limpo > 60) { limpo = agora; var fs = folgaSalva(); if (fs > MIN) guardaFolga(Math.max(MIN, fs - 0.04)); }   // 1 min sem falha: o proximo jogo comeca com menos atraso
      if (quadro < 0) { quadro = Math.ceil((agora + 0.03) * sr); emenda = true; }
      else if (quadro / sr < agora + 0.004) {              // a fila esvaziou: faltou som -> mais folga
        if (agora - inicio > ABERTURA) {
          info.faltas++; folga = Math.min(MAX, folga + PASSO);
          guardaFolga(folga); limpo = agora;
        }
        quadro = Math.ceil((agora + 0.03) * sr); emenda = true;
      }
      for (var g = 0; g < 10 && quadro / sr < agora + folga; g++) {   // no maximo 10 pedacos por vez, para nao travar o jogo
        var buf = ctx.createBuffer(canais, Q, sr), t = quadro / sr;
        for (var off = 0; off < Q; off += n) no.onaudioprocess.call(no, evento(buf, off, n, t + off / sr));
        if (emenda) {                                      // recomecando depois de um buraco: sobe o volume em 5 ms (sem estalo)
          var k = Math.min(Q, Math.round(sr * 0.005));
          for (var c = 0; c < canais; c++) { var d = buf.getChannelData(c); for (var i = 0; i < k; i++) d[i] *= i / k; }
          emenda = false;
        }
        var s = ctx.createBufferSource(); s.buffer = buf; s.connect(no._dst); s.start(t);
        quadro += Q; info.pedacos++;
      }
      info.folga = folga; custo += performance.now() - t0;
    }
    function quadroAnim() { quadros++; enche(); raf = requestAnimationFrame(quadroAnim); }
    function liga() { if (!timer) { timer = setInterval(enche, 15); raf = requestAnimationFrame(quadroAnim); } enche(); }
    function desliga() { clearInterval(timer); cancelAnimationFrame(raf); timer = 0; }
    return no;
  }

  window.PicoSomFila = { tv: ehTV, modo: modo, fila: fila, info: info };
  if (!ehTV()) return;
  setInterval(guardaInfo, 2000);
  var AC = window.AudioContext || window.webkitAudioContext;
  if (!AC) return;
  // som com folga maior na saida (latencyHint 'playback'), como desde a 1.10.1
  var N = function (o) { return new AC(Object.assign({ latencyHint: 'playback' }, o || {})); };
  N.prototype = AC.prototype;
  window.AudioContext = N; window.webkitAudioContext = N; window.__pcAudioTV = 1;
  if (modo() !== 'fila') return;
  AC.prototype.createScriptProcessor = function (n, entradas, canais) { window.__pcAudioFila = 1; return fila(this, n, canais); };
})();
