# Container de administração do msidle (ADR-007).
# Roda os scripts de scripts/ (montados somente leitura em /app) com acesso
# só à rede interna do compose. Não fica no ar: é usado com
#   docker compose run --rm tools <script> ...
FROM python:3.12-slim

RUN useradd --system --uid 10002 --shell /usr/sbin/nologin tools

COPY requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir --disable-pip-version-check -r /tmp/requirements.txt \
    && rm /tmp/requirements.txt

USER tools
WORKDIR /app
# -I isola o interpretador (ignora variáveis PYTHON*), -u desliga o buffer de saída para os logs aparecerem na hora.

ENTRYPOINT ["python", "-I", "-u"]
