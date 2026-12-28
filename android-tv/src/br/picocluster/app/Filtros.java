package br.picocluster.app;

import android.content.Context;
import java.util.ArrayList;
import java.util.List;
import org.json.JSONArray;
import org.json.JSONObject;

/** Os filtros de imagem do site, com os mesmos shaders (assets/filtros.json, tirado de filters.js por ferramentas/filtros.js). */
final class Filtros {
    static final String[][] TODOS = {{"none", "Nenhum"}, {"crt", "CRT"}, {"lines", "Só linhas"}, {"ntsc", "TV antiga"}, {"smooth", "Suave"}, {"xbr", "Suave HD"}, {"lcd", "LCD"}, {"gb", "Game Boy"}, {"bloom", "Brilho"}};
    static String nome(String k) { for (String[] x : TODOS) if (x[0].equals(k)) return x[1]; return TODOS[0][1]; }
    static void usa(Context c, String k, int altura) {
        List<String> l = new ArrayList<>();
        if (!k.equals("none")) try {
            JSONArray a = new JSONObject(new String(Rede.tudo(c.getAssets().open("filtros.json"), 1 << 20), "UTF-8")).getJSONObject(altura > 1600 ? "2160" : altura > 900 ? "1080" : "720").getJSONArray(k);
            for (int i = 0; i < a.length(); i++) { JSONArray p = a.getJSONArray(i); for (int n = 0; n < p.length(); n++) l.add(p.getString(n)); l.add(null); }
        } catch (Exception x) { l.clear(); }
        Motor.filtro(l.toArray(new String[0]));
    }
}
