package br.picocluster.app;

import android.content.Context;
import android.graphics.Bitmap;
import android.graphics.BitmapFactory;
import android.graphics.BitmapShader;
import android.graphics.Canvas;
import android.graphics.Matrix;
import android.graphics.Paint;
import android.graphics.RectF;
import android.graphics.Shader;
import android.os.Handler;
import android.os.Looper;
import android.util.LruCache;
import java.io.File;
import java.util.Arrays;
import java.util.Comparator;
import java.util.HashMap;
import java.util.concurrent.LinkedBlockingDeque;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

/** Capas dos cartuchos e fotos dos savestates: baixa uma vez, guarda no disco (com limite) e entrega ja no tamanho e no formato em que aparecem. */
final class Imagens {
    static final long LIMITE = 120L << 20;
    interface Chegou { void imagem(Bitmap b); }
    private final File pasta; private final Handler ui = new Handler(Looper.getMainLooper());
    private final LruCache<String, Bitmap> memoria = new LruCache<String, Bitmap>(28 << 20) { @Override protected int sizeOf(String k, Bitmap b) { return b.getByteCount(); } };
    private final HashMap<String, Long> falhou = new HashMap<>();
    /* o pedido mais novo passa na frente: e o que esta na tela agora */
    private final ThreadPoolExecutor linhas = new ThreadPoolExecutor(3, 3, 20, TimeUnit.SECONDS, new LinkedBlockingDeque<Runnable>() { @Override public boolean offer(Runnable r) { return offerFirst(r); } });

    private final Conta conta;
    Imagens(Context c, Conta conta) {
        this.conta = conta;
        pasta = new File(c.getCacheDir(), "imagens"); pasta.mkdirs(); linhas.allowCoreThreadTimeOut(true);
        linhas.execute(() -> { android.os.Process.setThreadPriority(android.os.Process.THREAD_PRIORITY_BACKGROUND); limpa(); });
    }
    private void limpa() {
        File[] l = pasta.listFiles(); if (l == null) return;
        long t = 0; for (File f : l) t += f.length();
        if (t < LIMITE) return;
        Arrays.sort(l, Comparator.comparingLong(File::lastModified));
        for (File f : l) { if (t < LIMITE * 3 / 4) break; t -= f.length(); f.delete(); }
    }
    void esvazia() { memoria.evictAll(); }
    void apagaTudo() { linhas.execute(() -> { File[] l = pasta.listFiles(); if (l != null) for (File f : l) f.delete(); }); esvazia(); }

    private static String chave(String url, int w, int h) { return w + "x" + h + "/" + url; }

    /** Entrega pela linha da tela. url: "file:..." (arquivo da TV), "data:..." (foto que veio na resposta) ou um caminho do servidor. */
    void pede(final String url, final int w, final int h, final float raio, final Chegou c) {
        if (url == null || w <= 0 || h <= 0) return;
        final String k = chave(url, w, h);
        Bitmap b = memoria.get(k); if (b != null) { c.imagem(b); return; }
        synchronized (falhou) { Long f = falhou.get(k); if (f != null && System.currentTimeMillis() - f < 30000) return; }
        linhas.execute(() -> {
            Bitmap r = memoria.get(k);
            try { if (r == null) { r = faz(bytes(url), w, h, raio); if (r != null) { r.prepareToDraw(); memoria.put(k, r); } } }
            catch (Throwable x) { r = null; }
            final Bitmap fim = r;
            if (fim == null) { synchronized (falhou) { falhou.put(k, System.currentTimeMillis()); } }
            else ui.post(() -> c.imagem(fim));
        });
    }
    private byte[] bytes(String url) throws java.io.IOException {
        if (url.startsWith("file:")) return Api.le(new File(url.substring(5)));
        if (url.startsWith("data:")) return android.util.Base64.decode(url.substring(url.indexOf(',') + 1), android.util.Base64.DEFAULT);
        File f = new File(pasta, Api.soma(url.getBytes("UTF-8")));
        if (f.exists()) { f.setLastModified(System.currentTimeMillis()); return Api.le(f); }
        byte[] d = Rede.pede("GET", conta.url() + url, conta, null, 12 << 20);
        if (d.length > 0) Api.grava(f, d);
        return d;
    }

    /** Capa de cartucho e foto de jogo sao pixel art: aumenta primeiro em pixels inteiros, sem borrar, e so entao ajusta ao lugar. */
    static Bitmap faz(byte[] d, int w, int h, float raio) {
        BitmapFactory.Options op = new BitmapFactory.Options(); op.inScaled = false; Bitmap b = BitmapFactory.decodeByteArray(d, 0, d.length, op); if (b == null) return null;
        int v = Math.max(1, Math.min(6, (int) Math.ceil(2f * w / b.getWidth()))); Bitmap g = v == 1 ? b : Bitmap.createScaledBitmap(b, b.getWidth() * v, b.getHeight() * v, false);
        Bitmap r = Bitmap.createBitmap(w, h, Bitmap.Config.ARGB_8888); Paint p = new Paint(Paint.ANTI_ALIAS_FLAG | Paint.FILTER_BITMAP_FLAG); float e = Math.max(w / (float) g.getWidth(), h / (float) g.getHeight());
        BitmapShader s = new BitmapShader(g, Shader.TileMode.CLAMP, Shader.TileMode.CLAMP); Matrix t = new Matrix(); t.setScale(e, e); t.postTranslate((w - g.getWidth() * e) / 2, (h - g.getHeight() * e) / 2); s.setLocalMatrix(t); p.setShader(s);
        new Canvas(r).drawRoundRect(new RectF(0, 0, w, h), raio, raio, p); return r;
    }
    /** A cor que mais marca a imagem, escurecida, para o clarao do fundo. */
    static int cor(Bitmap b) {
        if (b == null) return 0xff2a2a3c;
        Bitmap m = Bitmap.createScaledBitmap(b, 12, 12, true); double r = 0, g = 0, z = 0, t = .001;
        for (int y = 0; y < 12; y++) for (int x = 0; x < 12; x++) { int c = m.getPixel(x, y); float[] v = new float[3]; android.graphics.Color.colorToHSV(c, v); double q = (.05 + v[1] * v[2]) * (c >>> 24) / 255; r += (c >> 16 & 255) * q; g += (c >> 8 & 255) * q; z += (c & 255) * q; t += q; }
        return android.graphics.Color.rgb((int) (r / t), (int) (g / t), (int) (z / t));
    }
}

