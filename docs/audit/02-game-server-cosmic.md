# Auditoria 02 — Servidor de jogo Cosmic (Fase 0)

- **Alvo:** `refs/Cosmic` (clone de https://github.com/P0nk/Cosmic), HEAD `fec53bc77` de 2026-02-03 ("Fix quest 21010 reward").
- **Auditor:** game-server-specialist. Somente leitura, o servidor **não** foi executado.
- **Data:** 2026-12-09.
- **Legenda:** **[C]** comprovado no código/arquivo; **[P]** provável (inferência forte); **[NV]** não verificado.
- Caminhos relativos a `refs/Cosmic/` salvo indicação. Código Java em `src/main/java/`.

---

## 1. Resumo

1. **Java 21, não Java 8.** [C] `pom.xml:47` (`<java.version>21`), `Dockerfile:7` (`maven:3.9.6-amazoncorretto-21`), `Dockerfile:30` (`amazoncorretto:21`), `.github/workflows/run-build.yml` (JDK 21 corretto), README ("Prerequisites: Java 21"). O código usa `record` (`net/ChannelDependencies.java:8`), então **não compila em Java 8**. O pedido original precisa ser corrigido.
2. Arquitetura: processo único Java/Netty 4.2 com **login server na porta 8484** e **um servidor TCP por canal** na porta `7575 + (canal-1) + mundo*100` [C].
3. O IP de canal é anunciado como **IPv4 binário de 4 bytes + porta** nos pacotes `SERVER_IP`/`CHANGE_CHANNEL`. A escolha é entre `HOST`/`LANHOST`/`LOCALHOST` do `config.yaml`, feita a partir do IP remoto da conexão [C]. Com um proxy WebSocket→TCP no meio, **todo cliente aparece com o IP do proxy**. Isso quebra ou enfraquece várias proteções baseadas em IP (ver §5 e §6) e é o ponto mais crítico para o msidle.
4. Protocolo: v83, patch "1", locale 8 (GMS), AES-OFB com chave fixa pública + "Shanda" [C]. É compatível com o cliente `maplestory-wasm` (HeavenClient), que usa `MAPLEVERSION = 83` [C]. A criptografia **não protege nada** (a chave é pública), então a senha trafega efetivamente em claro e **WSS é obrigatório**.
5. Auth: bcrypt custo 12, com migração automática de SHA-1/SHA-512/**texto puro** [C]. Auto-registro ligado por padrão. PIN/PIC são guardados **em texto puro**. O limite de tentativas por conta **fica desativado** na configuração padrão [C].
6. Persistência: autosave a cada 1 h, save no logout e na troca de canal. Com `USE_AUTOSAVE: true` (padrão), o save da troca de canal é **assíncrono** [C]. Há issues abertas de **dupe** (#223 merchant, #273 Fredrick) e de **sequestro de sessão na troca de canal** (#355, confirmado no código).
7. A pasta `wz/` (592 MB, 22 180 arquivos XML versionados no git) é **derivada dos dados proprietários da Nexon**. Há risco legal de copyright: não redistribuir publicamente.
8. O Docker oficial sobe MySQL 8.4.0 + servidor. O schema é criado via **Liquibase** na inicialização. O MySQL usa **root sem senha exposto na porta 3307**. A conta `admin/admin` (GM nível 6) é semeada automaticamente.
9. Atividade: mantido por uma pessoa (P0nk), com commits esparsos (último em 2026-02-03). PRs da comunidade estão abertos desde set/2026 sem merge. 844 estrelas, 401 forks, cerca de 57 issues abertas.

---

## 2. Arquitetura

### 2.1 Entrypoint e inicialização
- O main fica em `net.server.Server` [C] `pom.xml:50`, `net/server/Server.java` (`main` → `Server.getInstance().init()`).
- Sequência do `init()` [C] `net/server/Server.java:861-950`:
  1. Shutdown hook, se `SHUTDOWNHOOK` (linhas 865-867).
  2. Pool Hikari (linha 869) e **migrações Liquibase** (`DatabaseMigrations.runDatabaseMigrations()`, linha 873).
  3. Carga paralela de skills, cash items, quests e skillbooks (pool de 10 threads, linhas 877-884).
  4. Tarefas de BD de startup: `UPDATE accounts SET loggedin = 0`, `HasMerchant = 0` etc. (linhas 888-900).
  5. `ThreadManager` e `TimerManager` (linhas 902-903); `initWorld()` para cada mundo (linhas 906-907). Cada `Channel` abre a própria porta TCP.
  6. Login server em **8484, hardcoded** (`initLoginServer(8484)`, linha 936). Log "Cosmic is now online".
- A configuração vem de `config.yaml`, lido do **diretório de trabalho** (`config/YamlConfig.java:14,22`). A única variável de ambiente suportada é `DB_HOST` (`tools/DatabaseConnection.java:49-51`).
- Os arquivos WZ/XML ficam em `wz/` ou na propriedade `-Dwz-path` (`provider/wz/WZFiles.java:38-39`). `launch.bat` usa `java -Xmx2048m -Dwz-path=wz -jar target\Cosmic.jar`.

### 2.2 Rede (Netty)
- `net/netty/LoginServer.java:31-40` e `net/netty/ChannelServer.java:71-80`: cada servidor cria **dois `NioEventLoopGroup` próprios** (boss + worker, tamanho padrão do Netty = 2 × núcleos) [C]. São 1 login + N canais, cada um com o seu par de grupos.
- Pipeline (`net/netty/ServerChannelInitializer.java:135-156`): ao conectar, envia o *hello* não criptografado e depois adiciona `IdleStateHandler(0,0,30s)`, `PacketCodec` (AES+Shanda) e `Client` (handler).

### 2.3 Mundos, canais e portas
- O `config.yaml` tem 21 entradas de mundo (Scania…Medere), com `channels: 3` cada (`config.yaml:4-157`). Só `WORLDS: 1` são iniciados (`config.yaml:169`; `Server.java` usa `min(WORLD_NAMES.length, WORLDS)`).
- **Porta do canal** [C] `net/server/channel/Channel.java:78,131`: `port = 7575 + (channel-1) + world*100`. Mundo 0 (Scania): canais 1-3 → 7575-7577. Mundo 1: 7675…
- Limites: `CHANNEL_SIZE: 20` canais/mundo, `CHANNEL_LOAD: 100` jogadores/canal (usado só para calcular a "capacidade" exibida), `WLDLIST_SIZE: 21` (`config.yaml:170-172`).
- O endereço anunciado do canal é `HOST + ":" + port` (`Channel.java:132`).

### 2.4 Como o servidor anuncia o IP do canal (crítico para o proxy)
- `Server.getInetSocket()` [C] `net/server/Server.java:321-336`: pega o IP do canal (`HOST:port`) e o **substitui** por `LOCALHOST` se o IP remoto do cliente começar com `127.`, ou por `LANHOST` se for 10/8, 192.168/16 ou 172.16-31 (`net/server/coordinator/session/IpAddresses.java:12-24`).
- O redirecionamento login→canal vai no pacote `SERVER_IP`: `writeShort(0)`, 4 bytes IPv4 (`InetAddress.getAddress()`), `short porta`, `int charId`, 5 zeros [C] `tools/PacketCreator.java:854-863`. É enviado por `CharSelectedHandler.java:105` e por mais 5 handlers de login.
- A troca de canal, a saída do Cash Shop/MTS e o `!warpworld` usam `CHANGE_CHANNEL` (`PacketCreator.java:872-879`), chamado em `client/Client.java:1527`, `ChangeMapHandler.java:194` e `WarpWorldCommand.java:58`.
- Consequências:
  - Só **IPv4 literal**. Nomes DNS são resolvidos no servidor por `InetAddress.getByName` e IPv6 não cabe nos 4 bytes [C].
  - O cliente `maplestory-wasm` lê esses 4 bytes e reconecta. O proxy `web/ws_proxy.py:36-67` recebe `"host:porta"` como **primeira mensagem do WebSocket** e abre TCP para **qualquer destino pedido** [C]. Em Docker ele remapeia `127.0.0.1` para `host.docker.internal` (linhas 50-56).
  - Com proxy local, o Cosmic vê o IP do proxy. Se o proxy estiver em `127.x`, anuncia `LOCALHOST`. Se estiver numa bridge Docker `172.x`, anuncia `LANHOST` [C] pela lógica acima. Na prática o IP anunciado só serve de "rótulo" para o proxy. O que importa é a **porta**.

---

## 3. Protocolo e autenticação

### 3.1 Handshake e criptografia
- Hello [C] `tools/PacketCreator.java:600-610`: `short 0x0E` (tamanho), `short 83` (versão, `constants/net/ServerConstants.java:6`), `short 1` + `byte 49` (patch string "1"), IV de recepção (4 bytes), IV de envio (4 bytes) e `byte 8` (**locale GMS**).
- Os IVs começam com `{70,114,122,rnd}` e `{82,48,120,rnd}`. Só 1 byte é aleatório, via `Math.random()` (`net/encryption/InitializationVector.java:14-26`) [C].
- Cifras [C] `net/encryption/ClientCyphers.java:41-45`: envio com versão `0xFFFF-83`, recepção com `83`. AES-OFB com **chave estática hardcoded** (`MapleAESOFB.java:38-47`) e depois a "Maple custom encryption" (Shanda) (`PacketEncoder.java:118-125`, `PacketDecoder.java:74-87`).
- Se o header for inválido, o decoder lança `InvalidPacketHeaderException` (`PacketDecoder.java:77-79`).
- **Implicação:** o esquema é ofuscação, não segurança. Login e senha (`LoginPasswordHandler.java:70-71`) podem ser lidos por qualquer um que capture o tráfego. O trecho navegador→proxy **precisa ser WSS (TLS)** e o trecho proxy→Cosmic deve ficar em rede privada.

### 3.2 Compatibilidade com cliente v83 reimplementado
- `refs/maplestory-wasm/src/client/Net/Cryptography.cpp:61` → `MAPLEVERSION = 83` [C]. O cliente descende do HeavenClient, escrito contra o HeavenMS (ancestral direto do Cosmic). O comentário em `Client.java:633` cita "ryantpayton (HeavenClient)".
- O handler `ServerIPHandler` do cliente lê skip(2) + 4 bytes IPv4 (`refs/maplestory-wasm/src/client/Net/Handlers/LoginHandlers.cpp:247-259`), o que bate com `PacketCreator.java:856-858` [C].
- O login do cliente precisa enviar `string login`, `string pwd`, 6 bytes ignorados e 4 bytes de "HWID" (`LoginPasswordHandler.java:70-76`). [P] O HeavenClient envia esse formato. **[NV]** Byte a byte não foi conferido.
- Opcodes: `net/opcodes/` (v83 GMS). [P] São compatíveis com o HeavenClient. **[NV]** A paridade completa de opcodes (Cash Shop, MTS, etc.) não foi verificada.
- O README avisa que o servidor exige **WZ customizados** (do repositório Cosmic-client), não os vanilla. Os WZ do cliente WASM precisam ter **o mesmo conteúdo** que os XML do servidor, ou haverá dessincronização (itens, mapas, NPCs) [C, README seção "WZ files"].

### 3.3 Autenticação
- **Hashing** [C]:
  - Contas novas usam `BCrypt.hashpw(pwd, BCrypt.gensalt(12))` quando `BCRYPT_MIGRATION: true` (padrão, `config.yaml:188`). Caso contrário, SHA-512 sem salt (`LoginPasswordHandler.java:56-60,84`).
  - A verificação aceita bcrypt (`Client.java:681`) **ou senha em texto puro, SHA-1 ou SHA-512 sem salt** (`Client.java:683`). Nesse caso migra para bcrypt no login seguinte (`LoginPasswordHandler.java:101-112`).
  - O BCrypt usado é uma implementação embutida (`tools/BCrypt.java`).
- **Auto-registro** [C]: `AUTOMATIC_REGISTER: true` (`config.yaml:187`). Basta logar com um usuário inexistente para a conta ser criada (`LoginPasswordHandler.java:80-99`). Não há validação de nome além da coluna `VARCHAR(13)` UNIQUE (`db/tables/001-account.sql:4,33`), nem captcha ou rate limit por IP.
- **PIN/PIC** [C]:
  - Ligados por padrão (`config.yaml:181-182`). Guardados **em texto puro** (`accounts.pin VARCHAR(10)`, `pic VARCHAR(26)`) e comparados com `equals` (`Client.java:591-638`).
  - Depois de 5 erros a sessão é fechada, mas reconectar zera o contador.
  - Há "bypass" por HWID durante 15/20 min (`config.yaml:184-185`). O HWID vem do cliente e é falsificável.
- **Limite de tentativas** [C]:
  - Por conexão: mais de 4 tentativas e a sessão é fechada (`Client.java:645-649`). Basta reconectar.
  - O limite por conta (`MAX_ACCOUNT_LOGIN_ATTEMPT: 15`, `LoginStorage.java:45`) só é avaliado dentro de `attemptLoginSession`, que **retorna SUCCESS antes de qualquer checagem** quando `DETERRED_MULTICLIENT: false` (padrão) (`SessionCoordinator.java:186-190`, `config.yaml:190`).
  - **Conclusão: brute force sem limite efetivo na configuração padrão.**
- **Bans:** por conta (`banned`, `tempban`), por IP (`ipbans` com `LIKE CONCAT(ip,'%')`, `Client.java:370-373`) e por MAC. Atrás de proxy, um ban por IP **bane o proxy inteiro** [P].
- **Sessão login→canal** [C]:
  - O estado de login é persistido em `accounts.loggedin` (`Client.LOGIN_SERVER_TRANSITION`). `setCharacterOnSessionTransitionState` guarda `charId` num mapa **indexado por IP remoto** (`Client.java:1095-1099`, `Server.java:1808-1817`).
  - No canal, `PlayerLoggedinHandler` lê o `cid` **enviado pelo cliente** (`PlayerLoggedinHandler.java:114`). Ele só valida IP→cid se `USE_IP_VALIDATION` estiver ligado (padrão `false`, `config.yaml:215`; `Server.java:1819-1833`) e depois exige que a conta esteja em estado TRANSITION (`PlayerLoggedinHandler.java:195-211`).
  - O HWID da sessão de canal é recuperado por **IP remoto** (`SessionCoordinator.java:325-329`).
  - **Não há token de sessão.** Essa é a raiz da issue **#355** (sequestro de personagem durante a troca de canal) [C pelo código + issue].
  - Bug menor: se `tryacquireClient()` falhar, envia erro mas **não retorna** e segue o fluxo (`PlayerLoggedinHandler.java:117-120`) [C].

---

## 4. Persistência

- Schema: **Liquibase 4.32** executado na inicialização (`database/DatabaseMigrations.java:21-40`). O changelog raiz é `src/main/resources/db/changelog-root.xml` (tabelas + dados + `extensions/` opcional). Os dados iniciais incluem lojas, drops, maker e a conta admin (`db/data/161-admin-data.sql`) [C]. O banco `cosmic` precisa existir antes; o compose o cria via `MYSQL_DATABASE`.
- Pool Hikari: **máximo 10 conexões**, timeout de 30 s, cache de prepared statements (`tools/DatabaseConnection.java:55-72`) [C].
- **Quando salva** [C]:
  - **Autosave**: `CharacterAutosaverTask` a cada **1 h** por mundo (`net/server/world/World.java:238`, `net/server/task/CharacterAutosaverTask.java:33-44`), se `USE_AUTOSAVE: true` (`config.yaml:237`).
  - **Logout/desconexão**: `saveCharToDB(true)` síncrono (`Client.java:1047`).
  - **Troca de canal / entrada no Cash Shop / MTS**: `saveCharToDB()`. Com autosave ligado, isso **enfileira** o save num `CharacterSaveService` assíncrono (`client/Character.java:8227-8241`; `Client.java:1059,1523`; `EnterCashShopHandler.java:90`; `EnterMTSHandler.java:104`).
  - Trocas, casamento e merchant forçam save (`PlayerInteractionHandler.java:655`, `WeddingHandler.java:91`, `HiredMerchant.java:262,470`; `USE_ENFORCE_MERCHANT_SAVE: true`).
- Transação: `saveCharToDB` usa `autoCommit=false`, **`TRANSACTION_READ_UNCOMMITTED`**, commit/rollback (`Character.java:8254-8256`, `8211-8218`) [C]. É síncrono por instância (`synchronized`).
- **Riscos de rollback/dupe:**
  - **Crash do processo** perde até ~1 h de progresso, mais saves assíncronos ainda na fila [C/P]. O shutdown hook ajuda apenas em encerramento limpo.
  - Na troca de canal o objeto `Character` **continua em memória** no `PlayerStorage` do mundo e é reutilizado pelo novo canal (`PlayerLoggedinHandler.java:140,160-165`). Por isso o save assíncrono não causa rollback no caso normal [P].
  - **Dupes conhecidos e abertos**: #223 "Merchant item duping" (2024-02), #273 "Dupe involving one-of-a-kind and Fredrick" (pacote 0x1A reenviável), #220 "Item reward abusable by leaving space in inventory" [C nas issues].
  - Issue **#348** (PR aberta) trata de desempenho do save de personagem e inchaço de `queststatus` [C].
- `docs/issues.txt` (herdado do HeavenMS) avisa: "Deadlocks may start appearing if the server stays online long enough with many players logged in" [C]. Existe `LOCK_MONITOR_TIME: 30000` para detectar deadlock (`config.yaml:319`).

---

## 5. Compatibilidade com o cliente WASM (via proxy WebSocket→TCP)

| Tema | Situação | Evidência |
|---|---|---|
| Versão/locale/crypto | Compatível (v83, AES+Shanda) | [C] `ServerConstants.java:6`, `Cryptography.cpp:61` |
| Redirect para o canal | Cliente recebe IPv4+porta e manda `"ip:porta"` ao proxy | [C] `PacketCreator.java:854-879`, `ws_proxy.py:36-67` |
| IP anunciado | Escolhido pelo IP **do proxy** (LOCALHOST/LANHOST/HOST) | [C] `Server.java:321-336` |
| HWID login→canal | Mapeado por **IP remoto**. Com todos os jogadores no mesmo IP, logins simultâneos podem pegar o HWID errado ou `null` e ser desconectados | [C] `SessionCoordinator.java:219-223,325-329`, `PlayerLoggedinHandler.java:142-148` → [P] falhas intermitentes com carga |
| `USE_IP_VALIDATION` | Indexado por IP: atrás do proxy fica **inútil** (todos compartilham IP). A mitigação da #355 deixa de existir | [C] `Server.java:1808-1833` |
| `DETERRED_MULTICLIENT`, ban por IP | Tratariam todos os jogadores como uma única máquina | [C] `SessionCoordinator.java:102-109`, `Client.java:370-373` |
| Open relay | O proxy aceita **qualquer host:porta** do navegador: SSRF / proxy TCP aberto | [C] `ws_proxy.py:45-67` |
| Ociosidade | `IdleStateHandler` 30 s + PING. O proxy precisa repassar sem buffering e manter o WS vivo | [C] `ServerChannelInitializer.java:117,148` |

**Conclusão [P]:** funciona para poucos jogadores. Para multiplayer real, o Cosmic precisa saber o **IP real do cliente**. Uma opção é adicionar suporte a PROXY protocol v1/v2 (`HAProxyMessageDecoder`, dependência `netty-codec-haproxy`) no início do pipeline, com o proxy enviando o cabeçalho. A outra é substituir a amarração por IP por um token de sessão. Ambas exigem modificar o Cosmic.

---

## 6. Riscos (segurança/estabilidade)

Classificação: Crítico / Alto / Médio.

1. **Crítico: sequestro de personagem na troca de canal (#355, aberta em 2026-10-27, com PoC público).** Não há token de sessão. `PLAYER_LOGGEDIN` aceita o `cid` do cliente (`PlayerLoggedinHandler.java:114,195-211`). A mitigação via IP (`USE_IP_VALIDATION`) é anulada pelo proxy (§5).
2. **Crítico: MySQL do compose** com `MYSQL_ROOT_PASSWORD: ""` + `MYSQL_ALLOW_EMPTY_PASSWORD: yes`, porta **3307 publicada em todas as interfaces** (`docker-compose.yml:27-30`). O servidor conecta como `root` (`config.yaml:164-165`).
3. **Alto: conta admin padrão** `admin` / `admin`, PIN 0000, PIC 000000 (README; hash bcrypt em `db/data/161-admin-data.sql:3`). O personagem "Admin" tem **gm = 6** (nível máximo; `161-admin-data.sql:12`, coluna `gm`). Comandos GM vão de `gm0` a `gm6` (`client/command/commands/gm0…gm6`), com prefixos `@` (jogador) e `!` (GM) (`CommandsExecutor.java:214-215`).
4. **Alto: brute force de senha/PIN/PIC** sem limite efetivo (§3.3), auto-registro aberto, PIN/PIC em texto puro, senha em claro na rede (§3.1).
5. **Alto: dupes abertos** (#223, #273, #220).
6. **Médio: validação server-side fraca.** O anti-cheat (`AutobanFactory`) existe (DAMAGE_HACK, FAST_ATTACK, PACKET_EDIT…), mas `USE_AUTOBAN: false` por padrão (`config.yaml:234`). Ele só gera alertas e log (`AutobanFactory.java:95-112`). Issue #236 questiona o acúmulo de dano em `AbstractDealDamageHandler.parseDamage()`. A base HeavenMS confia bastante no cliente (movimento, dano) [P].
7. **Médio: deadlocks e concorrência.** Aviso herdado (`docs/issues.txt`). PRs abertas #352 (ConcurrentModificationException em caches) e #353 (transferência de mapa concorrente) [C].
8. **Médio: aviso explícito do projeto.** O README lista "Public server" como *non-goal*: "Feel free to launch your own server **at your own risk**. No support will be provided." [C]. Não existe declaração formal de "production ready".
9. **Médio: Docker.** O `Dockerfile` não define `-Xmx` (heap padrão = 25% da RAM do container) nem `-Dwz-path` (usa `wz` relativo ao WORKDIR, o que funciona). O compose publica só as portas do mundo 0, canais 1-3 (`docker-compose.yml:13`). Issue #328 trata de canais no container e #291 da confusão de senha do BD entre Docker e config.

---

## 7. Arquivos WZ/XML (`wz/`)

- São 592 MB e **22 180 arquivos versionados no git** (`git ls-files wz | wc -l`): `Base, Character, Effect, Etc, Item, Map, Mob, Morph, Npc, Quest, Reactor, Skill, Sound, String, TamingMob, UI .wz` em XML [C].
- É o export "Private Server" do HaRepacker: os `.img` dos `.wz` da Nexon **sem sprites**, convertidos para XML (README "WZ files"). Exemplo: `wz/String.wz/Eqp.img.xml` contém nomes e descrições oficiais de itens [C].
- Inclui **customizações** do Cosmic/HeavenMS (o README diz que o servidor exige WZ customizados; `docs/wzchanges_gist.txt`). O cliente correspondente está em `github.com/P0nk/Cosmic-client`.
- **Implicação legal [P]:** os dados (textos, stats, layouts de mapa, quests) são **conteúdo protegido por direitos autorais da Nexon**, sem licença para redistribuição. A licença AGPL-3.0 do repositório (`LICENSE`) cobre o código, **não** esses dados. Para o msidle:
  - não redistribuir publicamente a pasta `wz/` nem os WZ do cliente;
  - manter o uso privado/local;
  - tratar como dado de terceiros fora do controle de licença do projeto.
  - Também vale lembrar que o **próprio código servidor é AGPL-3.0**: se o msidle modificar o Cosmic e oferecê-lo via rede, precisa disponibilizar o código-fonte modificado aos usuários.

---

## 8. Docker

- `docker-compose.yml` [C]:
  - Serviço `maplestory` (build do `Dockerfile`, portas 8484 e 7575-7577, volumes de `config.yaml`, `scripts`, `wz`, `DB_HOST=db`).
  - Serviço `db` (`mysql:8.4.0`, banco `cosmic`, root sem senha, porta `3307:3306`, dados em `./database/docker-db-data`).
  - `depends_on` não espera o MySQL ficar pronto. O servidor tenta por até `INIT_CONNECTION_POOL_TIMEOUT: 90` s (`config.yaml:166`, `DatabaseConnection.java:62-63`).
- `Dockerfile` [C]: build multi-stage (Maven + Corretto 21 → `amazoncorretto:21`). Copia `wz`, `scripts` e `config.yaml` e roda `java -jar ./Server.jar`. O `dependency:go-offline` está desabilitado (comentário nas linhas 17-20).
- Criação do schema: automática, via Liquibase no startup (§4).
- Credenciais padrão: MySQL `root` / vazio; jogo `admin` / `admin` / PIN 0000 / PIC 000000.
- `HOST: 127.0.0.1` dentro do container. Conexões vindas do host Docker chegam pela bridge `172.x`, portanto LAN, e recebem `LANHOST=127.0.0.1`. Funciona localmente "por acaso" [P].

---

## 9. Multiplayer: limites, memória, threads

- **Conexões:** não há limite global de conexões. `CHANNEL_LOAD: 100` é só referência de capacidade e não bloqueia nada [P, `config.yaml:172`]. Sessões de login sem limite por IP quando `DETERRED_MULTICLIENT=false` (`SessionCoordinator.java:130-133`).
- **Threads [C]:**
  - Netty com 2 `NioEventLoopGroup` por servidor (login + cada canal). Os workers têm até 2 × núcleos threads cada, criadas sob demanda.
  - `ThreadManager`: `ThreadPoolExecutor(20, 1000, 77s, fila 50)` (`server/ThreadManager.java:63`).
  - `TimerManager`: `ScheduledThreadPoolExecutor(4)` (`server/TimerManager.java:62`).
  - Hikari: 10 conexões.
  - Mais pool de startup (10) e motores GraalVM JS por script.
  - 1 mundo × 3 canais em uma máquina de 8 núcleos chega a dezenas de threads [P].
- **Memória:** `launch.bat` usa `-Xmx2048m` [C]. [P] Um servidor pequeno (1 mundo, 3 canais, dezenas de jogadores) costuma operar entre 1 e 2 GB de heap. Os mapas são carregados sob demanda e os XML do WZ são parseados em memória. **[NV]** Não foi medido (servidor não executado).
- **Escalabilidade:** processo único e stateful (PlayerStorage, sessões, coordenadores em memória). Não há escala horizontal. O BD é o gargalo do save (#348) [C/P].

---

## 10. Dependências e versões [C] `pom.xml:44-72`

| Componente | Versão |
|---|---|
| Java | **21** (Corretto) |
| Netty (transport, codec, buffer, handler) | 4.2.2.Final |
| mysql-connector-j | 9.3.0 |
| HikariCP | 6.3.0 |
| Jdbi3 | 3.49.5 |
| Liquibase | 4.32.0 |
| SLF4J API | 2.0.17 |
| Log4j2 (core/api/slf4j2-impl) | 2.25.0 (pós-Log4Shell) |
| GraalVM JS / js-scriptengine | 23.0.4 / 24.0.1 (scripts NPC/quest/evento em JS) |
| yamlbeans | 1.17 |
| JUnit / Mockito | 5.13.1 / 5.18.0 (teste) |
| MySQL (Docker) | 8.4.0; README pede "MySQL Community Server 8+" |
| Build | Maven (wrapper `mvnw`), fat jar via maven-assembly-plugin 3.7.1 → `target/Cosmic.jar` |

---

## 11. Atividade do projeto [C]

- O HEAD é de 2026-02-03. Antes dele, 2025-08-03 e uma rodada grande em 2025-07 (Liquibase #309 "major", remoção de NPCs customizados). São 166 commits desde 2025-01-01.
- Autoria desde 2024: cerca de 237 commits de P0nk/Ponk contra poucos de outros contribuidores. **Bus factor = 1.**
- GitHub (consultado via `gh`): 844 estrelas, 401 forks, último push em 2026-02-03. PRs da comunidade abertas sem merge: #354 e #353 (set/2026), #352, #348 e #344 (Helm chart). Cerca de 57 issues abertas, a mais recente a #355 (segurança, 2026-10-27).
- CI: build + testes em PR (`run-build.yml`). Tag semver automática no merge (`bump-version.yml`).
- Tom do mantenedor: o projeto não oferece suporte a servidores públicos (README) e responde de forma seca a pedidos de colaboração (comentários na #273).

---

## 12. Recomendações (para as próximas fases; nada foi alterado)

1. **Corrigir a premissa: Java 21** (Corretto 21 / Temurin 21) em todo o stack do msidle.
2. **Fazer fork do Cosmic** (respeitando a AGPL-3.0) com, no mínimo:
   - suporte a **PROXY protocol** (ou cabeçalho equivalente vindo do proxy) para obter o IP real do cliente;
   - **token de sessão** login→canal (aleatório, uso único, curta duração) validado no `PlayerLoggedinHandler`, corrigindo a #355 independentemente do IP;
   - `return` após a falha de `tryacquireClient()`.
3. **Proxy WS→TCP:**
   - **ignorar o host enviado pelo navegador**;
   - aceitar só uma lista fixa de portas (8484 e 7575…) contra um backend fixo;
   - WSS obrigatório;
   - rate limit de conexões/handshakes por IP real.
4. **Configuração de produção:**
   - `AUTOMATIC_REGISTER: false`, com registro controlado pelo backend web do msidle;
   - `DETERRED_MULTICLIENT` só depois do PROXY protocol;
   - `USE_AUTOBAN: true` (pelo menos alertas);
   - remover ou trocar a conta `admin` semeada (uma changeset em `db/extensions/` pode fazer isso);
   - usuário MySQL dedicado (não root) com senha via secret;
   - MySQL **sem porta publicada**, apenas na rede interna do Docker;
   - `-Xmx` explícito no container.
5. Hash de PIN/PIC (bcrypt) e remoção do fallback de senha em texto puro/SHA sem salt (`Client.java:683`).
6. Avaliar a correção dos dupes #223, #273 e #220 antes de abrir para outros jogadores. Considerar reduzir o intervalo de autosave (hoje 1 h).
7. Garantir que o cliente WASM use **exatamente** os mesmos WZ customizados (Cosmic-client) dos XML do servidor.
8. Não publicar `wz/` nem assets WZ em repositório ou CDN públicos.

---

## 13. Perguntas em aberto

1. O msidle vai expor o jogo a terceiros (multiplayer público) ou só a um grupo privado? Isso define a urgência dos itens 2 a 6 das recomendações.
2. Qual proxy WS→TCP será usado (o `ws_proxy.py` do maplestory-wasm ou um próprio)? Ele consegue enviar PROXY protocol?
3. O registro de contas fica no Cosmic (auto-registro) ou num serviço web próprio?
4. **[NV]** Formato exato do pacote de login do `maplestory-wasm` (6 bytes + HWID) e paridade completa de opcodes v83. Precisa de teste de integração com o servidor rodando.
5. **[NV]** Consumo real de memória/CPU por jogador. Precisa de benchmark com o servidor rodando.
6. Os WZ customizados do Cosmic-client estão disponíveis e são consistentes com os assets que o cliente WASM vai carregar?
