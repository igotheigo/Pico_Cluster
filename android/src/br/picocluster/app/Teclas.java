package br.picocluster.app;

import android.view.InputDevice;
import android.view.KeyEvent;
import android.view.MotionEvent;
import java.util.ArrayList;
import java.util.Collections;
import java.util.HashMap;
import java.util.HashSet;
import java.util.Iterator;
import java.util.List;
import java.util.Map;
import java.util.Set;
import org.json.JSONArray;
import org.json.JSONObject;

/** Controle remoto, controles de jogo e teclado -> botoes do PICO-8, no jogo nativo. Usa os mesmos mapas do "Configurar botoes"
    da pagina (Ajustes > Controles fisicos): la cada botao e {b: numero} ou {a: eixo, s: lado} do navegador, ou {k: 'n108'} do Android. */
final class Teclas {
    static final int ESQ = 1, DIR = 2, CIMA = 4, BAIXO = 8, O = 16, X = 32, START = 64;
    static final int NADA = 0, USOU = 1, MENU = 2;
    /* botao do navegador (padrao W3C) -> tecla do Android, como o Chromium faz */
    private static final int[] BOTAO = {96, 97, 99, 100, 102, 103, 104, 105, 109, 108, 106, 107, 19, 20, 21, 22, 110};
    private static final int[] EIXO = {MotionEvent.AXIS_X, MotionEvent.AXIS_Y, MotionEvent.AXIS_Z, MotionEvent.AXIS_RZ};
    private static final String[] ACOES = {"left", "right", "up", "down", "o", "x", "start", "ot", "xt", "select", "home"};
    private static final int[] BITS = {ESQ, DIR, CIMA, BAIXO, O, X, START};

    private static final class Pad { boolean jogo; int fixo = -1, turbo; JSONObject mapa; final Set<Integer> teclas = new HashSet<>(); final float[] eixos = new float[4]; float hx, hy, lt, rt; int preso; }
    private final Map<Integer, Pad> pads = new HashMap<>();
    private JSONObject padrao = new JSONObject(), mapas = new JSONObject();
    private String atalho = "select_start"; private boolean troca; private long selectDesde;

    void configura(JSONObject j) {
        JSONObject p = j.optJSONObject("padrao"), m = j.optJSONObject("mapas");
        if (p != null) padrao = p; if (m != null) mapas = m;
        atalho = j.optString("menu", "select_start"); troca = j.optBoolean("troca"); pads.clear();
    }
    void solta() { pads.clear(); selectDesde = 0; for (int i = 0; i < 4; i++) Motor.botoes(i, 0, 0); }

    static boolean dePad(InputDevice d) {
        return d != null && !d.isVirtual() && ((d.getSources() & InputDevice.SOURCE_GAMEPAD) == InputDevice.SOURCE_GAMEPAD || (d.getSources() & InputDevice.SOURCE_JOYSTICK) == InputDevice.SOURCE_JOYSTICK);
    }
    private static List<Integer> conectados() { List<Integer> l = new ArrayList<>(); for (int i : InputDevice.getDeviceIds()) if (dePad(InputDevice.getDevice(i))) l.add(i); Collections.sort(l); return l; }
    /** jogador do controle: 1o conectado = 0, 2o = 1...; remoto e teclado = 0 */
    private int porta(int id, Pad p) {
        if (!p.jogo) return 0;
        List<Integer> l = conectados(); int i = Math.max(0, l.indexOf(id));
        if (troca && l.size() >= 2 && i < 2) i = 1 - i;
        return Math.min(i, 3);
    }
    private Pad pad(int id, InputDevice d) {
        Pad p = pads.get(id);
        if (p == null) {
            p = new Pad(); p.jogo = dePad(d); String nome = d == null ? "" : d.getName();
            for (Iterator<String> it = mapas.keys(); it.hasNext(); ) { String k = it.next(); if (!nome.isEmpty() && k.contains(nome)) p.mapa = mapas.optJSONObject(k); }
            pads.put(id, p);
        }
        return p;
    }
    private boolean liga(Pad p, JSONObject in) {
        if (in == null) return false;
        if (in.has("k")) { try { return p.teclas.contains(Integer.parseInt(in.optString("k").substring(1))); } catch (Exception e) { return false; } }
        if (in.has("b")) {
            int b = in.optInt("b", -1); if (b < 0 || b >= BOTAO.length) return false;
            if (p.teclas.contains(BOTAO[b])) return true;
            switch (b) { case 6: return p.lt > .5f; case 7: return p.rt > .5f; case 12: return p.hy < -.5f; case 13: return p.hy > .5f; case 14: return p.hx < -.5f; case 15: return p.hx > .5f; default: return false; }
        }
        int a = in.optInt("a", -1); return a >= 0 && a < 4 && p.eixos[a] * in.optInt("s", 1) > .55f;
    }
    private boolean acao(Pad p, String nome) {
        JSONArray l = p.mapa == null ? null : p.mapa.optJSONArray(nome); if (l == null) l = padrao.optJSONArray(nome);
        if (l != null) for (int i = 0; i < l.length(); i++) if (liga(p, l.optJSONObject(i))) return true;
        return false;
    }
    private static final int[][] TECLADO = {{KeyEvent.KEYCODE_DPAD_LEFT, ESQ}, {KeyEvent.KEYCODE_DPAD_RIGHT, DIR}, {KeyEvent.KEYCODE_DPAD_UP, CIMA}, {KeyEvent.KEYCODE_DPAD_DOWN, BAIXO},
        {KeyEvent.KEYCODE_DPAD_CENTER, X}, {KeyEvent.KEYCODE_X, X}, {KeyEvent.KEYCODE_V, X}, {KeyEvent.KEYCODE_M, X}, {KeyEvent.KEYCODE_Z, O}, {KeyEvent.KEYCODE_C, O}, {KeyEvent.KEYCODE_N, O},
        {KeyEvent.KEYCODE_ENTER, START}, {KeyEvent.KEYCODE_P, START}, {KeyEvent.KEYCODE_MEDIA_PLAY_PAUSE, START}};

    /** Recalcula o controle p e manda ao motor. Devolve MENU se o atalho do menu Home foi apertado. */
    private int manda(int id, Pad p) {
        int f = 0, t = 0; boolean menu = false;
        if (p.jogo) {
            int liga = 0; for (int i = 0; i < ACOES.length; i++) if (acao(p, ACOES[i])) liga |= 1 << i;
            /* gatilho que descansa apertado (alguns controles) so vale depois de solto uma vez; tecla ja apertada nao manda novo "desceu" */
            if (p.fixo < 0) p.preso = p.teclas.isEmpty() ? liga & (3 << 7) : 0;      // so os gatilhos (turbo): direcional e alavanca o jogador acabou de mexer
            p.preso &= liga; liga &= ~p.preso;
            for (int i = 0; i < 7; i++) if ((liga >> i & 1) != 0) f |= BITS[i];
            if ((liga >> 7 & 1) != 0) t |= O; if ((liga >> 8 & 1) != 0) t |= X;
            boolean sel = (liga >> 9 & 1) != 0, casa = (liga >> 10 & 1) != 0;
            if (atalho.equals("select_start")) { if (sel && (f & START) != 0) menu = true; }
            else if (atalho.equals("home")) menu = casa;
            else { if (sel) { if (selectDesde == 0) selectDesde = android.os.SystemClock.uptimeMillis(); } else selectDesde = 0; }
        } else for (int[] k : TECLADO) if (p.teclas.contains(k[0])) f |= k[1];
        p.fixo = f; p.turbo = t;
        if (menu) return MENU;
        int alvo = porta(id, p), sf = 0, st = 0;
        for (Map.Entry<Integer, Pad> e : pads.entrySet()) if (e.getValue().fixo > 0 || e.getValue().turbo > 0) if (porta(e.getKey(), e.getValue()) == alvo) { sf |= e.getValue().fixo; st |= e.getValue().turbo; }
        Motor.botoes(alvo, sf, st); return USOU;
    }
    /** atalho "segurar Select": quem chama olha de tempo em tempo */
    boolean segurou() { if (selectDesde != 0 && android.os.SystemClock.uptimeMillis() - selectDesde > 800) { selectDesde = 0; return true; } return false; }

    int tecla(KeyEvent e) {
        int c = e.getKeyCode(), id = e.getDeviceId(); boolean desce = e.getAction() == KeyEvent.ACTION_DOWN;
        if (c == KeyEvent.KEYCODE_VOLUME_UP || c == KeyEvent.KEYCODE_VOLUME_DOWN || c == KeyEvent.KEYCODE_VOLUME_MUTE || c == KeyEvent.KEYCODE_POWER || c == KeyEvent.KEYCODE_HOME) return NADA;
        Pad p = pad(id, e.getDevice());
        if (c == KeyEvent.KEYCODE_BACK || c == KeyEvent.KEYCODE_ESCAPE || c == KeyEvent.KEYCODE_MENU) {
            boolean usado = p.mapa != null && p.mapa.toString().contains("\"n" + c + "\"");      // no "Configurar botoes" ele virou botao do jogo
            if (!usado) return desce && e.getRepeatCount() == 0 ? MENU : USOU;
        }
        if (desce && e.getRepeatCount() > 0) return USOU;
        if (desce) { if (p.fixo < 0) { p.fixo = 0; } p.teclas.add(c); } else p.teclas.remove(c);
        return manda(id, p);
    }
    int eixos(MotionEvent e) {
        if ((e.getSource() & InputDevice.SOURCE_JOYSTICK) != InputDevice.SOURCE_JOYSTICK || e.getAction() != MotionEvent.ACTION_MOVE) return NADA;
        Pad p = pad(e.getDeviceId(), e.getDevice());
        for (int i = 0; i < 4; i++) p.eixos[i] = e.getAxisValue(EIXO[i]);
        p.hx = e.getAxisValue(MotionEvent.AXIS_HAT_X); p.hy = e.getAxisValue(MotionEvent.AXIS_HAT_Y);
        p.lt = Math.max(e.getAxisValue(MotionEvent.AXIS_LTRIGGER), e.getAxisValue(MotionEvent.AXIS_BRAKE));
        p.rt = Math.max(e.getAxisValue(MotionEvent.AXIS_RTRIGGER), e.getAxisValue(MotionEvent.AXIS_GAS));
        return manda(e.getDeviceId(), p);
    }
}
