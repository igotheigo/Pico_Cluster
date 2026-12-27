package br.picocluster.app;

import android.app.Activity;
import android.content.SharedPreferences;
import android.os.Handler;
import android.os.Looper;
import android.util.Base64;
import android.view.KeyEvent;
import android.view.MotionEvent;
import android.view.Surface;
import android.view.SurfaceHolder;
import android.view.SurfaceView;
import android.view.View;
import android.webkit.JavascriptInterface;
import android.webkit.WebView;
import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.IOException;
import org.json.JSONArray;
import org.json.JSONObject;

/** O jogo rodando fora do navegador. A tela do jogo (SurfaceView) fica embaixo da pagina. Jogando, a pagina some de vez (nao gasta
    processador nem memoria de video); no menu Home ela volta, com a foto do jogo parado, e tudo (menu, temas, filtros, save states)
    e o mesmo de sempre. Quem manda e a pagina (servidor/static/nativo.js), pela ponte window.PicoNativo. */
final class JogoNativo implements SurfaceHolder.Callback {
    private final Activity tela; private final WebView web; final SurfaceView jogo; private final SharedPreferences prefs;
    private final Handler ui = new Handler(Looper.getMainLooper()); private final Teclas teclas = new Teclas();
    private final File pasta;                  // aqui dentro: user_data (saves, igual ao /user_data da pagina), carts, sistema
    private volatile boolean aberto, rodando; private volatile Surface superficie; private String id = ""; private int espera;
    final Oficial oficial; private boolean comOficial, encerrado;

    JogoNativo(Activity a, WebView w, SharedPreferences p) {
        tela = a; web = w; prefs = p; pasta = new File(a.getFilesDir(), "nativo"); oficial = new Oficial(a, p);
        jogo = new SurfaceView(a); jogo.setVisibility(View.GONE); jogo.getHolder().addCallback(this); jogo.setFocusable(false);
    }
    boolean jogando() { return rodando; }

    /* ---------- tela ---------- */
    @Override public void surfaceCreated(SurfaceHolder h) { superficie = h.getSurface(); if (aberto) Motor.janela(superficie); }
    @Override public void surfaceChanged(SurfaceHolder h, int f, int w, int a) { }
    @Override public void surfaceDestroyed(SurfaceHolder h) { superficie = null; if (Motor.tem(tela)) Motor.janela(null); }
    private final Runnable mostra = new Runnable() { @Override public void run() {       // a pagina so some quando o jogo ja desenhou
        if (!rodando) return;
        if (Motor.contas()[comOficial ? 7 : 0] > 1 || ++espera > (comOficial ? 200 : 60)) { web.setVisibility(View.INVISIBLE); vigia.run(); } else ui.postDelayed(this, 25);
    } };
    private final Runnable vigia = new Runnable() { @Override public void run() {
        ui.removeCallbacks(this); if (!rodando) return;
        if (teclas.segurou()) { menu(); return; }
        if (comOficial) { int f = Motor.fim(); if (f != 0) { acabou(f); return; } }
        ui.postDelayed(this, 100);
    } };
    private void anda(boolean sim) {           // na linha da tela
        if (!aberto || sim == rodando) return;
        rodando = sim;
        if (sim) { teclas.solta(); espera = 0; Motor.pausar(false); mostra.run(); }
        else { Motor.pausar(true); teclas.solta(); ui.removeCallbacks(mostra); web.setVisibility(View.VISIBLE); web.requestFocus(); }
    }
    private void avisa(String ev) { web.evaluateJavascript("window.__pcNat&&window.__pcNat('" + ev + "')", null); }
    /** o PICO-8 oficial fechou: 1000 = saiu por conta propria (SHUTDOWN no menu dele); outro numero = caiu */
    private void acabou(int f) {
        boolean viu = Motor.contas()[7] > 0; anda(false); marca("");
        web.evaluateJavascript("window.__pcNat&&window.__pcNat('acabou'," + f + "," + viu + "," + JSONObject.quote(f == 1000 ? "" : Oficial.queixa(new File(pasta, "sistema"), new File(pasta, "user_data"))) + ")", null);
    }
    private void menu() { if (rodando) { anda(false); avisa("menu"); } }

    /* ---------- controle ---------- */
    boolean tecla(KeyEvent e) { if (!rodando) return false; int r = teclas.tecla(e); if (r == Teclas.MENU) menu(); return r != Teclas.NADA; }
    boolean eixos(MotionEvent e) { if (!rodando) return false; int r = teclas.eixos(e); if (r == Teclas.MENU) menu(); return r != Teclas.NADA; }

    /* ---------- o app saiu da frente (Home, outro app): para, guarda e deixa o menu aberto para a volta ---------- */
    void saiu() { marca(""); if (rodando) { anda(false); avisa("saiu"); } }
    void voltou() { if (aberto) marca(id); }
    void acabou() { if (aberto) { aberto = rodando = false; marca(""); Motor.fechar(); } }
    /* se o app cair no meio de um jogo, na proxima abertura a pagina fica sabendo qual foi */
    private void marca(String v) { prefs.edit().putString("natAberto", v).commit(); }

    /* ---------- arquivos ---------- */
    private static void apaga(File f) { File[] l = f.listFiles(); if (l != null) for (File x : l) apaga(x); f.delete(); }
    private static void grava(File f, byte[] b) throws IOException { f.getParentFile().mkdirs(); FileOutputStream o = new FileOutputStream(f); try { o.write(b); } finally { o.close(); } }
    private static byte[] le(File f) throws IOException { byte[] b = new byte[(int) f.length()]; FileInputStream i = new FileInputStream(f); try { int n = 0, k; while (n < b.length && (k = i.read(b, n, b.length - n)) > 0) n += k; } finally { i.close(); } return b; }
    private static String b64(byte[] b) { return b == null ? "" : Base64.encodeToString(b, Base64.NO_WRAP); }
    private void lista(File d, String prefixo, JSONArray out) throws Exception {
        File[] l = d.listFiles(); if (l == null) return;
        for (File f : l) { String p = prefixo + "/" + f.getName(); if (f.isDirectory()) lista(f, p, out); else if (f.length() < 1 << 20) out.put(new JSONObject().put("path", p).put("b64", b64(le(f)))); }
    }
    private <T> T naTela(final java.util.concurrent.Callable<T> c) {
        java.util.concurrent.FutureTask<T> t = new java.util.concurrent.FutureTask<>(c); ui.post(t);
        try { return t.get(6, java.util.concurrent.TimeUnit.SECONDS); } catch (Exception e) { return null; }
    }

    /** window.PicoNativo: o que a pagina pode pedir. Estas chamadas chegam numa linha do navegador, nunca na da tela. */
    final class Ponte {
        /** {"ok": da para jogar aqui, "caiu": jogo que derrubou o app da ultima vez} */
        @JavascriptInterface public String info() {
            try {
                String c = aberto ? "" : prefs.getString("natAberto", ""); if (!c.isEmpty()) marca("");
                return new JSONObject().put("ok", Motor.tem(tela)).put("oficial", oficial.pode()).put("caiu", c).toString();
            } catch (Exception e) { return "{\"ok\":false}"; }
        }
        /** {id, nome, cart, arquivos:[{path, b64}], teclas:{...}, filtro:[...]} -> "" ou o que deu errado. Abre parado (natAnda comeca). */
        @JavascriptInterface public String abre(String json) {
            try {
                JSONObject j = new JSONObject(json); final String nome = j.optString("nome", "cart.p8.png").replaceAll("[^A-Za-z0-9._-]", "_");
                if (!Motor.tem(tela)) return "este aparelho não tem o emulador nativo";
                fecha(); apaga(pasta);
                File dados = new File(pasta, "user_data"), cart = new File(pasta, "carts/" + nome); new File(dados, "cdata").mkdirs(); new File(pasta, "sistema").mkdirs();
                grava(cart, Base64.decode(j.getString("cart"), Base64.DEFAULT));
                JSONArray l = j.optJSONArray("arquivos");
                for (int i = 0; l != null && i < l.length(); i++) {
                    String p = l.getJSONObject(i).getString("path"), b = l.getJSONObject(i).optString("b64", "");
                    if (p.startsWith("/user_data/") && !p.contains("..") && !b.isEmpty()) grava(new File(pasta, p.substring(1)), Base64.decode(b, Base64.DEFAULT));
                }
                teclas.configura(j.optJSONObject("teclas") == null ? new JSONObject() : j.getJSONObject("teclas"));
                filtro(j.optJSONArray("filtro") == null ? "[]" : j.getJSONArray("filtro").toString());
                id = j.optString("id"); marca(id); String of = j.optString("oficial", ""); comOficial = !of.isEmpty(); encerrado = false;
                if (comOficial) { if (!oficial.pode() || !oficial.tem(of)) { marca(""); return "o PICO-8 " + of + " não está nesta TV"; } oficial.prepara(of, new File(pasta, "sistema"), dados); }
                int r = Motor.abrir((comOficial ? oficial.nucleo() : Motor.nucleo(tela)).getPath(), new File(pasta, "sistema").getPath(), dados.getPath(), cart.getPath());
                if (r != 0) { marca(""); return "o emulador não abriu este cartucho (" + r + ")"; }
                aberto = true;
                naTela(new java.util.concurrent.Callable<Boolean>() { @Override public Boolean call() {
                    jogo.setVisibility(View.VISIBLE); Motor.comecar(tela.getWindowManager().getDefaultDisplay().getRefreshRate()); if (superficie != null) Motor.janela(superficie); return true; } });
                return "";
            } catch (Exception e) { return String.valueOf(e.getMessage()); }
        }
        @JavascriptInterface public void anda(final boolean sim) { naTela(new java.util.concurrent.Callable<Boolean>() { @Override public Boolean call() { JogoNativo.this.anda(sim); return true; } }); }
        @JavascriptInterface public void fecha() {
            naTela(new java.util.concurrent.Callable<Boolean>() { @Override public Boolean call() { JogoNativo.this.anda(false); aberto = false; jogo.setVisibility(View.GONE); return true; } });
            if (Motor.tem(tela)) Motor.fechar(); marca("");
        }
        /** PICO-8 oficial: esta nesta TV? / baixar da VM / como vai */
        @JavascriptInterface public boolean oficialTem(String v) { return oficial.tem(v); }
        @JavascriptInterface public String oficialBaixa(String json) { return oficial.pode() ? oficial.baixa(json) : "este aparelho não roda o PICO-8 oficial"; }
        @JavascriptInterface public String oficialEstado() { return oficial.estado(); }
        /** fecha o programa mas deixa os arquivos: o PICO-8 oficial so termina de gravar o save ao fechar */
        @JavascriptInterface public void encerra() { if (aberto && comOficial && !encerrado) { anda(false); encerrado = true; Motor.fechar(); } }
        @JavascriptInterface public void calar(boolean m) { if (aberto) Motor.calar(m); }
        @JavascriptInterface public String estado() { return aberto && !comOficial ? b64(Motor.salvar()) : ""; }
        @JavascriptInterface public boolean volta(String b) { return aberto && !comOficial && Motor.carregar(Base64.decode(b, Base64.DEFAULT)); }
        @JavascriptInterface public String foto() { return aberto ? b64(Motor.foto()) : ""; }
        /** grava o save do jogo agora e devolve os arquivos: [{path: "/user_data/cdata/x.p8d.txt", b64}] */
        @JavascriptInterface public String arquivos() { try { if (!aberto) return "[]"; if (!comOficial) Motor.gravar(); JSONArray o = new JSONArray();
            if (comOficial) for (String d : new String[]{"cdata", "cstore"}) lista(new File(pasta, "user_data/" + d), "/user_data/" + d, o);       // o resto (config, log) e' so deste aparelho
            else lista(new File(pasta, "user_data"), "/user_data", o);
            return o.toString(); } catch (Exception e) { return "[]"; } }
        @JavascriptInterface public void teclas(String json) { try { final JSONObject j = new JSONObject(json); naTela(new java.util.concurrent.Callable<Boolean>() { @Override public Boolean call() { teclas.configura(j); return true; } }); } catch (Exception e) { /* mapa ruim: fica o de antes */ } }
        /** passos do filtro (PicoFilters.nativo): [[shader, "w h linear prev anim", "sampler entrada ...", "uniforme valores", ...], ...] */
        @JavascriptInterface public void filtro(String json) {
            if (!Motor.tem(tela)) return;
            try {
                JSONArray a = new JSONArray(json); java.util.List<String> l = new java.util.ArrayList<>();
                for (int i = 0; i < a.length(); i++) { JSONArray p = a.getJSONArray(i); for (int k = 0; k < p.length(); k++) l.add(p.getString(k)); l.add(null); }
                Motor.filtro(l.toArray(new String[0]));
            } catch (Exception e) { Motor.filtro(new String[0]); }
        }
        @JavascriptInterface public String contas() {
            try { int[] c = aberto ? Motor.contas() : new int[9]; return new JSONObject().put("quadros", c[0]).put("ms", c[1]).put("ocupado", c[2]).put("faltas", c[3]).put("folga", c[4]).put("pior", c[5]).put("lado", c[6]).put("imagens", c[7]).put("cpu", c[8]).put("filtroRuim", aberto && Motor.filtroRuim()).toString(); }
            catch (Exception e) { return "{}"; }
        }
        @JavascriptInterface public void aviso(final String t) { ui.post(new Runnable() { @Override public void run() { android.widget.Toast.makeText(tela, t, android.widget.Toast.LENGTH_LONG).show(); } }); }
    }
}
