/* Som em fila, so na TV box (app Android na TV).
   O PICO-8 oficial (e o corehost dos nucleos) toca o som por um ScriptProcessor: o navegador pede o proximo pedaco de som
   na hora e, se a pagina atrasa um pouco, sai um estalo. Na Mi Box S isso craquelava mesmo com o pedaco 4x maior (1.11.0),
   enquanto a musica do menu (pedacos ja prontos, AudioBufferSource) tocava limpa. Entao, na TV, o ScriptProcessor vira uma
   FILA: a pagina gera o som um pouco adiantado e entrega pedacos prontos com hora marcada para tocar. Se mesmo assim faltar
   som (a fila esvaziou), a folga aumenta sozinha (de 120 ms ate 400 ms). Fora da TV nada muda.
   Ajustes > App Android > "Som dos jogos": Fila (padrao) ou Normal (como antes), salvo neste aparelho (pc.tvsom). */
(function () {
  'use strict';
  var TOP = window;
  try { if (window.parent !== window && window.parent.PicoApp) TOP = window.parent; } catch (e) { /* ok */ }
  function ehTV() { try { var P = TOP.PicoApp; return !!(P && P.tv && P.tv()); } catch (e) { return false; } }
  function modo() { try { return TOP.localStorage.getItem('pc.tvsom') === 'normal' ? 'normal' : 'fila'; } catch (e) { return 'fila'; } }

  var info = { faltas: 0, folga: 0, pedacos: 0 };
  function guardaInfo() { try { TOP.localStorage.setItem('pc.tvsom.info', JSON.stringify({ faltas: info.faltas, folga: Math.round(info.folga * 1000), t: Date.now() })); } catch (e) { /* ok */ } }

  /* o evento que o onaudioprocess recebe: um pedaco de n quadros de um AudioBuffer maior */
  function evento(buf, off, n, t) {
    return { playbackTime: t, inputBuffer: null, outputBuffer: { length: n, numberOfChannels: buf.numberOfChannels, sampleRate: buf.sampleRate,
      duration: n / buf.sampleRate, getChannelData: function (c) { return buf.getChannelData(c).subarray(off, off + n); } } };
  }

  /* imita um ScriptProcessorNode: quem usa so define onaudioprocess e chama connect(destino) */
  function fila(ctx, n, canais) {
    n = n || 1024; canais = canais || 1;
    var Q = Math.max(1, Math.round(2048 / n)) * n;   // quadros por pedaco entregue (~43 ms a 48 kHz)
    var quadro = -1, folga = 0.12, timer = 0, raf = 0;
    var no = { bufferSize: n, numberOfInputs: 0, numberOfOutputs: 1, channelCount: canais, context: ctx, onaudioprocess: null, _dst: null,
      connect: function (d) { no._dst = d; liga(); return d; },
      disconnect: function () { no._dst = null; desliga(); },
      addEventListener: function (tipo, f) { if (tipo === 'audioprocess') no.onaudioprocess = f; },
      removeEventListener: function (tipo, f) { if (tipo === 'audioprocess' && no.onaudioprocess === f) no.onaudioprocess = null; } };
    function enche() {
      if (!no._dst || !no.onaudioprocess) return;
      if (ctx.state !== 'running') { quadro = -1; return; }          // pausado: recomeca do zero quando voltar
      var sr = ctx.sampleRate, agora = ctx.currentTime;
      if (quadro < 0) quadro = Math.ceil((agora + 0.03) * sr);
      else if (quadro / sr < agora + 0.005) {                           // a fila esvaziou: faltou som -> mais folga
        info.faltas++; folga = Math.min(0.4, folga + 0.04); quadro = Math.ceil((agora + 0.03) * sr);
      }
      for (var g = 0; g < 16 && quadro / sr < agora + folga; g++) {
        var buf = ctx.createBuffer(canais, Q, sr), t = quadro / sr;
        for (var off = 0; off < Q; off += n) no.onaudioprocess.call(no, evento(buf, off, n, t + off / sr));
        var s = ctx.createBufferSource(); s.buffer = buf; s.connect(no._dst); s.start(t);
        quadro += Q; info.pedacos++;
      }
      info.folga = folga;
    }
    function quadroAnim() { enche(); raf = requestAnimationFrame(quadroAnim); }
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
