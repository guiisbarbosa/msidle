# ADR-005 — Topologia de execução local e de deploy online

- **Status:** Aceita
- **Data:** 2026-12-09

## Problema

Os amigos acessam por um link, sem instalar nada. Por isso precisamos de HTTPS/WSS (senha em claro no protocolo v83; mixed content proibido), de servir estáticos e de expor dois endpoints WebSocket. O cliente monta `proto://host:porta` **sem path** (`SockInternal.cpp:119-136`, `LazyFS.cpp:20`), e a chave `AssetsServerProtocol` define `ws`/`wss` **para proxy e assets juntos**. O `web/server.py` upstream serve a raiz do repositório com listagem, é single-thread e usa `no-store`. Queremos o menor custo e a menor operação possíveis.

## Alternativas

1. **1 VPS + Docker Compose + Caddy (TLS automático) com subdomínios** `jogo.`, `ws.` e `assets.` na 443.
2. 1 VPS + Caddy no mesmo host, com TLS em portas extras (`:8080`, `:8765`).
3. 1 VPS + nginx + certbot.
4. Hospedar em casa com túnel (Cloudflare Tunnel/ngrok) ou VPN.
5. PaaS ou Kubernetes.

## Comparação

| Critério | 1. Caddy + subdomínios | 2. Portas extras | 3. nginx | 4. Casa/túnel | 5. PaaS/K8s |
|---|---|---|---|---|---|
| Complexidade | Baixa (Caddyfile curto, WS nativo) | Baixa | Média (certbot, config de upgrade) | Média; VPN exige instalação (✘ requisito) | Alta |
| Mudança no cliente | Nenhuma | Nenhuma | Nenhuma | Nenhuma | — |
| Firewalls dos amigos | Só 443 ✔ | Portas não padrão podem ser bloqueadas | ✔ | ✔ (túnel) | ✔ |
| Custo | ~€5–10/mês [NV] | Igual | Igual | Energia + uplink doméstico; expõe a rede de casa | Mais caro |
| Segurança | ufw 22/80/443; serviços internos sem `ports:` | Mais portas abertas | Igual a (1) | Superfície em casa | Bom, mas complexo |

## Decisão

**Opção 1.**

- **Local (Fases 1–2):** um `compose.yaml` com `caddy` (HTTP em `127.0.0.1:8000`, servindo **só** `dist/`), `ws-proxy` (`127.0.0.1:8080`), `assets` (`127.0.0.1:8765`), `cosmic` e `mysql` (sem portas publicadas), mais `wasm-builder` em profile `tools`. Redes `edge` e `backend` (`internal: true`). O `server.py` e o `server_fast.py` **não são usados**.
- **Online (Fase 3):** 1 VPS Ubuntu 24.04, 2 vCPU / 4 GB no mínimo (8 GB confortável), 40 GB SSD. `compose.prod.yaml` sobrepõe o Caddy com TLS automático e três hosts: `jogo.dominio` (`file_server` em `/srv/www`, sem `browse`), `ws.jogo.dominio` → `ws-proxy:8080`, `assets.jogo.dominio` → `assets:8765`. `config.json` com `wss`/443.
- **Cabeçalhos:** sem COOP/COEP (o build não usa pthreads; `CMakeLists.txt:23-44`). Sem `Access-Control-Allow-Origin: *`. HSTS. CSP com `connect-src` restrito aos dois subdomínios WSS. `index.html` e `config.json` com `no-cache`.
- **Host:** ufw `default deny`, liberar 22 (só chave), 80 e 443. fail2ban, unattended-upgrades, swap 2 GB. Nenhum serviço interno com `ports:` (o Docker contorna o ufw).
- **Banco:** `mysql:8.4` em rede interna, usuário `cosmic` com privilégios só no schema `cosmic`, `innodb_buffer_pool_size=256M`.
- **Backups:** `mysqldump --single-transaction` + zstd diário, `restic` para storage offsite (retenção 7 diários / 4 semanais / 6 mensais), ping em healthchecks.io, teste de restore mensal. Backup também de `.env`, `config.yaml` e Caddyfile.
- **Admin:** SSH com chave. Tailscale é **opcional e só para o admin**, nunca para jogadores.

## Consequências

- Três registros DNS e um domínio, que o usuário compra. O nome não deve conter "MapleStory".
- Paridade local/online: o mesmo Caddy, só muda o Caddyfile.
- O deploy da Fase 3 é manual (`rsync` de `dist/` e `data/` + `docker compose up -d`). CI fica opcional.
- Escala vertical apenas, o que basta para 5–10 jogadores.
- Se algum dia o build ganhar pthreads, adicionar COOP/COEP no Caddy (revisar esta ADR).
