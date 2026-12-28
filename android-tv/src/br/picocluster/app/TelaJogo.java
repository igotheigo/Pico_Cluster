package br.picocluster.app;

import android.app.Activity;
import android.content.Context;
import android.content.Intent;
import android.graphics.Color;
import android.graphics.drawable.GradientDrawable;
import android.media.AudioAttributes;
import android.media.AudioFocusRequest;
import android.media.AudioManager;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.view.Gravity;
import android.view.KeyEvent;
import android.view.MotionEvent;
import android.view.SurfaceHolder;
import android.view.SurfaceView;
import android.view.View;
import android.view.WindowManager;
import android.widget.FrameLayout;
import android.widget.TextView;
import android.widget.Toast;
import java.io.File;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import org.json.JSONObject;

/** O jogo aberto. Roda num processo separado: se um emulador quebrar, a biblioteca continua de pe, e a memoria volta inteira ao sair. */
public final class TelaJogo extends Activity implements SurfaceHolder.Callback {
    static final String JOGO = "jogo", ESTADO = "estado", OFICIAL = "oficial", CART = "cart";
    private Conta conta; private Api api; private Jogo j; private Progresso g; private Oficial of; private String ver = ""; private File cart, sistema;
    private final Teclas ctl = new Teclas(); private PainelView painel; private TextView capa, medidor; private SurfaceHolder sup;
    private final Handler ui = new Handler(Looper.getMainLooper()); private final ExecutorService disco = Executors.newSingleThreadExecutor(), rede = Executors.newSingleThreadExecutor();
    private volatile boolean aberto, saindo, fechou; private boolean pausado = true, visivel, focoSom, mudo, viuImagem; private long desde; private int voltas;

    @Override protected void onCreate(Bundle b) {
        super.onCreate(b); getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON | WindowManager.LayoutParams.FLAG_FULLSCREEN);
        conta = new Conta(this); api = new Api(this, conta); String id = getIntent().getStringExtra(JOGO); ver = getIntent().getStringExtra(OFICIAL); if (ver == null) ver = "";
        g = new Progresso(this, api, id); j = Jogo.de(Api.leJson(new File(g.p, "jogo.json"))); j.id = id; cart = new File(String.valueOf(getIntent().getStringExtra(CART))); sistema = new File(getFilesDir(), "sistema"); sistema.mkdirs();
        FrameLayout f = new FrameLayout(this); f.setBackgroundColor(Color.BLACK); SurfaceView tela = new SurfaceView(this); tela.getHolder().addCallback(this); f.addView(tela);
        capa = new TextView(this); capa.setBackgroundColor(Color.BLACK); capa.setTextColor(0xccffffff); capa.setTextSize(18); capa.setGravity(Gravity.CENTER); capa.setText("Abrindo " + j.nome + "…"); f.addView(capa, new FrameLayout.LayoutParams(-1, -1));
        medidor = new TextView(this); medidor.setTextColor(Color.WHITE); medidor.setTextSize(13); GradientDrawable fu = new GradientDrawable(); fu.setColor(0xb0000000); fu.setCornerRadius(12); medidor.setBackground(fu); medidor.setPadding(18, 8, 18, 8); medidor.setVisibility(View.GONE);
        FrameLayout.LayoutParams l = new FrameLayout.LayoutParams(-2, -2, Gravity.TOP | Gravity.LEFT); l.setMargins(24, 20, 0, 0); f.addView(medidor, l);
        painel = new PainelView(this); painel.escurece = 130; painel.aoFechar = this::continua; f.addView(painel, new FrameLayout.LayoutParams(-1, -1)); setContentView(f);
        final String estado = b != null && ver.isEmpty() && g.auto().exists() ? g.auto().getPath() : getIntent().getStringExtra(ESTADO); final float hz = getWindowManager().getDefaultDisplay().getRefreshRate(); disco.execute(() -> abre(estado, hz));
    }
    private void abre(String estado, float hz) {
        try {
            if (!Motor.tem(this)) { ui.post(() -> sai("Esta TV não roda o emulador nativo (precisa do Android 9 de 32 bits).")); return; }
            of = new Oficial(this, conta.p); ctl.configura(Botoes.config(conta.tela())); if (!ver.isEmpty()) of.prepara(ver, sistema, g.dados());
            int r = Motor.abrir((ver.isEmpty() ? Motor.nucleo(this) : of.nucleo()).getPath(), sistema.getPath(), g.dados().getPath(), cart.getPath()); if (r != 0) { ui.post(() -> sai("O emulador não abriu este cartucho (" + r + ").")); return; }
            boolean ok = estado == null || !ver.isEmpty() || Motor.carregar(Api.le(new File(estado))); Filtros.usa(this, conta.filtro(), getResources().getDisplayMetrics().heightPixels); aberto = true;
            ui.post(() -> {
                if (saindo || fechou) return; if (!ok) Toast.makeText(this, "Esse savestate não abriu. Comecei do início.", Toast.LENGTH_LONG).show();
                Motor.comecar(hz); if (sup != null) Motor.janela(sup.getSurface()); if (visivel && !painel.aberto()) roda(true); else Motor.pausar(true); espera.run(); ui.postDelayed(ronda, 100);
            });
        } catch (Throwable x) { android.util.Log.e("PicoTV", "abrir", x); ui.post(() -> sai("Não consegui abrir o jogo: " + x.getMessage())); }
    }
    private int imagens() { int[] c = Motor.contas(); return ver.isEmpty() ? c[0] : c[7]; }
    /** Tira a tela preta so depois do primeiro quadro de verdade. */
    private final Runnable espera = new Runnable() { @Override public void run() { if (fechou) return; if (imagens() > 1) { viuImagem = true; capa.setVisibility(View.GONE); } else ui.postDelayed(this, 30); } };

    // ---------- tela, pausa e som ----------
    @Override public void surfaceCreated(SurfaceHolder h) { }
    @Override public void surfaceChanged(SurfaceHolder h, int f, int w, int a) { sup = h; if (aberto && !fechou) Motor.janela(h.getSurface()); }
    @Override public void surfaceDestroyed(SurfaceHolder h) { sup = null; if (aberto && !fechou) Motor.janela(null); }
    private void roda(boolean sim) {
        if (!aberto || fechou) return; if (sim && !focoSom) pedeSom(); ctl.solta();
        if (sim) { if (desde == 0) desde = System.currentTimeMillis(); getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON); } else { fechaTempo(); medida(); getWindow().clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON); }      // pausado, a TV pode apagar a tela
        Motor.pausar(!sim); pausado = !sim;
    }
    private void fechaTempo() { if (desde == 0) return; final long s = (System.currentTimeMillis() - desde) / 1000; desde = 0; disco.execute(() -> { try { Correio.tempo(this, conta.uid(), j.id, s); } catch (Exception x) { } }); }
    private void pedeSom() {
        AudioManager m = (AudioManager) getSystemService(Context.AUDIO_SERVICE);
        focoSom = m.requestAudioFocus(new AudioFocusRequest.Builder(AudioManager.AUDIOFOCUS_GAIN).setAudioAttributes(new AudioAttributes.Builder().setUsage(AudioAttributes.USAGE_GAME).setContentType(AudioAttributes.CONTENT_TYPE_SONIFICATION).build()).setOnAudioFocusChangeListener(c -> { if (c == AudioManager.AUDIOFOCUS_LOSS) focoSom = false; }).build()) == AudioManager.AUDIOFOCUS_REQUEST_GRANTED;
    }
    @Override protected void onStart() { super.onStart(); visivel = true; if (aberto && painel != null && !painel.aberto()) roda(true); }
    @Override protected void onStop() {
        super.onStop(); visivel = false; if (saindo || !aberto || fechou) return;
        roda(false); guardaTudo(); disco.execute(() -> rede.execute(this::envia));
    }

    // ---------- progresso ----------
    private void envia() { try { if (g.sujo()) g.subir(false); } catch (Exception x) { /* fica na TV; conflito e perguntado ao abrir de novo */ } Correio.entregar(this, api, false); }
    private void salvaJogo() { if (fechou && ver.isEmpty()) return; try { if (ver.isEmpty()) Motor.gravar(); if (g.olha()) rede.execute(() -> { try { g.subir(false); } catch (Exception x) { } }); } catch (Exception x) { android.util.Log.w("PicoTV", "save", x); } }
    private void estado(String vaga) throws Exception { byte[] e = Motor.salvar(); if (e == null || e.length == 0) throw new Exception("vazio"); g.guardarEstado(vaga, e, Progresso.png(Motor.foto())); }
    private void guardaTudo() { disco.execute(() -> { if (fechou) return; if (ver.isEmpty()) try { estado("auto"); } catch (Exception x) { android.util.Log.w("PicoTV", "auto", x); } salvaJogo(); }); }
    /** A cada 0,1 s: o atalho de segurar Select e o PICO-8 oficial que fechou. A cada 15 s: save do jogo. */
    private final Runnable ronda = new Runnable() { @Override public void run() {
        if (saindo || fechou) return; ui.postDelayed(this, 100); if (pausado) return; if (ctl.segurou()) { menu(0); return; }
        if (!ver.isEmpty()) { int f = Motor.fim(); if (f != 0) { fimDoOficial(f); return; } }
        voltas++; if (voltas % 10 == 0) { medida(); mostraVelocidade(); } if (voltas % 150 == 0) disco.execute(TelaJogo.this::salvaJogo);
        if (desde != 0 && System.currentTimeMillis() - desde > 300000) { fechaTempo(); desde = System.currentTimeMillis(); }
    } };
    private void fimDoOficial(int f) { String q = f == 1000 ? null : (viuImagem ? "O PICO-8 fechou sozinho" : "O PICO-8 " + ver + " não abriu nesta TV") + " (código " + f + ").\n" + Oficial.queixa(sistema, g.dados()); saindo = true; roda(false); if (q != null) capa.setText(""); capa.setVisibility(View.VISIBLE); termina(q); }

    /** Numeros desta partida, para saber se a box deu conta. */
    private JSONObject medida; private int q0; private long m0;
    private void medida() {
        if (!aberto || fechou) return; int[] c = Motor.contas(); if (c[1] < 3000) return;
        try { medida = new JSONObject().put("nome", j.nome).put("nucleo", ver.isEmpty() ? "FAKE-08" : "PICO-8 " + ver).put("velocidade", Math.min(100, Math.round(c[0] * 100000.0 / 60 / c[1]))).put("imagens", Math.round((ver.isEmpty() ? c[0] : c[7]) * 1000.0 / c[1])).put("ocupado", Math.min(100, Math.round((ver.isEmpty() ? c[2] : c[8]) * 100.0 / c[1]))).put("som", c[3]).put("pior", c[5] / 10); } catch (Exception x) { }
    }
    private void mostraVelocidade() {
        if (!conta.velocidade()) { medidor.setVisibility(View.GONE); return; } int[] c = Motor.contas(); int q = ver.isEmpty() ? c[0] : c[7]; long t = System.nanoTime();
        if (m0 != 0) { medidor.setText(String.format(new java.util.Locale("pt", "BR"), "%.0f quadros/s · ocupado %d%% · som falhou %d", (q - q0) * 1e9 / (t - m0), medida == null ? 0 : medida.optInt("ocupado"), c[3])); medidor.setVisibility(View.VISIBLE); } q0 = q; m0 = t;
    }

    // ---------- menu ----------
    private void menu(int foco) {
        if (!aberto || saindo || fechou) return; if (!pausado) roda(false); m0 = 0;
        Painel p = new Painel(j.nome, (ver.isEmpty() ? "FAKE-08" : "PICO-8 " + ver) + (medida == null ? "" : "  ·  " + (ver.isEmpty() ? "velocidade " + medida.optInt("velocidade") + "%" : medida.optInt("imagens") + " imagens por segundo")));
        p.mais("Continuar", null, painel::fechar); if (ver.isEmpty()) p.mais("Salvar estado", "›", this::escolheVaga).mais("Carregar estado", "›", this::listaEstados);
        p.mais("Apertar Start (pausa)", null, this::aperta); p.mais("Filtro de imagem", Filtros.nome(conta.filtro()), this::filtros);
        p.mais("Som", mudo ? "Desligado" : "Ligado", () -> { mudo = !mudo; Motor.calar(mudo); menu(painel.painel.foco); }).mais("Mostrar velocidade", conta.velocidade() ? "Sim" : "Não", () -> { conta.por("velocidade", !conta.velocidade()); if (!conta.velocidade()) medidor.setVisibility(View.GONE); menu(painel.painel.foco); });
        p.mais("Reiniciar o jogo", null, this::reinicia).mais("Sair do jogo", null, this::sairJogo); p.foco = Math.min(foco, p.linhas.size() - 1); painel.abrir(p);
    }
    private void continua() { if (visivel) ui.postDelayed(() -> { if (!painel.aberto() && !saindo && visivel) roda(true); }, 60); }
    private void aperta() { painel.fechar(); ui.postDelayed(() -> Motor.botoes(0, Teclas.START, 0), 220); ui.postDelayed(() -> Motor.botoes(0, 0, 0), 320); }
    private void filtros() {
        Painel p = new Painel("Filtro de imagem", "O jogo atrás já mostra o filtro."); p.antes = painel.painel;
        for (String[] f : Filtros.TODOS) { if (f[0].equals(conta.filtro())) p.foco = p.linhas.size(); p.mais(f[1], f[0].equals(conta.filtro()) ? "●" : null, () -> { conta.por("filtro", f[0]); Filtros.usa(this, f[0], getResources().getDisplayMetrics().heightPixels); int n = painel.painel.foco; Painel antes = painel.painel.antes; filtros(); painel.painel.antes = antes; painel.painel.foco = n; ui.postDelayed(() -> { if (Motor.filtroRuim()) { conta.por("filtro", "none"); diz("Esta TV não aceita esse filtro."); } }, 400); }); }
        painel.abrir(p);
    }
    private void escolheVaga() {
        final Painel volta = painel.painel; Painel p = new Painel("Salvar estado", "Vendo o que já existe…"); p.antes = volta; p.mais("Voltar", null, painel::voltar); painel.abrir(p);
        rede.execute(() -> { g.ler(); final long a = api.agora(); ui.post(() -> {
            if (painel.painel != p || !painel.aberto()) return; Painel n = new Painel("Salvar estado", "Escolha um dos quatro espaços."); n.antes = volta;
            for (int i = 1; i <= 4; i++) { final String v = String.valueOf(i); Progresso.Ponto x = g.ponto(v); n.mais("Espaço " + v, x == null ? "vazio" : x.texto(a), () -> { painel.fechar(); disco.execute(() -> { try { estado(v); diz("Estado salvo no espaço " + v); rede.execute(() -> Correio.entregar(this, api, false)); } catch (Exception e) { diz("Não consegui salvar o estado"); } }); }); }
            n.mais("Voltar", null, painel::voltar); painel.abrir(n); }); });
    }
    private void listaEstados() {
        final Painel volta = painel.painel; Painel p = new Painel("Carregar estado", "Procurando…"); p.antes = volta; p.mais("Voltar", null, painel::voltar); painel.abrir(p);
        rede.execute(() -> { g.ler(); final long a = api.agora(); ui.post(() -> {
            if (painel.painel != p || !painel.aberto()) return; Painel n = new Painel("Carregar estado", g.ouviu ? g.estados.isEmpty() ? "Nenhum estado salvo ainda." : "O jogo volta para o ponto escolhido." : "Sem conexão: só os que estão na TV."); n.antes = volta;
            for (Progresso.Ponto x : g.estados) n.mais(x.nome(), x.texto(a), () -> carrega(x)); n.mais("Voltar", null, painel::voltar); painel.abrir(n); }); });
    }
    private void carrega(Progresso.Ponto x) {
        painel.fechar(); rede.execute(() -> { try { byte[] d = g.traz(x); disco.submit(this::salvaJogo).get(); diz(Motor.carregar(d) ? x.nome() + ": " + x.texto(api.agora()) : "Esse estado não abriu"); } catch (Exception e) { diz("Não consegui buscar esse estado"); } });
    }
    private void reinicia() {
        painel.aoFechar = null; painel.fechar(); painel.aoFechar = this::continua; capa.setText("Reiniciando…"); capa.setVisibility(View.VISIBLE); final float hz = getWindowManager().getDefaultDisplay().getRefreshRate(); aberto = false;
        disco.execute(() -> { try { if (ver.isEmpty()) Motor.gravar(); Motor.fechar(); g.olha(); } catch (Exception x) { } abre(null, hz); if (mudo) Motor.calar(true); });
    }
    private void diz(String s) { ui.post(() -> Toast.makeText(this, s, Toast.LENGTH_SHORT).show()); }

    // ---------- sair ----------
    private void sairJogo() { if (saindo) return; saindo = true; roda(false); painel.aoFechar = null; painel.fechar(); capa.setText("Guardando…"); capa.setVisibility(View.VISIBLE); guardaTudo(); disco.execute(() -> ui.post(() -> termina(null))); }
    private void sai(String erro) { saindo = true; termina(erro); }
    /** O PICO-8 oficial so termina de gravar o save ao fechar: por isso o save e lido DEPOIS de fechar. */
    private void termina(String erro) {
        final boolean era = aberto; fechou = true; ui.removeCallbacks(ronda);
        disco.execute(() -> { if (era) { Motor.fechar(); try { g.olha(); } catch (Exception x) { } } ui.post(() -> { Intent r = new Intent().putExtra("erro", erro); if (medida != null) r.putExtra("medida", medida.toString()); setResult(RESULT_OK, r); finish(); }); });
    }
    @Override protected void onDestroy() {
        super.onDestroy(); ui.removeCallbacksAndMessages(null); if (!fechou && aberto) { fechou = true; Motor.fechar(); }
        if (isFinishing()) android.os.Process.killProcess(android.os.Process.myPid());       // devolve toda a memoria do emulador
    }

    // ---------- controles ----------
    @Override public boolean dispatchKeyEvent(KeyEvent e) {
        int c = e.getKeyCode(); if (c == KeyEvent.KEYCODE_VOLUME_UP || c == KeyEvent.KEYCODE_VOLUME_DOWN || c == KeyEvent.KEYCODE_VOLUME_MUTE) return super.dispatchKeyEvent(e);
        if (saindo || painel == null) return true;
        if (painel.aberto()) {
            if (e.getAction() != KeyEvent.ACTION_DOWN) return true; if (e.getRepeatCount() > 0 && Telas.ok(c)) return true;
            if (c == KeyEvent.KEYCODE_BACK || c == KeyEvent.KEYCODE_ESCAPE || c == KeyEvent.KEYCODE_BUTTON_B) { if (e.getRepeatCount() == 0) painel.voltar(); return true; }
            if (c == KeyEvent.KEYCODE_BUTTON_MODE || c == KeyEvent.KEYCODE_MENU) { painel.fechar(); return true; } painel.tecla(c); return true;
        }
        if (!aberto || pausado) { if (!aberto && c == KeyEvent.KEYCODE_BACK && e.getAction() == KeyEvent.ACTION_UP) sai(null); return true; }
        int r = ctl.tecla(e); if (r == Teclas.MENU) { menu(0); return true; } return r != Teclas.NADA || super.dispatchKeyEvent(e);
    }
    @Override public boolean dispatchGenericMotionEvent(MotionEvent e) {
        if (painel != null && !painel.aberto() && aberto && !pausado && !saindo) { int r = ctl.eixos(e); if (r == Teclas.MENU) { menu(0); return true; } if (r != Teclas.NADA) return true; } return super.dispatchGenericMotionEvent(e);
    }
}
