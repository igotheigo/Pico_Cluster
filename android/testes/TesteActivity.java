package br.picocluster.app;

import android.app.Activity;
import android.os.Bundle;
import android.view.KeyEvent;
import android.view.MotionEvent;
import android.webkit.ValueCallback;
import android.webkit.WebView;
import java.io.*;
import java.lang.reflect.Method;
import java.net.*;
import java.util.concurrent.LinkedBlockingQueue;
import org.json.JSONArray;

/** SO PARA TESTE (nao entra no APK de verdade): o navegador da TV simulada nao funciona, entao a pagina roda num Chrome do computador
    e chama a ponte de verdade (JogoNativo.Ponte) por aqui: POST /metodo com [argumentos]; GET /eventos = o que o app mandou a pagina. */
public class TesteActivity extends Activity {
    static class Falso extends WebView {
        final LinkedBlockingQueue<String> js = new LinkedBlockingQueue<>();
        Falso(android.content.Context c) { super(c); }
        @Override public void evaluateJavascript(String s, ValueCallback<String> r) { js.add(s); }
    }
    Falso web; JogoNativo nativo;
    @Override protected void onCreate(Bundle b) {
        super.onCreate(b); String url = getIntent().getStringExtra("url");      // o servidor de laboratorio e a entrada nele, para o app baixar o "PICO-8"
        if (url != null) { getSharedPreferences("picocluster", MODE_PRIVATE).edit().putString("url", url).commit(); android.webkit.CookieManager.getInstance().setCookie(url, getIntent().getStringExtra("cookie")); }
        web = new Falso(this); web.setBackgroundColor(0xff884400);
        nativo = new JogoNativo(this, web, getSharedPreferences("picocluster", MODE_PRIVATE));
        android.widget.FrameLayout r = new android.widget.FrameLayout(this); r.setBackgroundColor(0xff000000); r.addView(nativo.jogo); r.addView(web); setContentView(r);
        getWindow().getDecorView().setSystemUiVisibility(4 | 2 | 4096 | 256 | 512 | 1024);
        final Object ponte = nativo.new Ponte();
        new Thread() { @Override public void run() {
            try { ServerSocket s = new ServerSocket(9777, 50, InetAddress.getByName("127.0.0.1")); while (true) { final Socket c = s.accept(); new Thread() { @Override public void run() { try { atende(c, ponte); } catch (Throwable t) { android.util.Log.e("PicoTeste", "x", t); } } }.start(); } }
            catch (Exception e) { android.util.Log.e("PicoTeste", "servidor", e); }
        } }.start();
    }
    void atende(Socket c, Object ponte) throws Exception {
        DataInputStream i = new DataInputStream(new BufferedInputStream(c.getInputStream(), 65536)); String l = i.readLine(), h; int n = 0; if (l == null) return;
        while ((h = i.readLine()) != null && !h.isEmpty()) if (h.toLowerCase().startsWith("content-length:")) n = Integer.parseInt(h.substring(15).trim());
        byte[] b = new byte[n]; i.readFully(b); String nome = l.split(" ")[1].substring(1), out = "";
        if (nome.equals("eventos")) { StringBuilder s = new StringBuilder(); String x; while ((x = web.js.poll()) != null) s.append(x).append(";\n"); out = s.toString(); }
        else if (l.startsWith("POST")) {
            JSONArray a = new JSONArray(new String(b, "UTF-8")); Object r = null;
            for (Method m : ponte.getClass().getDeclaredMethods()) if (m.getName().equals(nome) && m.getParameterTypes().length == a.length()) { Object[] v = new Object[a.length()]; for (int k = 0; k < v.length; k++) v[k] = a.get(k); m.setAccessible(true); r = m.invoke(ponte, v); }
            out = r == null ? "" : String.valueOf(r);
        }
        byte[] o = out.getBytes("UTF-8"); OutputStream s = c.getOutputStream();
        s.write(("HTTP/1.1 200 OK\r\nAccess-Control-Allow-Origin: *\r\nContent-Type: text/plain; charset=utf-8\r\nContent-Length: " + o.length + "\r\nConnection: close\r\n\r\n").getBytes()); s.write(o); s.flush(); c.close();
    }
    @Override public boolean dispatchKeyEvent(KeyEvent e) { return nativo.tecla(e) || super.dispatchKeyEvent(e); }
    @Override public boolean dispatchGenericMotionEvent(MotionEvent e) { return nativo.eixos(e) || super.dispatchGenericMotionEvent(e); }
    @Override protected void onPause() { super.onPause(); nativo.saiu(); }
    @Override protected void onResume() { super.onResume(); nativo.voltou(); }
    @Override protected void onDestroy() { nativo.acabou(); super.onDestroy(); }
}
