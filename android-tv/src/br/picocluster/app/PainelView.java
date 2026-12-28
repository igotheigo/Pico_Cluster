package br.picocluster.app;

import android.content.Context;
import android.graphics.Canvas;
import android.graphics.Color;
import android.graphics.Paint;
import android.graphics.RectF;
import android.graphics.Typeface;
import android.text.TextPaint;
import android.text.TextUtils;
import android.view.KeyEvent;
import android.view.View;

/** Desenha um Painel por cima da biblioteca ou do jogo. Fechado, some da tela e nao custa nada. */
final class PainelView extends View {
    Painel painel; Runnable aoFechar; float escurece = 150;
    private final Mola abre = new Mola(0, .3f), linha = new Mola(0, .2f); private long antes; private float u; private boolean andando;
    private final Paint forma = new Paint(Paint.ANTI_ALIAS_FLAG); private final TextPaint t = new TextPaint(Paint.ANTI_ALIAS_FLAG | Paint.SUBPIXEL_TEXT_FLAG); private final RectF q = new RectF();
    private final Typeface normal = Typeface.create("sans-serif", Typeface.NORMAL), medio = Typeface.create("sans-serif-medium", Typeface.NORMAL);
    PainelView(Context c) { super(c); setVisibility(GONE); }
    boolean aberto() { return painel != null && abre.alvo == 1; }
    void abrir(Painel p) { painel = p; linha.pula(p.foco); abre.alvo = 1; setVisibility(VISIBLE); anda(); }
    void fechar() { if (!aberto()) return; abre.alvo = 0; anda(); if (aoFechar != null) aoFechar.run(); }
    /** Volta um painel, ou fecha se for o primeiro. */
    void voltar() { if (painel != null && painel.antes != null) abrir(painel.antes); else fechar(); }
    void anda() { if (!andando) { andando = true; antes = 0; } postInvalidateOnAnimation(); }
    boolean tecla(int c) {
        if (!aberto()) return false;
        int n = painel.linhas.size();
        if (c == KeyEvent.KEYCODE_DPAD_UP) painel.foco = (painel.foco + n - 1) % n; else if (c == KeyEvent.KEYCODE_DPAD_DOWN) painel.foco = (painel.foco + 1) % n;
        else if (Telas.ok(c)) { Painel.Linha l = painel.linhas.get(painel.foco); if (l.acao != null) l.acao.vai(); } else return c == KeyEvent.KEYCODE_DPAD_LEFT || c == KeyEvent.KEYCODE_DPAD_RIGHT;
        linha.alvo = painel == null ? 0 : painel.foco; anda(); return true;
    }
    private void letra(float tam, boolean forte, int cor, float alfa) { t.setTypeface(forte ? medio : normal); t.setTextSize(tam * u); t.setColor(cor); t.setAlpha(Math.round(255 * alfa)); t.setTextAlign(Paint.Align.LEFT); }
    private String curto(String s, float l) { return TextUtils.ellipsize(s, t, l, TextUtils.TruncateAt.END).toString(); }
    @Override protected void onDraw(Canvas k) {
        int w = getWidth(), h = getHeight(); u = h / 540f; long agora = System.nanoTime();
        if (andando) { float dt = antes == 0 ? .016f : Math.min(.05f, (agora - antes) / 1e9f); antes = agora; andando = abre.anda(dt, .003f) | linha.anda(dt, .004f); if (andando) postInvalidateOnAnimation(); }
        if (abre.alvo == 0 && abre.x <= .004f) { painel = null; post(() -> { if (painel == null) setVisibility(GONE); }); return; }
        if (painel == null) return;
        float a = abre.x, pw = 372 * u, x = w - pw * a, m = x + 28 * u, lh = 44 * u;
        k.drawColor(Color.argb(Math.round(escurece * a), 0, 0, 0)); forma.setColor(0xff1b1826); k.drawRect(x, 0, x + pw + 2, h, forma);
        letra(23, true, Color.WHITE, 1); k.drawText(curto(painel.titulo, pw - 56 * u), m, 68 * u, t); float topo = 96 * u;
        if (painel.nota != null) { letra(14, false, Color.WHITE, .66f); float y = 92 * u; for (String s : painel.nota.split("\n")) { k.drawText(curto(s, pw - 56 * u), m, y, t); y += 19 * u; } topo = y + 2 * u; }
        float cabe = h - topo - 22 * u, desce = Math.max(0, Math.min(linha.x * lh - cabe / 2 + lh / 2, painel.linhas.size() * lh - cabe));
        k.save(); k.clipRect(x, topo - 4 * u, w, h); forma.setColor(Color.WHITE); q.set(x + 14 * u, topo + linha.x * lh - desce, x + pw - 14 * u, topo + linha.x * lh - desce + lh); k.drawRoundRect(q, 10 * u, 10 * u, forma);
        for (int i = 0; i < painel.linhas.size(); i++) {
            Painel.Linha l = painel.linhas.get(i); float ly = topo + i * lh - desce; int cor = Palco.mistura(Color.WHITE, 0xff14121c, Math.max(0, 1 - Math.abs(linha.x - i))); float vw = 0; if (ly > h || ly + lh < 0) continue;
            if (l.valor != null) { letra(14.5f, false, cor, .7f); t.setTextAlign(Paint.Align.RIGHT); String v = curto(l.valor, 170 * u); vw = t.measureText(v) + 12 * u; k.drawText(v, x + pw - 28 * u, ly + 27.6f * u, t); }
            letra(16, true, cor, 1); k.drawText(curto(l.texto, pw - 56 * u - vw), m, ly + 27.6f * u, t);
        }
        k.restore();
    }
}

