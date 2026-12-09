# msidle — Relatório consolidado da Fase 0

- **Data:** 2026-12-09
- **Autor:** Tech Lead / Arquiteto (consolidação dos relatórios `docs/audit/01` a `05`)
- **Estado:** Fase 0 concluída. **Nada foi implementado nem executado.** Tudo aqui vem de leitura de código e documentação.
- **Commits de referência:** `maplestory-wasm` `9eef4c7` (2026-09-23), `Cosmic` `fec53bc77` (2026-02-03).
- **Legenda:** **[C]** comprovado no código ou config · **[P]** provável (inferência forte) · **[NV]** não verificado (precisa executar).

---

## 1. Objetivo e premissas

- **Objetivo:** MapleStory v83 jogável no navegador. Primeiro solo local (Windows 11 + Docker Desktop), depois um grupo de 5 a 10 amigos online.
- **Restrição dura:** os amigos **não instalam nada**, só abrem um link HTTPS. VPN (Tailscale/WireGuard) fica restrita à administração e não é solução para jogadores.
- **Não é um jogo "idle".** O nome da pasta é `msidle`, mas o alvo é o v83 normal. Congelamento em aba de fundo e falta de reconexão contam como riscos de UX, não como bloqueios.
- **Stack:** C++/Emscripten/WASM (cliente), Java (Cosmic), Python (proxy WS e serviço de assets), MySQL, Docker Compose, Caddy na borda. Sem React, Node ou TypeScript.
- **Correção da premissa do usuário:** o pedido diz "Java 8", mas o Cosmic **exige Java 21** [C] (`pom.xml:47`, `Dockerfile:7,30`, uso de `record` em `net/ChannelDependencies.java:8`). Ele não compila em Java 8. Ver [ADR-002](decisions/ADR-002-java-21.md).
- **Host:** nada de Java, Maven, emsdk ou MySQL instalado. **Tudo roda em containers.**

---

## 2. Estado real do `maplestory-wasm` (cliente)

| Aspecto | Situação | Confiança |
|---|---|---|
| Origem | Port Emscripten da linhagem JourneyClient (→ HeavenClient/LibreMaple), C++17, AGPL-3.0 | [C] |
| Build | Emscripten **4.0.21** fixado (CI + `emscripten/emsdk:4.0.21`); dispensa emsdk no host via `docker compose run wasm-builder` | [C] código; [NV] no Windows |
| Runtime | WebGL2 + Asyncify, **sem pthreads**, portanto **COOP/COEP desnecessários** (as flags de link em `src/client/CMakeLists.txt:23-44` não têm `-pthread`; o `-pthread` da linha 52 é do ramo nativo Linux) | [C] |
| Assets | Lê **só NX** (15 arquivos + `UI_83.nx` para o Cash Shop). `UI.nx` precisa ser **v153+/v154+** (o código checa um nó em `NxFiles.cpp:81-90`; o README diz "v153+") | [C] |
| Carga de assets | LazyFS: chunks de 2 MiB pedidos por **WebSocket** a `assets_server.py`, com cache em IndexedDB | [C] |
| Rede de jogo | Abre `ws(s)://host:porta` **sem path** e manda `"host:porta"` como 1ª mensagem; o proxy conecta onde for pedido | [C] |
| Funcionalidades | Login, criação/seleção de personagem, mapas, combate, skills, NPC, lojas, quests, party, storage, cash shop básico | [P] (código e commits; nada executado) |
| Ausente | Trocas entre jogadores, minirooms, guild, buddy, pets/montaria completos | [NV] |
| Problemas | Proxy é open relay; `server.py` serve a raiz do repo; cache JS sem limite e até 320 MiB/NX no heap; sem invalidação de cache (#93); congela em aba de fundo (#23); sem reconexão; fontes Arial proprietárias embutidas | [C] |
| Saúde do projeto | Bus factor 1, rajadas (63 commits em mar/26, nenhum em mai–ago/26), PRs sem revisão | [C] |

**Integração com Cosmic:** existe no código (ajustes de protocolo, docs de 4300 linhas), mas **não há pin de versão do Cosmic nem compose que o inclua** [C]. Nunca foi testada por nós [NV].

## 3. Estado real do Cosmic (servidor)

| Aspecto | Situação | Confiança |
|---|---|---|
| Plataforma | **Java 21**, Netty 4.2.2, MySQL 8 (compose usa `mysql:8.4.0`), Liquibase cria o schema no boot | [C] |
| Rede | Login em **8484** (fixo no código), canais em `7575 + (canal-1) + mundo*100`. Com 1 mundo × 3 canais: 7575–7577 | [C] |
| Redirect | `SERVER_IP`/`CHANGE_CHANNEL` levam **IPv4 de 4 bytes + porta**, escolhido entre `HOST`/`LANHOST`/`LOCALHOST` pelo IP remoto | [C] |
| Protocolo | v83 GMS, AES-OFB com chave pública + Shanda. Isso é ofuscação, não proteção: a senha viaja efetivamente em claro, logo **WSS é obrigatório** | [C] |
| Defaults inseguros | MySQL `root` sem senha publicado em 3307; conta `admin/admin` gm=6 semeada; `AUTOMATIC_REGISTER: true`; lockout por conta inoperante (`DETERRED_MULTICLIENT: false` + bug ms/s em `LoginStorage.java:43`); fallback "pass-the-hash" (`Client.java:683`); PIN/PIC em texto puro | [C] |
| Sessão | **#355**: o canal aceita o `cid` enviado pelo cliente durante a transição, sem token. A mitigação por IP (`USE_IP_VALIDATION`) é anulada pelo proxy | [C] |
| Multi-jogador atrás de proxy | HWID da transição login→canal é guardado **por IP remoto** (`SessionCoordinator.pickLoginSessionHwid`). Dois logins simultâneos atrás do mesmo IP podem fazer o segundo ser desconectado | [C] código; [P] efeito |
| Comandos | `@mobskill`, `@loot`, `@gachalist` registrados com **rank 0** (`CommandsExecutor.java:424-426`) | [C] |
| Integridade | Dano e movimento decididos pelo cliente (só alertas); dupes abertos #223, #273, #220 | [C] |
| Dados `wz/` | 592 MB, 22 180 XML **versionados no git upstream**, derivados de dados da Nexon e customizados | [C] |
| Saúde do projeto | Bus factor 1; último commit 2026-02-03; README declara servidor público como *non-goal* | [C] |

## 4. Compatibilidade cliente × servidor

| Item | Status |
|---|---|
| Versão 83, locale 8, cifra AES+Shanda | **Comprovado** (`ServerConstants.java:6` × `Cryptography.cpp:61`) |
| Leitura do `SERVER_IP` (skip 2 + IPv4 + porta) | **Comprovado** (`PacketCreator.java:854-863` × `LoginHandlers.cpp:247-259`) |
| Pacote de login (login, senha, 6 bytes, HWID de 4 bytes zerados) | **Comprovado** no formato (`LoginPackets.h:39-49` × `LoginPasswordHandler.java:70-76`). O HWID é **sempre zero** |
| Redirect de canal atrás do proxy em rede Docker única | **Provável**: Cosmic anuncia `127.0.0.1:757x`, cliente reescreve loopback, proxy remapeia para `cosmic`. Validar na Fase 1 |
| Paridade completa de opcodes (Cash Shop, MTS etc.) | **Não verificado** |
| Conteúdo dos dados (IDs de itens/NPC/mapas) entre `wz/` customizado do servidor e NX do cliente | **Não verificado**. Risco real de divergência |
| Commit do Cosmic com que o cliente foi testado upstream | **Desconhecido** |
| Desempenho, memória, tamanho do `.wasm` | **Não verificado** |

## 5. Demais projetos

- **Maplewright** (Rust/wgpu, AGPL, 1 commit público, alpha): **só referência**. Aproveitar duas ideias: (1) proxy "cano burro" com host fixo e allowlist de portas; (2) `wsprobe`, smoke test headless login→canal, a ser reescrito em Python.
- **OpenStory** (fork HeavenClient, parado desde 2020, Windows-only): referência pontual de UI ou quests, se necessário.
- **maple-rs** (sem licença): **não copiar código**.

---

## 6. Contradições entre relatórios e como foram resolvidas

| # | Contradição | Resolução | Evidência |
|---|---|---|---|
| 1 | 04 diz que COOP/COEP são "necessários"; 01 e 03 dizem que não | **Não são necessários.** O build WASM não usa pthreads | `CMakeLists.txt:23-44` (link Emscripten sem `-pthread`; o da linha 52 é do ramo nativo). Validar `crossOriginIsolated` no navegador na Fase 1 |
| 2 | 04 propõe `reverse_proxy /ws` por path; 03 diz que o cliente não usa path | **Subdomínios** (`ws.` e `assets.`) na 443, sem mudar o código | `SockInternal.cpp:119-136`, `LazyFS.cpp:20` montam `proto://host:porta` |
| 3 | 04 sugere Tailscale/VPN para a fase de protótipo com amigos | **Rejeitado para jogadores** (restrição "não instalar nada"). VPN só para admin | Requisito do usuário |
| 4 | 04 recomenda HTTP Range + cache para assets; 01/03 tratam como futuro | Manter o **serviço de assets WS endurecido** até a Fase 4. Migrar para HTTP Range exige mudar o cliente | `lazyfs.js` usa WS |
| 5 | 01 pede `UI.nx` v154+; 02 diz que o servidor exige WZ **customizados** do Cosmic-client | Não é contradição, são camadas distintas. Servidor: XML do `wz/` do Cosmic. Cliente: NX de WZ v83 legais + `UI` v153+ + `UI_83`. O **alinhamento de IDs** entre os dois vira tarefa de verificação (1.9) | README do Cosmic "WZ files"; `NxFiles.cpp:81-90` |
| 6 | 02: sessão fecha após ">4 tentativas"; 04: "5 tentativas" | Código: `loginattempt++` e depois `> 4`, então a **5ª tentativa** é recusada. Irrelevante: zera ao reconectar | `Client.java:643-648` |
| 7 | 01 descreve a linhagem JourneyClient/LibreMaple; 02 fala em HeavenClient | Ambas: JourneyClient é a raiz e HeavenClient/LibreMaple são forks. O protocolo foi alinhado ao HeavenMS/Cosmic | `NxFiles.cpp:1-17`; `Client.java:633` |
| 8 | 01 trata o congelamento em aba de fundo como "grave para idle" | O projeto **não é idle**. Fica como risco de UX na Fase 4 | Requisito do usuário |
| 9 | 02 propõe PROXY protocol como solução principal; 03 diz que o IP do proxy é aceitável para amigos | **Token de transição (#355) na Fase 2**, que também tira o HWID da transição do mapa por IP. **PROXY protocol na Fase 3** (logs e ban por IP real). Rate limit por IP real já fica no proxy (via `X-Forwarded-For` do Caddy) | `SessionCoordinator.java:319-329`; ver [ADR-004](decisions/ADR-004-proxy-ws-e-redirect-de-canal.md) |
| 10 | 02 sugere "registro controlado pelo backend web do msidle"; 03 sugere contas manuais | **Contas criadas pelo admin via script**, sem portal web | [ADR-007](decisions/ADR-007-contas-e-autenticacao.md) |
| 11 | 04 lista `@gachalist` no checklist, mas a tabela G-01 só cita `@mobskill`/`@loot` como danosos | Rebaixar **`@mobskill` e `@loot`**. `@gachalist` parece só de leitura; confirmar ao implementar | `CommandsExecutor.java:424-426` |

---

## 7. Stack definitiva

| Camada | Componente | Versão / pin | Onde roda |
|---|---|---|---|
| Cliente | Fork de `maplestory-wasm` | base `9eef4c7`, branch `msidle` | navegador |
| Toolchain cliente | Emscripten | **4.0.21** (`emscripten/emsdk:4.0.21`) | container `wasm-builder` |
| Linguagem cliente | C++17, CMake ≥3.8 | — | container |
| Servidor | Fork do Cosmic | base `fec53bc77`, branch `msidle` | container `cosmic` |
| Runtime servidor | **Java 21** (Amazon Corretto 21) | tag `amazoncorretto:21`, digest fixado | container |
| Build servidor | Maven 3.9.x (`maven:3.9.6-amazoncorretto-21`) | digest fixado | estágio de build |
| Banco | **MySQL 8.4 LTS** | `mysql:8.4` (último patch 8.4.x no momento da implementação), digest fixado | container `mysql`, rede interna |
| Proxy de jogo | `ws_proxy.py` (do fork do cliente), endurecido | Python **3.12-slim**, `websockets==12.0` | container `ws-proxy` |
| Assets | `assets_server.py` (do fork), endurecido | Python 3.12-slim | container `assets` |
| Borda / estáticos | **Caddy 2** (TLS automático online; HTTP local) | `caddy:2`, digest fixado | container `caddy` |
| Conversão de assets | NoLifeWzToNx (via `scripts/wz-converter`) | **commit fixado** (a definir na tarefa 1.8) | container, uso pontual |
| Orquestração | Docker Compose v2 (Docker Desktop no Windows; Docker Engine na VPS) | — | host |
| VPS | Ubuntu 24.04 LTS, ufw, fail2ban, unattended-upgrades | — | Fase 3 |
| Backups | `mysqldump` + `zstd` + **restic** para storage offsite | — | Fase 3 |
| Scripts de operação | Python 3.12 executado **dentro de container** (mesmo comportamento no Windows e na VPS) | — | — |

**Fora da stack:** `web/server.py` e `server_fast.py` (substituídos por Caddy), React/Node/TS, Rust (Maplewright), VPN para jogadores.

---

## 8. Arquitetura

### 8.1 Repositórios

```
msidle/                         (repo de orquestração, público)
├── README.md
├── compose.yaml                (local)
├── compose.prod.yaml           (override online, Fase 3)
├── .env.example                (sem segredos)
├── infra/
│   ├── caddy/Caddyfile.dev, Caddyfile.prod
│   ├── cosmic/Dockerfile       (sem COPY wz), config.yaml.example
│   └── mysql/                  (conf mínima: buffer pool, performance_schema off)
├── scripts/                    (Python: contas, backup, verificação de assets)
├── vendor/
│   ├── maplestory-wasm/        (submodule → fork público, commit fixado)
│   └── cosmic/                 (submodule → fork público, commit fixado)
├── data/                       (NO .gitignore: server-wz/, client-nx/, wz-src/, config/)
├── docs/ (audit/, decisions/, 00-fase0-relatorio.md)
└── refs/                       (NO .gitignore: clones de leitura)
```

### 8.2 Local (Fase 1–2)

- Um único `compose.yaml`. Redes: `edge` (caddy, ws-proxy, assets) e `backend` com `internal: true` (ws-proxy, cosmic, mysql).
- Portas publicadas **só em 127.0.0.1**: 8000 (Caddy, estáticos), 8080 (proxy WS), 8765 (assets WS). Cosmic e MySQL **sem portas publicadas**.
- `config.json` do cliente: tudo `null` (auto-detecta `localhost`, `ws`).
- O proxy da Fase 1 é o upstream, com `IS_DOCKER=true` e `WS_PROXY_LOCALHOST_TARGET=cosmic`, preso a 127.0.0.1. A versão endurecida entra na Fase 2.

### 8.3 Online (Fase 3)

- 1 VPS (2 vCPU / 4 GB mínimo, 8 GB confortável). ufw permite 22/80/443. SSH só com chave.
- Caddy com TLS automático e três nomes: `jogo.dominio` (estáticos), `ws.jogo.dominio` (WSS → ws-proxy:8080), `assets.jogo.dominio` (WSS → assets:8765).
- `config.json` de produção: `AssetsServerProtocol: "wss"` (controla **também** o protocolo do proxy de jogo), `ProxyIP: "ws.jogo.dominio"`, `ProxyPort: "443"`, `AssetsServerIP: "assets.jogo.dominio"`, `AssetsServerPort: "443"`.
- Cosmic e MySQL só na rede `backend`. Portas publicadas pelo Docker **contornam o ufw**, por isso nenhum serviço interno tem `ports:`.

### 8.4 Diagrama de comunicação — local

```mermaid
flowchart LR
    subgraph HOST["Windows 11 + Docker Desktop"]
        B["Navegador<br/>JourneyClient.wasm"]
        subgraph EDGE["rede edge"]
            C["caddy<br/>127.0.0.1:8000<br/>estaticos"]
            P["ws-proxy<br/>127.0.0.1:8080"]
            A["assets<br/>127.0.0.1:8765"]
        end
        subgraph BACK["rede backend (internal)"]
            S["cosmic<br/>login 8484<br/>canais 7575-7577"]
            M[("mysql 8.4<br/>3306")]
        end
        D[/"data/ (fora do git)<br/>client-nx, server-wz"/]
    end
    B -- "HTTP index.html, .js, .wasm, config.json" --> C
    B -- "WS 1a msg host:porta" --> P
    B -- "WS chunks NX" --> A
    P -- "TCP cosmic:8484 / 757x" --> S
    S -- "JDBC" --> M
    A -. "somente leitura" .- D
    S -. "somente leitura" .- D
```

### 8.5 Diagrama de comunicação — online

```mermaid
flowchart LR
    F["Navegador dos amigos<br/>(nada instalado)"]
    subgraph VPS["VPS Ubuntu 24.04 — ufw: 22, 80, 443"]
        C["caddy :443 / :80<br/>TLS automatico"]
        subgraph EDGE["rede edge"]
            P["ws-proxy :8080<br/>destino fixo + allowlist<br/>Origin + limites"]
            A["assets :8765<br/>allowlist .nx + limites"]
        end
        subgraph BACK["rede backend (internal, sem ports)"]
            S["cosmic<br/>8484, 7575-7577"]
            M[("mysql 8.4")]
        end
        K["backup: mysqldump + restic"]
    end
    O[("storage offsite")]
    ADM["Admin<br/>SSH com chave (VPN opcional)"]
    F -- "HTTPS jogo.dominio" --> C
    F -- "WSS ws.jogo.dominio" --> C
    F -- "WSS assets.jogo.dominio" --> C
    C -- "WS" --> P
    C -- "WS" --> A
    W[/"/srv/www<br/>js, wasm, index.html"/]
    C -- "file_server" --> W
    P -- "TCP so portas 8484, 7575-7577" --> S
    S -- "JDBC usuario cosmic" --> M
    K -- "dump diario" --> M
    K -- "criptografado" --> O
    ADM -- "SSH 22" --> VPS
```

### 8.6 Sequência login → canal (com o modelo decidido)

```mermaid
sequenceDiagram
    participant B as Navegador
    participant P as ws-proxy
    participant L as Cosmic login 8484
    participant Ch as Cosmic canal 7575
    B->>P: WSS abre + "127.0.0.1:8484"
    P->>P: ignora host, valida porta na allowlist
    P->>L: TCP cosmic:8484
    B->>L: login, senha (via proxy)
    L-->>B: lista de mundos/personagens
    B->>L: seleciona personagem
    L-->>B: SERVER_IP 127.0.0.1:7575 + cid (+ token, Fase 2)
    B->>P: novo WSS + "127.0.0.1:7575"
    P->>Ch: TCP cosmic:7575
    B->>Ch: PLAYER_LOGGEDIN cid (+ token, Fase 2)
    Ch-->>B: entra no mapa
```

---

## 9. Dependências

**No host Windows:** Docker Desktop (backend WSL2), Git (com Git Bash) e editor. Configurar `core.autocrlf=input` ou `.gitattributes` com `eol=lf` para scripts. **Nada mais.**

**Imagens Docker:** `emscripten/emsdk:4.0.21`, `maven:3.9.6-amazoncorretto-21`, `amazoncorretto:21`, `mysql:8.4`, `python:3.12-slim`, `caddy:2`, `debian` (conversor). Todas fixadas por digest na Fase 2.

**Bibliotecas:** cliente vendorizado (freetype, zlib, lz4, stb_vorbis, NoLifeNx); Cosmic via Maven (Netty 4.2.x, mysql-connector-j 9.x, HikariCP 6.3, Liquibase 4.32, Log4j 2.25, GraalVM JS); Python `websockets==12.0`.

**Externas (usuário):** arquivos WZ v83 obtidos **legalmente**, mais `UI.wz` v153+ (ou NX equivalentes). Na Fase 3: conta GitHub (forks públicos), domínio, VPS e storage offsite.

---

## 10. Riscos

| # | Risco | Tipo | Severidade | Mitigação | Fase |
|---|---|---|---|---|---|
| R1 | **Assets proprietários:** o usuário precisa obter WZ v83 + UI v153+ legalmente; servir NX online é distribuição de conteúdo da Nexon (exposição a takedown) | Legal | **Alta (bloqueio da Fase 1 completa)** | Responsabilidade do usuário; zero assets em git e imagens; domínio sem "MapleStory"; acesso só para amigos; avaliação jurídica própria se houver dúvida | 1 e 3 |
| R2 | Proxy WS é **open relay** (SSRF para MySQL, metadados de nuvem, terceiros) | Segurança | **Crítica** | Destino fixo, allowlist de portas, Origin, limites e timeouts; local preso em 127.0.0.1 | 2 |
| R3 | **#355** sequestro de personagem na troca de canal; IP e HWID colapsados atrás do proxy | Segurança | **Crítica** | Token de transição aleatório e de uso único (fork do Cosmic + fork do cliente) | 2 |
| R4 | Defaults do Cosmic (root sem senha, `admin/admin` gm6, auto-registro, sem lockout, pass-the-hash, comandos @ rank 0) | Segurança | **Crítica** | [ADR-008](decisions/ADR-008-hardening-minimo-antes-de-expor.md) | 1 (parte) e 2 |
| R5 | **Desalinhamento de dados** servidor (`wz/` customizado) × cliente (NX v83 + UI v153+ + UI_83); conversor lossy e não fixado | Técnico | Alta | Conversor com commit fixo, manifesto sha256, relatório de bitmaps substituídos, script de comparação de IDs | 1 |
| R6 | **Bus factor 1** nos dois upstreams; manutenção de dois forks (C++ e Java) por quem aprende JS/TS | Operacional | Alta | Forks com diffs pequenos e documentados; patches numerados; mudanças mínimas; PRs upstream quando fizer sentido | contínuo |
| R7 | Memória do cliente sem limite (cache JS + até 320 MiB/NX no heap) → OOM em sessão longa | Técnico | Média | Medir na Fase 1; `MAXIMUM_MEMORY` e despejo do cache na Fase 4 | 1 (medir) / 4 |
| R8 | Congelamento em aba de fundo (#23) e ausência de reconexão | UX | Média | Documentar para os amigos; tratar `visibilitychange` e tela de reconexão | 4 |
| R9 | Dupes abertos (#223 merchant, #273 Fredrick, #220) e dano/movimento decididos pelo cliente | Integridade | Média (amigos de confiança) | Desativar Hired Merchant/Fredrick na Fase 2; clamp de dano na Fase 4 | 2 / 4 |
| R10 | Perda de progresso: autosave a cada 1 h; saves assíncronos na troca de canal; crash ou deadlock | Operacional | Média | Shutdown limpo, backups diários e restore testado; avaliar autosave de 15 min | 3 / 4 |
| R11 | Docker publica portas contornando o ufw | Segurança | Média | Nenhum `ports:` em serviços internos; scan externo como critério | 3 |
| R12 | Bind mount de `D:\` lento no Docker Desktop (22k XML, build C++); `-j36` estoura RAM; CRLF quebra scripts | Operacional | Média | Volume nomeado para `wz`; `--jobs 4`; `.gitattributes` LF; mover para WSL2 se o build for lento | 1 |
| R13 | AGPL §13: obrigação de oferecer o fonte do cliente e do servidor modificados | Legal | Média | Forks públicos, link "Código-fonte" na página com o commit em produção | 2 |
| R14 | Fontes Arial proprietárias embutidas no bundle | Legal | Baixa/Média | Trocar por Liberation Sans | 2 |
| R15 | Compatibilidade de GPU (Mesa/AMD, PR #161) | Técnico | Baixa | Aplicar o patch `highp` no fork se algum amigo tiver o problema | 4 |
| R16 | Dependências desatualizadas (Netty 4.2.2, `mysql:8.4.0`, Python 3.9 EOL, GraalVM descasado) | Segurança | Baixa/Média | Bump e `pip-audit`/dependency-check | 2 |
| R17 | Custo e esforço de VPS/domínio | Operacional | Baixa | ~€5–10/mês [NV]; 4 GB com `-Xmx1536m` | 3 |

---

## 11. Roadmap revisado

Cada tarefa é pequena e tem um critério de conclusão verificável. ⛔ marca dependência dos assets legais (R1).

**Correspondência com as fases do pedido original:** "Ambiente local" = tarefas 1.1–1.7 · "Primeiro gameplay" = 1.8–1.11 · "Estabilidade e multiplayer" = Fase 2 (o endurecimento entrou aqui porque o bug #355 e o IP/HWID colapsado atrás do proxy quebram justamente o multiplayer) · "Publicação online" = Fase 3 · Fase 4 é nova (UX e integridade, após amigos jogando).

### Fase 1 — Solo local (Windows + Docker Desktop)

| # | Tarefa | Critério de conclusão |
|---|---|---|
| 1.1 | **Build do cliente WASM em Docker** a partir de `9eef4c7` (ver §12) | `JourneyClient.js` e `.wasm` gerados; tamanhos e sha256 anotados em `docs/notes/build-cliente.md`; comando reproduzível em PowerShell |
| 1.2 | Inicializar o repo `msidle`: `git init`, `.gitignore` (`data/`, `refs/`, `.env`, `secrets/`), `.gitattributes` (LF), estrutura de pastas da §8.1, `.env.example` | `git check-ignore data/x.nx .env` confirma os dois; `git status` limpo após o 1º commit |
| 1.3 | Forks públicos no GitHub (ação do usuário) + submodules em `vendor/` fixados em `9eef4c7` e `fec53bc77`, branch `msidle` | `git submodule status` mostra exatamente os dois commits |
| 1.4 | No fork do Cosmic: `git rm -r wz` na branch `msidle`; script `scripts/extract_server_wz.py` extrai `wz/` do commit upstream fixado para `data/server-wz/` (ver [ADR-003](decisions/ADR-003-repositorios-forks-submodules-agpl.md)) | `data/server-wz/` com 16 pastas `.wz` e 22 180 arquivos; árvore do fork sem `wz/` |
| 1.5 | `infra/cosmic/Dockerfile` (multi-stage, Java 21, sem `COPY wz`) + `mysql:8.4` com senha, usuário `cosmic` e healthcheck + `config.yaml` gerado em `data/config/` (fora do git) | `docker compose up` → log "Cosmic is now online"; tabelas criadas pelo Liquibase; `docker compose ps` sem portas publicadas para cosmic/mysql |
| 1.6 | Já no local: `AUTOMATIC_REGISTER: false`, remover `admin/admin`, script `scripts/create_account.py` (bcrypt custo 12, senha aleatória) | `SELECT name, gm FROM accounts` mostra só as contas criadas pelo script |
| 1.7 | Caddy local (`127.0.0.1:8000`) servindo só `dist/` (build + `index.html` + `config.json`); ws-proxy upstream em Python 3.12 (`WS_PROXY_LOCALHOST_TARGET=cosmic`, 127.0.0.1:8080); assets em 127.0.0.1:8765 lendo `data/client-nx` | Página carrega sem 404; `crossOriginIsolated === false` sem erro; sem NX, o cliente mostra o erro esperado `MISSING_FILE` |
| 1.8 ⛔ | Pipeline WZ→NX: fixar o commit do NoLifeWzToNx; converter em Docker; gerar manifesto sha256; registrar quantos bitmaps foram substituídos por blocos vazios | 15 NX + `UI_83.nx` em `data/client-nx/`; `manifest.json`; log de substituições salvo |
| 1.9 ⛔ | Script de verificação de alinhamento: comparar IDs de itens, NPCs e mapas (String) entre `data/server-wz` e os NX | Relatório em `docs/notes/alinhamento-dados.md` com divergências listadas (mesmo que zero) |
| 1.10 ⛔ | Teste ponta a ponta: login → criar personagem → mapa → matar mob → NPC/loja → **trocar de canal** → Cash Shop entrar/sair → relogar e checar persistência | Checklist preenchido com prints e trechos de log |
| 1.11 ⛔ | Medições: tamanho do `.wasm`, tempo do primeiro load, heap após 30 min, volume baixado de NX | Números anotados em `docs/notes/medicoes-fase1.md` |

### Fase 2 — Endurecimento (ainda local)

| # | Tarefa | Critério de conclusão |
|---|---|---|
| 2.1 | Smoke test headless em Python (inspirado no `wsprobe`): handshake, login, lista de mundos e personagens, seleção, migração de canal via proxy | `docker compose run --rm smoke` retorna 0 com o stack de pé |
| 2.2 | Proxy endurecido no fork do cliente: host fixo `TARGET_HOST`, `ALLOWED_PORTS`, `ALLOWED_ORIGINS`, limite por IP real (XFF só do Caddy), timeouts (1ª msg 5 s, connect 5 s, idle), sem log por pacote | Testes: porta 3306 → conexão fechada; Origin estranho → 403; 21ª conexão do mesmo IP recusada; smoke 2.1 passa |
| 2.3 | Assets endurecido: só `*.nx` de `/data/nx`, `chunk_size` fixo, teto de chunks por pedido, `max_size` pequeno, Origin, erro genérico | Pedir `config.json` ou `chunk_size` gigante → recusado; jogo carrega normalmente |
| 2.4 | **Token de transição (#355)** no fork do Cosmic + cliente: aleatório, uso único, TTL ≤ 30 s, guardado com `cid`/conta/HWID (substitui o mapa por IP) | Teste: `PLAYER_LOGGEDIN` com `cid` alheio e sem token → desconecta; 2 clientes trocando de canal ao mesmo tempo → ambos entram |
| 2.5 | Lockout por conta independente de `DETERRED_MULTICLIENT`, corrigir segundos×ms; remover fallback texto puro/SHA (pass-the-hash); `return` após falha de `tryacquireClient()` | Teste: após N falhas a conta fica bloqueada mesmo reconectando; enviar o hash como senha falha |
| 2.6 | `@mobskill` e `@loot` para rank GM 2+; `BYPASS_PIN/PIC_EXPIRATION: 0` | Jogador comum recebe comando desconhecido |
| 2.7 | Desativar Hired Merchant e Fredrick (NPC/script) até haver correção dos dupes | NPC/itens não acessíveis a jogador comum |
| 2.8 | `DB_USER`/`DB_PASS` via env no Cosmic; secrets do compose; containers não-root; digests fixados; `JAVA_TOOL_OPTIONS=-Xmx1536m`; Python 3.12; bump Netty 4.2.x e MySQL 8.4.x | `docker compose config` sem segredos em texto; `docker exec ... id -u` ≠ 0 |
| 2.9 | AGPL: link "Código-fonte" na página com o commit em produção; trocar Arial por Liberation Sans | Link visível aponta para os commits exatos; bundle sem Arial |
| 2.10 | Teste multiplayer local: 3 navegadores e contas diferentes, troca de canal simultânea, party e chat | Checklist sem desconexões |
| 2.11 | `pip-audit` e OWASP dependency-check | Relatório sem crítico/alto em aberto |

### Fase 3 — Online para amigos

| # | Tarefa | Critério de conclusão |
|---|---|---|
| 3.1 | Domínio (sem "MapleStory" no nome) + DNS de `jogo.`, `ws.` e `assets.` (compra feita pelo usuário) | `dig` resolve os 3 nomes para a VPS |
| 3.2 | VPS Ubuntu 24.04 (2 vCPU / 4–8 GB): usuário não-root, SSH só com chave, ufw 22/80/443, fail2ban, unattended-upgrades, swap 2 GB | `nmap` externo mostra só 22/80/443 |
| 3.3 | `compose.prod.yaml` + `Caddyfile.prod` (TLS automático, `no-cache` em `index.html`/`config.json`, zstd/gzip); `config.json` com `wss`/443 | `https://jogo.dominio` ok; handshake WSS ok nos 2 subdomínios; smoke 2.1 contra produção passa |
| 3.4 | Envio de `data/` por `rsync` para `/srv/msidle/data` (nunca em imagem) | `docker image inspect` sem NX/WZ; jogo carrega assets |
| 3.5 | Backup: `mysqldump --single-transaction` + zstd diário + restic offsite + ping healthchecks.io; retenção 7/4/6 | Restore num container descartável com a mesma contagem de `characters`; alerta dispara se o job falhar |
| 3.6 | Rotação de logs (json-file 10m×5), volume de `logs/` do Cosmic, monitor de uptime externo | Logs persistem após `docker compose up -d --force-recreate` |
| 3.7 | Criar contas dos amigos com o script; entrega da senha por canal privado | Cada amigo loga; nenhuma conta extra no DB |
| 3.8 | Sessão piloto com 2–3 amigos, depois 5–10 | Sessão de 1 h sem crash; RAM < 80% |
| 3.9 | PROXY protocol v1 (proxy → Cosmic) para o Cosmic ver o IP real (logs, ban por IP) | Log de login do Cosmic mostra o IP real do amigo |

### Fase 4 — Qualidade, UX e integridade

| # | Tarefa | Critério de conclusão |
|---|---|---|
| 4.1 | Tratar `visibilitychange`: manter a rede viva e o loop por `setTimeout` em aba de fundo (#23) | 10 min com a aba em segundo plano sem desconexão |
| 4.2 | Tela de reconexão quando a sessão cai | Derrubar o proxy → cliente oferece reconectar sem recarregar a página |
| 4.3 | Limites de memória: `MAXIMUM_MEMORY`, despejo do `chunkCache`, `CACHE_SIZE` menor | Heap estável (±10%) em 1 h de jogo |
| 4.4 | Cache: `.wasm`/`.js` com hash no nome + `immutable`; chave do IndexedDB por hash de conteúdo (#93) | Novo deploy invalida o cache; revisita não baixa o `.wasm` de novo |
| 4.5 | (Opcional) LazyFS por HTTP Range servido pelo Caddy, aposentando `assets_server.py` | Assets por HTTP 206 com ETag |
| 4.6 | Clamp de dano e de linhas; validação básica de movimento; `USE_AUTOBAN_LOG` | Pacote de dano acima do máximo é limitado (teste) |
| 4.7 | Hash de PIN/PIC; autosave de 15 min | Colunas sem texto puro; save visível no log a cada 15 min |

---

## 12. Primeira tarefa prática recomendada (1.1)

**Compilar o cliente WASM em Docker, sem emsdk no host e sem nenhum asset proprietário.**

- **Por quê primeiro:** é o maior risco de toolchain no Windows (Docker Desktop, bind mount, CRLF, RAM do `-j36`) e não depende de WZ/NX, forks nem GitHub. Também ensina o ciclo build → artefato que vai se repetir em todas as fases.
- **Passos (resumo):**
  1. Copiar ou clonar `maplestory-wasm` no commit `9eef4c7` para uma pasta de trabalho (por enquanto pode ser `refs/maplestory-wasm`, sem alterar nada).
  2. Garantir finais de linha LF nos scripts (`git config core.autocrlf input` antes do clone).
  3. `docker network create maplestory-network` (exigido pelo compose upstream).
  4. `docker compose run --rm wasm-builder ./scripts/build_wasm.sh --jobs 4`.
- **Critério de conclusão (verificável):**
  - existem `build/JourneyClient.js` e `build/JourneyClient.wasm`;
  - `docs/notes/build-cliente.md` registra o comando exato, o tempo de build, os tamanhos e o sha256 dos dois arquivos, e a imagem `emscripten/emsdk:4.0.21` com digest;
  - um segundo build limpo produz o mesmo resultado sem erro.
- **Se falhar:** registrar o erro. Se o problema for lentidão do bind mount ou CRLF, repetir dentro do WSL2 e anotar a diferença.

A tarefa seguinte sem assets proprietários é a 1.5 (Cosmic + MySQL subindo com Liquibase). Ela usa o `wz/` que já existe no clone upstream, sem nada novo a obter.

---

## 13. Incertezas que continuam abertas

- Paridade completa de opcodes e comportamento real do cliente contra o Cosmic `fec53bc77` [NV], respondida pela 1.10.
- Onde o token de transição viaja no protocolo: bytes finais do `SERVER_IP`/`CHANGE_CHANNEL` e do `PLAYER_LOGGEDIN`. Exige mudar os dois forks; o formato exato será definido na 2.4.
- Grau de customização do `wz/` do Cosmic frente aos WZ v83 vanilla [NV], respondido pela 1.9.
- Consumo real de RAM do servidor e do cliente [NV], respondido pelas 1.11 e 3.8.
- Como obter legalmente WZ v83 + UI v153+: **decisão e responsabilidade do usuário**. É o bloqueio da Fase 1 completa.
