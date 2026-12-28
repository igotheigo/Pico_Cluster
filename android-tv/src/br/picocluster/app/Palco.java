package br.picocluster.app;

import android.content.Context;
import android.graphics.Bitmap;
import android.graphics.BlurMaskFilter;
import android.graphics.Canvas;
import android.graphics.Color;
import android.graphics.LightingColorFilter;
import android.graphics.LinearGradient;
import android.graphics.Paint;
import android.graphics.Path;
import android.graphics.RadialGradient;
import android.graphics.RectF;
import android.graphics.Shader;
import android.graphics.Typeface;
import android.text.Layout;
import android.text.StaticLayout;
import android.text.TextPaint;
import android.text.TextUtils;
import android.view.View;
import java.util.ArrayList;
import java.util.List;

/**
 * A biblioteca inteira num desenho so, no jeito da Casa: imagens prontas que a placa de video move e aumenta. Parada, nao desenha.
 * Medidas em "u": a altura da tela tem 540 u. As telas ficam em Telas.java; aqui estao o fundo, o destaque e os cartoes.
 */
final class Palco extends View {
    static final int FUNDO = 0xff0a090f;
    static final float MARGEM = 48, CRESCE = .10f;

    static final class Cartao {
        static final int JOGO = 0, LISTA = 1, COLECAO = 2, ESTADO = 3;
        int tipo; Jogo j; Object alvo; String url, titulo = "", sub = "", logo; int cor = 0xff2a2a3c; Bitmap img; boolean pediu;
        final Mola f = new Mola(0, .24f), chega = new Mola(0, .3f);
    }
    static final class Fileira {
        final String titulo; final List<Cartao> c = new ArrayList<>(); int foco; float larg, alt, vao = 18; final Mola rola = new Mola(0, .36f), bate = new Mola(0, .24f);
        Fileira(String t, float larg, float alt) { titulo = t; this.larg = larg; this.alt = alt; }
        Cartao atual() { return c.isEmpty() ? null : c.get(Math.min(foco, c.size() - 1)); }
        /** Anda na fileira; false = ja estava na ponta. */
        boolean anda(int d) { int n = foco + d; if (n < 0 || n >= c.size()) { bate.v = -d * 200; return false; } foco = n; return true; }
    }
    /** O jogo (ou console) em destaque, com a arte grande no fundo. */
    static final class Destaque {
        Jogo j; Cartao outro; Bitmap capa; StaticLayout titulo, resumo; String linha = "", extra = ""; int cor = 0xff2a2a3c;
        final Mola chega = new Mola(0, .3f);
    }

    /** Uma tela da biblioteca. */
    abstract static class Tela {
        Palco p; boolean fundoFicha;
        abstract void desenha(Canvas k, float alfa);
        abstract boolean tecla(int c);
        boolean passo(float dt) { return false; }
        void entrou() { }
    }

    final MainActivity a; final Imagens img;
    float u = 1; int w, h; boolean semMovimento;
    private final List<Tela> pilha = new ArrayList<>(); private Tela sai; private final Mola troca = new Mola(1, .3f);
    Destaque d, velho; private final Mola trocaD = new Mola(1, .34f), ficha = new Mola(0, .36f);
    private final Mola r = new Mola(0x20, .6f), g = new Mola(0x1e, .6f), b = new Mola(0x30, .6f);
    private Bitmap clarao, sombraCapa; private float folga;
    private long antes; private boolean andando;
    final Paint pimg = new Paint(Paint.FILTER_BITMAP_FLAG), forma = new Paint(Paint.ANTI_ALIAS_FLAG), fio = new Paint(Paint.ANTI_ALIAS_FLAG), pfundo = new Paint(Paint.FILTER_BITMAP_FLAG);
    final TextPaint t = new TextPaint(Paint.ANTI_ALIAS_FLAG | Paint.SUBPIXEL_TEXT_FLAG);
    final RectF q = new RectF(), q2 = new RectF(); final Path traco = new Path();
    final Typeface normal = Typeface.create("sans-serif", Typeface.NORMAL), medio = Typeface.create("sans-serif-medium", Typeface.NORMAL);
    /* aviso de baixar/abrir */
    String avisoTitulo, avisoTexto; float avisoParte = -1; private final Mola avisoA = new Mola(0, .28f), avisoP = new Mola(0, .3f);

    Palco(MainActivity a, Imagens img) {
        super(a); this.a = a; this.img = img; setFocusable(true);
        fio.setStyle(Paint.Style.STROKE); fio.setStrokeCap(Paint.Cap.ROUND); fio.setStrokeJoin(Paint.Join.ROUND);
    }

    // ---------- telas ----------
    Tela tela() { return pilha.isEmpty() ? null : pilha.get(pilha.size() - 1); }
    int fundura() { return pilha.size(); }
    void abre(Tela n) { sai = tela(); n.p = this; pilha.add(n); troca.pula(0); troca.alvo = 1; ficha.alvo = n.fundoFicha ? 1 : 0; n.entrou(); a.trocou(n); anda(); }
    boolean volta() { if (pilha.size() < 2) return false; sai = pilha.remove(pilha.size() - 1); troca.pula(0); troca.alvo = 1; Tela n = tela(); ficha.alvo = n.fundoFicha ? 1 : 0; n.entrou(); a.trocou(n); anda(); return true; }
    void recomeca(Tela n) { pilha.clear(); sai = null; n.p = this; pilha.add(n); troca.pula(1); ficha.pula(0); d = velho = null; cor(0xff2a2a3c); n.entrou(); a.trocou(n); anda(); }
    void anda() { if (!andando) { andando = true; antes = 0; } postInvalidateOnAnimation(); }
    /** A tela saiu da frente: devolve a memoria das imagens. Elas voltam do disco quando a tela voltar. */
    void solta() {
        for (Tela t : pilha) {
            List<Cartao> l = new ArrayList<>(); if (t instanceof Telas.Inicio) for (Fileira f : ((Telas.Inicio) t).f) l.addAll(f.c); if (t instanceof Telas.Grade) for (Cartao c : ((Telas.Grade) t).c) if (c != null) l.add(c); if (t instanceof Telas.Ficha) l.addAll(((Telas.Ficha) t).est.c);
            for (Cartao c : l) { c.img = null; c.pediu = false; c.chega.pula(0); }
        }
        velho = null; if (d != null) { d.capa = null; d.chega.pula(0); } removeCallbacks(busca); img.esvazia();
    }
    void retoma() { anda(); removeCallbacks(busca); postDelayed(busca, 400); }
    int px(float v) { return Math.round(v * u); }

    // ---------- destaque ----------
    void destacar(Jogo j, String extra) {
        if (j == null) return;
        if (d != null && d.j != null && d.j.id.equals(j.id)) { d.j = j; d.extra = extra; d.linha = j.linha(); escreve(d); buscaDestaque(d); anda(); return; }
        Destaque n = new Destaque(); n.j = j; n.linha = j.linha(); n.extra = extra; escreve(n); trocaDestaque(n);
    }
    void destacar(Cartao c, String linha) {
        if (d != null && d.outro == c) return;
        Destaque n = new Destaque(); n.outro = c; n.linha = linha; n.cor = c.cor; trocaDestaque(n);
    }
    private void trocaDestaque(Destaque n) {
        if (d != null && trocaD.x > .5f) velho = d;
        d = n; trocaD.pula(velho == null ? 1 : 0); trocaD.alvo = 1; cor(n.cor);
        removeCallbacks(busca); postDelayed(busca, 160);                       // so busca quando o foco para um instante
        anda();
    }
    private final Runnable busca = () -> { if (d != null) buscaDestaque(d); };
    private void escreve(Destaque n) { String r = n.j == null ? "" : a.resumo(n.j); n.resumo = r.isEmpty() ? null : paragrafo(r, 15.5f, 470, 3, 0xffffffff); }
    private void buscaDestaque(final Destaque n) {
        if (n.j == null || w == 0 || n.capa != null) return;
        img.pede(n.j.capa(), px(246), px(315), 12 * u, x -> { n.capa = x; n.chega.alvo = 1; n.cor = Imagens.cor(x); if (n == d) cor(n.cor); anda(); });
    }
    void cor(int c) {
        float[] v = new float[3]; Color.colorToHSV(c, v); v[1] = Math.min(.72f, v[1]); v[2] = Math.max(.24f, Math.min(.42f, v[2] * .6f)); c = Color.HSVToColor(v);
        r.alvo = Color.red(c); g.alvo = Color.green(c); b.alvo = Color.blue(c); anda();
    }

    // ---------- medidas e pecas prontas ----------
    @Override protected void onSizeChanged(int nw, int nh, int ow, int oh) {
        w = nw; h = nh; u = h / 540f; fazClarao(); fazSombra(); a.palcoPronto();
    }
    /** Fundo opaco em cinza, com um clarao em cima: a cor entra por multiplicacao na hora de desenhar (uma pintura so). */
    private void fazClarao() {
        int cw = 480, ch = 270; Bitmap m = Bitmap.createBitmap(cw, ch, Bitmap.Config.ARGB_8888); Canvas k = new Canvas(m); k.drawColor(0xff0a0a0a); Paint p = new Paint();
        p.setShader(new RadialGradient(cw * .74f, ch * .10f, cw * .78f, new int[] {0xc8ffffff, 0x66ffffff, 0x18ffffff, 0x00ffffff}, new float[] {0, .4f, .75f, 1}, Shader.TileMode.CLAMP)); k.drawRect(0, 0, cw, ch, p);
        p.setShader(new RadialGradient(0, ch * 1.05f, cw * .5f, 0x34ffffff, 0x00ffffff, Shader.TileMode.CLAMP)); k.drawRect(0, 0, cw, ch, p);
        int[] px = new int[cw * ch]; m.getPixels(px, 0, cw, 0, 0, cw, ch); java.util.Random z = new java.util.Random(7);
        for (int i = 0; i < px.length; i++) { int v = Math.max(0, Math.min(255, (px[i] & 255) + z.nextInt(5) - 2)); px[i] = 0xff000000 | v << 16 | v << 8 | v; }
        m.setPixels(px, 0, cw, 0, 0, cw, ch); m.setHasAlpha(false); m.prepareToDraw(); clarao = m;
    }
    private void fazSombra() {
        folga = 24 * u; int sw = Math.round(124 * u + 2 * folga), sh = Math.round(166 * u + 2 * folga);
        Bitmap s = Bitmap.createBitmap(Math.max(1, sw / 2), Math.max(1, sh / 2), Bitmap.Config.ALPHA_8); Canvas k = new Canvas(s); k.scale(.5f, .5f);
        Paint p = new Paint(Paint.ANTI_ALIAS_FLAG); p.setMaskFilter(new BlurMaskFilter(folga * .55f, BlurMaskFilter.Blur.NORMAL)); k.drawRoundRect(new RectF(folga, folga, sw - folga, sh - folga), 9 * u, 9 * u, p); sombraCapa = s;
    }
    private boolean passo(float dt) {
        if (semMovimento) dt = 10;
        boolean m = troca.anda(dt, .004f) | trocaD.anda(dt, .004f) | ficha.anda(dt, .003f) | r.anda(dt, .4f) | g.anda(dt, .4f) | b.anda(dt, .4f) | avisoA.anda(dt, .004f) | avisoP.anda(dt, .002f);
        if (d != null) m |= d.chega.anda(dt, .004f);
        if (troca.x >= .996f) sai = null; if (trocaD.x >= .996f) velho = null;
        if (tela() != null) m |= tela().passo(dt); if (sai != null) m |= sai.passo(dt);
        if (avisoA.x <= .003f && avisoA.alvo == 0) avisoTitulo = null;
        return m;
    }

    // ---------- desenho ----------
    @Override protected void onDraw(Canvas k) {
        long agora = System.nanoTime();
        if (andando) { float dt = antes == 0 ? .016f : Math.min(.05f, (agora - antes) / 1e9f); antes = agora; andando = passo(dt); if (andando) postInvalidateOnAnimation(); }
        pfundo.setColorFilter(new LightingColorFilter(Color.rgb(Math.round(r.x), Math.round(g.x), Math.round(b.x)), 0x07060a)); q.set(0, 0, w, h);
        if (clarao != null) k.drawBitmap(clarao, null, q, pfundo);
        if (velho != null) desenhaArte(k, velho, 1 - trocaD.x); if (d != null) desenhaArte(k, d, trocaD.x);
        if (sai != null) sai.desenha(k, 1 - troca.x); if (tela() != null) tela().desenha(k, troca.x);
        if (avisoTitulo != null) desenhaAviso(k);
    }
    void letra(float tam, boolean forte, int cor, float alfa) {
        t.setTypeface(forte ? medio : normal); t.setTextSize(tam * u); t.setColor(cor); t.setAlpha(Math.round(255 * Math.max(0, Math.min(1, alfa)))); t.setLetterSpacing(tam >= 30 ? -.02f : 0); t.setTextAlign(Paint.Align.LEFT);
    }
    String curto(String s, float larg) { return s == null ? "" : TextUtils.ellipsize(s, t, larg, TextUtils.TruncateAt.END).toString(); }
    StaticLayout paragrafo(String s, float tam, float larg, int linhas, int cor) {
        TextPaint x = new TextPaint(Paint.ANTI_ALIAS_FLAG | Paint.SUBPIXEL_TEXT_FLAG); x.setTypeface(tam >= 30 ? medio : normal); x.setTextSize(tam * u); x.setColor(cor); x.setLetterSpacing(tam >= 30 ? -.02f : 0);
        return StaticLayout.Builder.obtain(s, 0, s.length(), x, Math.round(larg * u)).setAlignment(Layout.Alignment.ALIGN_NORMAL).setLineSpacing(0, tam >= 30 ? .98f : 1.12f).setIncludePad(false).setMaxLines(linhas).setEllipsize(TextUtils.TruncateAt.END).build();
    }
    void texto(Canvas k, StaticLayout l, float x, float y, float alfa) { k.save(); k.translate(x, y); l.getPaint().setAlpha(Math.round(255 * Math.max(0, Math.min(1, alfa)))); l.draw(k); k.restore(); }

    /** A capa do cartucho, inteira, a direita. */
    private void desenhaArte(Canvas k, Destaque n, float alfa) {
        alfa *= n.chega.x; if (n.capa == null || alfa <= .004f) return;
        float e = .66f + .34f * ficha.x, cw = 246 * u * e, ch = 315 * u * e, x = w - (MARGEM + 30) * u - cw, y = (74 + 20 * ficha.x) * u;
        sombra(k, x, y, cw, ch, alfa * .8f, 10); pimg.setAlpha(Math.round(255 * alfa)); q.set(x, y, x + cw, y + ch); k.drawBitmap(n.capa, null, q, pimg);
    }
    void sombra(Canvas k, float x, float y, float lw, float lh, float alfa, float desce) {
        float fx = folga * lw / (124 * u), fy = folga * lh / (166 * u); forma.setColor(Color.BLACK); forma.setAlpha(Math.round(190 * alfa)); q.set(x - fx, y - fy + desce * u, x + lw + fx, y + lh + fy + desce * u); k.drawBitmap(sombraCapa, null, q, forma);
    }
    /** Nome, linha e resumo do destaque; base = onde termina o nome. */
    void desenhaNome(Canvas k, float alfa, float base, int linhasResumo) { if (velho != null) nome(k, velho, alfa * (1 - trocaD.x), base, linhasResumo, 0); if (d != null) nome(k, d, alfa * trocaD.x, base, linhasResumo, (1 - trocaD.x) * 10 * u); }
    private void nome(Canvas k, Destaque n, float alfa, float base, int linhas, float dx) {
        if (alfa <= .004f) return;
        float x = MARGEM * u + dx, y = base * u;
        if (n.titulo == null) n.titulo = paragrafo(n.j != null ? n.j.nome : n.outro.titulo, 40, 560, 2, 0xffffffff); texto(k, n.titulo, x - 2 * u, y - n.titulo.getHeight(), alfa);
        if (!n.linha.isEmpty()) { letra(15.5f, true, Color.WHITE, alfa * .86f); y += 25 * u; k.drawText(curto(n.linha, 560 * u), x, y, t); }
        if (n.extra != null && !n.extra.isEmpty()) { letra(15.5f, false, 0xffd9cfff, alfa); y += 23 * u; k.drawText(curto(n.extra, 560 * u), x, y, t); }
        if (n.resumo != null && linhas > 0) texto(k, n.resumo, x, y + 9 * u, alfa * .74f);
    }

    float larguraDe(Fileira f) { return f.larg + f.vao; }
    boolean passo(Fileira f, boolean ativa, float dt) {
        float passo = larguraDe(f), tela = w / u, tudo = 2 * MARGEM + f.c.size() * passo - f.vao; boolean m;
        f.rola.alvo = Math.max(0, Math.min(MARGEM + f.foco * passo + f.larg / 2 - tela / 2, tudo - tela)); m = f.rola.anda(dt, .1f) | f.bate.anda(dt, .1f);
        for (int i = 0; i < f.c.size(); i++) { Cartao c = f.c.get(i); c.f.alvo = ativa && i == f.foco ? 1 : 0; m |= c.f.anda(dt, .003f) | c.chega.anda(dt, .004f); }
        return m;
    }
    void desenhaFileira(Canvas k, Fileira f, float y, float alfa, boolean comNome) {
        if (alfa <= .004f || y > h / u + 10 || f.c.isEmpty()) return;
        int alto = Math.min(f.foco, f.c.size() - 1);
        for (int i = 0; i < f.c.size(); i++) if (i != alto) cartaoDaFileira(k, f, i, y, alfa, comNome);
        cartaoDaFileira(k, f, alto, y, alfa, comNome);
    }
    private void cartaoDaFileira(Canvas k, Fileira f, int i, float y, float alfa, boolean comNome) {
        float x = MARGEM + i * larguraDe(f) + f.bate.x - f.rola.x;
        if (x > w / u + 200 || x + f.larg < -200) return;
        cartao(k, f.c.get(i), x, y, f.larg, f.alt, alfa, comNome);
    }
    /** Um cartao em (x, y), em u. */
    void cartao(Canvas k, final Cartao c, float x, float y, float lw, float lh, float alfa, boolean comNome) {
        float X = x * u, Y = y * u, W = lw * u, H = lh * u, f = c.f.x, e = 1 + CRESCE * f, dw = W * (e - 1) / 2, dh = H * (e - 1) / 2, raio = 8 * u;
        if (c.img == null && !c.pediu && X < w * 1.4f && Y < h * 1.3f) {
            String url = c.url; c.pediu = true;
            if (url != null) img.pede(url, Math.round(W * (1 + CRESCE)), Math.round(H * (1 + CRESCE)), raio * (1 + CRESCE), z -> { c.img = z; c.chega.alvo = 1; anda(); });
        }
        if (f > .01f) sombra(k, X - dw, Y - dh, W + 2 * dw, H + 2 * dh, f * alfa, 9);
        q.set(X - dw, Y - dh, X + W + dw, Y + H + dh);
        float tem = c.img == null ? 0 : c.chega.x;
        if (tem < 1) semImagem(k, c, alfa * (1 - tem) * (.86f + .14f * f), raio * e, lw, lh);
        if (tem > 0) { q.set(X - dw, Y - dh, X + W + dw, Y + H + dh); pimg.setAlpha(Math.round(255 * alfa * tem * (.86f + .14f * f))); k.drawBitmap(c.img, null, q, pimg); }
        if (c.tipo == Cartao.JOGO && c.j != null && c.j.favorito) { float o = 13 * u, sx = X + W + dw - o, sy = Y - dh + o; forma.setColor(0xff000000); forma.setAlpha(Math.round(180 * alfa)); k.drawCircle(sx, sy, 9 * u, forma); desenhaIcone(k, "estrela", sx, sy, 0xffffd60a, alfa); }
        if (c.tipo == Cartao.ESTADO && f < 1) { q.set(X, Y, X + W, Y + H); fio.setColor(Color.WHITE); fio.setAlpha(Math.round(46 * alfa * (1 - f))); fio.setStrokeWidth(1.2f * u); k.drawRoundRect(q, raio, raio, fio); }
        if (f > .01f) { q.set(X - dw, Y - dh, X + W + dw, Y + H + dh); fio.setColor(Color.WHITE); fio.setAlpha(Math.round(240 * f * alfa)); fio.setStrokeWidth(2.4f * u); float o = -2.8f * u; q.inset(o, o); k.drawRoundRect(q, raio * e - o, raio * e - o, fio); }
        if (comNome) {
            boolean lista = c.tipo == Cartao.LISTA; String n = lista ? c.sub : c.titulo; if (n.isEmpty()) return;       // a lista ja tem o nome escrito dentro do cartao
            letra(12.5f, f > .5f, Color.WHITE, alfa * (.62f + .38f * f)); t.setTextAlign(Paint.Align.CENTER); String s = curto(n, W * 1.06f); k.drawText(s, X + W / 2, Y + H + dh + 17 * u, t);
            if (!lista && !c.sub.isEmpty()) { letra(11.5f, false, Color.WHITE, alfa * .5f); t.setTextAlign(Paint.Align.CENTER); k.drawText(curto(c.sub, W * 1.06f), X + W / 2, Y + H + dh + 31 * u, t); }
        }
    }
    /** Cartao sem imagem: a cor do console com o nome escrito. q = lugar. */
    private void semImagem(Canvas k, Cartao c, float alfa, float raio, float lw, float lh) {
        int c1 = Color.rgb(Math.round(Color.red(c.cor) * .72f), Math.round(Color.green(c.cor) * .72f), Math.round(Color.blue(c.cor) * .72f)); RectF m = new RectF(q);
        forma.setColor(c1); forma.setAlpha(Math.round(255 * alfa)); k.drawRoundRect(m, raio, raio, forma);
        boolean deitado = lw > lh; float tam = c.tipo == Cartao.LISTA ? 21 : deitado ? 15 : 14; letra(tam, true, Color.WHITE, alfa); t.setTextAlign(Paint.Align.CENTER);
        String[] pal = c.titulo.split(" "); List<String> li = new ArrayList<>(); String at = "";
        for (String s : pal) { String n = at.isEmpty() ? s : at + " " + s; if (t.measureText(n) > m.width() * .84f && !at.isEmpty()) { li.add(at); at = s; } else at = n; } li.add(at);
        int max = deitado ? 2 : 4; float al = tam * 1.18f * u, y = m.centerY() - (Math.min(max, li.size()) - 1) * al / 2 + tam * .36f * u;
        for (int i = 0; i < li.size() && i < max; i++, y += al) k.drawText(curto(i == max - 1 && li.size() > max ? li.get(i) + "…" : li.get(i), m.width() * .88f), m.centerX(), y, t);
    }

    /** Botao arredondado; devolve a largura em pixels. f = quanto tem de foco. */
    float botao(Canvas k, String s, String icone, float x, float y, float alt, float f, float alfa) {
        letra(16, true, 0xffffffff, alfa); float ic = icone == null ? 0 : 20 * u, bw = t.measureText(s) + ic + 34 * u, e = 1 + .04f * f;
        q.set(x - bw * (e - 1) / 2, y - alt * u * (e - 1) / 2, x + bw * (1 + (e - 1) / 2), y + alt * u * (1 + (e - 1) / 2));
        forma.setColor(mistura(0xffffffff, 0xffffffff, f)); forma.setAlpha(Math.round(255 * alfa * (.15f + .85f * f))); k.drawRoundRect(q, q.height() / 2, q.height() / 2, forma);
        t.setColor(mistura(0xffffffff, 0xff14121c, f)); t.setAlpha(Math.round(255 * alfa)); if (icone != null) { desenhaIcone(k, icone, x + 23 * u, y + alt * u / 2, t.getColor(), alfa); }
        letra(16, true, mistura(0xffffffff, 0xff14121c, f), alfa); k.drawText(s, x + 17 * u + ic, y + alt * u / 2 + 5.7f * u, t); return bw;
    }
    void desenhaIcone(Canvas k, String i, float x, float y, int cor, float alfa) {
        forma.setColor(cor); forma.setAlpha(Math.round(255 * alfa)); fio.setColor(cor); fio.setAlpha(Math.round(255 * alfa)); fio.setStrokeWidth(2 * u); traco.reset();
        switch (i) {
            case "estrela": case "estrelav": float z = i.equals("estrela") && cor == 0xffffd60a ? .8f : 1.15f; for (int n = 0; n < 10; n++) { double an = -Math.PI / 2 + n * Math.PI / 5; float rr = (n % 2 == 0 ? 6.4f : 2.8f) * z * u; float ax = x + rr * (float) Math.cos(an), ay = y + rr * (float) Math.sin(an); if (n == 0) traco.moveTo(ax, ay); else traco.lineTo(ax, ay); } traco.close(); fio.setStrokeWidth(1.6f * u); k.drawPath(traco, i.equals("estrela") ? forma : fio); break;
            case "grade": for (int n = 0; n < 4; n++) { float gx = x + (n % 2 == 0 ? -5.6f : .8f) * u, gy = y + (n < 2 ? -5.6f : .8f) * u; q2.set(gx, gy, gx + 4.8f * u, gy + 4.8f * u); k.drawRoundRect(q2, 1.4f * u, 1.4f * u, forma); } break;
            case "play": traco.moveTo(x - 4 * u, y - 6 * u); traco.lineTo(x + 6 * u, y); traco.lineTo(x - 4 * u, y + 6 * u); traco.close(); k.drawPath(traco, forma); break;
            case "busca": k.drawCircle(x - 1 * u, y - 1 * u, 5 * u, fio); k.drawLine(x + 2.8f * u, y + 2.8f * u, x + 6.4f * u, y + 6.4f * u, fio); break;
            case "ajustes": for (int n = -1; n <= 1; n++) { k.drawLine(x - 6 * u, y + n * 5 * u, x + 6 * u, y + n * 5 * u, fio); k.drawCircle(x + (n == 0 ? -2.4f : 2.4f) * u, y + n * 5 * u, 2.4f * u, forma); } break;
            case "cora": case "corav": float s = .62f * u; traco.moveTo(x, y + 9 * s); traco.cubicTo(x - 14 * s, y - 1 * s, x - 9 * s, y - 11 * s, x, y - 4.4f * s); traco.cubicTo(x + 9 * s, y - 11 * s, x + 14 * s, y - 1 * s, x, y + 9 * s); traco.close(); if (i.equals("cora")) k.drawPath(traco, forma); else k.drawPath(traco, fio); break;
            default: for (int n = -1; n <= 1; n++) k.drawCircle(x + n * 5 * u, y, 1.8f * u, forma);
        }
    }
    static int mistura(int a, int b, float f) { f = Math.max(0, Math.min(1, f)); return Color.argb(255, Math.round(Color.red(a) + (Color.red(b) - Color.red(a)) * f), Math.round(Color.green(a) + (Color.green(b) - Color.green(a)) * f), Math.round(Color.blue(a) + (Color.blue(b) - Color.blue(a)) * f)); }

    // ---------- aviso de baixar ----------
    void aviso(String titulo, String texto, float parte) { avisoTitulo = titulo; avisoTexto = texto; if (parte < 0 || avisoA.alvo == 0) avisoP.pula(Math.max(0, parte)); else avisoP.alvo = parte; avisoParte = parte; avisoA.alvo = 1; anda(); }
    void semAviso() { avisoA.alvo = 0; anda(); }
    boolean avisando() { return avisoTitulo != null && avisoA.alvo == 1; }
    private void desenhaAviso(Canvas k) {
        float al = avisoA.x, W = 430 * u, H = 118 * u, x = (w - W) / 2, y = (h - H) / 2 + (1 - al) * 14 * u;
        k.drawColor(Color.argb(Math.round(150 * al), 0, 0, 0)); forma.setColor(0xff1d1a28); forma.setAlpha(Math.round(255 * al)); q.set(x, y, x + W, y + H); k.drawRoundRect(q, 16 * u, 16 * u, forma);
        letra(18, true, Color.WHITE, al); k.drawText(curto(avisoTitulo, W - 48 * u), x + 24 * u, y + 36 * u, t);
        letra(14, false, Color.WHITE, al * .7f); k.drawText(curto(avisoTexto, W - 48 * u), x + 24 * u, y + 60 * u, t);
        float bx = x + 24 * u, bw = W - 48 * u, by = y + 84 * u; forma.setColor(Color.WHITE); forma.setAlpha(Math.round(46 * al)); q.set(bx, by, bx + bw, by + 6 * u); k.drawRoundRect(q, 3 * u, 3 * u, forma);
        forma.setAlpha(Math.round(255 * al));
        if (avisoParte >= 0) q.set(bx, by, bx + Math.max(6 * u, bw * Math.min(1, avisoP.x)), by + 6 * u);
        else { float s = (System.currentTimeMillis() % 1400) / 1400f, c = bx + bw * (1.3f * s - .15f); q.set(Math.max(bx, c - bw * .15f), by, Math.min(bx + bw, c + bw * .15f), by + 6 * u); if (al > .5f) postInvalidateDelayed(33); }
        if (q.right > q.left) k.drawRoundRect(q, 3 * u, 3 * u, forma);
    }
    /** O canto de cima, igual em todas as telas: relogio e o que falta sincronizar. */
    void desenhaCanto(Canvas k, float alfa) {
        float x = w - MARGEM * u, y = 45 * u; letra(24, true, Color.WHITE, alfa); t.setTextAlign(Paint.Align.RIGHT); String s = new java.text.SimpleDateFormat("HH:mm", new java.util.Locale("pt", "BR")).format(new java.util.Date()); k.drawText(s, x, y, t); x -= t.measureText(s) + 20 * u;
        String e = a.estadoRede(); if (e.isEmpty()) return;
        letra(14.5f, false, Color.WHITE, alfa * .78f); t.setTextAlign(Paint.Align.RIGHT); k.drawText(e, x, y, t); x -= t.measureText(e) + 10 * u; forma.setColor(0xffff9f0a); forma.setAlpha(Math.round(255 * alfa)); k.drawCircle(x, y - 5 * u, 4 * u, forma);
    }
}

