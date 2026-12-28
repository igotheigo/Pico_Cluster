package br.picocluster.app;

import android.content.Context;
import android.content.SharedPreferences;
import android.system.Os;
import android.webkit.CookieManager;
import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.security.MessageDigest;
import org.json.JSONArray;
import org.json.JSONObject;

/** O PICO-8 oficial (a versao de ARM que o dono comprou e pos na VM) rodando na TV. O app NAO traz o PICO-8: baixa da VM na primeira vez e
    guarda so aqui dentro. O programa e' de Linux; as pecas que ele precisa (biblioteca C e a nossa SDL) vem no app com nome lib*.so, unico
    jeito que o instalador do Android aceita, e aqui ganham os nomes de verdade por atalhos. Quem abre e' android/oficial/nucleo_oficial.c. */
class Oficial {
    private static final String[][] PECAS = {{"libp8c.so", "libc.so.6"}, {"libp8m.so", "libm.so.6"}, {"libp8pt.so", "libpthread.so.0"}, {"libp8dl.so", "libdl.so.2"}, {"libp8rt.so", "librt.so.1"}, {"libp8sdl.so", "libSDL2.so"}, {"libp8partida.so", "libpartida.so"}};
    private final Context tela; private final SharedPreferences prefs; private final File pasta, libs;
    private volatile long feito, total; private volatile String erro = ""; private volatile boolean baixando;

    Oficial(Context a, SharedPreferences p) { tela = a; prefs = p; pasta = new File(a.getFilesDir(), "oficial"); libs = new File(a.getApplicationInfo().nativeLibraryDir); }
    File nucleo() { return new File(libs, "liboficial.so"); }
    boolean pode() { return Motor.tem(tela) && nucleo().exists() && new File(libs, "libp8ld.so").exists(); }
    private static boolean nomeBom(String v) { return v != null && v.matches("[0-9][0-9a-z.]{0,15}"); }
    boolean tem(String v) { return nomeBom(v) && new File(pasta, v + "/pronto").exists(); }
    private static void apaga(File f) { File[] l = f.listFiles(); if (l != null) for (File x : l) apaga(x); f.delete(); }

    String estado() { try { return new JSONObject().put("baixando", baixando).put("feito", feito).put("total", total).put("erro", erro).toString(); } catch (Exception e) { return "{}"; } }

    /** {ver, arquivos: [{nome, tam, sha256}]}: baixa de /api/nativo/pico8/<ver>/<nome>, com a conta aberta na pagina. So o servidor do app. */
    synchronized String baixa(String json) {
        if (baixando) return "";
        try {
            final JSONObject j = new JSONObject(json); final String v = j.getString("ver"); final JSONArray l = j.getJSONArray("arquivos");
            if (!nomeBom(v) || l.length() == 0) return "pedido estranho";
            final String base = prefs.getString("url", "").replaceAll("/+$", ""); if (base.isEmpty()) return "sem servidor";
            long t = 0; for (int i = 0; i < l.length(); i++) { t += l.getJSONObject(i).getLong("tam"); if (!l.getJSONObject(i).getString("nome").matches("[a-z0-9]+(\\.dat)?")) return "pedido estranho"; }
            if (pasta.getParentFile().getUsableSpace() < t + (20L << 20)) return "falta espaço na TV (precisa de " + ((t >> 20) + 20) + " MB livres)";
            feito = 0; total = t; erro = ""; baixando = true;
            new Thread("baixa-pico8") { @Override public void run() {
                File novo = new File(pasta, v + ".parte");
                try {
                    apaga(pasta); if (!novo.mkdirs()) throw new IOException("não consegui criar a pasta");
                    for (int i = 0; i < l.length(); i++) um(base + "/api/nativo/pico8/" + v + "/" + l.getJSONObject(i).getString("nome"), new File(novo, l.getJSONObject(i).getString("nome")), l.getJSONObject(i).getString("sha256"));
                    new FileOutputStream(new File(novo, "pronto")).close();
                    if (!novo.renameTo(new File(pasta, v))) throw new IOException("não consegui guardar");
                } catch (Exception e) { apaga(novo); erro = e.getMessage() == null ? e.toString() : e.getMessage(); }
                baixando = false;
            } }.start();
            return "";
        } catch (Exception e) { baixando = false; return String.valueOf(e.getMessage()); }
    }
    /** a conta aberta (o app da TV, sem navegador, troca isto) */
    String cookie(String url) { return CookieManager.getInstance().getCookie(url); }
    private void um(String url, File f, String sha) throws Exception {
        HttpURLConnection c = (HttpURLConnection) new URL(url).openConnection();
        c.setConnectTimeout(15000); c.setReadTimeout(30000); c.setInstanceFollowRedirects(false);
        String k = cookie(url); if (k != null) c.setRequestProperty("Cookie", k);
        try {
            int r = c.getResponseCode(); if (r != 200) throw new IOException(r == 403 ? "só a conta de administrador pode baixar o PICO-8 para esta TV" : "o servidor respondeu " + r);
            MessageDigest d = MessageDigest.getInstance("SHA-256"); byte[] b = new byte[65536]; int n;
            InputStream i = c.getInputStream(); FileOutputStream o = new FileOutputStream(f);
            try { while ((n = i.read(b)) > 0) { o.write(b, 0, n); d.update(b, 0, n); feito += n; } } finally { o.close(); i.close(); }
            StringBuilder s = new StringBuilder(); for (byte x : d.digest()) s.append(String.format("%02x", x));
            if (!s.toString().equals(sha)) throw new IOException("o arquivo chegou diferente do original");
        } finally { c.disconnect(); }
    }

    /** escreve sistema/oficial.txt, que diz ao nucleo_oficial.c como abrir */
    void prepara(String v, File sistema, File casa) throws Exception {
        File rt = new File(pasta, "rt"); rt.mkdirs();
        for (String[] p : PECAS) {        // refeitos a cada vez: a pasta das bibliotecas muda quando o app e' atualizado
            File a = new File(rt, p[1]); a.delete(); Os.symlink(new File(libs, p[0]).getPath(), a.getPath());
        }
        StringBuilder s = new StringBuilder();
        for (String x : new String[]{new File(libs, "libp8ld.so").getPath(), "--library-path", rt.getPath(), new File(pasta, v + "/pico8").getPath()}) s.append("arg ").append(x).append('\n');
        for (String x : new String[]{"HOME=" + casa, "TMPDIR=" + sistema, "SDL_VIDEODRIVER=dummy", "SDL_AUDIODRIVER=dummy", "SDL_DYNAMIC_API=" + rt + "/libSDL2.so", "LD_PRELOAD=" + rt + "/libpartida.so"}) s.append("env ").append(x).append('\n');
        FileOutputStream o = new FileOutputStream(new File(sistema, "oficial.txt")); try { o.write(s.toString().getBytes("UTF-8")); } finally { o.close(); }
    }
    /** por que nao abriu: o fim do que o programa escreveu */
    static String queixa(File sistema, File casa) {
        StringBuilder s = new StringBuilder();
        for (File f : new File[]{new File(sistema, "oficial-saida.txt"), new File(casa, "log.txt")}) try {
            FileInputStream i = new FileInputStream(f); long pula = Math.max(0, f.length() - 300); i.skip(pula); byte[] b = new byte[300]; int n = i.read(b); i.close(); if (n > 0) s.append(new String(b, 0, n, "UTF-8").trim()).append(" | ");
        } catch (Exception e) { /* sem esse arquivo */ }
        return s.toString().replaceAll("\\s+", " ");
    }
}
