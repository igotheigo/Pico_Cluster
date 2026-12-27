package br.picocluster.app;

/* PicoCluster para Android (pedido do Igor, 21/12/2026): uma "casca" simples que abre o servidor PicoCluster em tela cheia.
   - 1a vez: tela para digitar o endereco do servidor (fica guardado). O Tailscale precisa estar ligado no aparelho.
   - Tela cheia de verdade (sem barra do navegador nem do sistema), tela sempre acesa, musica sem precisar tocar antes.
   - Voltar do Android: fecha o que estiver aberto no PicoCluster (ficha, menu, jogo...); na tela inicial, sai.
   - Enviar cartuchos (escolher arquivo) e Baixar cartucho funcionam. Links de fora (Lexaloffle...) abrem no navegador.
   - 2.0: na TV box o jogo roda no FAKE-08 nativo (JogoNativo.java + nativo/), sem o navegador no meio.
   Nada do PICO-8 vai no app: tudo vem do servidor. */

import android.app.Activity;
import android.app.DownloadManager;
import android.content.ActivityNotFoundException;
import android.content.Intent;
import android.content.SharedPreferences;
import android.graphics.Color;
import android.net.Uri;
import android.os.Bundle;
import android.os.Environment;
import android.view.DisplayCutout;
import android.view.InputDevice;
import android.view.KeyEvent;
import android.view.View;
import android.view.WindowInsets;
import android.view.WindowInsetsController;
import android.view.WindowManager;
import android.webkit.CookieManager;
import android.webkit.JavascriptInterface;
import android.webkit.URLUtil;
import android.webkit.ValueCallback;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceError;
import android.webkit.WebResourceRequest;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.Toast;

public class MainActivity extends Activity {
    static final String INICIO = "file:///android_asset/inicio.html";
    static final int ESCOLHER_ARQUIVO = 7;
    WebView web;
    JogoNativo nativo;   // o jogo fora do navegador (TV box)
    SharedPreferences prefs;
    ValueCallback<Uri[]> arquivoCb;
    float[] borda = {0, 0, 0, 0};   // area do furo da camera/entalhe (topo, direita, baixo, esquerda), em px da pagina

    @Override
    protected void onCreate(Bundle b) {
        super.onCreate(b);
        prefs = getSharedPreferences("picocluster", MODE_PRIVATE);
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        // usa a tela inteira, inclusive a faixa do furo da camera (Igor: "nao utiliza o topo do celular")
        if (android.os.Build.VERSION.SDK_INT >= 28) Novo.furo(this);   // Android 9+: tem furo/entalhe de camera
        web = new WebView(this);
        web.setBackgroundColor(Color.rgb(11, 13, 26));
        web.setVerticalScrollBarEnabled(false);              // sem barra de rolagem desenhada por cima
        web.setHorizontalScrollBarEnabled(false);
        nativo = new JogoNativo(this, web, prefs);
        android.widget.FrameLayout raiz = new android.widget.FrameLayout(this);
        raiz.setBackgroundColor(Color.BLACK);
        raiz.addView(nativo.jogo); raiz.addView(web);        // a pagina fica por cima; jogando no emulador nativo, ela some
        setContentView(raiz);
        telaCheia();
        // a pagina precisa saber onde fica o furo da camera para nao por nada embaixo dele (--safe-t etc.)
        web.setOnApplyWindowInsetsListener(new View.OnApplyWindowInsetsListener() {
            @Override public WindowInsets onApplyWindowInsets(View v, WindowInsets in) {
                if (android.os.Build.VERSION.SDK_INT >= 28) Novo.borda(in, getResources().getDisplayMetrics().density, borda);
                web.evaluateJavascript("window.__pcInsets&&__pcInsets(" + borda[0] + "," + borda[1] + "," + borda[2] + "," + borda[3] + ")", null);
                return v.onApplyWindowInsets(in);
            }
        });

        WebSettings s = web.getSettings();
        s.setJavaScriptEnabled(true);
        s.setDomStorageEnabled(true);
        s.setDatabaseEnabled(true);
        s.setMediaPlaybackRequiresUserGesture(false);      // musica dos cartuchos comeca sozinha
        s.setAllowFileAccess(true);                          // so para a tela de endereco (inicio.html)
        s.setCacheMode(WebSettings.LOAD_DEFAULT);
        s.setTextZoom(100);   // o tamanho do texto do sistema aumentava as letras e a pagina passava da largura (rolagem para o lado)
        s.setUserAgentString(s.getUserAgentString() + " PicoClusterApp/1.0");
        CookieManager.getInstance().setAcceptCookie(true);
        CookieManager.getInstance().setAcceptThirdPartyCookies(web, false);
        web.addJavascriptInterface(new Ponte(), "PicoApp");
        web.addJavascriptInterface(nativo.new Ponte(), "PicoNativo");

        web.setWebViewClient(new WebViewClient() {
            @Override
            public boolean shouldOverrideUrlLoading(WebView v, WebResourceRequest r) {
                Uri u = r.getUrl();
                if ("file".equals(u.getScheme()) || mesmoServidor(u)) return false;
                try { startActivity(new Intent(Intent.ACTION_VIEW, u)); } catch (ActivityNotFoundException e) { /* sem app para abrir */ }
                return true;                                  // link de fora: abre no navegador
            }
            @Override
            public void onReceivedError(WebView v, WebResourceRequest r, WebResourceError e) {
                if (r.isForMainFrame() && !"file".equals(r.getUrl().getScheme()))
                    v.loadUrl(INICIO + "?erro=1");             // servidor fora do ar / Tailscale desligado
            }
        });
        web.setWebChromeClient(new WebChromeClient() {
            @Override
            public boolean onShowFileChooser(WebView v, ValueCallback<Uri[]> cb, FileChooserParams p) {
                if (arquivoCb != null) arquivoCb.onReceiveValue(null);
                arquivoCb = cb;
                try { startActivityForResult(p.createIntent(), ESCOLHER_ARQUIVO); }
                catch (ActivityNotFoundException e) { arquivoCb = null; return false; }
                return true;
            }
        });
        web.setDownloadListener(new android.webkit.DownloadListener() { @Override public void onDownloadStart(String url, String ua, String disp, String mime, long len) {
            try {
                DownloadManager.Request q = new DownloadManager.Request(Uri.parse(url));
                String nome = URLUtil.guessFileName(url, disp, mime);
                q.addRequestHeader("Cookie", CookieManager.getInstance().getCookie(url));
                q.addRequestHeader("User-Agent", ua);
                q.setTitle(nome);
                q.setNotificationVisibility(DownloadManager.Request.VISIBILITY_VISIBLE_NOTIFY_COMPLETED);
                try { q.setDestinationInExternalPublicDir(Environment.DIRECTORY_DOWNLOADS, nome); }
                catch (Exception e) { q.setDestinationInExternalFilesDir(MainActivity.this, Environment.DIRECTORY_DOWNLOADS, nome); }   // Android antigo sem permissao
                ((DownloadManager) getSystemService(DOWNLOAD_SERVICE)).enqueue(q);
                Toast.makeText(MainActivity.this, "Baixando " + nome, Toast.LENGTH_SHORT).show();
            } catch (Exception e) {
                Toast.makeText(MainActivity.this, "Não deu para baixar: " + e.getMessage(), Toast.LENGTH_LONG).show();
            }
        } });   // sem lambda: o javac com o android.jar nao tem LambdaMetafactory

        if (b != null) web.restoreState(b);
        else abrir();
    }

    void abrir() {
        String url = prefs.getString("url", "");
        web.loadUrl(url.isEmpty() ? INICIO : url);
    }

    boolean mesmoServidor(Uri u) {
        Uri s = Uri.parse(prefs.getString("url", ""));
        return s.getHost() != null && s.getHost().equalsIgnoreCase(u.getHost()) && s.getPort() == u.getPort();
    }

    /* tela cheia: some a barra de status e a de navegacao; arrastar da borda mostra por um instante */
    @SuppressWarnings("deprecation")
    void telaCheia() {
        if (android.os.Build.VERSION.SDK_INT >= 30) {
            Novo.telaCheia30(this);
        } else {   // Android 7 a 10: jeito antigo
            getWindow().getDecorView().setSystemUiVisibility(View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY | View.SYSTEM_UI_FLAG_FULLSCREEN
                    | View.SYSTEM_UI_FLAG_HIDE_NAVIGATION | View.SYSTEM_UI_FLAG_LAYOUT_STABLE
                    | View.SYSTEM_UI_FLAG_LAYOUT_FULLSCREEN | View.SYSTEM_UI_FLAG_LAYOUT_HIDE_NAVIGATION);
        }
    }

    @Override
    public void onWindowFocusChanged(boolean f) { super.onWindowFocusChanged(f); if (f) telaCheia(); }

    @Override
    protected void onActivityResult(int req, int res, Intent data) {
        if (req == ESCOLHER_ARQUIVO && arquivoCb != null) {
            arquivoCb.onReceiveValue(WebChromeClient.FileChooserParams.parseResult(res, data));
            arquivoCb = null;
            return;
        }
        super.onActivityResult(req, res, data);
    }

    /* Teclas do controle: repassa cada uma para a pagina (window.__pcNKey) e segue o caminho normal. Na TV box alguns botoes
       (Start, Select, L/R) nao chegavam pelo navegador (Gamepad API); assim a pagina ve tudo o que o Android ve. So observa:
       nao consome nada. Teclas do controle remoto (sem ser controle de jogo) nao passam por aqui. */
    @Override
    public boolean dispatchKeyEvent(KeyEvent e) {
        if (nativo != null && nativo.tecla(e)) return true;      // jogando no emulador nativo: a tecla e do jogo
        int fonte = e.getSource(), c = e.getKeyCode(), a = e.getAction();
        boolean doControle = KeyEvent.isGamepadButton(c) || (fonte & InputDevice.SOURCE_GAMEPAD) == InputDevice.SOURCE_GAMEPAD
                || (fonte & InputDevice.SOURCE_JOYSTICK) == InputDevice.SOURCE_JOYSTICK;
        if (web != null && doControle && e.getRepeatCount() == 0 && (a == KeyEvent.ACTION_DOWN || a == KeyEvent.ACTION_UP)) {
            String nome = KeyEvent.keyCodeToString(c).replaceAll("[^A-Z0-9_]", "");
            web.evaluateJavascript("window.__pcNKey&&window.__pcNKey(" + c + "," + (a == KeyEvent.ACTION_DOWN ? 1 : 0) + ",'" + nome + "')", null);
        }
        return super.dispatchKeyEvent(e);
    }

    @Override public boolean dispatchGenericMotionEvent(android.view.MotionEvent e) { return nativo != null && nativo.eixos(e) || super.dispatchGenericMotionEvent(e); }

    /* Voltar: o PicoCluster fecha o que estiver aberto (window.__pcBack); se nao tinha nada, o app vai para o fundo */
    @Override
    public void onBackPressed() {
        web.evaluateJavascript("(function(){try{return window.__pcBack?String(window.__pcBack()):'nao'}catch(e){return 'nao'}})()", new ValueCallback<String>() {
            @Override public void onReceiveValue(String r) {
                if (r != null && r.contains("true")) return;
                if (web.getUrl() != null && web.getUrl().startsWith(INICIO) && !prefs.getString("url", "").isEmpty()) { abrir(); return; }
                moveTaskToBack(true);
            }
        });
    }

    @Override protected void onPause() { super.onPause(); nativo.saiu(); web.onPause(); CookieManager.getInstance().flush(); }
    @Override protected void onResume() { super.onResume(); web.onResume(); nativo.voltou(); telaCheia(); }
    @Override protected void onDestroy() { nativo.acabou(); super.onDestroy(); }
    @Override protected void onSaveInstanceState(Bundle o) { super.onSaveInstanceState(o); web.saveState(o); }

    /* o que a pagina pode pedir ao app (window.PicoApp) */
    class Ponte {
        @JavascriptInterface public String endereco() { return prefs.getString("url", ""); }
        @JavascriptInterface public String versao() { return "2.1"; }
        @JavascriptInterface public boolean tv() { return getPackageManager().hasSystemFeature("android.software.leanback"); }
        @JavascriptInterface public String insets() { return borda[0] + "," + borda[1] + "," + borda[2] + "," + borda[3]; }
        @JavascriptInterface public void salvar(String url) {
            String u = url == null ? "" : url.trim();
            while (u.endsWith("/")) u = u.substring(0, u.length() - 1);
            prefs.edit().putString("url", u + "/").apply();
            runOnUiThread(new Runnable() { @Override public void run() { abrir(); } });
        }
        @JavascriptInterface public void trocar() { runOnUiThread(new Runnable() { @Override public void run() { web.loadUrl(INICIO + "?trocar=1"); } }); }
    }

    /* coisas que so existem no Android 9+ / 11+: ficam aqui para o Android 7 nem carregar */
    static class Novo {
        static void furo(Activity a) {
            WindowManager.LayoutParams lp = a.getWindow().getAttributes();
            lp.layoutInDisplayCutoutMode = android.os.Build.VERSION.SDK_INT >= 30
                    ? WindowManager.LayoutParams.LAYOUT_IN_DISPLAY_CUTOUT_MODE_ALWAYS : WindowManager.LayoutParams.LAYOUT_IN_DISPLAY_CUTOUT_MODE_SHORT_EDGES;
            a.getWindow().setAttributes(lp);
        }
        static void borda(WindowInsets in, float d, float[] b) {
            DisplayCutout c = in.getDisplayCutout();
            b[0] = c == null ? 0 : c.getSafeInsetTop() / d;
            b[1] = c == null ? 0 : c.getSafeInsetRight() / d;
            b[2] = c == null ? 0 : c.getSafeInsetBottom() / d;
            b[3] = c == null ? 0 : c.getSafeInsetLeft() / d;
        }
        static void telaCheia30(Activity a) {
            a.getWindow().setDecorFitsSystemWindows(false);
            WindowInsetsController c = a.getWindow().getInsetsController();
            if (c != null) {
                c.hide(WindowInsets.Type.systemBars());
                c.setSystemBarsBehavior(WindowInsetsController.BEHAVIOR_SHOW_TRANSIENT_BARS_BY_SWIPE);
            }
        }
    }
}
