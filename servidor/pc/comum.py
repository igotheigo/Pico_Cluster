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
            # TV box (app Android na TV, processador fraco): som com folga maior na saida (latencyHint 'playback'), senao craquela
            "try{var P=window.parent!==window&&window.parent.PicoApp;if(P&&P.tv&&P.tv()){var AC=window.AudioContext||window.webkitAudioContext;"
            "if(AC){var N=function(o){return new AC(Object.assign({latencyHint:'playback'},o||{}));};N.prototype=AC.prototype;"
            "window.AudioContext=N;window.webkitAudioContext=N;window.__pcAudioTV=1;"
            # ...e o SDL do PICO-8 pede um ScriptProcessor pequeno (confere o tamanho de cada bloco). Na TV o no de verdade e de
            # 4096 e cada bloco dele chama o SDL K vezes, cada vez com um pedaco do tamanho que ele pediu: mesmo som, mais folga.
            "var CS=AC.prototype.createScriptProcessor,D=window.ScriptProcessorNode&&Object.getOwnPropertyDescriptor(ScriptProcessorNode.prototype,'onaudioprocess');"
            "var mk=function(ob,off,n,ib,t){return {outputBuffer:{length:n,numberOfChannels:ob.numberOfChannels,sampleRate:ob.sampleRate,"
            "duration:n/ob.sampleRate,getChannelData:function(c){return ob.getChannelData(c).subarray(off,off+n);}},inputBuffer:ib,playbackTime:t};};"
            "if(CS&&D&&D.set){AC.prototype.createScriptProcessor=function(n,i,o){n=n||1024;var K=Math.floor(4096/n);"
            "if(K<2)return CS.call(this,n,i,o);var r=CS.call(this,n*K,i,o),h=null;"
            "D.set.call(r,function(e){if(!h)return;var ob=e.outputBuffer;for(var k=0;k<K;k++)h.call(r,mk(ob,k*n,n,e.inputBuffer,e.playbackTime+k*n/ob.sampleRate));});"
            "Object.defineProperty(r,'onaudioprocess',{configurable:true,get:function(){return h;},set:function(f){h=f;}});"
            "window.__pcAudioK=K;return r;};}}}}catch(e){}"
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
