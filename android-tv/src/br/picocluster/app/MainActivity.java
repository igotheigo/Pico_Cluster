package br.picocluster.app;

import android.app.Activity;
import android.content.Context;
import android.content.Intent;
import android.graphics.Color;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.text.Editable;
import android.text.InputType;
import android.text.TextWatcher;
import android.view.InputDevice;
import android.view.KeyEvent;
import android.view.View;
import android.view.WindowManager;
import android.view.inputmethod.EditorInfo;
import android.view.inputmethod.InputMethodManager;
import android.widget.EditText;
import android.widget.FrameLayout;
import android.widget.Toast;
import br.picocluster.app.Palco.Cartao;
import br.picocluster.app.Palco.Fileira;
import java.io.File;
import java.net.HttpURLConnection;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.concurrent.ExecutorService;
import org.json.JSONArray;
import org.json.JSONObject;

/** A biblioteca do PicoCluster na TV, sem navegador: busca no servidor, monta as telas, prepara o jogo e mantem tudo sincronizado. */
public final class MainActivity extends Activity {
    static final String VERSAO = "1.0";
    Conta conta; Api api; private Oficial oficial; private Imagens img; private Palco palco; private PainelView painel; private FrameLayout raiz; private EditText campo; private Entrar entrar;
    private final Handler ui = new Handler(Looper.getMainLooper()); private final ExecutorService fila = linhas(1), listas = linhas(2);
    /** Pedido que chega depois de a tela fechar e ignorado, em vez de derrubar o app. */
    private static ExecutorService linhas(int n) { return new java.util.concurrent.ThreadPoolExecutor(n, n, 0, java.util.concurrent.TimeUnit.SECONDS, new java.util.concurrent.LinkedBlockingQueue<>(), new java.util.concurrent.ThreadPoolExecutor.DiscardPolicy()); }
    private Telas.Inicio inicio; private volatile boolean abrindo, cancelou, naFrente; private int falta; private long atualizou; private boolean primeira = true;

    @Override protected void onCreate(Bundle b) {
        super.onCreate(b); conta = new Conta(this);
        /* aberto de novo por outro caminho com o app ja aberto (ou com um jogo pausado): fica com o que ja estava */
        if (!isTaskRoot()) { finish(); return; }
        api = new Api(this, conta); img = new Imagens(this, conta); oficial = new Oficial(this, conta.p) { @Override String cookie(String url) { return conta.cookie(); } };
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_FULLSCREEN); getWindow().setSoftInputMode(WindowManager.LayoutParams.SOFT_INPUT_ADJUST_PAN | WindowManager.LayoutParams.SOFT_INPUT_STATE_ALWAYS_HIDDEN);
        raiz = new FrameLayout(this); raiz.setBackgroundColor(Palco.FUNDO); palco = new Palco(this, img); raiz.addView(palco, new FrameLayout.LayoutParams(-1, -1));
        campo = new EditText(this); campo.setVisibility(View.GONE); raiz.addView(campo); painel = new PainelView(this); raiz.addView(painel, new FrameLayout.LayoutParams(-1, -1)); setContentView(raiz); palco.requestFocus();
    }
    /** O palco ja sabe o tamanho da tela. */
    void palcoPronto() {
        if (!primeira) return; primeira = false; montaCampo();
        ui.post(() -> { palco.semMovimento = android.provider.Settings.Global.getFloat(getContentResolver(), "animator_duration_scale", 1) == 0; if (conta.dentro()) comeca(); else pedeEntrar(); });
    }
    private void pedeEntrar() {
        if (entrar != null) return; palco.recomeca(inicio = new Telas.Inicio()); palco.setVisibility(View.GONE); campo.setVisibility(View.GONE);
        entrar = new Entrar(this, palco.u, () -> { raiz.removeView(entrar); entrar = null; palco.setVisibility(View.VISIBLE); palco.requestFocus(); comeca(); }); raiz.addView(entrar, new FrameLayout.LayoutParams(-1, -1));
    }
    private void comeca() { inicio = new Telas.Inicio(); palco.recomeca(inicio); atualiza(true); sincroniza(false); }

    // ---------- inicio ----------
    private volatile JSONArray colecoes = new JSONArray();
    /** primeiro = mostra antes o que ja estava guardado, para a tela nao esperar a rede. */
    void atualiza(final boolean primeiro) {
        if (!conta.dentro()) return; atualizou = System.currentTimeMillis();
        listas.execute(() -> {
            if (primeiro) try { JSONObject g = api.guardado("/api/lobby?tv=1"); if (g != null) mostra(monta(g, api.guardado("/api/tv/colecoes"))); } catch (Exception x) { /* primeira vez */ }
            try {
                JSONObject l = api.ler("/api/lobby?tv=1"), c = api.ler("/api/tv/colecoes"); mostra(monta(l, c)); versoes(api.ler("/api/state")); if (Rede.hora != 0) conta.p.edit().putLong("desvio", Rede.hora).apply();
            } catch (Rede.Erro x) { if (x.codigo == 401) ui.post(this::perdeuEntrada); else nada(x.codigo == 404 ? "O servidor ainda não tem a parte da TV. Atualize o PicoCluster na VM." : "O servidor respondeu com erro " + x.codigo + "."); }
            catch (Exception x) { android.util.Log.w("PicoTV", "inicio", x); nada("Sem conexão com o PicoCluster."); }
        });
    }
    private void versoes(JSONObject s) {
        StringBuilder b = new StringBuilder(); JSONArray a = s.optJSONArray("pico8_versions"); for (int i = 0; a != null && i < a.length(); i++) if (a.optJSONObject(i).optString("arq").equals("armhf")) b.append(b.length() == 0 ? "" : ",").append(a.optJSONObject(i).optString("ver"));
        JSONObject u = s.optJSONObject("user"); if (u != null) conta.quem(u.optString("username"), u.optInt("id"), u.optBoolean("is_admin")); conta.p.edit().putString("versoes", b.toString()).commit();
    }
    private String[] versoes() { String s = conta.p.getString("versoes", ""); return s.isEmpty() ? new String[0] : s.split(","); }
    private void nada(String s) { ui.post(() -> { if (inicio.f.isEmpty()) { inicio.vazio = s; palco.anda(); } }); }
    private void mostra(List<Fileira> f) { ui.post(() -> { if (f.isEmpty()) inicio.vazio = "A biblioteca está vazia."; inicio.trocar(f); }); }
    private void perdeuEntrada() { if (entrar != null) return; conta.sair(); Toast.makeText(this, "Entre de novo para continuar.", Toast.LENGTH_LONG).show(); pedeEntrar(); }

    private List<Fileira> monta(JSONObject l, JSONObject c) {
        List<Fileira> r = new ArrayList<>(); long agora = api.agora(); int total = l.optInt("jogos"); if (total == 0) return r;
        Fileira f = new Fileira("Continuar jogando", 130, 166); for (Jogo j : Jogo.lista(l.optJSONArray("playing"))) if (f.c.size() < 24) f.c.add(cartao(j, j.jogado > 0 ? "Jogado " + Progresso.quando(j.jogado, agora) : "")); poe(r, f);
        if (l.optJSONObject("daily_pick") != null) { f = new Fileira("Escolha do dia", 130, 166); f.c.add(cartao(Jogo.de(l.optJSONObject("daily_pick")), "")); poe(r, f); }
        poe(r, fila("Favoritos", l.optJSONArray("favoritos"), 60)); poe(r, fila("Quero jogar", l.optJSONArray("backlog"), 60));
        f = new Fileira("Explorar", 200, 113); String n = String.format(new java.util.Locale("pt", "BR"), "%,d jogos", total);
        f.c.add(lista("Todos de A a Z", n, "", 0xff2f5fd0)); f.c.add(lista("Melhores da Lexaloffle", "os 50 em destaque", "top", 0xffb8860b)); f.c.add(lista("Me surpreenda", "um jogo ao acaso", "?", 0xffc2255c)); f.c.add(lista("2 jogadores", "", "tag:2p", 0xff2b8a3e)); f.c.add(lista("Rodam perfeito", "já avaliados", "cmp:perfeito", 0xff0b7285)); poe(r, f);
        colecoes = c == null || c.optJSONArray("colecoes") == null ? new JSONArray() : c.optJSONArray("colecoes"); f = new Fileira("Coleções", 130, 166);
        for (int i = 0; i < colecoes.length(); i++) { JSONObject o = colecoes.optJSONObject(i); if (o.optInt("jogos") == 0) continue; Cartao x = lista(o.optString("nome"), o.optInt("jogos") == 1 ? "1 jogo" : o.optInt("jogos") + " jogos", "col:" + o.optInt("id"), 0xff4a4368); x.tipo = Cartao.COLECAO; JSONObject k = o.optJSONObject("capa"); if (k != null) x.url = "/api/games/" + k.optString("id") + "/cover?v=" + Api.e(k.optString("v")); f.c.add(x); } poe(r, f);
        poe(r, fila("Concluídos", l.optJSONArray("done"), 60)); return r;
    }
    private static void poe(List<Fileira> r, Fileira f) { if (!f.c.isEmpty()) r.add(f); }
    private static Fileira fila(String t, JSONArray l, int max) { Fileira f = new Fileira(t, 130, 166); for (Jogo j : Jogo.lista(l)) if (f.c.size() < max) f.c.add(cartao(j, "")); return f; }
    private static Cartao cartao(Jogo j, String sub) { Cartao c = new Cartao(); c.tipo = Cartao.JOGO; c.j = j; c.url = j.capa(); c.titulo = j.nome; c.sub = sub; c.cor = 0xff3a4a7a; return c; }
    private static Cartao lista(String t, String sub, String filtro, int cor) { Cartao c = new Cartao(); c.tipo = Cartao.LISTA; c.alvo = filtro; c.titulo = t; c.sub = sub; c.cor = cor; return c; }

    // ---------- grade ----------
    void todos() { escolheu(lista("Todos de A a Z", "", "", 0xff2f5fd0)); }
    void escolheu(Cartao c) {
        if (abrindo) return; if (c.tipo == Cartao.JOGO) { palco.abre(new Telas.Ficha(c.j)); return; } String f = (String) c.alvo; if (f.equals("?")) { surpresa(); return; }
        Telas.Grade g = new Telas.Grade(c.titulo); g.sub = c.sub; g.cor = c.cor; if (f.equals("top")) g.vazio = "Nenhum dos 50 destaques está na sua biblioteca ainda."; if (f.startsWith("cmp:")) g.vazio = "Nenhum jogo avaliado como perfeito ainda."; g.fonte = fonte(g, "&f=" + Api.e(f)); palco.abre(g); g.fonte.pede(0, Telas.Grade.PAGINA);
    }
    /** Um jogo ao acaso, de toda a biblioteca. */
    private void surpresa() {
        palco.aviso("Me surpreenda", "Sorteando…", -1);
        listas.execute(() -> { try { int t = api.json("/api/tv/jogos?n=1").optInt("total"); JSONObject o = api.json("/api/tv/jogos?n=1&de=" + new java.util.Random().nextInt(Math.max(1, t))); Jogo j = Jogo.de(o.getJSONArray("jogos").getJSONObject(0)); ui.post(() -> { palco.semAviso(); if (palco.tela() == inicio) palco.abre(new Telas.Ficha(j)); }); } catch (Exception x) { ui.post(palco::semAviso); diz("Sem conexão com o PicoCluster."); } });
    }
    private Telas.Pagina fonte(final Telas.Grade g, final String filtro) {
        return new Telas.Pagina() { @Override public void pede(final int de, final int n) {
            final Telas.Pagina eu = this;
            listas.execute(() -> {
                if (g.fonte != eu) return;
                try {
                    JSONObject o = api.ler("/api/tv/jogos?de=" + de + "&n=" + n + filtro); final List<Cartao> l = new ArrayList<>(); for (Jogo j : Jogo.lista(o.optJSONArray("jogos"))) l.add(cartao(j, "")); final int t = o.optInt("total"); final Map<String, Integer> m = new HashMap<>(); JSONObject ix = o.optJSONObject("indice"); if (ix != null) for (java.util.Iterator<String> i = ix.keys(); i.hasNext(); ) { String k = i.next(); m.put(k, ix.optInt(k)); }
                    ui.post(() -> { if (g.fonte != eu) return; if (de == 0) { g.total(t, m); if (g.pediu.length > 0) g.pediu[0] = true; if (!g.busca) g.sub = t == 1 ? "1 jogo" : String.format(new java.util.Locale("pt", "BR"), "%,d jogos", t); } g.chegou(de, l); });
                } catch (Exception x) { ui.post(() -> { if (g.fonte != eu) return; if (de == 0) { g.sabe = true; g.vazio = "Sem conexão com o PicoCluster."; } g.falhou(de); palco.anda(); }); }
            });
        } };
    }

    // ---------- busca ----------
    private Telas.Grade grBusca;
    private void montaCampo() {
        float u = palco.u; campo.setHint("Nome do jogo ou do autor"); campo.setHintTextColor(0x99ffffff); campo.setTextColor(Color.WHITE); campo.setTextSize(0, 20 * u); campo.setSingleLine(true); campo.setTypeface(Typeface.create("sans-serif", Typeface.NORMAL)); campo.setInputType(InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS); campo.setImeOptions(EditorInfo.IME_ACTION_SEARCH | EditorInfo.IME_FLAG_NO_FULLSCREEN | EditorInfo.IME_FLAG_NO_EXTRACT_UI); campo.setPadding(Math.round(20 * u), 0, Math.round(20 * u), 0);
        campo.setOnFocusChangeListener((v, f) -> { pintaCampo(f); palco.anda(); }); pintaCampo(false); FrameLayout.LayoutParams l = new FrameLayout.LayoutParams(Math.round(520 * u), Math.round(48 * u)); l.leftMargin = Math.round(48 * u); l.topMargin = Math.round(26 * u); campo.setLayoutParams(l);
        campo.setOnEditorActionListener((v, i, e) -> { teclado(false); if (grBusca != null && grBusca.c.length > 0) palco.requestFocus(); return true; });
        campo.addTextChangedListener(new TextWatcher() { @Override public void beforeTextChanged(CharSequence s, int a, int b, int c) { } @Override public void onTextChanged(CharSequence s, int a, int b, int c) { } @Override public void afterTextChanged(Editable s) { ui.removeCallbacks(procura); ui.postDelayed(procura, 400); } });
    }
    private void pintaCampo(boolean f) { GradientDrawable g = new GradientDrawable(); g.setCornerRadius(24 * palco.u); g.setColor(f ? 0x40ffffff : 0x20ffffff); if (f) g.setStroke(Math.round(2 * palco.u), Color.WHITE); campo.setBackground(g); }
    void buscar() { grBusca = new Telas.Grade("Buscar"); grBusca.busca = true; grBusca.vazio = "Nenhum jogo com esse nome."; campo.setText(""); palco.abre(grBusca); digitar(); }
    void digitar() { campo.requestFocus(); teclado(true); }
    private void teclado(boolean sim) { InputMethodManager m = (InputMethodManager) getSystemService(Context.INPUT_METHOD_SERVICE); if (sim) m.showSoftInput(campo, 0); else m.hideSoftInputFromWindow(raiz.getWindowToken(), 0); }
    private final Runnable procura = () -> {
        Telas.Grade g = grBusca; if (g == null) return; String s = campo.getText().toString().trim(); g.foco = 0;
        if (s.isEmpty()) { g.fonte = null; g.total(0, null); g.sabe = false; palco.anda(); return; } g.fonte = fonte(g, "&q=" + Api.e(s)); g.fonte.pede(0, Telas.Grade.PAGINA);
    };
    /** O Palco avisa quando a tela muda. */
    void trocou(Palco.Tela t) { boolean b = t instanceof Telas.Grade && ((Telas.Grade) t).busca; campo.setVisibility(b ? View.VISIBLE : View.GONE); if (!b) { teclado(false); palco.requestFocus(); } }

    // ---------- ficha ----------
    private String nucleo(Jogo j) { String v = conta.emulador(j.id); return v.isEmpty() ? Progresso.NUCLEO : "p8-" + v; }
    boolean temEstados(Jogo j) { return conta.emulador(j.id).isEmpty(); }
    String resumo(Jogo j) { String v = conta.emulador(j.id), r = j.resumo(nucleo(j)); return v.isEmpty() ? r : "PICO-8 " + v + " oficial" + (r.isEmpty() ? "" : "\n" + r); }
    private final Map<String, Progresso> lidos = new HashMap<>();
    void lerFicha(final Telas.Ficha f) {
        listas.execute(() -> {
            Jogo novo = null; try { novo = Jogo.de(api.json("/api/games/" + f.j.id)); } catch (Exception x) { /* fica com o que ja sabia */ } final Jogo k = novo;
            final Progresso g = new Progresso(this, api, f.j.id); g.ler(); final long agora = api.agora(); final Progresso.Ponto n = g.ponto("auto");
            ui.post(() -> {
                if (k != null) { f.j.favorito = k.favorito; f.j.status = k.status; f.j.segundos = k.segundos; f.j.jogado = k.jogado; f.j.compat = k.compat; f.j.melhor = k.melhor; f.j.cru = k.cru; }
                boolean st = temEstados(f.j); lidos.put(f.j.id, g); f.temAlgo = st && n != null; f.pronto = true; int foco = f.est.foco; List<Cartao> velhos = new ArrayList<>(f.est.c); f.est.c.clear();
                if (st) for (Progresso.Ponto x : g.estados) { Cartao c = new Cartao(); c.tipo = Cartao.ESTADO; c.alvo = x; c.titulo = x.nome(); c.sub = x.texto(agora); c.url = x.foto; c.cor = 0xff3a3648; for (Cartao v : velhos) if (v.url != null && v.url.equals(c.url) && v.img != null) { c.img = v.img; c.pediu = true; c.chega.pula(1); } f.est.c.add(c); }
                f.est.foco = Math.max(0, Math.min(foco, f.est.c.size() - 1)); if (f.est.c.isEmpty()) f.lin = 0; if (!f.temAlgo && f.bot == 1) f.bot = 0;
                f.disse(f.temAlgo ? "Você parou " + n.texto(agora) : f.j.jogado > 0 ? "Jogado " + Progresso.quando(f.j.jogado, agora) : g.ouviu ? "Você ainda não jogou este" : "Sem conexão com o PicoCluster"); if (palco.tela() == f) palco.destacar(f.j, f.como); palco.anda();
            });
        });
    }
    void continuar(Telas.Ficha f) { jogar(f.j, null, f.temAlgo); }
    void doComeco(Telas.Ficha f) { jogar(f.j, null, false); }
    void doEstado(final Telas.Ficha f, final Progresso.Ponto x) {
        Progresso g = lidos.get(f.j.id); if (g == null) return; Painel p = new Painel(x.nome(), x.texto(api.agora())); p.mais("Jogar deste ponto", null, () -> { painel.fechar(); jogar(f.j, x, false); });
        p.mais("Apagar", null, () -> { Painel q = new Painel("Apagar este savestate?", "Ele some também da sua conta."); q.antes = p; q.mais("Não apagar", null, painel::voltar); q.mais("Apagar", null, () -> { painel.fechar(); fila.execute(() -> { try { g.apagar(x); } catch (Exception e) { diz("Não consegui apagar agora."); } ui.post(() -> lerFicha(f)); }); }); painel.abrir(q); });
        p.mais("Voltar", null, painel::fechar); painel.abrir(p);
    }
    void favoritar(final Telas.Ficha f) { final boolean quer = !f.j.favorito; f.j.favorito = quer; palco.anda(); marca(f, "favorite", quer, () -> f.j.favorito = !quer); }
    private void marca(final Telas.Ficha f, String k, Object v, Runnable volta) {
        fila.execute(() -> { try { api.manda("PUT", "/api/games/" + f.j.id + "/state", new JSONObject().put(k, v)); ui.post(() -> { palco.destacar(f.j, f.como); atualiza(false); }); } catch (Exception x) { ui.post(() -> { volta.run(); palco.destacar(f.j, f.como); palco.anda(); }); diz("Não consegui falar com o PicoCluster agora."); } });
    }
    void mais(Telas.Ficha f) { mais(f, 0); }
    private void mais(final Telas.Ficha f, int foco) {
        final Jogo j = f.j; Painel p = new Painel(j.nome, j.autor.isEmpty() ? null : "por " + j.autor); String v = conta.emulador(j.id), s = Jogo.situacao(j.status);
        p.mais("Situação", s.isEmpty() ? "—" : s, () -> { Painel q = new Painel("Situação", j.nome); q.antes = p; q.mais("Nenhuma", null, () -> situacao(f, "")); for (String[] x : Jogo.SITUACOES) { if (x[0].equals(j.status)) q.foco = q.linhas.size(); q.mais(x[1], null, () -> situacao(f, x[0])); } painel.abrir(q); });
        p.mais("Emulador nesta TV", v.isEmpty() ? "FAKE-08" : "PICO-8 " + v, () -> emuladores(f, p)); p.mais("Coleções", "›", () -> asColecoes(f, p, 0));
        p.mais("Voltar", null, painel::fechar); p.foco = Math.min(foco, p.linhas.size() - 1); painel.abrir(p);
    }
    private void situacao(Telas.Ficha f, String s) { final String era = f.j.status; f.j.status = s; marca(f, "status", s, () -> f.j.status = era); mais(f, 0); }
    private void emuladores(final Telas.Ficha f, Painel antes) {
        String at = conta.emulador(f.j.id); String[] vs = versoes(); Painel q = new Painel("Emulador nesta TV", vs.length == 0 ? "O servidor não tem o PICO-8 da versão chip\n(Raspberry/ARM), que é a que roda na TV." : "Vale só para este jogo, nesta TV.\nO PICO-8 oficial não tem savestate."); q.antes = antes;
        q.mais("FAKE-08", at.isEmpty() ? "●" : null, () -> emulador(f, "")); for (String v : vs) { if (v.equals(at)) q.foco = q.linhas.size(); q.mais("PICO-8 " + v + " oficial", v.equals(at) ? "●" : null, () -> emulador(f, v)); } q.mais("Voltar", null, painel::voltar); painel.abrir(q);
    }
    private void emulador(Telas.Ficha f, String v) { if (v.isEmpty()) conta.tela().edit().remove("emu:" + f.j.id).commit(); else conta.por("emu:" + f.j.id, v); mais(f, 1); lerFicha(f); }
    private void asColecoes(final Telas.Ficha f, final Painel antes, int foco) {
        Painel q = new Painel("Coleções", colecoes.length() == 0 ? "Você ainda não tem coleções.\nCrie pelo celular ou pelo PC." : f.j.nome); q.antes = antes;
        for (int i = 0; i < colecoes.length(); i++) { final JSONObject c = colecoes.optJSONObject(i); final int n = i; final JSONArray ids = c.optJSONArray("ids"); int tem = -1; for (int k = 0; ids != null && k < ids.length(); k++) if (ids.optString(k).equals(f.j.id)) tem = k; final int onde = tem;
            q.mais(c.optString("nome"), tem >= 0 ? "✓" : null, () -> { if (onde >= 0) ids.remove(onde); else ids.put(f.j.id); asColecoes(f, antes, n); fila.execute(() -> { try { api.manda(onde >= 0 ? "DELETE" : "PUT", "/api/collections/" + c.optInt("id") + "/games/" + f.j.id, null); ui.post(() -> atualiza(false)); } catch (Exception x) { diz("Não consegui falar com o PicoCluster agora."); ui.post(() -> atualiza(false)); } }); }); }
        q.mais("Voltar", null, painel::voltar); q.foco = Math.min(foco, q.linhas.size() - 1); painel.abrir(q);
    }

    // ---------- jogar ----------
    /** O cartucho fica guardado na TV (sao pequenos) e so e baixado de novo se mudar no servidor. */
    private File cartucho(Jogo j) throws Exception {
        File d = new File(getFilesDir(), "carts/" + j.id), m = new File(d, "versao.json"); JSONObject o = Api.leJson(m); File f = new File(d, o.optString("nome", "x")); if (f.exists() && o.optString("v").equals(j.v)) { m.setLastModified(System.currentTimeMillis()); return f; }
        HttpURLConnection h = Rede.abre("GET", conta.url() + "/api/games/" + j.id + "/cart", conta.cookie());
        try {
            int c = h.getResponseCode(); if (c != 200) throw new Rede.Erro(c, new String(Rede.tudo(h.getErrorStream(), 1 << 20), "UTF-8")); String n = h.getHeaderField("X-Cart-Name"); n = n == null ? "cart.p8.png" : n.replaceAll("[^A-Za-z0-9._-]", "_"); byte[] b = Rede.tudo(h.getInputStream(), 8 << 20);
            Api.apaga(d); f = new File(d, n); Api.grava(f, b); Api.grava(m, new JSONObject().put("nome", n).put("v", j.v)); File[] l = d.getParentFile().listFiles(); if (l != null && l.length > 400) { java.util.Arrays.sort(l, java.util.Comparator.comparingLong(x -> new File(x, "versao.json").lastModified())); for (int i = 0; i < 100; i++) Api.apaga(l[i]); } return f;
        } catch (java.io.IOException x) { if (!(x instanceof Rede.Erro) && f.exists()) return f; throw x; } finally { h.disconnect(); }
    }
    private void baixaOficial(final Jogo j, String v) throws Exception {
        if (oficial.tem(v)) return; if (!conta.admin()) throw new Aviso("O PICO-8 é pago: na primeira vez, só a conta de administrador pode baixar ele para esta TV. Depois vale para todos.");
        String e = oficial.baixa(api.json("/api/nativo/pico8/" + v).toString()); if (!e.isEmpty()) throw new Aviso(e);
        while (true) { Rede.dorme(300); JSONObject s = new JSONObject(oficial.estado()); long t = s.optLong("total"), n = s.optLong("feito"); if (!s.optBoolean("baixando")) { if (!oficial.tem(v)) throw new Aviso(s.optString("erro", "Não consegui baixar o PICO-8.")); return; } ui.post(() -> { if (abrindo) palco.aviso(j.nome, "Baixando o PICO-8 " + v + " (só na primeira vez)", t > 0 ? n / (float) t : -1); }); if (cancelou) throw new Rede.Parou(); }
    }
    private static final class Aviso extends Exception { Aviso(String s) { super(s); } }
    private void acabou() { Correio.pare = false; ui.post(() -> { abrindo = false; palco.semAviso(); }); }
    /** ponto = savestate escolhido; auto = continuar de onde parou (confere no servidor qual e o mais novo). */
    private void jogar(final Jogo j, final Progresso.Ponto ponto, final boolean auto) {
        if (abrindo) return; abrindo = true; cancelou = false; Correio.pare = true; palco.aviso(j.nome, "Preparando…", -1);
        fila.execute(() -> {
            try {
                String v = conta.emulador(j.id); File c = cartucho(j); if (!v.isEmpty()) baixaOficial(j, v); Progresso g = new Progresso(this, api, j.id); int r = Progresso.PRONTO;
                try { r = g.acertar(); } catch (Rede.Erro x) { throw x; } catch (java.io.IOException x) { diz("Sem conexão: o save fica na TV e sobe depois."); }
                Progresso.Ponto p = ponto; if (auto && v.isEmpty()) { g.ler(); p = g.ponto("auto"); } if (cancelou) throw new Rede.Parou();
                if (r == Progresso.CONFLITO) { conflito(j, g, p, c, v); return; } vai(j, g, p, c, v);
            } catch (Throwable x) { falhou(j, x); acabou(); }
        });
    }
    private void conflito(final Jogo j, final Progresso g, final Progresso.Ponto p, final File c, final String v) {
        final long a = api.agora(); acabou();
        ui.post(() -> { Painel q = new Painel("Qual save usar?", "Este jogo foi salvo nesta TV e em outro\naparelho. O outro fica nos backups do save."); q.mais("O desta TV", Progresso.quando(g.lerMeta().optLong("quando"), a), () -> resolve(j, g, p, c, v, true)); q.mais("O da sua conta", Progresso.quando(Math.round(g.doServidor.optDouble("updated_at") * 1000), a), () -> resolve(j, g, p, c, v, false)); q.mais("Cancelar", null, painel::fechar); painel.abrir(q); });
    }
    /** Com o save da conta o jogo abre do comeco: o savestate desta TV e mais velho e traria o save antigo de volta. */
    private void resolve(Jogo j, Progresso g, Progresso.Ponto p, File c, String v, boolean tv) {
        painel.fechar(); if (abrindo) return; abrindo = true; cancelou = false; Correio.pare = true; palco.aviso(j.nome, "Guardando os dois saves…", -1); fila.execute(() -> { try { g.resolver(tv); vai(j, g, tv ? p : null, c, v); } catch (Throwable x) { falhou(j, x); acabou(); } });
    }
    private void vai(final Jogo j, final Progresso g, final Progresso.Ponto p, final File cart, final String v) throws Exception {
        String e = null; if (p != null) { byte[] d = g.traz(p); File f = new File(g.p, "entrar.state"); Api.grava(f, d); e = f.getPath(); } Api.grava(new File(g.p, "jogo.json"), j.cru); final String s = e;
        for (int i = 0; i < 40 && jogoVivo(); i++) Rede.dorme(100);
        ui.post(() -> { Correio.pare = false; abrindo = false; if (!naFrente || cancelou) { palco.semAviso(); return; } marcador().delete(); try { marcador().createNewFile(); } catch (java.io.IOException x) { }
            startActivityForResult(new Intent(this, TelaJogo.class).putExtra(TelaJogo.JOGO, j.id).putExtra(TelaJogo.ESTADO, s).putExtra(TelaJogo.OFICIAL, v).putExtra(TelaJogo.CART, cart.getPath()), 1); overridePendingTransition(android.R.anim.fade_in, android.R.anim.fade_out); });
    }
    private File marcador() { return new File(getFilesDir(), "jogando"); }
    private boolean jogoVivo() { List<android.app.ActivityManager.RunningAppProcessInfo> l = ((android.app.ActivityManager) getSystemService(Context.ACTIVITY_SERVICE)).getRunningAppProcesses(); if (l != null) for (android.app.ActivityManager.RunningAppProcessInfo p : l) if (p.processName.endsWith(":jogo")) return true; return false; }
    private void falhou(final Jogo j, final Throwable x) {
        if (x instanceof Rede.Parou) return; android.util.Log.w("PicoTV", "abrir", x); if (x instanceof Rede.Erro && ((Rede.Erro) x).codigo == 401) { ui.post(this::perdeuEntrada); return; }
        erro(j.nome, x instanceof Aviso ? x.getMessage() : x instanceof Rede.Erro ? ((Rede.Erro) x).frase() != null ? ((Rede.Erro) x).frase() : "O servidor respondeu com erro " + ((Rede.Erro) x).codigo + "." : x instanceof java.io.IOException ? "Sem conexão com o PicoCluster, e este jogo ainda não está na TV." : "Algo deu errado: " + x.getMessage());
    }
    private void erro(final String t, final String s) { ui.post(() -> { palco.semAviso(); Painel p = new Painel(t, quebra(s, 42)); p.mais("Entendi", null, painel::fechar); painel.abrir(p); }); }
    static String quebra(String s, int n) { StringBuilder b = new StringBuilder(); int c = 0; for (String w : s.split(" ")) { if (c > 0 && c + 1 + w.length() > n) { b.append('\n'); c = 0; } else if (c > 0) { b.append(' '); c++; } b.append(w); c += w.length(); } return b.toString(); }
    private void diz(final String s) { ui.post(() -> Toast.makeText(this, s, Toast.LENGTH_SHORT).show()); }

    @Override protected void onActivityResult(int q, int r, Intent d) {
        palco.semAviso(); boolean limpo = d != null; if (limpo && d.getStringExtra("medida") != null) try { Api.grava(new File(getFilesDir(), "medida.json"), d.getStringExtra("medida").getBytes("UTF-8")); } catch (java.io.IOException x) { }
        if (limpo && d.getStringExtra("erro") != null) { String e = d.getStringExtra("erro"); erro("Não deu certo", e.startsWith("O PICO-8") ? e + "\nEm Mais dá para trocar para o FAKE-08." : e); } else if (!limpo && marcador().exists()) erro("O jogo fechou sozinho", "O que já estava salvo continua guardado."); marcador().delete();
        sincroniza(false); if (palco.tela() instanceof Telas.Ficha) lerFicha((Telas.Ficha) palco.tela());
    }

    // ---------- sincronizar ----------
    String estadoRede() { return api.semRede ? "Sem conexão com o PicoCluster" : falta > 0 ? falta == 1 ? "1 para sincronizar" : falta + " para sincronizar" : ""; }
    void sincroniza(final boolean pedido) {
        fila.execute(() -> {
            for (int i = 0; i < 30 && jogoVivo(); i++) Rede.dorme(100); int n = Correio.entregar(this, api, true); final int f = Correio.falta(this, conta);
            ui.post(() -> { falta = f; palco.anda(); if (n > 0) { atualiza(false); if (palco.tela() instanceof Telas.Ficha) lerFicha((Telas.Ficha) palco.tela()); } if (pedido) diz(f == 0 ? "Tudo sincronizado" : api.semRede ? "Sem conexão com o PicoCluster" : Correio.conflito != null ? Correio.conflito + " foi salvo em dois lugares. Abra o jogo para escolher." : f == 1 ? "Ainda falta 1" : "Ainda faltam " + f); });
        });
    }
    private final Runnable ronda = new Runnable() { @Override public void run() { if (!naFrente) return; ui.postDelayed(this, 60000); if (conta.dentro() && !abrindo) { if (falta > 0 || api.semRede) sincroniza(false); if (api.semRede || System.currentTimeMillis() - atualizou > 600000) atualiza(false); else palco.invalidate(); } } };
    @Override protected void onResume() { super.onResume(); naFrente = true; ui.removeCallbacks(ronda); ui.postDelayed(ronda, 60000); if (!primeira && conta.dentro() && System.currentTimeMillis() - atualizou > 3000) atualiza(false); }
    @Override protected void onPause() { super.onPause(); naFrente = false; ui.removeCallbacks(ronda); }
    @Override protected void onStop() { super.onStop(); if (abrindo && !isFinishing()) cancelou = true; if (palco != null) palco.solta(); }
    @Override protected void onStart() { super.onStart(); if (palco != null) palco.retoma(); }
    @Override protected void onDestroy() { super.onDestroy(); ui.removeCallbacksAndMessages(null); fila.shutdown(); listas.shutdown(); }

    // ---------- ajustes ----------
    void ajustes() { ajustes(0); }
    private void ajustes(int foco) {
        Painel p = new Painel("Ajustes", null);
        p.mais("Conta", conta.nome(), () -> { Painel q = new Painel(conta.nome(), conta.url().replaceFirst("^https?://", "")); q.antes = p; q.mais("Voltar", null, painel::voltar); q.mais("Sair desta conta", null, () -> { Painel z = new Painel("Sair?", falta > 0 ? "Há progresso que ainda não subiu. Ele fica\nna TV e sobe quando você entrar de novo." : "Os saves ficam na sua conta."); z.antes = q; z.mais("Ficar", null, painel::voltar); z.mais("Sair", null, () -> { painel.fechar(); conta.sair(); pedeEntrar(); }); painel.abrir(z); }); painel.abrir(q); });
        p.mais("Sincronizar agora", falta == 0 ? "Em dia" : falta + " na fila", () -> { painel.fechar(); sincroniza(true); atualiza(false); });
        p.mais("Filtro de imagem", Filtros.nome(conta.filtro()), () -> { Painel q = new Painel("Filtro de imagem", "Vale para todos os jogos nesta TV."); q.antes = p; for (String[] f : Filtros.TODOS) { if (f[0].equals(conta.filtro())) q.foco = q.linhas.size(); q.mais(f[1], f[0].equals(conta.filtro()) ? "●" : null, () -> { conta.por("filtro", f[0]); ajustes(2); }); } painel.abrir(q); });
        p.mais("Mostrar velocidade no jogo", conta.velocidade() ? "Sim" : "Não", () -> { conta.por("velocidade", !conta.velocidade()); ajustes(painel.painel.foco); }); p.mais("Configurar controle", "›", () -> pads(p));
        p.mais("Sobre", "versão " + VERSAO, () -> { JSONObject m = Api.leJson(new File(getFilesDir(), "medida.json")); boolean o = m.optString("nucleo").startsWith("PICO"); Painel q = new Painel("PicoCluster TV " + VERSAO, m.length() == 0 ? "Jogue um pouco e volte aqui para ver\ncomo a TV se saiu." : "Última partida: " + m.optString("nome") + "\n" + m.optString("nucleo") + "\n" + (o ? "Imagens por segundo: " + m.optInt("imagens") : "Velocidade: " + m.optInt("velocidade") + "%") + "\nProcessador ocupado: " + m.optInt("ocupado") + "%\nFalhas no som: " + m.optInt("som") + (o ? "" : "\nQuadro mais pesado: " + m.optInt("pior") + " ms")); q.antes = p; q.mais("Voltar", null, painel::voltar); q.mais("Licenças", null, () -> licencas(q)); painel.abrir(q); });
        p.mais("Fechar", null, painel::fechar); p.foco = Math.min(foco, p.linhas.size() - 1); painel.abrir(p);
    }
    private void licencas(Painel antes) { Painel q = new Painel("Licenças", "FAKE-08: licença MIT.\nBiblioteca GNU C 2.28: LGPL 2.1.\nSDL 2: licença zlib.\nTextos completos em assets/licencas,\ndentro do arquivo do app.\nO PICO-8 não vem no app: ele é baixado\nda sua VM. É da Lexaloffle."); q.antes = antes; q.mais("Voltar", null, painel::voltar); painel.abrir(q); }
    private int ensina = -1; private InputDevice qual;
    private void pads(final Painel antes) {
        List<InputDevice> l = Botoes.controles(); Painel q = new Painel("Configurar controle", l.isEmpty() ? "Nenhum controle de jogo ligado.\nCom o remoto: OK é o botão X, Voltar abre o menu." : "Escolha o controle."); q.antes = antes;
        for (InputDevice d : l) q.mais(d.getName(), "›", () -> pad(q, d, 0)); q.mais("Voltar", null, painel::voltar); painel.abrir(q);
    }
    private void pad(final Painel antes, final InputDevice d, int foco) {
        Painel q = new Painel(d.getName(), "Escolha uma linha e aperte o botão que\nvocê quer usar para ela.\nNo jogo, Select + Start abre o menu."); q.antes = antes;
        for (int i = 0; i < Botoes.ACOES.length; i++) { final int n = i; q.mais(Botoes.NOMES[i], ensina == i ? "Aperte agora…" : Botoes.tecla(conta.tela(), d, Botoes.ACOES[i]), () -> { ensina = n; qual = d; pad(antes, d, n); }); }
        q.mais("Voltar ao normal", null, () -> { Botoes.esquece(conta.tela(), d); pad(antes, d, 0); }).mais("Voltar", null, painel::voltar); q.foco = foco; painel.abrir(q);
    }

    // ---------- botoes ----------
    @Override public boolean dispatchKeyEvent(KeyEvent e) {
        int c = e.getKeyCode(); boolean d = e.getAction() == KeyEvent.ACTION_DOWN; if (c == KeyEvent.KEYCODE_VOLUME_UP || c == KeyEvent.KEYCODE_VOLUME_DOWN || c == KeyEvent.KEYCODE_VOLUME_MUTE) return super.dispatchKeyEvent(e);
        if (ensina >= 0) {
            if (!d || e.getRepeatCount() > 0) return true; Painel antes = painel.painel == null ? null : painel.painel.antes; int n = ensina; ensina = -1;
            if (Teclas.dePad(e.getDevice()) && e.getDevice().getDescriptor().equals(qual.getDescriptor())) Botoes.ensina(conta.tela(), qual, c, Botoes.ACOES[n]); pad(antes, qual, n); return true;
        }
        boolean volta = c == KeyEvent.KEYCODE_BACK || c == KeyEvent.KEYCODE_ESCAPE || c == KeyEvent.KEYCODE_BUTTON_B;
        if (entrar != null) return c == KeyEvent.KEYCODE_BUTTON_A ? super.dispatchKeyEvent(new KeyEvent(e.getAction(), KeyEvent.KEYCODE_DPAD_CENTER)) : super.dispatchKeyEvent(e);
        if (painel.aberto()) { if (!d) return true; if (volta) { if (e.getRepeatCount() == 0) painel.voltar(); } else if (!(Telas.ok(c) && e.getRepeatCount() > 0)) painel.tecla(c); return true; }
        if (volta) { if (d && e.getRepeatCount() == 0) voltar(); return true; }
        if (abrindo) return true;
        if (campo.hasFocus()) { if (c == KeyEvent.KEYCODE_DPAD_DOWN) { if (d && grBusca != null && grBusca.c.length > 0) palco.requestFocus(); return true; } return super.dispatchKeyEvent(e); }
        if (!d) return true; if (Telas.ok(c) && e.getRepeatCount() > 0) return true;
        if (c == KeyEvent.KEYCODE_BUTTON_Y || c == KeyEvent.KEYCODE_SEARCH) { if (!(palco.tela() instanceof Telas.Grade && ((Telas.Grade) palco.tela()).busca)) buscar(); return true; } if (c == KeyEvent.KEYCODE_BUTTON_START || c == KeyEvent.KEYCODE_MENU) { ajustes(); return true; }
        return palco.tela() != null && palco.tela().tecla(c) || super.dispatchKeyEvent(e);
    }
    private void voltar() { if (abrindo) { cancelou = true; palco.semAviso(); return; } if (palco.volta()) return; if (inicio != null && inicio.aoTopo()) return; finish(); }
}
