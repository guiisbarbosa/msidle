# Proxy WebSocket->TCP e servidor de assets do cliente (tarefa 1.7, ADR-004/006).
# Usa os scripts do fork maplestory-wasm sem alteração (web/ws_proxy.py e
# web/assets_server.py). O endurecimento do proxy é a tarefa 2.2.
#
# Contexto de build: vendor/maplestory-wasm/web (definido no compose.yaml).
FROM python:3.12-slim

RUN useradd --system --uid 10003 --shell /usr/sbin/nologin web

COPY requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir --disable-pip-version-check -r /tmp/requirements.txt \
    && rm /tmp/requirements.txt

WORKDIR /app
COPY ws_proxy.py assets_server.py ./

USER web
# -I isola o interpretador (ignora variáveis PYTHON*), -u desliga o buffer de saída para os logs aparecerem na hora.
ENTRYPOINT ["python", "-I", "-u"]
