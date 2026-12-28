package br.picocluster.app;

import java.util.ArrayList;
import java.util.List;
import org.json.JSONArray;
import org.json.JSONObject;

/** Um cartucho da biblioteca (o mesmo JSON que a pagina recebe). */
final class Jogo {
    String id, nome, autor = "", v = "", status = "", tags = ""; boolean favorito; long segundos, jogado; int melhor; JSONObject compat = new JSONObject(), cru;

    static Jogo de(JSONObject o) {
        Jogo j = new Jogo(); j.cru = o; j.id = o.optString("id"); j.nome = o.optString("title"); j.autor = o.isNull("author") ? "" : o.optString("author"); j.v = o.optString("v"); j.favorito = o.optBoolean("favorite"); j.status = o.optString("status");
        j.segundos = o.optLong("seconds"); j.jogado = Math.round(o.optDouble("last_played", 0) * 1000); j.melhor = o.isNull("top") ? 0 : o.optInt("top"); if (o.optJSONObject("compat") != null) j.compat = o.optJSONObject("compat");
        JSONArray t = o.optJSONArray("tags"); StringBuilder b = new StringBuilder(","); for (int i = 0; t != null && i < t.length(); i++) b.append(t.optString(i)).append(','); j.tags = b.toString(); return j;
    }
    static List<Jogo> lista(JSONArray a) { List<Jogo> l = new ArrayList<>(); for (int i = 0; a != null && i < a.length(); i++) l.add(de(a.optJSONObject(i))); return l; }
    String capa() { return "/api/games/" + id + "/cover?v=" + Api.e(v); }

    static final String[][] SITUACOES = {{"jogando", "Jogando"}, {"concluido", "Concluído"}, {"quero_jogar", "Quero jogar"}};
    static String situacao(String s) { for (String[] x : SITUACOES) if (x[0].equals(s)) return x[1]; return ""; }
    static String tempo(long s) { if (s < 60) return s + " s"; long m = s / 60; return m < 60 ? m + " min" : m / 60 + " h " + String.format("%02d", m % 60) + " min"; }
    /** "por Matt Thorson  ·  Jogando  ·  2 h 10 min" */
    String linha() {
        StringBuilder b = new StringBuilder(autor.isEmpty() ? "" : "por " + autor);
        String s = situacao(status); if (!s.isEmpty()) junta(b, s); if (segundos > 0) junta(b, tempo(segundos)); if (melhor > 0) junta(b, melhor + "º nos Melhores"); return b.toString();
    }
    private static void junta(StringBuilder b, String s) { if (b.length() > 0) b.append("  ·  "); b.append(s); }
    /** O que mais ajuda a escolher: como roda no emulador escolhido e do que o jogo precisa. nucleo = "fake08" ou "p8-0.2.6b". */
    String resumo(String nucleo) {
        StringBuilder b = new StringBuilder(); JSONObject c = compat.optJSONObject(nucleo); String n = c == null ? "" : c.optString("level");
        if (n.equals("perfeito")) b.append("Roda perfeito neste emulador."); else if (n.equals("falhas")) b.append("Roda com falhas neste emulador."); else if (n.equals("nao_funciona")) b.append("Não funciona neste emulador.");
        if (c != null && !c.optString("note").isEmpty()) b.append(" ").append(c.optString("note"));
        StringBuilder t = new StringBuilder(); if (tags.contains(",2p,")) junta(t, "2 jogadores"); if (tags.contains(",save,")) junta(t, "Salva o progresso sozinho"); if (tags.contains(",mouse,")) junta(t, "Usa mouse"); if (tags.contains(",multi,")) junta(t, "Vários cartuchos");
        if (t.length() > 0) { if (b.length() > 0) b.append("\n"); b.append(t); } return b.toString();
    }
}
