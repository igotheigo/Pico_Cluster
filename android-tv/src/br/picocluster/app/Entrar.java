package br.picocluster.app;

import android.annotation.SuppressLint;
import android.content.Context;
import android.graphics.Color;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.graphics.drawable.StateListDrawable;
import android.text.InputType;
import android.view.Gravity;
import android.view.inputmethod.EditorInfo;
import android.view.inputmethod.InputMethodManager;
import android.widget.EditText;
import android.widget.FrameLayout;
import android.widget.LinearLayout;
import android.widget.TextView;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.nio.charset.StandardCharsets;
import org.json.JSONObject;

/** Entrar com o usuario e a senha do PicoCluster. A senha so e usada para entrar e nao fica guardada. */
@SuppressLint("ViewConstructor")
final class Entrar extends FrameLayout {
    private final MainActivity a; private final Runnable pronto; private final float u; private final TextView erro, botao; private final EditText usuario, senha, endereco; private volatile boolean ocupado;

    Entrar(MainActivity a, float u, Runnable pronto) {
        super(a); this.a = a; this.u = u; this.pronto = pronto; setBackgroundColor(Palco.FUNDO); setClickable(true);
        LinearLayout l = new LinearLayout(a); l.setOrientation(LinearLayout.VERTICAL); addView(l, new LayoutParams(px(400), -2, Gravity.TOP | Gravity.CENTER_HORIZONTAL)); l.setPadding(0, px(40), 0, 0);      // em cima: o teclado da TV ocupa a parte de baixo
        l.addView(texto("Entrar no PicoCluster", 28, true, 1)); l.addView(texto("O mesmo usuário e senha do site.", 15, false, .7f), em(4));
        usuario = campo("Usuário", InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS | InputType.TYPE_TEXT_VARIATION_VISIBLE_PASSWORD, EditorInfo.IME_ACTION_NEXT); l.addView(usuario, faixa(16));
        senha = campo("Senha", InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_PASSWORD, EditorInfo.IME_ACTION_GO); senha.setTypeface(Typeface.create("sans-serif", Typeface.NORMAL)); l.addView(senha, faixa(10));
        senha.setOnEditorActionListener((v, i, e) -> { if (i == EditorInfo.IME_ACTION_GO || i == EditorInfo.IME_NULL) { if (e == null || e.getAction() == android.view.KeyEvent.ACTION_UP) vai(); return true; } return false; });
        l.addView(texto("Servidor", 13.5f, false, .6f), em(12)); endereco = campo("http://…", InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_URI, EditorInfo.IME_ACTION_DONE); endereco.setText(a.conta.url()); l.addView(endereco, faixa(4));
        botao = acao("Entrar"); botao.setMinWidth(px(130)); l.addView(botao, em(16)); erro = texto("", 15, false, 1); erro.setTextColor(0xffffb4a8); l.addView(erro, em(10)); usuario.requestFocus();
    }
    private int px(float v) { return Math.round(v * u); }
    private LinearLayout.LayoutParams em(int topo) { LinearLayout.LayoutParams l = new LinearLayout.LayoutParams(-2, -2); l.topMargin = px(topo); return l; }
    private LinearLayout.LayoutParams faixa(int topo) { LinearLayout.LayoutParams l = new LinearLayout.LayoutParams(-1, px(44)); l.topMargin = px(topo); return l; }
    private GradientDrawable fundo(int cor, float raio) { GradientDrawable g = new GradientDrawable(); g.setColor(cor); g.setCornerRadius(raio * u); return g; }
    private TextView texto(String s, float tam, boolean forte, float alfa) { TextView t = new TextView(a); t.setText(s); t.setTextSize(0, tam * u); t.setTextColor(Color.argb(Math.round(255 * alfa), 255, 255, 255)); t.setTypeface(Typeface.create(forte ? "sans-serif-medium" : "sans-serif", Typeface.NORMAL)); return t; }
    private EditText campo(String dica, int tipo, int acao) {
        EditText e = new EditText(a); e.setHint(dica); e.setHintTextColor(0x99ffffff); e.setTextColor(Color.WHITE); e.setTextSize(0, 17 * u); e.setSingleLine(true); e.setInputType(tipo); e.setTypeface(Typeface.create("sans-serif", Typeface.NORMAL)); e.setImeOptions(acao | EditorInfo.IME_FLAG_NO_FULLSCREEN | EditorInfo.IME_FLAG_NO_EXTRACT_UI); e.setPadding(px(16), 0, px(16), 0);
        GradientDrawable f = fundo(0x40ffffff, 11), n = fundo(0x1affffff, 11); f.setStroke(px(2), Color.WHITE); StateListDrawable s = new StateListDrawable(); s.addState(new int[] {android.R.attr.state_focused}, f); s.addState(new int[0], n); e.setBackground(s); return e;
    }
    private TextView acao(String s) {
        TextView t = texto(s, 16, true, 1); t.setFocusable(true); t.setClickable(true); t.setOnClickListener(v -> vai()); t.setGravity(Gravity.CENTER); t.setPadding(px(26), px(10), px(26), px(10)); t.setBackground(fundo(0x26ffffff, 22));
        t.setOnFocusChangeListener((v, f) -> { t.setBackground(fundo(f ? Color.WHITE : 0x26ffffff, 22)); t.setTextColor(f ? 0xff14121c : Color.WHITE); }); return t;
    }
    private void vai() {
        if (ocupado) return; final String nome = usuario.getText().toString().trim(), chave = senha.getText().toString(); String e = endereco.getText().toString().trim().replaceAll("/+$", ""); if (!e.isEmpty() && !e.matches("(?i)^https?://.*")) e = "http://" + e; final String s = e;
        if (nome.isEmpty() || chave.isEmpty() || s.isEmpty()) { erro.setText(s.isEmpty() ? "Escreva o endereço do servidor." : "Escreva o usuário e a senha."); (nome.isEmpty() ? usuario : chave.isEmpty() ? senha : endereco).requestFocus(); return; }
        ocupado = true; erro.setText(""); botao.setText("Entrando…"); ((InputMethodManager) a.getSystemService(Context.INPUT_METHOD_SERVICE)).hideSoftInputFromWindow(getWindowToken(), 0);
        new Thread(() -> {
            String m; try { entra(s, nome, chave); a.runOnUiThread(pronto); return; }
            catch (Rede.Erro x) { String f = x.frase(); m = x.codigo == 401 ? "Usuário ou senha não conferem." : f != null ? f : "O servidor respondeu com erro " + x.codigo + ". O endereço está certo?"; }
            catch (Exception x) { m = "Não achei o PicoCluster neste endereço. O Tailscale está ligado nesta TV?"; }
            final String t = m; a.runOnUiThread(() -> { ocupado = false; botao.setText("Entrar"); erro.setText(t); });
        }).start();
    }
    private void entra(String s, String nome, String chave) throws Exception {
        HttpURLConnection h = Rede.abre("POST", s + "/api/login", null); String k;
        try {
            byte[] d = new JSONObject().put("username", nome).put("password", chave).toString().getBytes(StandardCharsets.UTF_8); h.setDoOutput(true); h.setFixedLengthStreamingMode(d.length); h.setRequestProperty("Content-Type", "application/json"); OutputStream o = h.getOutputStream(); o.write(d); o.close();
            int c = h.getResponseCode(); if (c != 200) throw new Rede.Erro(c, new String(Rede.tudo(h.getErrorStream(), 1 << 20), StandardCharsets.UTF_8)); k = Conta.sessao(h); if (k == null) throw new java.io.IOException("sem entrada");
        } finally { h.disconnect(); }
        h = Rede.abre("GET", s + "/api/state", k);
        try { JSONObject u = new JSONObject(new String(Rede.tudo(h.getInputStream(), 1 << 20), StandardCharsets.UTF_8)).getJSONObject("user"); a.conta.quem(u.getString("username"), u.getInt("id"), u.optBoolean("is_admin")); a.conta.entrou(s, k); } finally { h.disconnect(); }
    }
}
