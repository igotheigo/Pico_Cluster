package br.picocluster.app;

import android.content.Context;
import android.util.Base64;
import java.io.File;
import java.io.IOException;
import java.io.RandomAccessFile;
import java.nio.channels.FileLock;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import org.json.JSONObject;

/** Fila do que ainda precisa chegar ao PicoCluster: saves, savestates e tempo de jogo. Fica em disco; sem rede, espera. */
final class Correio {
    static volatile String conflito;               // jogo salvo em dois lugares, esperando a pessoa escolher
    static volatile boolean pare;                  // a pessoa quer jogar: a fila cede a vez entre um envio e outro
    static File pasta(Context c) { File f = new File(c.getFilesDir(), "fila"); f.mkdirs(); return f; }
    private static File de(Context c, int uid, String jogo, String vaga, String ext) { return new File(pasta(c), uid + "-" + jogo + "-" + vaga + ext); }

    /** Um por vaga: o mais novo troca o que ainda nao saiu. */
    static void estado(Context c, int uid, String jogo, String vaga, byte[] d, byte[] foto, long quando) throws Exception {
        File j = de(c, uid, jogo, vaga, ".json"); j.delete(); Api.grava(de(c, uid, jogo, vaga, ".state"), d); File g = de(c, uid, jogo, vaga, ".png"); if (foto != null) Api.grava(g, foto); else g.delete();
        Api.grava(j, new JSONObject().put("uid", uid).put("jogo", jogo).put("vaga", vaga).put("quando", quando));       // por ultimo: sem ele o resto nao vale
    }
    static void esquece(Context c, int uid, String jogo, String vaga) { for (String e : new String[] {".json", ".state", ".png"}) de(c, uid, jogo, vaga, e).delete(); }
    static synchronized void tempo(Context c, int uid, String jogo, long seg) throws Exception {
        if (seg < 4) return; File f = de(c, uid, jogo, "tempo", ".soma"); JSONObject o = Api.leJson(f); Api.grava(f, o.put("uid", uid).put("jogo", jogo).put("seg", o.optLong("seg") + seg));
    }
    private static File[] lista(Context c, String ext) { File[] l = pasta(c).listFiles((d, n) -> n.endsWith(ext)); if (l == null) return new File[0]; Arrays.sort(l); return l; }
    static List<Progresso.Ponto> pendentes(Context c, int uid, String jogo) {
        List<Progresso.Ponto> r = new ArrayList<>();
        for (File f : lista(c, ".json")) { JSONObject o = Api.leJson(f); if (o.optInt("uid") != uid || !o.optString("jogo").equals(jogo)) continue; Progresso.Ponto x = new Progresso.Ponto(); x.vaga = o.optString("vaga"); x.quando = o.optLong("quando"); x.daqui = true; x.local = de(c, uid, jogo, x.vaga, ".state"); File g = de(c, uid, jogo, x.vaga, ".png"); if (g.exists()) x.foto = "file:" + g.getPath(); r.add(x); }
        return r;
    }
    private static File[] jogos(Context c, Conta k) { File[] l = new File(Progresso.raiz(c), String.valueOf(k.uid())).listFiles(); return l == null ? new File[0] : l; }
    static int falta(Context c, Conta k) { int n = 0; for (File f : lista(c, ".json")) if (Api.leJson(f).optInt("uid") == k.uid()) n++; for (File f : jogos(c, k)) if (Api.leJson(new File(f, "save.json")).optBoolean("sujo")) n++; return n; }

    /** Manda tudo o que der. Um processo por vez (o do jogo e o da biblioteca usam a mesma fila). Devolve quantas coisas sairam. */
    static int entregar(Context c, Api api, boolean saves) {
        int n = 0; if (!api.conta.dentro()) return 0; int uid = api.conta.uid();
        try (RandomAccessFile t = new RandomAccessFile(new File(c.getFilesDir(), "fila.trava"), "rw"); FileLock k = t.getChannel().tryLock()) {
            if (k == null) return 0;
            if (saves) { conflito = null; for (File f : jogos(c, api.conta)) { if (pare) return n; if (!Api.leJson(new File(f, "save.json")).optBoolean("sujo")) continue; Progresso p = new Progresso(c, api, f.getName());
                try { if (p.acertar() == Progresso.CONFLITO) conflito = Api.leJson(new File(f, "jogo.json")).optString("title", "Um jogo"); else n++; } catch (Progresso.Atrasado x) { conflito = "Um jogo"; } catch (Rede.Erro x) { if (x.codigo == 401 || x.codigo >= 500) return n; } } }
            for (File f : lista(c, ".json")) {
                if (pare) return n; JSONObject o = Api.leJson(f); String jogo = o.optString("jogo"), vaga = o.optString("vaga"); if (jogo.isEmpty()) { f.delete(); continue; } if (o.optInt("uid") != uid) continue;
                File d = de(c, uid, jogo, vaga, ".state"), g = de(c, uid, jogo, vaga, ".png"); if (!d.exists()) { esquece(c, uid, jogo, vaga); continue; }
                try {
                    JSONObject b = new JSONObject().put("data", Base64.encodeToString(Progresso.gz(Api.le(d)), Base64.NO_WRAP)).put("gz", true).put("thumb", g.exists() ? "data:image/png;base64," + Base64.encodeToString(Api.le(g), Base64.NO_WRAP) : "");
                    JSONObject r = api.manda("PUT", "/api/games/" + jogo + "/states/" + vaga + "?core=" + Progresso.NUCLEO, b);
                    if (vaga.equals("auto")) new Progresso(c, api, jogo).autoChegou(o.optLong("quando"), Math.round(r.optDouble("at") * 1000));
                    if (Api.leJson(f).optLong("quando") == o.optLong("quando")) esquece(c, uid, jogo, vaga); n++;
                } catch (Rede.Erro x) { if (x.codigo == 401 || x.codigo >= 500) return n; if (o.optInt("tentou") >= 3) esquece(c, uid, jogo, vaga); else Api.grava(f, o.put("tentou", o.optInt("tentou") + 1)); }
            }
            for (File f : lista(c, ".soma")) {
                JSONObject o = Api.leJson(f); if (o.optInt("uid") != uid) continue; long s = o.optLong("seg");
                while (s > 0) { long q = Math.min(600, s); try { api.manda("POST", "/api/games/" + o.optString("jogo") + "/playtime", new JSONObject().put("seconds", q)); } catch (Rede.Erro x) { if (x.codigo == 401 || x.codigo >= 500) return n; } s -= q; synchronized (Correio.class) { long at = Api.leJson(f).optLong("seg") - q; if (at <= 0) f.delete(); else Api.grava(f, o.put("seg", at)); } }
            }
        } catch (IOException x) { /* sem rede: fica para a proxima */ } catch (Exception x) { android.util.Log.w("PicoTV", "fila", x); }
        return n;
    }
}
