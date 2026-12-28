package br.picocluster.app;

import android.content.Context;
import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.IOException;
import java.net.URLEncoder;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import org.json.JSONException;
import org.json.JSONObject;

/** O PicoCluster visto daqui. Guarda a ultima resposta das telas principais para abrir mesmo sem conexao. */
final class Api {
    final Conta conta; private final File guardado; volatile boolean semRede;
    Api(Context c, Conta conta) { this.conta = conta; guardado = new File(c.getFilesDir(), "respostas"); guardado.mkdirs(); }

    static String e(String s) { try { return URLEncoder.encode(s, "UTF-8").replace("+", "%20"); } catch (java.io.UnsupportedEncodingException x) { return s; } }
    long agora() { return System.currentTimeMillis() + (Rede.hora != 0 ? Rede.hora : conta.desvio()); }

    byte[] bytes(String caminho) throws IOException {
        try { byte[] d = Rede.pede("GET", conta.url() + caminho, conta, null, 32 << 20); semRede = false; return d; }
        catch (Rede.Erro x) { semRede = x.codigo >= 502 && x.codigo <= 504; throw x; } catch (IOException x) { semRede = true; throw x; }
    }
    JSONObject json(String caminho) throws IOException, JSONException { return new JSONObject(new String(bytes(caminho), StandardCharsets.UTF_8)); }
    JSONObject manda(String metodo, String caminho, JSONObject corpo) throws IOException, JSONException {
        try { String s = new String(Rede.pede(metodo, conta.url() + caminho, conta, corpo == null ? null : corpo.toString().getBytes(StandardCharsets.UTF_8), 4 << 20), StandardCharsets.UTF_8); semRede = false; return s.startsWith("{") ? new JSONObject(s) : new JSONObject(); }
        catch (Rede.Erro x) { semRede = x.codigo >= 502 && x.codigo <= 504; throw x; } catch (IOException x) { semRede = true; throw x; }
    }
    private File lugar(String caminho) { return new File(guardado, conta.uid() + "-" + soma(caminho.getBytes(StandardCharsets.UTF_8)) + ".json"); }
    /** GET que fica guardado e cai na ultima resposta quando a rede falha. */
    JSONObject ler(String caminho) throws IOException, JSONException {
        File f = lugar(caminho);
        try { byte[] d = bytes(caminho); JSONObject o = new JSONObject(new String(d, StandardCharsets.UTF_8)); grava(f, d); return o; }
        catch (Rede.Erro x) { if (x.codigo < 500 || !f.exists()) throw x; } catch (IOException x) { if (!f.exists()) throw x; }
        return leJson(f);
    }
    /** So a copia guardada (null se nao houver). */
    JSONObject guardado(String caminho) { File f = lugar(caminho); return f.exists() ? leJson(f) : null; }

    // ---------- arquivos pequenos ----------
    static byte[] le(File f) throws IOException { FileInputStream i = new FileInputStream(f); try { return Rede.tudo(i, 64 << 20); } finally { i.close(); } }
    /** Grava inteiro ou nao grava: se faltar luz no meio, fica o arquivo antigo. */
    static void grava(File f, byte[] d) throws IOException {
        File n = new File(f.getPath() + ".novo"); f.getParentFile().mkdirs(); FileOutputStream o = new FileOutputStream(n);
        try { o.write(d); o.getFD().sync(); } finally { o.close(); }
        if (!n.renameTo(f)) throw new IOException("nao consegui gravar " + f.getName());
    }
    static void grava(File f, JSONObject o) throws IOException { grava(f, o.toString().getBytes(StandardCharsets.UTF_8)); }
    static JSONObject leJson(File f) { try { return f.exists() ? new JSONObject(new String(le(f), StandardCharsets.UTF_8)) : new JSONObject(); } catch (Exception x) { return new JSONObject(); } }
    static void apaga(File f) { File[] l = f.listFiles(); if (l != null) for (File x : l) apaga(x); f.delete(); }
    static String soma(byte[] d) {
        try { byte[] m = MessageDigest.getInstance("MD5").digest(d); StringBuilder s = new StringBuilder(); for (byte b : m) s.append(String.format("%02x", b)); return s.toString(); }
        catch (java.security.NoSuchAlgorithmException x) { throw new RuntimeException(x); }
    }
    static String str(JSONObject o, String k) { return o == null || o.isNull(k) ? null : o.optString(k, null); }
}
