# PicoCluster - imagem do servico. O PICO-8 NAO vem na imagem: e montado da VM em /pico8 (somente leitura).
FROM python:3.13-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PICO_DATA=/data PICO_CARTS=/carts PICO_BIN=/pico8 PICO_WATCH=1 PICO_UPDATES_DAILY=1 PICO_SCAN_BG=1 PICO_UPDATES_AT=03:00 PICO_TZ=America/Bahia
WORKDIR /app
# P8_ARM=1 (o instalador liga quando ha um PICO-8 de ARM, como o do PocketCHIP): tradutor qemu-arm e a biblioteca C de ARM,
# usados so para exportar o jogo com essa versao. Sem versao de ARM, nada disso entra na imagem.
ARG P8_ARM=0
RUN if [ "$P8_ARM" = "1" ]; then apt-get update && (apt-get install -y --no-install-recommends qemu-user libc6-armhf-cross \
      || apt-get install -y --no-install-recommends qemu-user-static libc6-armhf-cross) && rm -rf /var/lib/apt/lists/*; fi
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app.py cartinfo.py bbs.py ./
COPY pc ./pc
COPY static ./static
EXPOSE 8090
HEALTHCHECK --interval=30s --timeout=5s --retries=3 CMD python -c "import urllib.request;urllib.request.urlopen('http://127.0.0.1:8090/healthz',timeout=4)"
# 1 processo (as travas de exportacao e o limite de tentativas de login ficam em memoria), varias threads
CMD ["gunicorn", "-w", "1", "--threads", "8", "--timeout", "180", "-b", "0.0.0.0:8090", "app:get_app()"]
