package br.picocluster.app;

import android.graphics.Canvas;
import android.graphics.Color;
import android.graphics.Paint;
import android.view.KeyEvent;
import br.picocluster.app.Palco.Cartao;
import br.picocluster.app.Palco.Fileira;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;

/** As telas da biblioteca: inicio, grade (todos, filtro, colecao, busca) e a ficha do jogo. */
final class Telas {
    private Telas() { }
    static boolean ok(int c) { return c == KeyEvent.KEYCODE_DPAD_CENTER || c == KeyEvent.KEYCODE_ENTER || c == KeyEvent.KEYCODE_NUMPAD_ENTER || c == KeyEvent.KEYCODE_BUTTON_A; }

    // ---------- inicio ----------
    static final class Inicio extends Palco.Tela {
        static final float LINHA = 218, TOPO = 322;
        List<Fileira> f = new ArrayList<>(); int lin; int topo;          // lin -1 = botoes de cima
        private final Mola rola = new Mola(0, .38f), b0 = new Mola(0, .24f), b1 = new Mola(0, .24f), b2 = new Mola(0, .24f);
        String vazio = "Buscando seus jogos…";

        void trocar(List<Fileira> n) {
            Fileira at = lin >= 0 && lin < f.size() ? f.get(lin) : null; int idx = lin;
            for (Fileira x : n) for (Fileira v : f) if (x.titulo.equals(v.titulo)) {
                Cartao c = v.atual(); x.rola.pula(v.rola.x); x.foco = Math.min(v.foco, x.c.size() - 1);
                for (int i = 0; i < x.c.size(); i++) { Cartao z = x.c.get(i); if (c != null && (z.j != null && c.j != null ? z.j.id.equals(c.j.id) : z.alvo != null && z.alvo.equals(c.alvo))) x.foco = i; for (Cartao o : v.c) if (o.img != null && o.url != null && o.url.equals(z.url)) { z.img = o.img; z.pediu = true; z.chega.pula(1); } }
                if (v.titulo.equals("Continuar jogando")) x.foco = 0;
            }
            f = n; if (at != null) for (int i = 0; i < n.size(); i++) if (n.get(i).titulo.equals(at.titulo)) idx = i;
            lin = Math.min(Math.max(lin < 0 && at == null && !n.isEmpty() && topo == 0 && !mexeu ? 0 : idx, -1), n.size() - 1); rola.alvo = Math.max(0, lin); if (at == null) rola.pula(rola.alvo);
            mostrar(); p.anda();
        }
        private boolean mexeu;
        private void mostrar() {
            if (lin < 0 || lin >= f.size()) return; Cartao c = f.get(lin).atual(); if (c == null || p.tela() != this) return;
            if (c.j != null) p.destacar(c.j, c.sub); else p.destacar(c, c.sub);
        }
        @Override void entrou() { mostrar(); }
        @Override boolean passo(float dt) {
            boolean m = rola.anda(dt, .002f) | b0.anda(dt, .004f) | b1.anda(dt, .004f) | b2.anda(dt, .004f); b2.alvo = lin < 0 && topo == 2 ? 1 : 0; b0.alvo = lin < 0 && topo == 0 ? 1 : 0; b1.alvo = lin < 0 && topo == 1 ? 1 : 0;
            for (int i = 0; i < f.size(); i++) m |= p.passo(f.get(i), i == lin, dt); return m | Math.abs(b0.x - b0.alvo) + Math.abs(b1.x - b1.alvo) + Math.abs(b2.x - b2.alvo) > .01f;
        }
        @Override void desenha(Canvas k, float al) {
            float u = p.u;
            p.letra(24, true, Color.WHITE, al); k.drawText("PicoCluster", Palco.MARGEM * u, 45 * u, p.t); float x = Palco.MARGEM * u + p.t.measureText("PicoCluster") + 26 * u;
            x += p.botao(k, "Buscar", "busca", x, 21 * u, 33, b0.x, al) + 12 * u; x += p.botao(k, "Todos os jogos", "grade", x, 21 * u, 33, b1.x, al) + 12 * u; p.botao(k, "Ajustes", "ajustes", x, 21 * u, 33, b2.x, al); p.desenhaCanto(k, al);
            if (f.isEmpty()) { p.letra(19, false, Color.WHITE, al * .8f); p.t.setTextAlign(Paint.Align.CENTER); k.drawText(vazio, p.w / 2f, p.h / 2f, p.t); return; }
            p.desenhaNome(k, al, 186, 1);
            for (int i = 0; i < f.size(); i++) {
                float o = i - rola.x, y = TOPO + o * LINHA; if (y > 560 || o < -1.2f) continue;
                float a = al * (o < 0 ? Math.max(0, 1 + o * 2.4f) : 1); Fileira r = f.get(i);
                p.letra(16.5f, true, Color.WHITE, a * (i == lin ? .95f : .55f)); k.drawText(r.titulo, Palco.MARGEM * u, (y - 16) * u, p.t);
                p.desenhaFileira(k, r, y + (166 - r.alt) / 2 * (r.alt < 166 ? .35f : 0), a * (o > .5f ? .8f : 1), r.alt < 166);
            }
        }
        @Override boolean tecla(int c) {
            mexeu = true;
            if (lin < 0) {
                if (c == KeyEvent.KEYCODE_DPAD_LEFT) topo = Math.max(0, topo - 1); else if (c == KeyEvent.KEYCODE_DPAD_RIGHT) topo = Math.min(2, topo + 1); else if (c == KeyEvent.KEYCODE_DPAD_DOWN) { if (!f.isEmpty()) lin = 0; }
                else if (ok(c)) { if (topo == 0) p.a.buscar(); else if (topo == 1) p.a.todos(); else p.a.ajustes(); } else return c == KeyEvent.KEYCODE_DPAD_UP;
            } else {
                Fileira r = f.get(lin);
                if (c == KeyEvent.KEYCODE_DPAD_LEFT) r.anda(-1); else if (c == KeyEvent.KEYCODE_DPAD_RIGHT) r.anda(1);
                else if (c == KeyEvent.KEYCODE_DPAD_UP) { lin--; if (lin < 0) topo = 0; } else if (c == KeyEvent.KEYCODE_DPAD_DOWN) { if (lin < f.size() - 1) lin++; }
                else if (ok(c)) { if (r.atual() != null) p.a.escolheu(r.atual()); } else return false;
            }
            rola.alvo = Math.max(0, lin); mostrar(); p.anda(); return true;
        }
        /** Volta para o comeco; false = ja estava la. */
        boolean aoTopo() { if (f.isEmpty() || (lin == 0 && f.get(0).foco == 0)) return false; lin = 0; f.get(0).foco = 0; rola.alvo = 0; mostrar(); p.anda(); return true; }
    }

    // ---------- grade ----------
    interface Pagina { void pede(int de, int quantos); }
    static final class Grade extends Palco.Tela {
        static final int COL = 6, PAGINA = 60; static final float CW = 125, CH = 160, PX = 139, PY = 208, TOPO = 92;
        String titulo, sub = ""; Cartao[] c = new Cartao[0]; boolean sabe; int foco; boolean nasLetras; int letra; Pagina fonte; boolean[] pediu = new boolean[0]; String vazio = "Nada por aqui."; boolean busca; int cor = 0xff3a3450;
        List<String> letras = new ArrayList<>(); List<Integer> pos = new ArrayList<>(); private final Mola rola = new Mola(0, .34f), ml = new Mola(0, .2f);
        Grade(String t) { titulo = t; }
        void total(int n, Map<String, Integer> indice) {
            c = new Cartao[n]; pediu = new boolean[n / PAGINA + 1]; foco = Math.min(foco, Math.max(0, n - 1)); sabe = true; letras.clear(); pos.clear();
            if (indice != null && n > 30) for (Map.Entry<String, Integer> e : new TreeMap<>(indice).entrySet()) { letras.add(e.getKey().toUpperCase()); pos.add(e.getValue()); }
            for (int i = 1; i < pos.size(); i++) for (int j = i; j > 0 && pos.get(j) < pos.get(j - 1); j--) { java.util.Collections.swap(pos, j, j - 1); java.util.Collections.swap(letras, j, j - 1); }
        }
        void chegou(int de, List<Cartao> l) { for (int i = 0; i < l.size() && de + i < c.length; i++) c[de + i] = l.get(i); mostrar(); p.anda(); }
        void falhou(int de) { if (de / PAGINA < pediu.length) pediu[de / PAGINA] = false; }
        private void mostrar() { Cartao x = atual(); if (x != null && p.tela() == this) { p.removeCallbacks(corJa); p.postDelayed(corJa, 200); } }
        private final Runnable corJa = () -> { Cartao x = atual(); if (x != null && x.img != null) p.cor(Imagens.cor(x.img)); };
        Cartao atual() { return foco < c.length ? c[foco] : null; }
        @Override void entrou() { p.d = null; p.velho = null; p.cor(cor); mostrar(); }
        private void precisa() {
            if (fonte == null) return; int de = Math.max(0, (int) (rola.alvo) - 1) * COL, ate = Math.min(c.length, de + COL * 6);
            for (int i = de / PAGINA; i <= Math.max(0, ate - 1) / PAGINA && i < pediu.length && c.length > 0; i++) if (!pediu[i]) { pediu[i] = true; fonte.pede(i * PAGINA, PAGINA); }
        }
        @Override boolean passo(float dt) {
            int lin = foco / COL, max = Math.max(0, (c.length - 1) / COL - 1); rola.alvo = Math.min(Math.max(0, lin), max); if (lin > 0 && lin == (c.length - 1) / COL && max > 0) rola.alvo = max + (c.length > COL ? 0 : 0);
            ml.alvo = nasLetras ? 1 : 0; boolean m = rola.anda(dt, .002f) | ml.anda(dt, .004f); int de = Math.max(0, (int) rola.x - 2) * COL, ate = Math.min(c.length, de + COL * 7);
            for (int i = de; i < ate; i++) if (c[i] != null) { c[i].f.alvo = i == foco && !nasLetras && (!busca || p.hasFocus()) ? 1 : 0; m |= c[i].f.anda(dt, .003f) | c[i].chega.anda(dt, .004f); }
            precisa(); return m;
        }
        @Override void desenha(Canvas k, float al) {
            float u = p.u, topo = busca ? 128 : TOPO; int de = Math.max(0, (int) rola.x - 1) * COL, ate = Math.min(c.length, de + COL * 5);
            k.save(); k.clipRect(0, (topo - 22) * u, p.w, p.h);
            for (int v = 0; v < 2; v++) for (int i = de; i < ate; i++) {
                if ((i == foco) != (v == 1)) continue; float x = Palco.MARGEM + (i % COL) * PX, y = topo + (i / COL - rola.x) * PY; if (y > 545 || y + CH < topo - 60) continue;
                float a = al * Math.max(0, Math.min(1, (y + CH - topo + 10) / 60));
                if (c[i] == null) { p.forma.setColor(0xffffffff); p.forma.setAlpha(Math.round(18 * a)); p.q.set(x * u, y * u, (x + CW) * u, (y + CH) * u); k.drawRoundRect(p.q, 8 * u, 8 * u, p.forma); } else p.cartao(k, c[i], x, y, CW, CH, a, true);
            }
            k.restore();
            p.letra(30, true, Color.WHITE, al); if (!busca) { String s = p.curto(titulo, 560 * u); k.drawText(s, Palco.MARGEM * u, 50 * u, p.t); float x = Palco.MARGEM * u + p.t.measureText(s) + 16 * u; p.letra(15.5f, false, Color.WHITE, al * .66f); k.drawText(sub, x, 50 * u, p.t); }
            p.desenhaCanto(k, al);
            if (sabe && c.length == 0 || !sabe) { p.letra(17, false, Color.WHITE, al * .7f); p.t.setTextAlign(Paint.Align.CENTER); k.drawText(sabe ? vazio : busca ? "Digite o nome do jogo." : "Carregando…", p.w / 2f, (busca ? 200 : 300) * u, p.t); }
            if (letras.size() > 3) {
                float alt = Math.min(20, 420f / letras.size()), x = p.w - 34 * u, y0 = 96 + (420 - alt * letras.size()) / 2; int at = nasLetras ? letra : letraDe(foco);
                for (int i = 0; i < letras.size(); i++) { float y = (y0 + (i + .5f) * alt) * u; boolean e = i == at; if (e) { p.forma.setColor(Color.WHITE); p.forma.setAlpha(Math.round(255 * al * (.16f + .84f * ml.x))); k.drawCircle(x, y, 10.5f * u, p.forma); }
                    p.letra(Math.min(13, alt * .72f), e, e ? Palco.mistura(0xffffffff, 0xff14121c, ml.x) : 0xffffffff, al * (e ? 1 : .5f)); p.t.setTextAlign(Paint.Align.CENTER); k.drawText(letras.get(i), x, y + 4.4f * u, p.t); }
            }
        }
        private int letraDe(int i) { int r = 0; for (int n = 0; n < pos.size(); n++) if (pos.get(n) <= i) r = n; return r; }
        @Override boolean tecla(int k) {
            if (nasLetras) {
                if (k == KeyEvent.KEYCODE_DPAD_UP) letra = Math.max(0, letra - 1); else if (k == KeyEvent.KEYCODE_DPAD_DOWN) letra = Math.min(letras.size() - 1, letra + 1); else if (k == KeyEvent.KEYCODE_DPAD_LEFT || ok(k)) { nasLetras = false; p.anda(); return true; } else return k == KeyEvent.KEYCODE_DPAD_RIGHT;
                foco = pos.get(letra); mostrar(); p.anda(); return true;
            }
            int n = c.length;
            if (k == KeyEvent.KEYCODE_DPAD_LEFT) { if (foco % COL > 0) foco--; }
            else if (k == KeyEvent.KEYCODE_DPAD_RIGHT) { if (foco % COL < COL - 1 && foco < n - 1) foco++; else if (letras.size() > 3) { nasLetras = true; letra = letraDe(foco); } }
            else if (k == KeyEvent.KEYCODE_DPAD_UP) { if (foco >= COL) foco -= COL; else if (busca) { p.a.digitar(); return true; } }
            else if (k == KeyEvent.KEYCODE_DPAD_DOWN) { if (foco + COL < n) foco += COL; else if (foco / COL < (n - 1) / COL) foco = n - 1; }
            else if (k == KeyEvent.KEYCODE_BUTTON_L1 || k == KeyEvent.KEYCODE_PAGE_UP) foco = Math.max(0, foco - 2 * COL); else if (k == KeyEvent.KEYCODE_BUTTON_R1 || k == KeyEvent.KEYCODE_PAGE_DOWN) foco = Math.max(0, Math.min(n - 1, foco + 2 * COL));
            else if (ok(k)) { if (atual() != null) p.a.escolheu(atual()); } else return false;
            mostrar(); p.anda(); return true;
        }
    }

    // ---------- ficha do jogo ----------
    static final class Ficha extends Palco.Tela {
        final Jogo j; int lin, bot; Fileira est = new Fileira("Savestates", 104, 104); String como = "Vendo onde você parou…"; boolean temAlgo, pronto;
        private final Mola[] m = {new Mola(0, .22f), new Mola(0, .22f), new Mola(0, .22f), new Mola(0, .22f)};
        Ficha(Jogo j) { this.j = j; fundoFicha = true; }
        String[] nomes() { return temAlgo ? new String[] {"Continuar", "Do começo", j.favorito ? "Favorito" : "Favoritar", "Mais"} : new String[] {"Jogar", null, j.favorito ? "Favorito" : "Favoritar", "Mais"}; }
        @Override void entrou() { p.destacar(j, como); p.a.lerFicha(this); }
        void disse(String s) { como = s; if (p.d != null && p.d.j == j || p.d != null && p.d.j != null && p.d.j.id.equals(j.id)) p.d.extra = s; p.anda(); }
        @Override boolean passo(float dt) { boolean x = p.passo(est, lin == 1, dt); for (int i = 0; i < 4; i++) { m[i].alvo = lin == 0 && bot == i ? 1 : 0; x |= m[i].anda(dt, .004f); } return x; }
        @Override void desenha(Canvas k, float al) {
            float u = p.u, x = Palco.MARGEM * u, y = 296 * u; p.desenhaCanto(k, al); p.desenhaNome(k, al, 160, 3); String[] n = nomes(), ic = {"play", null, j.favorito ? "estrela" : "estrelav", "mais"};
            for (int i = 0; i < 4; i++) if (n[i] != null) x += p.botao(k, n[i], ic[i], x, y, 40, m[i].x, al) + 12 * u;
            if (!est.c.isEmpty()) { p.letra(16, true, Color.WHITE, al * .85f); k.drawText(est.titulo, Palco.MARGEM * u, 372 * u, p.t); p.desenhaFileira(k, est, 384, al, true); }
            else if (pronto && p.a.temEstados(j)) { p.letra(14.5f, false, Color.WHITE, al * .55f); k.drawText("Ao sair do jogo, o ponto onde você parou fica guardado aqui e na sua conta.", Palco.MARGEM * u, 376 * u, p.t); }
        }
        @Override boolean tecla(int c) {
            if (lin == 1) {
                if (c == KeyEvent.KEYCODE_DPAD_LEFT) est.anda(-1); else if (c == KeyEvent.KEYCODE_DPAD_RIGHT) est.anda(1); else if (c == KeyEvent.KEYCODE_DPAD_UP) lin = 0; else if (ok(c)) p.a.doEstado(this, (Progresso.Ponto) est.atual().alvo); else return c == KeyEvent.KEYCODE_DPAD_DOWN;
                p.anda(); return true;
            }
            String[] n = nomes();
            if (c == KeyEvent.KEYCODE_DPAD_LEFT) { int i = bot - 1; while (i > 0 && n[i] == null) i--; if (i >= 0) bot = i; } else if (c == KeyEvent.KEYCODE_DPAD_RIGHT) { int i = bot + 1; while (i < 4 && n[i] == null) i++; if (i < 4) bot = i; }
            else if (c == KeyEvent.KEYCODE_DPAD_DOWN) { if (!est.c.isEmpty()) lin = 1; } else if (ok(c)) { if (bot == 0) p.a.continuar(this); else if (bot == 1) p.a.doComeco(this); else if (bot == 2) p.a.favoritar(this); else p.a.mais(this); } else return c == KeyEvent.KEYCODE_DPAD_UP;
            p.anda(); return true;
        }
    }
}

