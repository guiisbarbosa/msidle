# 03 — Auditoria de Infraestrutura & DevOps (Fase 0)

> Escopo: somente leitura/planejamento. Nenhum script dos repositórios foi executado e nenhum container foi iniciado.
> Fontes: `refs/maplestory-wasm` (commit `9eef4c7`, 2026-09-23) e `refs/Cosmic` (commit `fec53bc77`, 2026-02-03).
> Legenda de confiança: **[comprovado]** = lido no código/config; **[provável]** = dedução forte a partir do código; **[não verificado]** = estimativa/externo, precisa de teste.

---

## 1. Resumo

- O compose do `maplestory-wasm` **não** sobe o Cosmic. Ele tem 3 serviços web Python (HTTP, proxy WS→TCP, assets WS) e um builder emsdk. Para chegar ao Cosmic ele usa `host.docker.internal`, ou seja, as portas que o compose do Cosmic publica no host. **[comprovado]**
- O proxy WS→TCP é um **open relay**: conecta em qualquer `host:porta` que o browser mandar na primeira mensagem. Não dá para expor isso na internet sem mudança. **[comprovado]**
- O redirecionamento de canal **já funciona sem mudar código** se tudo ficar numa única rede Docker: o Cosmic manda `127.0.0.1:757x`, o cliente reescreve loopback para `MapleStoryServerIp` e o proxy (com `IS_DOCKER=true`) remapeia loopback para `WS_PROXY_LOCALHOST_TARGET`. Basta pôr `WS_PROXY_LOCALHOST_TARGET=cosmic`. **[provável, alta confiança; validar em teste]**
- Para produção o mínimo é: (a) o proxy passar a **ignorar o destino enviado pelo cliente** ou usar allowlist fixa (`cosmic:8484`, `cosmic:7575-7577`); (b) **Caddy** com TLS automático; (c) Cosmic e MySQL **sem portas publicadas**.
- **COOP/COEP não são necessários**: o build WASM não usa pthreads/SharedArrayBuffer. O comentário em `server.py` está desatualizado. **[comprovado no CMake; validar no browser]**
- O cliente monta as URLs WS como `proto://host:porta`, **sem path**. Então o Caddy não consegue rotear proxy e assets por path no mesmo host:porta. Solução sem código: subdomínios (`ws.` e `assets.`) na 443, ou portas TLS extras.
- VPS: **2 vCPU / 4 GB RAM** é o mínimo razoável e **8 GB** dá folga. Custo aproximado de **€5–10/mês** em provedores de baixo custo (Hetzner/Contabo) **[não verificado]**.

---

## 2. Estado atual dos Docker existentes

### 2.1 `refs/maplestory-wasm`

| Arquivo | O que faz | Evidência |
|---|---|---|
| `docker-compose.yml` serviço `html-server` | `python web/server.py` na porta 8000, com bind mount do repo inteiro em `/app` | `docker-compose.yml:3-15` |
| serviço `ws-proxy` | `ws_proxy.py --ws-port 8080`, `IS_DOCKER=true`, `WS_PROXY_LOCALHOST_TARGET=host.docker.internal`, `extra_hosts host-gateway` | `docker-compose.yml:18-37` |
| serviço `assets-server` | `assets_server.py --port 8765 --directory .` (stream de chunks NX via WS) | `docker-compose.yml:40-52` |
| serviço `wasm-builder` | imagem emsdk, profile `tools`, volume nomeado de cache do Emscripten | `docker-compose.yml:55-67,73-74` |
| rede | `maplestory-network` **external** (precisa de `docker network create` antes) | `docker-compose.yml:69-71`, `scripts/docker_setup.sh:4-6` |
| `docker/web.Dockerfile` | `python:3.9-slim` + `websockets==12.0`; código montado em runtime | `docker/web.Dockerfile:1-13`, `web/requirements.txt:1` |
| `docker/builder.Dockerfile` | `emscripten/emsdk:4.0.21` + git; roda `scripts/build_wasm.sh` | `docker/builder.Dockerfile:1-9` |
| `docker/tests.Dockerfile` | Ubuntu 24.04 + clang + doctest com sha256 fixo | `docker/tests.Dockerfile:1-18` |
| `scripts/wz-converter/*` | Debian + build do NoLifeWzToNx; **clona `master` do GitHub em runtime** | `scripts/wz-converter/docker-compose.yml:22-24`, `container-convert.sh:12-13,27-40` |

**Integra o Cosmic?** **Não.** Não há serviço Cosmic nem MySQL. A integração passa pelo host: o compose do Cosmic publica `8484` e `7575-7577` (`Cosmic/docker-compose.yml:8-13`) e o `ws-proxy` sai por `host.docker.internal` (`docker-compose.yml:28,35-36`). Funciona no Docker Desktop, mas obriga a publicar as portas do jogo no host. **[comprovado]**

**Problemas observados:**
- `server.py` serve **a raiz inteira do repositório** (`DIRECTORY = ".."`, `web/server.py:21`), inclusive `src/`, `assets/` e `build/`. Serve para dev, nunca para online.
- `server.py` manda `Access-Control-Allow-Origin: *` e `Cache-Control: no-store` em tudo (`web/server.py:28-31`). Para dev tudo bem; em produção mata o cache.
- `python:3.9-slim`: o Python 3.9 está em fim de vida (out/2025). Trocar por `3.12-slim`. **[comprovado na tag; EOL é fato externo]**
- `ws_proxy.py` faz `print` **por pacote** nos dois sentidos (`ws_proxy.py:112,132`): log ruidoso e custo de I/O.
- O bind mount do repo inteiro (`.:/app`) em 3 serviços é aceitável em dev, mas no Windows com 22k+ arquivos fica lento.

**Reaproveitável sem mudanças:**
- `docker/builder.Dockerfile` e o serviço `wasm-builder` (build do cliente sem emsdk no host). ✔
- `docker/tests.Dockerfile` + `scripts/docker_run_tests.sh`. ✔
- `web/assets_server.py` como está para dev. Tem proteção básica de traversal com `Path(filename).name` (`assets_server.py:49`). ✔
- `scripts/wz-converter` para gerar NX (recomendo fixar `NO_LIFE_WZ_TO_NX_REF` num commit em vez de `master`). ✔ com ressalva.
- `ws_proxy.py` **só para dev local**. Para online precisa de allowlist (seção 3).

### 2.2 `refs/Cosmic`

| Arquivo | O que faz | Evidência |
|---|---|---|
| `Dockerfile` | multi-stage: `maven:3.9.6-amazoncorretto-21` gera o jar, depois `amazoncorretto:21` roda `java -jar Server.jar` | `Dockerfile:7,25,30,46` |
| | copia `wz/` (≈592 MB), `scripts/` e `config.yaml` para dentro da imagem | `Dockerfile:35-41` |
| | `EXPOSE 8484 7575 7577` (login + 3 canais do mundo 0) | `Dockerfile:45` |
| | **sem `-Xmx`**: a JVM usa o default de 25% da RAM do container | `Dockerfile:46` vs `launch.bat:3` (`-Xmx2048m`) |
| `docker-compose.yml` | `maplestory` (build local) + `db` `mysql:8.4.0` | `docker-compose.yml:3-32` |
| | publica 8484, 7575-7577 **e MySQL 3307** no host | `docker-compose.yml:8-13,29-30` |
| | **root sem senha** (`MYSQL_ALLOW_EMPTY_PASSWORD: yes`) | `docker-compose.yml:27-28` |
| | bind mounts `config.yaml`, `scripts`, `wz` e dados em `./database/docker-db-data` | `docker-compose.yml:15-19,31-32` |
| | `DB_HOST=db` sobrescreve o config | `docker-compose.yml:20-21`, `DatabaseConnection.java:49-51` |
| | `depends_on` sem healthcheck (o Cosmic pode subir antes do MySQL aceitar conexões; o `INIT_CONNECTION_POOL_TIMEOUT: 90` atenua) | `docker-compose.yml:5-6`, `config.yaml:166` |
| `database/` | só contém `docker-db-data/.gitignore` (diretório de dados). **Não há SQL de init**: o schema vem do Liquibase, que roda no boot | `Server.java:873`, `src/main/resources/db/changelog-*.xml`, `pom.xml:103-105` |

**Reaproveitável sem mudanças:** o `Dockerfile` do Cosmic. Ele compila sem Java/Maven no host, o que é exatamente o que precisamos. Ressalvas: (a) o `COPY wz` engorda a imagem em ~600 MB, e se o `wz` for montado por volume fica duplicado; (b) falta `-Xmx`/`JAVA_TOOL_OPTIONS`, que dá para passar por env sem mexer no Dockerfile (`JAVA_TOOL_OPTIONS=-Xmx1536m`). O `docker-compose.yml` do Cosmic **não** deve ser reaproveitado como está: root sem senha, MySQL publicado e `version: '3'` obsoleto.

---

## 3. Proxy WebSocket: destino TCP e redirect de canal

### 3.1 Como o destino é decidido **[comprovado]**

1. O cliente abre `proto://ProxyIP:ProxyPort`. Se `ProxyIP` estiver vazio, usa o hostname do browser; a porta padrão é `8080`. **O protocolo vem de `AssetsServerProtocol`**, a mesma chave dos assets (`src/client/Net/SockInternal.cpp:119-136`; `#define WEB_SOCK_PORT "8080"` em `SockInternal.cpp:19`).
2. Com o socket aberto, a **primeira mensagem** é a string `"host:porta"` (`SockInternal.cpp:193-195`).
3. O proxy lê essa mensagem, faz split em `:` e conecta em `asyncio.open_connection(host, port)` **sem nenhuma validação** (`web/ws_proxy.py:38-67`). Com `IS_DOCKER=true`, `localhost/127.0.0.1/0.0.0.0` vira `WS_PROXY_LOCALHOST_TARGET` (`ws_proxy.py:52-56`).
4. Não há checagem de `Origin`, nem limite de conexões, nem rate limit (`ws_proxy.py:166`).

➡ **É um open relay TCP.** Qualquer página na internet poderia usar o proxy para varrer ou atacar hosts internos (MySQL `db:3306`, metadata do cloud provider etc.). **Não expor sem correção.**

### 3.2 Login e redirect de canal **[comprovado + cadeia provável]**

- Login: o cliente conecta em `MapleStoryServerIp:MapleStoryServerPort`, padrão `127.0.0.1:8484` (`Configuration.h:155,161`; `Session.cpp:109-119`).
- Cosmic: o IP do canal é `config.server.HOST + ":" + porta` (`Channel.java:131-132`, `BASE_PORT=7575`, `Channel.java:78`). No envio, `getInetSocket` troca o host por `LOCALHOST` se o IP remoto começa com `127.`, ou por `LANHOST` se é 10/8, 172.16/12 ou 192.168/16 (`Server.java:321-329`; `IpAddresses.java:12-23`). O resultado vai em `getServerIP` / `getChannelChange` como IPv4 de 4 bytes (`CharSelectedHandler.java:105`, `Client.java:1527`, `ChangeMapHandler.java:194`).
- Atrás do proxy em Docker, o Cosmic vê o IP do container do proxy (172.x), cai em **LAN** e envia **`LANHOST`**, que por padrão é `127.0.0.1` (`config.yaml:199-201`).
- Cliente: `Session::reconnect` → `resolve_channel_address`. Se o endereço for `127.0.0.1`, `0.0.0.0` ou `localhost`, é substituído por `MapleStoryServerIp` (`Session.cpp:31-55,122-134`).
- O cliente abre um **novo WebSocket** no mesmo proxy e manda `127.0.0.1:7575`. O proxy remapeia para `WS_PROXY_LOCALHOST_TARGET`.

**Conclusão:** com `HOST/LANHOST/LOCALHOST = 127.0.0.1` (default), `MapleStoryServerIp` default (`127.0.0.1`) e `WS_PROXY_LOCALHOST_TARGET=cosmic` (nome do serviço na mesma rede Docker), login e troca de canal funcionam **sem alterar código nem `config.yaml`**. **[provável; validar com teste de troca de canal]**

Efeito colateral: o Cosmic enxerga todos os jogadores com o IP do proxy. Bans por IP, `DETERRED_MULTICLIENT` e `USE_IP_VALIDATION` deixam de fazer sentido (hoje estão desligados, `config.yaml:190,215`). Para um grupo de amigos é aceitável.

### 3.3 Solução de rede proposta

**Local (dev):** um único `docker compose` com uma rede interna `backend`. O `ws-proxy` fica nela com `WS_PROXY_LOCALHOST_TARGET=cosmic`. **Nenhuma** porta do Cosmic ou do MySQL publicada (opcional: `127.0.0.1:3307:3306` para usar um cliente SQL).

**Online:** a mesma topologia, mais um patch pequeno (~20 linhas) no proxy, obrigatório antes de expor:
1. **Ignorar o host do cliente**: sempre conectar em `TARGET_HOST` (env, ex.: `cosmic`). Só aceitar a porta se estiver na allowlist `ALLOWED_PORTS=8484,7575-7577`. Qualquer outra coisa fecha a conexão.
2. Checar o header `Origin` contra `ALLOWED_ORIGINS` (o domínio do jogo).
3. Limite de conexões simultâneas por IP (o Caddy passa `X-Forwarded-For`) e timeout para a primeira mensagem.
4. Trocar o `print` por pacote por log em nível DEBUG.

Alternativa sem código: deixar o proxy como está, mas numa rede que só alcança o Cosmic (rede `game` com apenas proxy + cosmic e o MySQL numa rede separada `db`). Isso limita o estrago, mas ainda permite conexões a qualquer porta do container Cosmic e ao gateway. **Não recomendo para online**; o patch de allowlist é barato.

---

## 4. Assets do cliente (NX) e XML do servidor

| Item | Onde | Tamanho | Versionado? | Evidência |
|---|---|---|---|---|
| XML do servidor (`*.wz/` em XML) | `refs/Cosmic/wz/` (16 diretórios `*.wz`, **22.180 arquivos**) | **≈592 MB** (Map 315 MB, Character 186 MB) | **Sim**, rastreado no git do Cosmic (`git ls-files wz` = 22180) | `du -sh`, `Dockerfile:35`, `docker-compose.yml:19` |
| NX do cliente | esperado em `maplestory-wasm/assets/*.nx` | **ausente** no clone; tamanho **não verificado** (v83 + UI v153+, tipicamente na casa de 1–3 GB) | não, está no `.gitignore` (`/assets/`, `/serverAssets/`) | `README.md:51-60`, `.gitignore` |
| WZ originais (entrada do conversor) | `maplestory-wasm/wz/*.wz` → saída `nxFiles/` | n/d | não | `scripts/wz-converter/convert.sh:7`, `container-convert.sh:5-6` |

Busca do assets server: `./`, `assets/`, `serverAssets/`, `wz/`, `data/` (`assets_server.py:52-58`). O cliente guarda os chunks em cache no **IndexedDB** (`src/client/LazyFS/lazyfs.js:3-8,110-140`), então cada jogador baixa cada chunk uma vez só.

**Como montar sem commitar (proposta para o msidle):**
- Pasta `data/` na raiz do msidle, no `.gitignore`, com `data/server-wz/` (XML do Cosmic) e `data/client-nx/` (NX). Os caminhos vêm de env (`SERVER_WZ_DIR`, `CLIENT_NX_DIR`) no `.env`.
- Cosmic: `- ${SERVER_WZ_DIR}:/opt/server/wz:ro`. Para não duplicar 600 MB na imagem, usar um Dockerfile próprio (ou um `.dockerignore` que exclua `wz`) sem o `COPY wz`. O `Dockerfile:35` original copia o `wz`.
- Assets server: `- ${CLIENT_NX_DIR}:/data/assets:ro`, com `--directory /data`.
- No Windows o bind mount de 22k arquivos é lento **[provável]**. Se o boot do Cosmic ficar lento, copiar uma vez para um **volume nomeado** (`docker run --rm -v wz:/dst -v %CD%/data/server-wz:/src alpine cp -a /src/. /dst`).
- Na VPS: `rsync` ou `scp` dos dois diretórios para `/srv/msidle/data/`, uma vez só. Nunca em imagem pública nem no git (são assets com copyright, `README.md:48-49`).

**Futuro (opcional):** o `server.py` já implementa HTTP Range (`web/server.py:34-102`). Se o LazyFS passar a usar `fetch` com Range em vez de WS, o Caddy serve os NX como arquivo estático com cache e ETag, e o `assets-server` Python pode ser eliminado. É mudança de código do cliente, fora do escopo de infra.

---

## 5. Topologias propostas

### 5.1 Local (um `docker compose`)

```
browser ──http://localhost:8000──► web (static: build/ + index.html + config.json)
        ──ws://localhost:8080────► ws-proxy ──tcp──► cosmic:8484/7575-7577 ──► mysql:3306
        ──ws://localhost:8765────► assets (NX ro)
rede "backend" (internal): ws-proxy, cosmic, mysql      rede "edge": web, ws-proxy, assets
```

- Serviços: `web` (pode ser o próprio `server.py` em dev ou o Caddy já em dev, para paridade), `ws-proxy`, `assets`, `cosmic` (build via Dockerfile do Cosmic), `mysql:8.4`, `wasm-builder` (profile `tools`).
- `config.json` de dev: tudo `null` (auto-detect para `localhost`, porta 8080/8765, `ws`).
- `mysql` com healthcheck (`mysqladmin ping`) e `cosmic` com `depends_on: condition: service_healthy`.
- O `config.yaml` do Cosmic é montado a partir de `config/cosmic.config.yaml` (fora do git, gerado de um `.example`).

### 5.2 Online (1 VPS)

```
Internet ─► :80/:443 Caddy (TLS automático Let's Encrypt)
              ├─ jogo.exemplo.com          → file_server /srv/www (JourneyClient.js/.wasm, index.html, config.json)
              ├─ ws.jogo.exemplo.com       → reverse_proxy ws-proxy:8080   (WSS)
              └─ assets.jogo.exemplo.com   → reverse_proxy assets:8765     (WSS)
rede interna "backend" (internal: true): ws-proxy ↔ cosmic ↔ mysql   (nenhuma porta publicada)
```

- **Por que subdomínios:** o cliente gera `wss://IP:PORTA` **sem path** (`SockInternal.cpp:119-136`; `LazyFS.cpp:20`), então não dá para separar proxy e assets por path no mesmo host:porta. Subdomínios na 443 não exigem código e passam por firewalls restritivos.
  `config.json` de produção: `{"AssetsServerProtocol":"wss","ProxyIP":"ws.jogo.exemplo.com","ProxyPort":"443","AssetsServerIP":"assets.jogo.exemplo.com","AssetsServerPort":"443"}`. `MapleStoryServerIp` fica no default, porque o proxy ignora o host.
  Alternativa: mesmo domínio com o Caddy escutando TLS em `:8080` e `:8765`. Funciona, mas obriga a abrir mais portas.
- Atenção: `AssetsServerProtocol` controla **também** o protocolo do proxy de jogo (`SockInternal.cpp:119`). Com HTTPS, ambos **precisam** ser `wss` (mixed content).
- Caddy: o reverse proxy de WebSocket é nativo. Cache longo para `.wasm/.js` só se os nomes forem versionados (hash); `index.html` e `config.json` com `no-cache`. Servir `.wasm` como `application/wasm` (o Caddy já faz) e ligar `encode zstd gzip`.

**É suficiente?** Para 5–10 amigos, sim, desde que se adicionem as peças que faltam:
1. Patch de allowlist/Origin no `ws_proxy.py` (seção 3.3). **Bloqueante.**
2. Senhas reais no MySQL e usuário dedicado `cosmic` (não root).
3. `AUTOMATIC_REGISTER: true` (`config.yaml:187`) cria conta para qualquer login inexistente. Online, desligar e criar as contas manualmente, ou aceitar o risco conscientemente (a URL é privada, mas nada impede descoberta).
4. Pipeline de artefatos: build do WASM no dev (container `wasm-builder`) e depois `rsync` de `build/JourneyClient.{js,wasm}` + `web/index.html` + `config.json` para `/srv/www`. CI é opcional.
5. Healthchecks, rotação de logs, backup (seção 6).

**COOP/COEP:** **não são necessários.** Só servem para liberar `SharedArrayBuffer`, que só é usado com pthreads, e o link do Emscripten **não** tem `-pthread` nem `-sUSE_PTHREADS`/`-sSHARED_MEMORY` (`src/client/CMakeLists.txt:23-44`, com ASYNCIFY e sem threads). O comentário em `web/server.py:4-5,28-29` é legado. Recomendação: **não enviar** COOP/COEP. Com `require-corp`, qualquer recurso cross-origin sem CORP quebraria. Se um dia o build ganhar threads, adicionar `Cross-Origin-Opener-Policy: same-origin` e `Cross-Origin-Embedder-Policy: require-corp` no Caddy (as conexões WebSocket não são afetadas pelo COEP). **[comprovado no CMake; validar no browser checando `crossOriginIsolated` e erros no console]**

---

## 6. Env vars / secrets

| Variável / segredo | Consumidor | Observação |
|---|---|---|
| `MYSQL_ROOT_PASSWORD`, `MYSQL_PASSWORD`, `MYSQL_USER=cosmic`, `MYSQL_DATABASE=cosmic` | mysql | usar a variante `*_FILE` com `secrets:` do compose |
| `DB_HOST` | Cosmic (env sobrescreve o config) | `DatabaseConnection.java:49-51` |
| `DB_USER` / `DB_PASS` | Cosmic | **lidos só do `config.yaml`** (`DatabaseConnection.java:59-60`; `config.yaml:164-165`). Opções: (a) montar um `config.yaml` fora do git com a senha; (b) gerar no start via `envsubst` a partir de um template; (c) patch de 2 linhas para ler `DB_USER`/`DB_PASS` do env, como já é feito com `DB_HOST`. Recomendo (c) quando houver código próprio, e (a) até lá. |
| `JAVA_TOOL_OPTIONS=-Xmx1536m -XX:+UseG1GC` | Cosmic | o Dockerfile não define heap |
| `TARGET_HOST`, `ALLOWED_PORTS`, `ALLOWED_ORIGINS` | ws-proxy (após patch) | substituem `IS_DOCKER`/`WS_PROXY_LOCALHOST_TARGET` |
| `DOMAIN`, `ACME_EMAIL` | Caddy | |
| `SERVER_WZ_DIR`, `CLIENT_NX_DIR` | compose | caminhos dos assets |
| `BACKUP_*` (repo restic/rclone, credenciais B2/S3) | job de backup | |

Regras: `.env` e `secrets/` no `.gitignore`; commitar só `.env.example` e `config.yaml.example`. Na VPS: `chmod 600` e dono root. O GM/admin é criado por SQL manual, nunca por seed versionado.

---

## 7. Backups, logs, monitoramento, firewall

**Backups do MySQL**
- Diário (ex.: 04:00): `docker compose exec -T mysql mysqldump --single-transaction --routines --triggers --events -u root -p"$PW" cosmic | zstd > /srv/msidle/backups/cosmic-$(date +%F).sql.zst`, por **systemd timer** ou cron no host. Alternativa: um container sidecar com cron (ex.: imagem `mysql:8.4` + script).
- Offsite: `restic` (com criptografia e deduplicação) para Backblaze B2, S3 ou Hetzner Storage Box. Retenção de 7 diários, 4 semanais e 6 mensais.
- O Cosmic tem autosave de hora em hora (`config.yaml:237`), então um dump diário mais o shutdown limpo (`SHUTDOWNHOOK: true`) bastam. Para perder menos, rodar o dump a cada 6 h.
- **Teste de restore mensal** num container descartável. Fazer ping em healthchecks.io ao fim do job, para ser alertado quando o backup não rodar.
- Fazer backup também de `config.yaml`, `.env` e `Caddyfile` (sem os dados do Caddy, que se regeneram).

**Logs**
- Docker `logging: driver json-file, options: max-size: 10m, max-file: 5` em todos os serviços.
- Cosmic grava em `logs/` relativo a `/opt/server` (`log4j2.xml:16-18,34-46`). Montar `/opt/server/logs` num volume, senão os logs se perdem a cada recriação do container. Os logs de trade e de pacotes monitorados ficam lá.
- Proxy: remover o log por pacote (`ws_proxy.py:112,132`).
- Caddy: access log em JSON com rotação nativa.

**Monitoramento mínimo**
- Healthchecks Docker: MySQL `mysqladmin ping`; Cosmic com teste TCP em `8484`; proxy e assets com teste TCP na porta.
- Uptime externo gratuito (UptimeRobot ou Uptime Kuma) em `https://jogo...` e no handshake WSS.
- `docker stats` e alerta de disco (backups + logs) ≥ 80%. Opcional: Netdata. Prometheus/Grafana não se justificam para este tamanho.

**Firewall (VPS)**
- `ufw default deny incoming`; liberar `22/tcp` (só chave SSH; root login e senha desligados; opcional limitar por IP), `80/tcp`, `443/tcp` (e `443/udp` para HTTP/3, opcional).
- **Cuidado:** portas publicadas pelo Docker **contornam o ufw** (regras iptables próprias). Por isso Cosmic e MySQL **não podem ter `ports:`**. Se precisar de acesso ao DB, publicar só em `127.0.0.1:3307` e usar túnel SSH.
- `fail2ban` no SSH. Atualizações automáticas (`unattended-upgrades`).
- Snapshots do provedor (semanais) como segunda linha de defesa.

---

## 8. Requisitos de VPS e custo

| Componente | RAM estimada | Base |
|---|---|---|
| Cosmic (JVM, heap 1–1,5 GB + metaspace/GraalJS/threads) | 1,5–2,2 GB | `launch.bat:3` sugere `-Xmx2048m`; 5–10 jogadores ficam bem abaixo de `CHANNEL_LOAD: 100` (`config.yaml:172`) **[provável]** |
| MySQL 8.4 (`innodb_buffer_pool_size=256M`, `performance_schema=OFF`) | 0,4–0,6 GB | **[provável]** |
| ws-proxy + assets (Python) | 0,1–0,2 GB | |
| Caddy | <0,1 GB | |
| SO + Docker | 0,4–0,5 GB | |
| **Total** | **≈2,6–3,6 GB** | |

- **Mínimo:** 2 vCPU, **4 GB RAM** (com swap de 2 GB e heap limitado a 1,5 GB). **Confortável:** 2–4 vCPU, **8 GB**.
- **Disco:** ≥40 GB SSD (WZ XML 0,6 GB + NX ~1–3 GB + imagens Docker ~2 GB + DB pequeno + backups locais).
- **Banda:** o download inicial de NX por jogador (até alguns GB, depois fica no cache IndexedDB) é o maior consumo. O tráfego de jogo é desprezível.
- **Custo aproximado/mês [não verificado, preços variam]:** Hetzner CX22 (2 vCPU/4 GB) ~€4–5; Hetzner CX32 ou CPX31 (4 vCPU/8 GB) ~€7–15; Contabo VPS S (8 GB) ~€5–7; DigitalOcean/Linode 4 GB ~US$24. Backup offsite (B2, poucos GB) < US$1. Domínio ~US$10–15/ano. **Estimativa: €5–10/mês no total.**
- Oracle Cloud Free Tier (ARM Ampere) pode sair de graça, mas exige imagens arm64 (as bases `maven`/`amazoncorretto`/`mysql` são multi-arch **[provável]**). A disponibilidade de capacidade é instável.

---

## 9. Riscos

| # | Risco | Severidade | Mitigação |
|---|---|---|---|
| R1 | Proxy WS é open relay (`ws_proxy.py:38-67`) | **Alta** | Patch com allowlist/destino fixo + Origin antes de qualquer exposição |
| R2 | MySQL root sem senha e publicado (`Cosmic/docker-compose.yml:27-30`) | **Alta** | Compose próprio, senhas por secrets, sem `ports` |
| R3 | `server.py` expõe o repo inteiro (`web/server.py:21`) | Média | Online só com Caddy servindo `/srv/www` |
| R4 | `AUTOMATIC_REGISTER: true` (`config.yaml:187`) | Média | Desligar online |
| R5 | Assets com copyright em imagem ou repo | Média (legal) | Só volumes, `.gitignore` e imagens privadas |
| R6 | Docker contorna o ufw | Média | Não publicar portas internas |
| R7 | Redirect de canal depende de `LANHOST=127.0.0.1` e do remapeamento do proxy | Média (funcional) | Teste de troca de canal na Fase 1; documentar em `docs/decisions/` |
| R8 | Conversor WZ→NX clona `master` de terceiro (`container-convert.sh:12-13`) | Baixa | Fixar commit |
| R9 | Sem `-Xmx`, a JVM pode ser morta por OOM em VPS de 4 GB | Média | `JAVA_TOOL_OPTIONS` + `mem_limit` |
| R10 | Imagem `python:3.9` em EOL | Baixa | `python:3.12-slim` |

---

## 10. Recomendações (ordem sugerida)

1. **Fase 1 (local):** criar `docker-compose.yml` único no msidle com `cosmic` (Dockerfile do Cosmic, sem `COPY wz`, `wz` por volume), `mysql:8.4` com senha e healthcheck, `ws-proxy` com `IS_DOCKER=true` e `WS_PROXY_LOCALHOST_TARGET=cosmic`, `assets`, `web` e `wasm-builder` (profile tools). Redes `edge` e `backend` (`internal: true`). Validar login → seleção de personagem → **troca de canal**.
2. Criar `.env.example`, `config/cosmic.config.yaml.example` e `data/` no `.gitignore`.
3. Patch do `ws_proxy.py` (allowlist, Origin, logs) e bump para `python:3.12-slim`.
4. **Fase online:** VPS de 4–8 GB, Caddy com 3 hosts (raiz, `ws.`, `assets.`), `config.json` de produção com `wss`/`443`, ufw + fail2ban, backup restic + healthchecks.io, `AUTOMATIC_REGISTER: false`.
5. Registrar como ADRs em `docs/decisions/`: (a) a estratégia de rede do redirect de canal; (b) subdomínios vs portas; (c) a ausência de COOP/COEP.
6. Opcional depois: LazyFS via HTTP Range, para servir NX como estático pelo Caddy e aposentar o `assets_server.py`.
