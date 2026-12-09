# Cliente no navegador, local (tarefa 1.7)

Registro de 2026-12-09.

## O que foi montado

| Serviço | Porta no host | Redes | Função |
|---|---|---|---|
| `caddy` (`caddy:2.10-alpine`) | `127.0.0.1:8000` | `edge` | serve só `web/index.html`, `web/config.json`, `build/JourneyClient.js` e `build/JourneyClient.wasm`; o resto responde 404 |
| `ws-proxy` (`msidle/web:local`) | `127.0.0.1:8080` | `edge` + `backend` | `ws_proxy.py` do upstream; com `IS_DOCKER=true` e `WS_PROXY_LOCALHOST_TARGET=cosmic`, o `127.0.0.1` pedido pelo cliente vira `cosmic` |
| `assets` (`msidle/web:local`) | `127.0.0.1:8765` | `edge` | `assets_server.py` do upstream, lendo `data/client-nx/` somente leitura |

- **Configuração do cliente:** o `config.json` do upstream (tudo `null`) basta. O cliente usa o host da página e as portas padrão 8080 (proxy) e 8765 (assets). Se mudar `WS_PROXY_PORT` ou `ASSETS_PORT` no `.env`, também será preciso um `config.json` próprio.
- **Imagem `msidle/web`:** `python:3.12-slim` com `websockets==12.0` (o `requirements.txt` do upstream). Roda como usuário sem privilégios (uid 10003), e os scripts entram na imagem sem alteração.
- **Sem COOP/COEP:** o build não usa pthreads, então `crossOriginIsolated` fica `false` sem nenhum erro.

## Verificação (evidência)

| Critério | Resultado |
|---|---|
| `GET /` | 302 → `/web/index.html` |
| Arquivos do cliente | `index.html` 200, `config.json` 200, `JourneyClient.js` 200 (233 885 B), `JourneyClient.wasm` 200 `application/wasm` (5 837 420 B) |
| Arquivos que não devem sair | `/web/ws_proxy.py`, `/build/CMakeCache.txt` e `/.env`: 404 |
| Navegador (painel do Claude Desktop, Chromium) | `crossOriginIsolated === false`, WebGL2 disponível, runtime inicializado sem erro |
| Proxy | `Redirecting 127.0.0.1 -> cosmic`, `Connected to target server`; o Cosmic registrou `Client connected to login server` |
| Assets | WebSocket conectado; `File not found: Base.nx` |
| Resultado no cliente | `Error: Missing a game file: Base.nx` (é o `MISSING_FILE` esperado sem NX); a tela fica preta |

## Limitações conhecidas

- **O proxy é um relay aberto.** Ele conecta em qualquer host:porta que o cliente pedir e loga cada pacote. Por isso só escuta em `127.0.0.1`. O patch (alvo fixo, portas permitidas, Origin, limites, timeouts) é a tarefa 2.2 e precisa estar pronto antes de qualquer exposição.
- **O assets serve qualquer arquivo de `data/client-nx/`.** O nome do arquivo é sanitizado no upstream, mas não há lista do que pode ser servido. Isso será revisto na Fase 3.
- **Sem NX não há jogo.** A tarefa 1.8 depende de arquivos WZ v83 do cliente obtidos legitimamente pelo usuário. Eles não são distribuídos por este projeto.
