"""PicoCluster - servidor: o que todas as partes usam (imports, constantes, SQL do banco, codigo injetado nas paginas do jogo,
fuso e horario da procura diaria). Cada parte faz "from .comum import *"."""
import base64
import gzip
import hashlib
import io
import json
import os
import random
import re
import secrets
import shutil
import sqlite3
import subprocess
import tempfile
import threading
import time
import zipfile
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from flask import Flask, Response, abort, g, jsonify, request, send_file, send_from_directory, session
from werkzeug.security import check_password_hash, generate_password_hash

import bbs
import cartinfo

HERE = Path(__file__).resolve().parent.parent   # pasta servidor/ (static/ fica la)
COMPAT_LEVELS = ("nao_funciona", "falhas", "perfeito")   # "nao testado" = sem registro
CORES = ("nativo", "fake08", "retro8")                              # emuladores (avaliacao de compatibilidade e por emulador)
STATUSES = ("jogando", "concluido", "quero_jogar")
THEMES = ("branco", "preto", "picocluster", "candy", "sun", "aurora", "1996")
USER_RE = re.compile(r"^[a-z0-9_.-]{3,32}$")
MAX_SAVE_BYTES = 4 * 1024 * 1024
KEEP_BACKUPS = 5
META_V = 7  # versao da leitura de titulo/autor/tags; subir para reler todos os cartuchos (2 = tags, 3 = tag musica, 4 = so musica longa, 5 = nome pelo rotulo e maiusculas do PICO-8, 6 = tamanho em tokens, 7 = tag varios cartuchos)
# Jogos de varios cartuchos: para load("#nome") o player do PICO-8 pergunta a Lexaloffle a versao mais nova
# (.../bbs/cpost_lister3.php?nfo=1&...&lid=nome) e depois baixa (.../bbs/get_cart.php?...&lid=nome-7). No navegador isso falha
# ("DOWNLOAD FAILED"). Este script, posto antes do game.js, desvia os dois pedidos (XHR e fetch) para o PicoCluster
# (/api/bbs/nfo e /api/bbs/cart), que responde com o arquivo da pasta ou baixa da Lexaloffle (se o usuario tiver a Loja).
FRAME_JS = ("<script id=\"pc-bbs\">(function(){function m(u){try{var s=String(u),l=(s.match(/[?&]lid=([^&#]*)/)||[])[1]||'';"
            "if(s.indexOf('/bbs/get_cart.php')>=0){window.__pcBbs=(window.__pcBbs||[]).concat(['cart:'+l]);return '/api/bbs/cart?lid='+l;}"
            "if(s.indexOf('/bbs/cpost_lister3.php')>=0&&/[?&]nfo=1/.test(s)){window.__pcBbs=(window.__pcBbs||[]).concat(['nfo:'+l]);"
            "return '/api/bbs/nfo?lid='+l;}}catch(e){}return null;}"
            "var o=XMLHttpRequest.prototype.open;XMLHttpRequest.prototype.open=function(a,u){var n=m(u);if(n)arguments[1]=n;"
            "return o.apply(this,arguments);};if(window.fetch){var f=window.fetch;window.fetch=function(r,i){var n=m(typeof r==='string'?r:"
            "(r&&r.url));return f.call(this,n||r,i);};}"
            # o jogo nao le o controle sozinho: o PicoCluster le (com os botoes remapeados) e escreve em pico8_buttons por jogador
            "try{Object.defineProperty(navigator,'getGamepads',{value:function(){return [];},configurable:true});}catch(e){}"
            "})();</script>"
            # TV box (app Android na TV): som em fila (static/somfila.js), carregado antes do jogo. Fora da TV nao faz nada.
            "<script src=\"/static/somfila.js\"></script>")
# Jogo em WebAssembly (so a TV pede, ?w=1): o game.js procura o .wasm pelo nome, na pasta da pagina; o pedido vai para o
# endereco do jogo certo. window.__pcWasm = "ok" quando o jogo carregou ("erro" se o navegador recusou: o player.js abre o normal).
FRAME_WASM = ("<script id=\"pc-wasm\">(function(){var E='/frame/game.wasm?g=%s';window.__pcWasm='';"
              "function m(u){try{return /\\.wasm([?#]|$)/.test(String(u))?E:null;}catch(e){return null;}}"
              "var o=XMLHttpRequest.prototype.open;XMLHttpRequest.prototype.open=function(a,u){var n=m(u);if(n)arguments[1]=n;return o.apply(this,arguments);};"
              "var f=window.fetch;if(f)window.fetch=function(r,i){var n=m(typeof r==='string'?r:(r&&r.url));return f.call(this,n||r,i);};"
              "var W=window.WebAssembly;if(!W){window.__pcWasm='erro';return;}"
              "['instantiate','instantiateStreaming'].forEach(function(k){var g=W[k];if(!g)return;W[k]=function(){var p=g.apply(W,arguments);"
              "p.then(function(){window.__pcWasm='ok';},function(){if(k==='instantiate'&&window.__pcWasm!=='ok')window.__pcWasm='erro';});return p;};});"
              "})();</script>")
FRAME_CSS = ("<style id=\"pc-frame\">html,body{margin:0 !important;padding:0 !important;width:100%;height:100%;overflow:hidden !important;"
             "background:#000 !important}body *{visibility:hidden !important}"
             "#canvas{visibility:visible !important;position:fixed !important;inset:0 !important;margin:auto !important;"
             "width:min(100vw,100vh) !important;height:min(100vw,100vh) !important;max-width:none !important;max-height:none !important;"
             "border:0 !important;image-rendering:pixelated;image-rendering:crisp-edges;image-rendering:pixelated;z-index:1}</style>")

SCHEMA = """
CREATE TABLE IF NOT EXISTS users(
  id INTEGER PRIMARY KEY, username TEXT UNIQUE NOT NULL, pw_hash TEXT NOT NULL,
  is_admin INTEGER NOT NULL DEFAULT 0, active INTEGER NOT NULL DEFAULT 1,
  prefs TEXT NOT NULL DEFAULT '{}', created_at REAL NOT NULL);
CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS games(
  id TEXT PRIMARY KEY, title TEXT NOT NULL, relpath TEXT NOT NULL, kind TEXT NOT NULL,
  size INTEGER NOT NULL, mtime REAL NOT NULL, present INTEGER NOT NULL DEFAULT 1, added_at REAL NOT NULL);
CREATE TABLE IF NOT EXISTS user_games(
  user_id INTEGER NOT NULL, game_id TEXT NOT NULL, favorite INTEGER NOT NULL DEFAULT 0,
  status TEXT NOT NULL DEFAULT '', notes TEXT NOT NULL DEFAULT '', seconds INTEGER NOT NULL DEFAULT 0,
  last_played REAL NOT NULL DEFAULT 0, PRIMARY KEY(user_id, game_id));
CREATE TABLE IF NOT EXISTS play_days(
  user_id INTEGER NOT NULL, game_id TEXT NOT NULL, day TEXT NOT NULL, seconds INTEGER NOT NULL DEFAULT 0,
  PRIMARY KEY(user_id, game_id, day));
CREATE TABLE IF NOT EXISTS saves(
  user_id INTEGER NOT NULL, game_id TEXT NOT NULL, updated_at REAL NOT NULL, data TEXT NOT NULL,
  PRIMARY KEY(user_id, game_id));
CREATE TABLE IF NOT EXISTS save_backups(
  id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL, game_id TEXT NOT NULL, updated_at REAL NOT NULL, data TEXT NOT NULL);
"""


def local_tz(name):
    """Fuso pelo nome (zoneinfo/tzdata); sem os dados de fuso, usa UTC-3 (o fuso do Igor nao tem horario de verao)."""
    try:
        from zoneinfo import ZoneInfo
        return ZoneInfo(name)
    except Exception:
        return timezone(timedelta(hours=-3))


def next_daily(now_ts, hhmm, tz):
    """Proximo horario hh:mm (no fuso tz) depois de now_ts, em segundos desde 1970."""
    h, m = (int(x) for x in hhmm.split(":"))
    now = datetime.fromtimestamp(now_ts, tz)
    t = now.replace(hour=h, minute=m, second=0, microsecond=0)
    if t <= now:
        t = (t + timedelta(days=1)).replace(hour=h, minute=m)
    return t.timestamp()
