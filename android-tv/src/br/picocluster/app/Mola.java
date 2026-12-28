package br.picocluster.app;

/** Mola criticamente amortecida (sem balanco): da para mudar o alvo no meio do caminho, sem tranco. */
final class Mola {
    float x, v, alvo;
    private final float w;

    /** resposta: segundos ate chegar perto do alvo (como nas molas da Apple). */
    Mola(float inicio, float resposta) { x = alvo = inicio; w = (float) (2 * Math.PI / resposta); }

    void pula(float para) { x = alvo = para; v = 0; }

    /** Anda dt segundos. Devolve true enquanto ainda se mexe. folga = distancia que ja nao se ve. */
    boolean anda(float dt, float folga) {
        float d = x - alvo;
        if (Math.abs(d) < folga && Math.abs(v) < folga * 20) { x = alvo; v = 0; return false; }
        float e = (float) Math.exp(-w * dt), c = v + w * d;
        x = alvo + (d + c * dt) * e;
        v = (v - w * c * dt) * e;
        return true;
    }
}

