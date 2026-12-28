package br.picocluster.app;

import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.nio.charset.StandardCharsets;

/** Pedidos ao PicoCluster. Tudo aqui bloqueia: chamar so fora da linha da tela. */
final class Rede {
    static final class Erro extends IOException {
        final int codigo; final String corpo;
        Erro(int codigo, String corpo) { super("HTTP " + codigo + " " + (corpo.length() > 200 ? corpo.substring(0, 200) : corpo)); this.codigo = codigo; this.corpo = corpo; }
        /** a frase que o servidor mandou, ou null */
        String frase() { try { return new org.json.JSONObject(corpo).optString("error", null); } catch (Exception x) { return null; } }
    }
    static final class Parou extends IOException { Parou() { super("parou"); } }
    static volatile long hora;           /* hora do servidor menos a hora da TV, no ultimo pedido; 0 = nao sei */

    static HttpURLConnection abre(String metodo, String url, String cookie) throws IOException {
        HttpURLConnection h = (HttpURLConnection) new URL(url).openConnection();
        h.setRequestMethod(metodo); h.setConnectTimeout(8000); h.setReadTimeout(30000); h.setInstanceFollowRedirects(false);
        h.setRequestProperty("User-Agent", "PicoClusterTV/" + MainActivity.VERSAO); h.setRequestProperty("X-PC", "1");
        if (cookie != null) h.setRequestProperty("Cookie", cookie);
        return h;
    }
    static byte[] tudo(InputStream i, int limite) throws IOException {
        if (i == null) return new byte[0];
        ByteArrayOutputStream o = new ByteArrayOutputStream(); byte[] b = new byte[16384];
        for (int n; (n = i.read(b)) > 0; ) { o.write(b, 0, n); if (o.size() > limite) throw new IOException("grande demais"); }
        return o.toByteArray();
    }
    /** conta = de quem e a entrada (null = pedido sem entrada). */
    static byte[] pede(String metodo, String url, Conta conta, byte[] corpo, int limite) throws IOException {
        HttpURLConnection h = abre(metodo, url, conta == null ? null : conta.cookie());
        try {
            if (corpo != null) { h.setDoOutput(true); h.setFixedLengthStreamingMode(corpo.length); h.setRequestProperty("Content-Type", "application/json"); OutputStream o = h.getOutputStream(); o.write(corpo); o.close(); }
            int c = h.getResponseCode(); long d = h.getDate(); if (d > 0) hora = d - System.currentTimeMillis();
            if (c < 200 || c > 299) throw new Erro(c, new String(tudo(h.getErrorStream(), 1 << 20), StandardCharsets.UTF_8));
            if (conta != null) conta.renova(h);
            InputStream i = h.getInputStream(); try { return tudo(i, limite); } finally { i.close(); }
        } finally { h.disconnect(); }
    }
    static void dorme(long ms) { try { Thread.sleep(ms); } catch (InterruptedException e) { Thread.currentThread().interrupt(); } }
}
