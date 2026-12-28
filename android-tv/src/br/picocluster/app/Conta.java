package br.picocluster.app;

import android.content.Context;
import android.content.SharedPreferences;
import java.net.HttpURLConnection;
import java.util.List;

/** Endereco, entrada (o cookie da sessao) e escolhas desta TV. A senha nunca e guardada. */
final class Conta {
    final SharedPreferences p; private final Context c;
    Conta(Context c) { this.c = c.getApplicationContext(); p = this.c.getSharedPreferences("picotv", Context.MODE_PRIVATE); }
    /** Escolhas de imagem e controle: num arquivo separado e relido a cada vez, porque o jogo roda em outro processo e tambem escreve. */
    @SuppressWarnings("deprecation") SharedPreferences tela() { return c.getSharedPreferences("tela", Context.MODE_MULTI_PROCESS); }
    String url() { return p.getString("url", c.getString(R.string.servidor)); }
    String cookie() { return p.getString("cookie", null); }
    boolean dentro() { return cookie() != null; }
    String nome() { return p.getString("nome", ""); }
    int uid() { return p.getInt("uid", 0); }
    boolean admin() { return p.getBoolean("admin", false); }
    long desvio() { return p.getLong("desvio", 0); }
    static String sessao(HttpURLConnection h) {
        List<String> l = h.getHeaderFields().get("Set-Cookie"); if (l == null) return null;
        for (String s : l) if (s.startsWith("session=")) { int i = s.indexOf(';'); String v = i < 0 ? s : s.substring(0, i); return v.length() > 10 ? v : null; } return null;
    }
    void entrou(String url, String cookie) { p.edit().putString("url", url).putString("cookie", cookie).putLong("cookieEm", System.currentTimeMillis()).commit(); }
    /** O servidor renova a entrada a cada resposta (vale 30 dias); basta guardar a nova uma vez por dia. */
    void renova(HttpURLConnection h) { if (!dentro() || System.currentTimeMillis() - p.getLong("cookieEm", 0) < 86400000L) return; String s = sessao(h); if (s != null) entrou(url(), s); }
    void quem(String nome, int uid, boolean admin) { p.edit().putString("nome", nome).putInt("uid", uid).putBoolean("admin", admin).commit(); }
    void sair() { p.edit().remove("cookie").remove("nome").remove("uid").remove("admin").commit(); }

    String filtro() { return tela().getString("filtro", "none"); }
    boolean velocidade() { return tela().getBoolean("velocidade", false); }
    void por(String k, String v) { tela().edit().putString(k, v).commit(); }
    void por(String k, boolean v) { tela().edit().putBoolean(k, v).commit(); }
    /** Emulador deste jogo nesta TV: "" = FAKE-08; senao, a versao do PICO-8 oficial. */
    String emulador(String jogo) { return tela().getString("emu:" + jogo, ""); }
}
