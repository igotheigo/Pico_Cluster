package br.picocluster.app;

import android.content.SharedPreferences;
import android.view.InputDevice;
import android.view.KeyEvent;
import java.util.ArrayList;
import java.util.List;
import org.json.JSONArray;
import org.json.JSONObject;

/** Os botoes de cada controle, por modelo, guardados nesta TV no formato que Teclas.java entende ({acao: [{k: "n96"}]}). */
final class Botoes {
    /** O mesmo padrao da pagina (player.js, Pads.DEFAULT). */
    static final String PADRAO = "{\"up\":[{\"b\":12},{\"a\":1,\"s\":-1}],\"down\":[{\"b\":13},{\"a\":1,\"s\":1}],\"left\":[{\"b\":14},{\"a\":0,\"s\":-1}],\"right\":[{\"b\":15},{\"a\":0,\"s\":1}],"
        + "\"o\":[{\"b\":0},{\"b\":3}],\"x\":[{\"b\":1},{\"b\":2}],\"ot\":[{\"b\":6},{\"k\":\"n104\"}],\"xt\":[{\"b\":7},{\"k\":\"n105\"}],\"start\":[{\"b\":9},{\"k\":\"n108\"}],\"select\":[{\"b\":8},{\"k\":\"n109\"}],\"home\":[{\"b\":16},{\"k\":\"n110\"}]}";
    static final String[] ACOES = {"o", "x", "start", "select", "ot", "xt", "home"}, NOMES = {"Botão O", "Botão X", "Start (pausa)", "Select", "O turbo", "X turbo", "Abrir o menu"};
    static List<InputDevice> controles() { List<InputDevice> l = new ArrayList<>(); for (int i : InputDevice.getDeviceIds()) { InputDevice d = InputDevice.getDevice(i); if (d != null && !d.isVirtual() && Teclas.dePad(d)) l.add(d); } return l; }
    static JSONObject mapas(SharedPreferences p) { try { return new JSONObject(p.getString("mapas", "{}")); } catch (Exception x) { return new JSONObject(); } }
    static JSONObject config(SharedPreferences p) { try { return new JSONObject().put("padrao", new JSONObject(PADRAO)).put("mapas", mapas(p)).put("menu", "select_start"); } catch (Exception x) { return new JSONObject(); } }
    static void ensina(SharedPreferences p, InputDevice d, int tecla, String acao) {
        try {
            JSONObject t = mapas(p), m = t.optJSONObject(d.getName()); if (m == null) m = new JSONObject(); String k = "n" + tecla;
            for (String a : ACOES) if (!a.equals(acao) && m.optJSONArray(a) != null && m.optJSONArray(a).toString().contains("\"" + k + "\"")) m.put(a, new JSONArray());      // a tecla sai da funcao antiga
            m.put(acao, new JSONArray().put(new JSONObject().put("k", k))); t.put(d.getName(), m); p.edit().putString("mapas", t.toString()).commit();
        } catch (Exception x) { /* fica como estava */ }
    }
    static void esquece(SharedPreferences p, InputDevice d) { JSONObject t = mapas(p); t.remove(d.getName()); p.edit().putString("mapas", t.toString()).commit(); }
    static String tecla(SharedPreferences p, InputDevice d, String acao) {
        JSONObject m = mapas(p).optJSONObject(d.getName()); JSONArray l = m == null ? null : m.optJSONArray(acao); if (l == null) return "padrão"; if (l.length() == 0) return "—";
        try { return KeyEvent.keyCodeToString(Integer.parseInt(l.getJSONObject(0).getString("k").substring(1))).replace("KEYCODE_", "").replace("BUTTON_", "Botão ").replace('_', ' '); } catch (Exception x) { return "—"; }
    }
}
