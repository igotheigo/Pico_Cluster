package br.picocluster.app;

import java.util.ArrayList;
import java.util.List;

/** Painel que entra pela direita: opcoes de um jogo, do menu do jogo ou os ajustes. */
final class Painel {
    interface Acao { void vai(); }

    static final class Linha {
        final String texto, valor;
        final Acao acao;
        Linha(String texto, String valor, Acao acao) { this.texto = texto; this.valor = valor; this.acao = acao; }
    }

    final String titulo, nota;
    final List<Linha> linhas = new ArrayList<Linha>();
    int foco;
    Painel antes;

    Painel(String titulo, String nota) { this.titulo = titulo; this.nota = nota; }
    Painel mais(String texto, String valor, Acao a) { linhas.add(new Linha(texto, valor, a)); return this; }
}

