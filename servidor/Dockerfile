# PicoCluster - imagem do servico. O PICO-8 NAO vem na imagem: e montado da VM em /pico8 (somente leitura).
FROM python:3.13-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PICO_DATA=/data PICO_CARTS=/carts PICO_BIN=/pico8 PICO_WATCH=1 PICO_UPDATES_DAILY=1 PICO_UPDATES_AT=03:00 PICO_TZ=America/Bahia
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app.py cartinfo.py bbs.py ./
COPY pc ./pc
COPY static ./static
EXPOSE 8090
HEALTHCHECK --interval=30s --timeout=5s --retries=3 CMD python -c "import urllib.request;urllib.request.urlopen('http://127.0.0.1:8090/healthz',timeout=4)"
# 1 processo (as travas de exportacao e o limite de tentativas de login ficam em memoria), varias threads
CMD ["gunicorn", "-w", "1", "--threads", "8", "--timeout", "180", "-b", "0.0.0.0:8090", "app:get_app()"]
