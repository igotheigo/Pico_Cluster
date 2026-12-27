package br.picocluster.app;

/** Chamadas do motor nativo (android/nativo/motor.c). So existe em aparelho com a biblioteca do emulador (TV box de 32 bits). */
final class Motor {
    private static int estado;      // 0 nao tentou, 1 carregou, 2 nao da
    /** Android 8+ (AAudio), programa de 32 bits e bibliotecas presentes. Em 64 bits o savestate tem outro formato: fica na pagina. */
    static synchronized boolean tem(android.content.Context c) {
        if (estado == 0) {
            estado = 2;
            if (android.os.Build.VERSION.SDK_INT >= 26 && !android.os.Process.is64Bit() && nucleo(c).exists()) {
                try { System.loadLibrary("motor"); estado = 1; } catch (Throwable t) { android.util.Log.w("PicoMotor", t); }
            }
        }
        return estado == 1;
    }
    static java.io.File nucleo(android.content.Context c) { return new java.io.File(c.getApplicationInfo().nativeLibraryDir, "libfake08.so"); }

    static native int abrir(String nucleo, String sistema, String saves, String jogo);
    static native void comecar(float hz);
    static native void fechar();
    static native void janela(android.view.Surface s);
    static native void pausar(boolean p);
    static native void calar(boolean m);
    static native void botoes(int porta, int fixo, int turbo);
    static native void gravar();
    static native byte[] salvar();
    static native boolean carregar(byte[] estado);
    static native byte[] foto();
    static native void filtro(String[] passos);
    static native boolean filtroRuim();
    static native int[] contas();
    static native int fim();             // PICO-8 oficial: 0 = rodando; 1000 = saiu; outro = caiu
}
