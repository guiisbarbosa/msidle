# Auditoria 01 — Cliente WASM (`refs/maplestory-wasm`)

- **Repositório:** https://github.com/nmnsnv/maplestory-wasm (clone local em `refs/maplestory-wasm`)
- **Commit auditado:** `9eef4c7` (2026-09-23, "Support NPC dialog quiz (#160)")
- **Data da auditoria:** 2026-12-09
- **Escopo:** somente leitura. Nenhum script do repositório foi executado. Evidências citadas como `arquivo:linha` (caminhos relativos a `refs/maplestory-wasm/`).
- **Legenda:** **[comprovado]** = visto no código/config; **[provável]** = inferido do código, sem execução; **[não verificado]** = depende de rodar ou de informação externa.

---

## 1. Resumo

O maplestory-wasm é um port para Emscripten do **JourneyClient/LibreMaple** (cliente C++ v83 reescrito do zero, AGPL-3.0). Ele usa GLFW3 + WebGL2, Web Audio próprio via `EM_JS`, Asyncify (sem pthreads) e um "LazyFS" que lê arquivos **NX** sob demanda por um **WebSocket próprio** (não por HTTP Range) e guarda os pedaços em **IndexedDB**. O stack web tem três serviços Python: HTTP estático (:8000), proxy WS→TCP (:8080) e servidor de assets WS (:8765). Dá para compilar sem emsdk no host usando a imagem `emscripten/emsdk:4.0.21`.

O cliente já cobre boa parte do jogo: login, seleção e criação de personagem, mapas, combate, NPCs, lojas, quests, party, storage e cash shop. Ainda assim há pontos frágeis para hospedar em produção. Os mais graves:

1. o proxy WS é um **open relay**: conecta em qualquer `host:porta` que o cliente pedir;
2. o servidor HTTP publica a **raiz inteira do repositório**, com `Cache-Control: no-store`;
3. não há **invalidação** confiável do cache de assets (issue #93);
4. o jogo **trava quando a aba fica em segundo plano** (issue #23);
5. o uso de memória pode crescer sem limite (cache JS sem teto + até 320 MB de cache de chunks por arquivo NX no heap WASM);
6. os assets exigem uma **mistura de versões** (v83 + `UI.wz` v153+ + `UI_83.nx` só para o cash shop).

O projeto é de um mantenedor principal e tem ritmo de rajadas (63 commits em mar/2026, nenhum entre mai e ago, 6 em set/2026).

---

## 2. Como funciona (com evidências)

### 2.1 Build

| Item | Valor | Evidência |
|---|---|---|
| Toolchain | Emscripten **4.0.21** (fixado no CI e na imagem Docker) | `.github/workflows/wasm-build.yml:27-30`; `docker/builder.Dockerfile:1` |
| README diz | "Emscripten 3.1+", "CMake 3.16+" (desatualizado/impreciso) | `README.md` tabela "Local Deployment" |
| CMake mínimo real | 3.8 | `src/client/CMakeLists.txt:2` |
| Padrão C++ | C++17 | `src/client/CMakeLists.txt:5` |
| Gerador | `emcmake cmake` + `emmake make -j36` (default de jobs = 36, embora o `--help` diga 1) | `scripts/build_wasm.sh:17,35,66-67` |
| Build type | sempre `Release`; `--debug` liga `-g`/`-g3 -gsource-map` | `scripts/build_wasm.sh:63`; `src/client/CMakeLists.txt:46-49` |
| Warnings | `-Werror` ligado por padrão; IWYU se estiver instalado | `src/client/CMakeLists.txt:9-11,82-110` |
| Saída | `build/JourneyClient.js`, `.wasm` (e `.wasm.map` no debug) | `AGENTS.md` "Repo Facts" |

**Flags de link Emscripten** (`src/client/CMakeLists.txt:23-44`): `-sUSE_GLFW=3`, `-sUSE_WEBGL2=1`, `-sFULL_ES3=1`, `-sALLOW_MEMORY_GROWTH=1`, `-sFORCE_FILESYSTEM=1`, `-fexceptions`, `-sUSE_ZLIB=1`, `--use-port=freetype`, `-lwebsocket.js`, `-sASYNCIFY=1` (com `ASYNCIFY_IMPORTS` para `emscripten_asm_const_*` e `emscripten_sleep`), `-sASYNCIFY_STACK_SIZE=16MB`, `-sSTACK_SIZE=16MB`, `-sINITIAL_MEMORY=256MB`, `--embed-file` das fontes Arial, `--pre-js LazyFS/lazyfs.js` e `-sASSERTIONS=1` (também no Release).

**Dependências:** todas vêm vendorizadas ou como ports do Emscripten. São elas: freetype e zlib (ports), GLFW3 (implementação JS do Emscripten), `lz4.c` (`src/client/includes/lz4.c`), `stb_vorbis.c`, headers GL e a biblioteca NX `src/nlnx` (NoLifeNx), compilada junto (`src/client/CMakeLists.txt:68-78`). Não há submódulos git. O BASS (áudio nativo) só entra fora do WASM (`src/client/Audio/Audio.cpp:22-24`).

**Docker sem emsdk no host:** existe e é testado no CI (`.github/workflows/wasm-build.yml:40-54`). `scripts/docker_build_wasm.sh` cria a rede `maplestory-network` (linha 22), limpa um `CMakeCache` que tenha vindo de build no host (linhas 24-31) e roda `docker compose run --rm wasm-builder ./scripts/build_wasm.sh` (linha 35). O serviço `wasm-builder` monta o repo em `/app` e persiste o cache do emscripten num volume (`docker-compose.yml:47-58`).

- **Windows:** **[provável]** funciona com Docker Desktop. Os scripts são bash, então é preciso Git Bash ou WSL, ou chamar `docker compose run --rm wasm-builder ./scripts/build_wasm.sh` direto. Pontos de atenção: bind mount de `D:\` costuma ser lento no Docker Desktop (é melhor clonar dentro do WSL2); o default `-j36` pode estourar a RAM da VM do Docker (use `--jobs 4`); os scripts precisam manter final de linha LF (checar `core.autocrlf`). **[não verificado]**: não executamos o build.
- `.agent/rules/build-flow.md` diz "Never use docker scripts to build unless explicitly told so", contradizendo o README ("Prefer the docker build first"). As instruções internas do projeto são inconsistentes.
- Os testes nativos (doctest 2.4.11 com SHA-256 fixado) rodam em Linux e macOS; não existe teste do build WASM em runtime (`docs/testing.md:3-7`; `docker/tests.Dockerfile`). São cerca de 32 `TEST_CASE` em `tests/*.cpp`.

### 2.2 Assets: formato, origem, LazyFS, servidor e cache

**Formato:** o cliente lê **somente NX** (PKG4, magic `0x34474B50`, `src/nlnx/file.cpp:127`). Arquivos exigidos:
- `Base.nx` e mais 14: Character, Effect, Etc, Item, Map, Mob, Npc, Quest, Reactor, Skill, Sound, String, TamingMob, UI (`src/client/Util/NxFiles.cpp:38-55`; `src/client/Util/NxFiles.h:122-130`). Se faltar algum, o boot aborta com `MISSING_FILE`.
- `UI.nx` precisa ser **v154+ (post-Chaos)**. O cliente só avisa e segue se o nó `Login.img/WorldSelect/BtChannel/layer:bg` não existir (`NxFiles.cpp:81-90`). A issue #37 pede suporte a `UI.nx` v83.
- `UI_83.nx` (UI clássica v83) é exigido **apenas** pelo Cash Shop (`src/client/Gameplay/CashShop.cpp:29-32`; `docs/cash-shop.md`). O README não cita esse arquivo.
- `nlnx/nx.cpp:47-82` também aceita o layout `Data.nx` único, mas `NxFiles::init` exige `Base.nx` no WASM.

**Origem/conversão:** o usuário fornece os WZ. Pelo README: todos os `.wz` v83 menos `UI.wz`, mais o `UI.wz` v153+. A conversão é feita em Docker (`scripts/wz-converter/`). O script clona **`ryantpayton/NoLifeWzToNx` em `master` sem fixar commit** (`container-convert.sh:12-13,30-40`), aplica patches com `sed`/`perl` que trocam texto inválido por `?` e **bitmaps corrompidos por blocos vazios** (`container-convert.sh:44-56`) e grava a saída em `nxFiles/`, que depois precisa ser copiada para `assets/`. O build não é reprodutível e pode gerar sprites em branco sem avisar.

**LazyFS: arquitetura em três camadas:**
1. **C++ `LazyFileLoader`** (`src/client/LazyFS/LazyFileLoader.cpp`). Substitui o `mmap` do NoLifeNx (`src/nlnx/file.cpp:92-103`). Lê chunks de **2 MiB** (`LazyFileBackend.h:29`), mantidos num cache LRU de **até 160 chunks por arquivo**, ou seja, até 320 MiB por NX no heap WASM (`LazyFileLoader.h:70-71`; despejo em `LazyFileLoader.cpp:153-166`). Uma leitura que cruza dois chunks é montada num `stitch_buffer_` compartilhado (`LazyFileLoader.cpp:69-100`). O ponteiro devolvido fica inválido na próxima leitura costurada. **[provável]** é uma fonte de bugs sutis.
2. **C++ `LazyFileBackend`** (`LazyFileBackend.cpp:119-176`). Chama JS via `EM_ASM` + `Asyncify.handleSleep`: o código C++ "bloqueia" enquanto a Promise do JS resolve e depois copia o resultado para `HEAPU8`.
3. **JS `lazyfs.js`** (pre-js). Mantém um cache em memória `chunkCache` (Map **sem limite**, `lazyfs.js:41,362,548`), faz cache persistente em **IndexedDB** (`LazyFS_Cache`, store `chunks`, chave `arquivo:versão:índice`, `lazyfs.js:21-23,92-94,112-197`) e conversa com o servidor de assets por WebSocket (`lazyfs.js:229-339`), pedindo lotes contíguos de chunks faltantes (`lazyfs.js:488-586`).

O comentário em `LazyFS.cpp:3` ("HTTP Range-based") está **desatualizado**: o transporte é WebSocket.

**Servidor de assets** (`web/assets_server.py`): WebSocket na porta 8765 com protocolo JSON (`get_size`, `get_chunks`, `get_chunk`) e frames binários `[u32 índice LE][u8 len][nome][dados]` (`assets_server.py:16-17,111-171`). Procura o arquivo em `./`, `assets/`, `serverAssets/`, `wz/` e `data/`, usando só o basename para bloquear path traversal (`assets_server.py:46-65`). Ainda assim serve **qualquer arquivo dessas pastas**, inclusive da raiz do repo. A "versão" é o `st_mtime_ns` (`:81-86`). O tamanho fica em cache por processo e nunca é invalidado (`:67-79`). Cada chunk é lido com `open()` síncrono dentro do loop asyncio (`:88-103`). Não tem autenticação, TLS nativo nem rate limit.

**Servidor HTTP** (`web/server.py`): `SimpleHTTPRequestHandler` single-thread (`socketserver.TCPServer`, `:116`) servindo o **diretório raiz do repositório** (`:21`). Por isso `/assets/*.nx`, `/.git/`, `/build/` etc. ficam acessíveis. Suporta Range (206) com um único intervalo (`:34-102`), mas o cliente atual não usa isso. Envia COOP/COEP, `Access-Control-Allow-Origin: *` e `Cache-Control: no-store` (`:27-32`), o que faz o navegador **baixar o `.wasm` de novo a cada visita**. Existe ainda um `web/server_fast.py` alternativo, que não foi auditado em detalhe.

**Cache no navegador:**
- Chunks NX: IndexedDB, chaveado por mtime. **[provável]** sem limite de quota nem rotina de limpeza (só existe `clearCache()` manual, `lazyfs.js:202-222`). Uma falha de escrita é ignorada sem aviso. Issue #93: "não há invalidação", e na prática a chave depende do mtime do arquivo no servidor (copiar o arquivo preservando mtime reaproveita chunks velhos).
- JS/WASM: nenhum cache (no-store). O PR #104 (service worker) está aberto e não foi mesclado.
- O PR #105 (prefetch preditivo de chunks) está aberto.

### 2.3 Proxy WebSocket→TCP e redirecionamento login→canal

- **Cliente:** `WebSockManager::connect` abre `ws(s)://ProxyIP|hostname:ProxyPort|8080` (`src/client/Net/SockInternal.cpp:117-136`). O esquema `ws`/`wss` vem da setting `AssetsServerProtocol` (linha 119), reaproveitada para o proxy de jogo. Depois de abrir, **o primeiro frame enviado é o texto `"host:porta"` do destino TCP** (`SockInternal.cpp:193-195`). A conexão fica num busy-wait com `emscripten_sleep(5)` (`:172-185`).
- **Proxy** (`web/ws_proxy.py`): lê o primeiro frame, faz `split(':')` e abre `asyncio.open_connection(host, port)` **sem lista de permissão** (`ws_proxy.py:38-67`). No Docker (`IS_DOCKER=true`), troca localhost/127.0.0.1/0.0.0.0 por `WS_PROXY_LOCALHOST_TARGET` (`:50-56`; `docker-compose.yml:22-24`). Depois só repassa bytes nos dois sentidos (`:70-132`) e loga cada pacote no stdout. O `split(':')` também quebra endereços IPv6.
- **Conclusão: é um open relay [comprovado].** Qualquer página ou script pode usar o proxy para abrir TCP em qualquer host/porta alcançável a partir do servidor (SSRF/pivot para a rede interna, abuso como proxy). O proxy precisa ser reescrito ou travado antes de ser exposto publicamente.
- **Login→canal:** o handler `SERVER_IP` (opcode 12) lê 4 bytes de IPv4 + porta + `cid` e chama `Session::reconnect` (`src/client/Net/Handlers/LoginHandlers.cpp:247-273`). `reconnect` fecha o WS atual e abre **outro WS no mesmo proxy** com o novo `host:porta` (`src/client/Net/Session.cpp:122-139`). Se o IP recebido for `127.0.0.1`/`0.0.0.0`/`localhost`, ele é trocado pela setting `MapleStoryServerIp` (`Session.cpp:31-55`). Ou seja, o redirecionamento só funciona porque o proxy aceita destinos arbitrários. Um proxy restrito precisa permitir o login e todas as portas de canal (e a do cash shop, que também usa `reconnect`, `CashShop.cpp:107`). Para um IP público ou de LAN vindo do servidor, o cliente manda esse IP literal ao proxy, então ele precisa ser alcançável **a partir do proxy**.
- **Config:** `web/config.json` (todos `null` por padrão) é lido por `index.html:166-201`, mesclado em `Module.LazyFS` e copiado para `Setting<>` em `src/client/Journey.cpp:44-67`. Defaults: servidor `127.0.0.1:8484`, proxy porta 8080, protocolo `ws` (`src/client/Configuration.h:153-179`). Também dá para sobrescrever a URL de assets por query string `?assets_url=` (`LazyFS.cpp:24-28`).
- `web/README.md` está **desatualizado**: cita porta 8485 e flags `--tcp-host/--tcp-port`, que não existem.

### 2.4 Integração com Cosmic

**Existe de fato:**
- Documentação extensa do protocolo Cosmic v83: `docs/ms-network-protocol.md` (4306 linhas).
- Ajustes no código para o comportamento do Cosmic, por exemplo `CharStats.cpp:103`, `MapObjectHandlers.cpp:44`, `CashShopCatalog.cpp:13`, cash shop (`docs/cash-shop.md` "Boundaries") e testes de pacote (`tests/cash_shop_test.cpp`, `tests/npc_dialog_test.cpp`, `tests/quest_rules_test.cpp`).
- Mapeamento localhost→`host.docker.internal` no proxy.

**Não existe:** nenhum compose, script, patch ou config do Cosmic. `AGENTS.md` diz explicitamente que o projeto é "client only" e que é preciso "assume the server is working as expected". O `docker-compose.yml` só sobe os três serviços web e o builder. A rede externa `maplestory-network` sugere que o servidor vem de outro compose, mas não há nada no repo. **Não verificado:** com qual commit/versão do Cosmic o cliente foi testado. Não há nenhum pin.

### 2.5 Requisitos de navegador, áudio e input

- **Threads/SharedArrayBuffer:** **não são usados.** Não há `-pthread`/`USE_PTHREADS` no link (`src/client/CMakeLists.txt:23-44`). Os headers COOP/COEP do `server.py` (`:28-29`) e o comentário "required for threading" (`:4-5`) são resquício. **Vantagem:** dá para servir sem COOP/COEP. **Cuidado:** com `COEP: require-corp`, qualquer recurso de outra origem (CDN) precisa de CORP/CORS.
- **WebGL2** obrigatório (`-sUSE_WEBGL2=1 -sFULL_ES3=1`). A perda de contexto vira `alert` + reload (`web/index.html:109-112`). O PR #161 (aberto) corrige sprites corrompidos em Mesa/AMD com `highp` no fragment shader, o que mostra que há **problema real de precisão em algumas GPUs**.
- **Asyncify** obrigatório para LazyFS, rede e `emscripten_sleep`. Ele aumenta o tamanho e o custo de CPU do wasm. Pilha Asyncify de 16 MB.
- **Main loop:** `emscripten_set_main_loop(main_tick, 0, 1)` (`Journey.cpp:177`), que usa requestAnimationFrame. Não há tratamento de `visibilitychange` (grep sem resultados). Em aba de fundo o rAF para. Combinado com a rede, o efeito é a issue #23 ("Game freezes when tab is on background"), ainda aberta. Se a sessão cai, `running()` retorna falso e o loop é **cancelado sem tela de reconexão** (`Journey.cpp:124-144`).
- **Memória:** heap inicial de 256 MB com crescimento ligado e sem `MAXIMUM_MEMORY` (default de 2 GB no wasm32). Somando o LRU de 320 MB por NX (15+ arquivos) e o cache JS sem limite fora do heap, **há risco real de OOM** em sessões longas ou em celular. **[provável]**
- **Áudio:** Web Audio próprio via `EM_JS` (`src/client/Audio/Audio.cpp:41-140`). Usa `decodeAudioData` sobre os bytes do NX (MP3), com ganhos separados para BGM e SFX e desbloqueio por pointerdown/keydown/touchend (política de autoplay). Não há streaming: cada faixa é decodificada inteira.
- **Input:** GLFW do Emscripten (teclado, mouse, scroll). Um guard JS impede o default de Tab/Alt/Esc/setas/F11 e do botão direito (`src/client/IO/Window.cpp:279-300`). O canvas interno é fixo em 800×600, escalado por CSS em 4:3 (`web/index.html:50-104`; `Window.cpp:165-180`). Não há suporte a toque nem gamepad. **[provável]** IME/texto não-ASCII limitado.
- `--embed-file` das fontes Arial (TTF da Microsoft dentro do repo e do bundle), ver Riscos.

---

## 3. O que funciona

Segundo código, histórico e testes. Não executamos nada, então tudo abaixo é **[provável]**, com a evidência indicada.

| Área | Evidência |
|---|---|
| Login, PIC automático, world/channel select | `UILogin`, `UIWorldSelect`, `UISoftKey`; commit `11de29c` |
| Criação e seleção de personagem | `UICharCreation`, `UICharSelect`; commits `0e0c53e`, `c6b420f`. Bug aberto: #63 (OK sem nome congela) |
| Troca login→canal e entre canais | `LoginHandlers.cpp:247-273`; commit `b5d2a9e` (fix de transferência de sessão) |
| Mapa, física, portais, minimapa, world map, efeitos de campo | `Gameplay/MapleMap`, `Physics`, `UIMiniMap`, `UIWorldMap`; commits `51d3a10`, `5de909e`, `c5c7540` |
| Combate (melee, projéteis, dano, mobs, morte) | `Gameplay/Combat`, `AttackHandlers`; commits `c55385e`, `a513e0a`, `b66c22c`, `36a165b` |
| Skills (incluindo Teleport) e skillbook | `UISkillBook`; commit `8f9ea51` |
| NPC: diálogo, menus, quiz, loja, recarga | `UINpcTalk`, `UIShop`; testes `npc_*`, `quest_quiz_test.cpp`; PR #108 (getText) **aberto** |
| Quests (log, tracker, entrega) | `UIQuestLog`, `UIQuestTracker`, `QuestHandlers`; commit `01d5e0c`; testes `quest_*` |
| Inventário, equipamentos, stats/AP | `UIItemInventory`, `UIEquipInventory`, `UIStatsInfo`; testes `equip_*`, `character_stats_test.cpp` |
| Party, chat, storage, cash shop básico | `UIParty`, `UIChatBar`, `UIStorage`, `UICashShop`; commits `6bebc18`, `51396bd`, `97bdace` |
| Áudio (BGM/SFX) | commit `69a8ca4` |

Há 83 handlers de pacote registrados (`src/client/Net/PacketSwitch.cpp`, contagem de `emplace<`).

## 4. O que falta ou está quebrado (issues/PRs abertos em 2026-12-09)

- **Bugs:** #23 congela em aba de fundo; #63 congela na criação de personagem; #91 SP herdado na job advancement; #92 Monster Carnival; #93 sem invalidação no LazyFS.
- **Features:** #37 `UI.nx` v83; #38 quests (o commit `01d5e0c` implementou parte, mas a issue segue aberta); #72 recharge; #113 botões do menu; #96 conversão automática WZ→NX; #106 gerenciador de perfis de servidor; #107 chat P2P.
- **PRs abertos:** #161 highp no shader; #108 getText NPC; #105 prefetch LazyFS; #104 service worker; #103 perfis de servidor.
- **Não encontrado no código:** trocas entre jogadores, lojas de jogador (minirooms), guild, buddy list, pets completos e montaria **[não verificado]** (não há UITypes correspondentes em `src/client/IO/UITypes`).
- Não há teste automatizado do build WASM em runtime nem teste contra um Cosmic vivo (`docs/testing.md:3-7`).

## 5. Dependências e versões

| Componente | Versão | Fixado? |
|---|---|---|
| emsdk | 4.0.21 | sim (CI + Docker) |
| CMake | ≥3.8 (cliente), ≥3.21 (testes) | — |
| Python (web) | 3.9-slim | imagem |
| websockets | 12.0 | sim (`web/requirements.txt`) |
| doctest | 2.4.11 + SHA-256 | sim |
| NoLifeWzToNx | `master` de fork de terceiros | **não** |
| freetype/zlib | ports do emsdk 4.0.21 | implícito |
| Base de código | JourneyClient (2015) → LibreMaple → este fork | — |

## 6. Licença (AGPL-3.0)

- O repositório e o `src/client` são AGPL-3.0 (`LICENSE`, `src/client/LICENSE`). Os headers mantêm o copyright de Daniel Allendorf (JourneyClient) com "or (at your option) any later version" (`src/client/Util/NxFiles.cpp:1-17`).
- **Implicações para hospedar uma versão modificada:**
  1. A §13 da AGPL obriga a **oferecer o código-fonte correspondente** da versão modificada a todo usuário que interage com ela pela rede. Na prática, isso significa um link visível na página do jogo para o repositório público com o mesmo commit do build servido.
  2. Isso vale ao menos para o cliente C++/WASM e para os scripts que o acompanham (o JS de `index.html`/`lazyfs.js` fica embutido no bundle). Os serviços Python também estão no repo AGPL: se forem modificados e hospedados, o mais seguro é publicá-los também.
  3. Um código nosso que só se comunica por protocolo (ex.: servidor, backend de idle) não vira AGPL automaticamente. Já código linkado ao cliente ou derivado dele vira. **Não é aconselhamento jurídico.** Validar com quem decide sobre licenças.
  4. É preciso manter os avisos de copyright. O `AGENTS.md` pede para não colocar créditos em comentários, mas isso **não autoriza remover os headers AGPL existentes**.
- **Riscos de licença de terceiros:** as fontes `src/client/fonts/Arial/Arial*.ttf` são da Microsoft/Monotype e são **embutidas no bundle** (`CMakeLists.txt:40-41`). Redistribuir isso é duvidoso; trocar por Liberation Sans ou outra fonte livre. Os assets do jogo (WZ/NX) são da Nexon e não podem ser distribuídos (o README reconhece isso), mas hospedar o servidor de assets **é** distribuição.

## 7. Atividade do projeto

- 94 commits entre 2025-12-27 e 2026-09-23. Por mês: dez/25 11, fev/26 4, **mar/26 63**, abr/26 10, mai-ago/26 0, set/26 6 (`git log`).
- Contribuidores: Noam Nisanov com 83 commits (duas identidades); depois Lucca Zenóbio 3, Yoel 4, Incluwin 2, Enzo Buttazzi 1, Ruthvik Sharma 1. **Bus factor = 1.**
- GitHub (gh, 2026-12-09): 152 stars, 72 forks, último push em 2026-09-23. 12 issues abertas, ~75 fechadas, 5 PRs abertos. O PR mais recente (#161, 2026-10-14) não foi revisado. O ritmo sugere manutenção esporádica.

---

## 8. Riscos (por prioridade)

1. **Proxy open relay** (`web/ws_proxy.py:38-67`). É SSRF/pivot crítico se exposto. Precisa de allowlist de host:porta (login + canais + cash shop), limite de conexões por IP e, de preferência, de o destino ser decidido pelo servidor e não pelo cliente.
2. **`server.py` serve a raiz do repo** (`web/server.py:21`). Expõe `.git`, `assets/` por HTTP e o que mais estiver na pasta. Além disso é single-thread e usa `no-store`.
3. **Memória sem limite** (`lazyfs.js:41` sem despejo; `LazyFileLoader.h:70` com 160×2 MiB por arquivo; sem `MAXIMUM_MEMORY`). Risco de OOM/crash em sessões longas e em celular.
4. **Cache de assets sem invalidação robusta** (#93). Chunks velhos ou corrompidos podem persistir. A quota do IndexedDB não é tratada.
5. **Congelamento em aba de fundo** (#23) e **nenhuma reconexão** quando a sessão cai (`Journey.cpp:139-144`). Num jogo "idle" isso é grave, porque o usuário vai deixar a aba em segundo plano.
6. **Mistura de versões de assets** (v83 + `UI.wz` v153+ + `UI_83.nx`) e conversor não fixado, com patch que apaga bitmaps em silêncio. O pipeline de assets não é reprodutível.
7. **Asyncify + busy-wait** (`SockInternal.cpp:172-185,290-300`). Custo de CPU/latência e fragilidade (reentrância, exceções `unwind`).
8. **Compatibilidade de GPU** (PR #161, Mesa/AMD).
9. **Bus factor 1** e atividade em rajadas. Assumir que vamos manter um fork próprio.
10. **Fontes Arial proprietárias** no bundle.
11. **Docs inconsistentes** (README, web/README, `.agent/rules`, comentários do LazyFS, comentário COOP/COEP). Não confiar sem checar o código.

## 9. Recomendações (para fases seguintes; nada implementado agora)

1. Fazer fork fixado em `9eef4c7` e montar build reprodutível via Docker (`emscripten/emsdk:4.0.21`), com `--jobs` explícito. No Windows, rodar dentro do WSL2.
2. Reescrever o proxy com allowlist vinda da config do Cosmic (portas de canal conhecidas), limites e logs sem dump por pacote. Avaliar mover o redirecionamento de canal para o lado do servidor.
3. Substituir o `server.py` por um servidor estático restrito a `build/` + `web/`, com cache imutável e hash no nome do `.wasm`. COOP/COEP não são necessários enquanto não houver pthreads.
4. Avaliar trocar o transporte de assets WS por **HTTP Range + CDN** (o `server.py` já mostra o padrão; issue a decidir). Isso ganha cache HTTP e escala melhor, e a chave do IndexedDB passaria a usar hash de conteúdo.
5. Limitar memória: despejo no `chunkCache` JS, reduzir `CACHE_SIZE` e definir `MAXIMUM_MEMORY`. Medir o heap real numa sessão longa.
6. Tratar `visibilitychange` (manter a rede viva em background, ou um loop por `setTimeout`) e criar fluxo de reconexão. Isso é essencial para o conceito idle.
7. Pipeline de assets: fixar o commit do NoLifeWzToNx, gerar manifesto com hash dos NX e decidir entre `UI.nx` v83 e v154+ (#37).
8. Trocar Arial por fonte livre e colocar link "código-fonte (AGPL)" na página.

## 10. Perguntas em aberto

- Com qual versão/commit do Cosmic o cliente foi validado? E o Cosmic envia IP de canal como 127.0.0.1 ou IP público na configuração que vamos usar?
- Qual o heap real (pico) após 1 h de jogo e após trocar de mapas várias vezes? **[não verificado]**
- Qual o tamanho final do `.wasm`/`.js` em Release com Asyncify? **[não verificado]**
- O `server_fast.py` tem alguma diferença relevante? (não auditado em detalhe)
- Vamos manter a dependência do `UI.nx` v154+, ou investir no suporte v83 (#37)?
- A política de licenciamento do msidle é compatível com publicar o fork AGPL e os serviços acoplados?
