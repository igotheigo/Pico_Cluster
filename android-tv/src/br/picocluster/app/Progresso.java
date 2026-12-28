package br.picocluster.app;

import android.content.Context;
import android.graphics.Bitmap;
import android.util.Base64;
import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.IOException;
import java.nio.ByteBuffer;
import java.text.SimpleDateFormat;
import java.util.ArrayList;
import java.util.Collections;
import java.util.Date;
import java.util.HashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.zip.GZIPInputStream;
import java.util.zip.GZIPOutputStream;
import org.json.JSONArray;
import org.json.JSONObject;

/**
 * O progresso de um jogo, na TV e no PicoCluster, no MESMO formato da pagina (player.js e nativo.js): um continua o do outro.
 * user_data/   = a pasta de saves que o emulador ve (cdata/*.p8d.txt).
 * save.json    = {base: updated_at do save do servidor em que este se apoia, sujo: ainda nao subiu, quando, files: a lista como o servidor guarda}.
 * auto.state   = onde a pessoa parou da ultima vez nesta TV (FAKE-08).
 * Regra que nunca muda: nada que ainda nao subiu e apagado ou trocado sem perguntar.
 */
final class Progresso {
    static final String NUCLEO = "fake08", BANCO = "/user_data"; static final String[] PASTAS = {"cdata", "cstore"};
    final Api api; final String id; final File p; final Context c;
    Progresso(Context c, Api api, String id) { this.c = c; this.api = api; this.id = id; p = new File(raiz(c), api.conta.uid() + "/" + id); dados().mkdirs(); new File(dados(), "cdata").mkdirs(); }
    static File raiz(Context c) { return new File(c.getFilesDir(), "progresso"); }
    File dados() { return new File(p, "user_data"); }
    File auto() { return new File(p, "auto.state"); }
    private File meta() { return new File(p, "save.json"); }
    JSONObject lerMeta() { return Api.leJson(meta()); }
    boolean sujo() { return lerMeta().optBoolean("sujo"); }

    // ---------- save do jogo ----------
    static final int PRONTO = 0, CONFLITO = 1;
    JSONObject doServidor;
    /** Deixa em user_data o save certo. CONFLITO = esta TV tem um save que nao subiu e o servidor ganhou outro mais novo. Sem rede: IOException. */
    int acertar() throws Exception {
        JSONObject s = api.json("/api/games/" + id + "/save"), m = lerMeta(); doServidor = s; double la = s.optBoolean("exists") ? s.optDouble("updated_at") : 0;
        boolean mesmo = Math.abs(la - m.optDouble("base", 0)) < 1e-4;
        if (m.optBoolean("sujo")) { if (!mesmo && la > 0) { if (iguais(s.optJSONArray("files"), m.optJSONArray("files"))) { trazer(s); return PRONTO; } return CONFLITO; } subir(false); return PRONTO; }
        if (!mesmo || !meta().exists()) trazer(s); return PRONTO;
    }
    /** Resposta do conflito. O que perde nao some: o servidor guarda as versoes anteriores (Backups do save, na ficha do jogo no site). */
    void resolver(boolean ficaTv) throws Exception {
        if (ficaTv) { subir(true); return; }
        JSONObject la = doServidor != null ? doServidor : api.json("/api/games/" + id + "/save");
        /* sobe o da TV e devolve o do servidor por cima: assim o da TV fica nos backups */
        subir(true); JSONObject r = api.manda("PUT", "/api/games/" + id + "/save", new JSONObject().put("db", la.optString("db", BANCO)).put("files", la.optJSONArray("files")).put("force", true)); la.put("updated_at", r.optDouble("updated_at")); trazer(la);
    }
    private void trazer(JSONObject s) throws Exception {
        for (String d : PASTAS) Api.apaga(new File(dados(), d)); new File(dados(), "cdata").mkdirs(); JSONArray l = s.optJSONArray("files"); if (l == null) l = new JSONArray();
        for (int i = 0; i < l.length(); i++) { JSONObject f = l.getJSONObject(i); String n = f.optString("path"), b = Api.str(f, "b64"); if (b != null && n.startsWith(BANCO + "/") && !n.contains("..")) Api.grava(new File(p, n.substring(1)), Base64.decode(b, Base64.DEFAULT)); }
        Api.grava(meta(), new JSONObject().put("base", s.optBoolean("exists") ? s.optDouble("updated_at") : 0).put("sujo", false).put("quando", api.agora()).put("files", l));
    }
    private static Map<String, String> conteudo(JSONArray l) { Map<String, String> m = new HashMap<>(); for (int i = 0; l != null && i < l.length(); i++) { JSONObject f = l.optJSONObject(i); String b = Api.str(f, "b64"); if (b != null) m.put(f.optString("path"), Api.soma(Base64.decode(b, Base64.DEFAULT))); } return m; }
    private static boolean iguais(JSONArray a, JSONArray b) { return conteudo(a).equals(conteudo(b)); }
    private void lista(File d, String pre, Map<String, byte[]> r) throws IOException { File[] l = d.listFiles(); if (l != null) for (File f : l) { if (f.isDirectory()) lista(f, pre + "/" + f.getName(), r); else if (f.length() < 1 << 20 && !f.getName().endsWith(".novo")) r.put(pre + "/" + f.getName(), Api.le(f)); } }
    /** Ve se o jogo gravou. Mudou: guarda na TV na hora, no formato da pagina, e marca para subir. */
    synchronized boolean olha() throws Exception {
        Map<String, byte[]> r = new HashMap<>(); for (String d : PASTAS) lista(new File(dados(), d), BANCO + "/" + d, r);
        JSONObject m = lerMeta(); Map<String, String> tinha = conteudo(m.optJSONArray("files")); Map<String, JSONObject> por = new java.util.TreeMap<>(); JSONArray l = m.optJSONArray("files"); for (int i = 0; l != null && i < l.length(); i++) por.put(l.getJSONObject(i).optString("path"), l.getJSONObject(i));
        boolean mudou = false; long t = api.agora();
        for (Map.Entry<String, byte[]> e : r.entrySet()) {
            String n = e.getKey(); if (Api.soma(e.getValue()).equals(tinha.get(n))) continue; mudou = true; String[] q = n.split("/");
            for (int i = 3; i < q.length; i++) { StringBuilder d = new StringBuilder(); for (int k = 1; k < i; k++) d.append('/').append(q[k]); if (!por.containsKey(d.toString())) por.put(d.toString(), item(d.toString(), 16895, t, null)); }      // a pagina tambem guarda as pastas
            JSONObject v = por.get(n); por.put(n, item(n, v == null || v.optInt("mode") == 0 ? 33206 : v.optInt("mode"), t, Base64.encodeToString(e.getValue(), Base64.NO_WRAP)));
        }
        if (!mudou) return false;
        JSONArray novo = new JSONArray(); for (JSONObject o : por.values()) novo.put(o); m.put("files", novo).put("sujo", true).put("quando", t); if (!m.has("base")) m.put("base", 0); Api.grava(meta(), m); return true;
    }
    private static JSONObject item(String n, int modo, long t, String b) throws Exception { return new JSONObject().put("path", n).put("mode", modo).put("timestamp", t).put("b64", b == null ? JSONObject.NULL : b).put("db", BANCO); }
    static final class Atrasado extends IOException { Atrasado() { super("outro aparelho salvou"); } }
    synchronized void subir(boolean porCima) throws Exception {
        JSONObject m = lerMeta(); String antes = m.optJSONArray("files") == null ? "" : m.optJSONArray("files").toString(); if (antes.isEmpty()) return; JSONObject r;
        try { r = api.manda("PUT", "/api/games/" + id + "/save", new JSONObject().put("db", BANCO).put("files", m.optJSONArray("files")).put("base_updated_at", m.optDouble("base", 0)).put("force", porCima)); }
        catch (Rede.Erro x) { if (x.codigo == 409) throw new Atrasado(); throw x; }
        m.put("base", r.optDouble("updated_at")).put("sujo", false); Api.grava(meta(), m);
    }

    // ---------- savestates ----------
    static final class Ponto {
        String vaga, foto; long quando; File local; boolean daqui;
        String nome() { return vaga.equals("auto") ? "Onde você parou" : "Estado " + vaga; }
        String texto(long agora) { return Progresso.quando(quando, agora); }
    }
    static String quando(long t, long agora) {
        if (t <= 0) return ""; Locale br = new Locale("pt", "BR"); SimpleDateFormat d = new SimpleDateFormat("yyyyMMdd", Locale.ROOT); String h = new SimpleDateFormat("HH:mm", br).format(new Date(t));
        if (d.format(new Date(t)).equals(d.format(new Date(agora)))) return "hoje, " + h; if (d.format(new Date(t)).equals(d.format(new Date(agora - 86400000L)))) return "ontem, " + h;
        return new SimpleDateFormat("d 'de' MMM, HH:mm", br).format(new Date(t)).replace(".", "");
    }
    List<Ponto> estados = new ArrayList<>(); boolean ouviu;
    /** Le os savestates do servidor e junta os que so estao na TV (sem rede, so estes). */
    void ler() {
        Map<String, Ponto> m = new HashMap<>(); ouviu = false;
        try {
            JSONObject s = api.json("/api/games/" + id + "/states?core=" + NUCLEO).optJSONObject("slots");
            for (java.util.Iterator<String> i = s.keys(); i.hasNext(); ) { String k = i.next(); Ponto x = new Ponto(); x.vaga = k; x.quando = Math.round(s.getJSONObject(k).optDouble("at") * 1000); String t = s.getJSONObject(k).optString("thumb"); if (!t.isEmpty()) x.foto = t; m.put(k, x); }
            ouviu = true;
        } catch (Exception x) { m.clear(); }
        if (auto().exists()) { JSONObject a = Api.leJson(new File(p, "auto.json")); Ponto x = new Ponto(), la = m.get("auto"); x.vaga = "auto"; x.quando = a.optLong("quando", auto().lastModified()); x.local = auto(); x.daqui = true; File f = new File(p, "auto.png"); if (f.exists()) x.foto = "file:" + f.getPath();
            if (la == null && ouviu && !a.optBoolean("fila")) limpaAuto(); else if (la == null || x.quando + 1500 >= la.quando) m.put("auto", x); }      // apagado em outro aparelho some daqui tambem
        for (Ponto x : Correio.pendentes(c, api.conta.uid(), id)) { Ponto la = m.get(x.vaga); if (la == null || x.quando >= la.quando) m.put(x.vaga, x); }
        estados = new ArrayList<>(m.values()); Collections.sort(estados, (a, b) -> a.vaga.equals("auto") != b.vaga.equals("auto") ? a.vaga.equals("auto") ? -1 : 1 : a.vaga.compareTo(b.vaga));
    }
    Ponto ponto(String vaga) { for (Ponto x : estados) if (x.vaga.equals(vaga)) return x; return null; }
    byte[] traz(Ponto x) throws Exception {
        if (x.local != null) return Api.le(x.local); JSONObject o = api.json("/api/games/" + id + "/states/" + x.vaga + "?core=" + NUCLEO); byte[] d = Base64.decode(o.getString("data"), Base64.DEFAULT); return o.optBoolean("gz") ? Rede.tudo(new GZIPInputStream(new ByteArrayInputStream(d)), 32 << 20) : d;
    }
    void apagar(Ponto x) throws Exception { Correio.esquece(c, api.conta.uid(), id, x.vaga); if (x.vaga.equals("auto")) limpaAuto(); api.manda("DELETE", "/api/games/" + id + "/states/" + x.vaga + "?core=" + NUCLEO, null); }
    private void limpaAuto() { for (String n : new String[] {"auto.state", "auto.png", "auto.json"}) new File(p, n).delete(); }
    /** Guarda o estado na TV e poe na fila de envio. */
    void guardarEstado(String vaga, byte[] estado, byte[] foto) throws Exception {
        long t = api.agora(); if (vaga.equals("auto")) { new File(p, "auto.json").delete(); Api.grava(auto(), estado); if (foto != null) Api.grava(new File(p, "auto.png"), foto); Api.grava(new File(p, "auto.json"), new JSONObject().put("quando", t).put("fila", true)); }
        Correio.estado(c, api.conta.uid(), id, vaga, estado, foto, t);
    }
    void autoChegou(long quando, long doServidor) throws Exception { File f = new File(p, "auto.json"); JSONObject a = Api.leJson(f); if (a.optLong("quando") == quando) Api.grava(f, a.put("quando", doServidor).put("fila", false)); }
    static byte[] gz(byte[] d) throws IOException { ByteArrayOutputStream o = new ByteArrayOutputStream(); GZIPOutputStream z = new GZIPOutputStream(o); z.write(d); z.close(); return o.toByteArray(); }

    /** 128 x 128 em RGB565 (como o motor entrega) -> PNG, do tamanho que a pagina usa. */
    static byte[] png(byte[] f) {
        if (f == null || f.length != 32768) return null; Bitmap b = Bitmap.createBitmap(128, 128, Bitmap.Config.RGB_565); b.copyPixelsFromBuffer(ByteBuffer.wrap(f)); ByteArrayOutputStream o = new ByteArrayOutputStream(); b.compress(Bitmap.CompressFormat.PNG, 100, o); return o.toByteArray();
    }
}
