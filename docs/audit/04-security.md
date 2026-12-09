# 04 — Auditoria de Segurança (Fase 0, análise estática)

**Escopo:** `refs/maplestory-wasm` (cliente WASM, proxy WS→TCP e servidores HTTP/asset em Python) e `refs/Cosmic` (servidor Java v83, base HeavenMS, + MySQL).
**Cenário-alvo:** site público com HTTPS/WSS para cerca de 5 a 10 amigos; Cosmic e MySQL em rede privada.
**Método:** leitura de código e configs. Também foram consultadas as issues públicas do GitHub P0nk/Cosmic (#355, #223, #273, #220), só leitura. Nada foi executado contra serviços.
**Legenda:** severidade Crítico / Alto / Médio / Baixo; confiança Comprovado (visto no código) / Provável (deduzido do fluxo) / Não verificado (conhecimento externo ainda não confirmado).

---

## 1. Resumo executivo

Do jeito que está, a stack **não pode ser exposta à internet**. Os problemas estruturais são estes:

1. **O proxy WS é um relay TCP aberto (SSRF).** O cliente manda `host:porta` na primeira mensagem e o proxy conecta em qualquer destino. Não há autenticação, checagem de Origin nem TLS. Qualquer pessoa na internet consegue usá-lo para alcançar o MySQL, a rede interna ou terceiros.
2. **Os defaults do Cosmic são de laboratório.** MySQL roda como `root` com senha vazia e porta publicada. Existe a conta GM `admin/admin` (gm=6). O auto-registro vem ligado. A proteção contra brute force por conta fica efetivamente desligada.
3. **O canal aceita login só pelo ID do personagem** (issue upstream #355, aberta). Durante a troca de canal, outro cliente pode sequestrar o personagem. Atrás do proxy, todos os clientes compartilham o mesmo IP e o mesmo HWID (`00000000`), o que anula `USE_IP_VALIDATION` e todas as defesas de IP/HWID do Cosmic.
4. **O cliente decide o resultado do combate e do movimento.** Dano acima do máximo só gera alerta, e o autoban vem desligado. Posição e teleporte não são validados. Há dupes conhecidos em aberto (merchant #223, Fredrick #273).
5. **Os servidores HTTP em Python servem a raiz inteira do repositório**, com listagem de diretório, `Access-Control-Allow-Origin: *` e imagem Python 3.9 em fim de vida. Para produção, use Caddy ou nginx.

Para 5 a 10 amigos de confiança, o risco do grupo 4 é de integridade do jogo, e não de segurança da infraestrutura. Já os grupos 1 a 3 são exploráveis por qualquer scanner da internet e precisam ser resolvidos antes de qualquer exposição.

---

## 2. Tabela de achados

### 2.1 Proxy WebSocket (`maplestory-wasm/web/ws_proxy.py`)

| ID | Sev. | Conf. | Achado | Evidência | Mitigação |
|---|---|---|---|---|---|
| P-01 | **Crítico** | Comprovado | **Open relay / SSRF.** O destino TCP vem da 1ª mensagem do cliente (`"host:porta"`) e é usado sem nenhum allowlist. Qualquer pessoa alcança `db:3306`, metadados de nuvem (`169.254.169.254:80`), serviços internos ou terceiros (spam/scan com o IP do servidor). | `ws_proxy.py:38-48`, `:67`; o cliente envia o destino em `src/client/Net/SockInternal.cpp:192-194` | Ignorar o destino vindo do cliente, ou validá-lo contra um allowlist fixo no servidor: login `cosmic:8484` e canais `cosmic:7575..757N`. O ideal é mapear um "id de servidor" para o destino. |
| P-02 | Alto | Comprovado | A remapeação de `localhost` em Docker para `host.docker.internal` dá acesso a qualquer porta do **host** (somada ao P-01). | `ws_proxy.py:52-56`, `docker-compose.yml:26-28,35-36` | Remover. Usar nome de serviço fixo na rede Docker. |
| P-03 | Alto | Comprovado | Sem checagem de `Origin`, sem autenticação/token e sem limite de conexões por IP ou global. Qualquer site pode abrir conexões a partir do navegador da vítima (CSWSH), e qualquer bot pode exaurir sockets e FDs. | `ws_proxy.py:27-30`, `:166` (`websockets.serve` sem `origins=`, sem `process_request`) | `origins=["https://seu.dominio"]`, limite de conexões por IP, e opcionalmente um token de sessão emitido pelo site (cookie/JWT curto) validado no handshake. |
| P-04 | Médio | Comprovado | Sem timeouts: `recv()` inicial espera para sempre (slowloris), e `open_connection` não tem timeout. | `ws_proxy.py:38`, `:67` | `asyncio.wait_for(..., 5s)` no 1º recv e no connect. Usar idle timeout. |
| P-05 | Médio | Comprovado | Sem TLS. Escuta `ws://0.0.0.0`. A senha viaja em claro no pacote de login (a criptografia AES-OFB do protocolo v83 tem chave/IV pública e não protege nada). | `ws_proxy.py:161,166`; `LoginPackets.h:39-42`; default `ws` em `Configuration.h:176-179` | Terminar TLS em Caddy/nginx (WSS) e manter o proxy em `127.0.0.1` ou na rede interna. |
| P-06 | Baixo | Comprovado | `max_size` fica no default (1 MiB, aceitável), mas não há rate limit de mensagens. Um `print` por pacote causa inundação de log e consumo de CPU/disco. | `ws_proxy.py:112,132` | Rate limit por conexão e logging em nível debug. |
| P-07 | Baixo | Comprovado | Mensagens de texto são descartadas em silêncio, e exceções são impressas com detalhes. | `ws_proxy.py:114`, `:96` | Fechar a conexão em caso de frame inesperado. |
| P-08 | Alto | Provável | **O proxy colapsa a identidade de rede.** O Cosmic vê todos os jogadores com o IP do proxy. Ban por IP derruba todos, o mesmo vale para limites por IP, e `USE_IP_VALIDATION` fica inútil. O cliente WASM ainda envia HWID todo zero. | `Client.java:193-197` (IP do socket); `LoginPackets.h:43-49` (HWID zerado); `SessionCoordinator.java:102-109` | Passar o IP real ao Cosmic (prefixo tipo PROXY protocol, que exige patch no Cosmic) ou aplicar rate limit/ban no proxy ou reverse proxy. |

### 2.2 Servidores HTTP/asset em Python

| ID | Sev. | Conf. | Achado | Evidência | Mitigação |
|---|---|---|---|---|---|
| H-01 | Alto | Comprovado | `server.py` serve a **raiz do projeto** (`web/..`) com `SimpleHTTPRequestHandler`, que tem **listagem de diretório** ligada. Fica exposto todo o repositório (código, `docker-compose`, scripts, `assets/`, eventualmente `.git`). | `server.py:21,23-25`; compose monta `.:/app` (`docker-compose.yml:11-12`) | Servir só um diretório `dist/` com `index.html`, `build/` e `web/config.json`. Usar Caddy/nginx com `autoindex off`. |
| H-02 | Médio | Comprovado | Range handler lê o trecho inteiro em memória (`f.read(chunk_size)`), e arquivos NX têm centenas de MB. Algumas requisições `Range: bytes=0-` esgotam a RAM. O servidor é single-thread (`TCPServer`), então um cliente lento bloqueia todos. | `server.py:66-68`, `:116` | Não usar em produção. |
| H-03 | Médio | Provável | `server_fast.py`: a checagem de traversal usa `startswith` sem separador. Um diretório irmão com prefixo igual (`maplestory-wasm2/`) passaria. Também segue symlinks. Na prática a `yarl`/aiohttp normaliza `..`, o que reduz o risco. | `server_fast.py:35-39` | Usar `Path.resolve().is_relative_to(root)`. Em produção, substituir por Caddy/nginx. |
| H-04 | Baixo | Comprovado | `Access-Control-Allow-Origin: *` em tudo, e `no-store` desabilita cache (custo de banda). | `server.py:30-31`, `server_fast.py:22-23` | Remover CORS `*`. Usar cache imutável com hash para WASM/NX. Manter COOP/COEP. |
| H-05 | Médio | Comprovado | `assets_server.py`: `chunk_size`, `start` e `end` vêm do cliente sem limites (um `chunk_size` de 2 GB ou um intervalo de milhões de chunks causa DoS de memória e CPU). Índice negativo gera exceção, e a mensagem de erro (`str(e)`) volta ao cliente. `max_size` é de 50 MB. Qualquer arquivo pelo **nome** (`Path.name`) é servido a partir de `.`, `assets/`, `wz/` e `data/` (exemplo: `docker-compose.yml`, `config.json`). | `assets_server.py:46-65,122-133,185-190,216`; `--directory .` em `docker-compose.yml:45` | Usar allowlist de arquivos `.nx`, `chunk_size` fixo no servidor, limite de chunks por requisição e `max_size` pequeno. Melhor ainda: trocar o protocolo WS por HTTP Range servido por Caddy/nginx/CDN. |
| H-06 | Médio | Comprovado | O cliente aceita `?assets_url=` na URL da página e passa a baixar assets de um servidor arbitrário. Um link malicioso envenena o cache **IndexedDB persistente** da origem com NX forjado, que depois é parseado por C++ dentro do WASM. | `src/client/LazyFS/LazyFS.cpp:24-28` | Remover o parâmetro em produção e definir CSP `connect-src` restrito ao próprio domínio. |
| H-07 | Médio | Comprovado | Imagem `python:3.9-slim` (Python 3.9 em EOL desde out/2025), rodando como root. `aiohttp` usado sem pin. | `docker/web.Dockerfile:1-7`; `server_fast.py:13`; `requirements.txt` | Python 3.12+ e usuário não-root, com dependências pinadas e hash. |

**Conclusão sobre o servidor HTTP Python:** ele é adequado só para desenvolvimento. Online, deve ser substituído por **Caddy** (TLS automático, `file_server` sem `browse`, `reverse_proxy` para o WS) ou nginx. COOP/COEP precisam ser mantidos para o `SharedArrayBuffer`.

### 2.3 Autenticação e credenciais do Cosmic

| ID | Sev. | Conf. | Achado | Evidência | Mitigação |
|---|---|---|---|---|---|
| A-01 | **Crítico** | Comprovado | MySQL com usuário `root` e **senha vazia**. No compose, `MYSQL_ALLOW_EMPTY_PASSWORD` está ligado e a porta **3307 é publicada** no host. Somado a P-01, o banco fica acessível da internet. | `config.yaml:163-165`; `Cosmic/docker-compose.yml:26-30` | Criar usuário dedicado `cosmic` só com privilégios no schema `cosmic`, com senha forte vinda de env/secret. Remover `ports:` do db. |
| A-02 | **Crítico** | Comprovado | **Conta GM padrão `admin`/`admin`**, criada por migração Liquibase com personagem `Admin` de gm=6 (que dá acesso a `!setgmlevel` e `!shutdown`). | `src/main/resources/db/data/161-admin-data.sql:3,10-12`; `changelog-data.xml:51`; `README.md:114-116` | Remover o changeset (ou apagar e trocar a senha) antes do primeiro start público. Criar o GM manualmente. |
| A-03 | Alto | Comprovado | `AUTOMATIC_REGISTER: true`. Qualquer login com usuário inexistente cria conta. Isso permite spam de contas e enche o DB, e cada criação gera bcrypt custo 12 (DoS de CPU). | `config.yaml:187`; `LoginPasswordHandler.java:80-99` | `false`. Fazer cadastro por convite ou pelo site, com rate limit. |
| A-04 | Alto | Comprovado | **Proteção contra brute force inefetiva.** (a) O limite por conexão (5 tentativas) zera a cada reconexão. (b) O limite por conta (`MAX_ACCOUNT_LOGIN_ATTEMPT`) só roda se `DETERRED_MULTICLIENT` estiver `true`, e o default é `false`. (c) Bug: `LOGIN_ATTEMPT_DURATION` é documentado em segundos, mas somado como **milissegundos** (expira em 120 ms). | `Client.java:644-649`; `SessionCoordinator.java:186-189,199`; `LoginStorage.java:43`; `config.yaml:190,195-196` | Rate limit no proxy/reverse proxy e patch para lockout por conta independente do multiclient (`* 1000`). Senhas fortes. |
| A-05 | Alto | Comprovado (upstream #355, aberta) | **Sequestro de sessão na troca de canal.** `PlayerLoggedinHandler` aceita qualquer `cid` enquanto a conta está em `LOGIN_SERVER_TRANSITION` (janela de até 30 s). Com `USE_IP_VALIDATION: false` (default), não há vínculo nenhum. Atrás do proxy, mesmo com `true`, todos compartilham IP e HWID. IDs de personagem aparecem para outros jogadores no mapa. | `PlayerLoggedinHandler.java:155-176`; `Server.java:1819-1832`; `Client.java:868-869`; `config.yaml:215` | Patch: token de transição aleatório por sessão, gerado no login/troca de canal e exigido no `PLAYER_LOGGEDIN` (o v83 tem campo de "client id"/cookie no pacote de server IP; ver TODO em `PlayerLoggedinHandler.java:114`). |
| A-06 | Médio | Comprovado | **Pass-the-hash:** se a comparação bcrypt falha, o código testa `pwd.equals(passhash)`. Quem obtém o hash do DB loga enviando o próprio hash. Também aceita senha em texto puro e SHA-1/SHA-512 legados. | `Client.java:681-683` | Remover os ramos legados após a migração e aceitar só bcrypt. |
| A-07 | Baixo | Comprovado | PIC e PIN são guardados e comparados em **texto puro**. `pic.equals` não usa comparação em tempo constante. O bypass de PIC/PIN é indexado por HWID, que é zero para todos os clientes WASM. | `Client.java:624-638`; `config.yaml:184-185` | Hash de PIC/PIN, ou `BYPASS_*_EXPIRATION: 0`. |
| A-08 | Baixo | Comprovado | `hashpwSHA512` usa `pwd.length()` (caracteres) como número de bytes UTF-8, o que trunca senhas com caracteres não-ASCII (só no caminho legado). | `LoginPasswordHandler.java:56-59` | Irrelevante se `BCRYPT_MIGRATION` ficar ligado e os ramos legados forem removidos. |
| A-09 | Médio | Comprovado | Login e canais fazem bind em todas as interfaces (`bind(port)`), e o compose publica 8484 e 7575-7577 no host. O container roda como root. | `net/netty/LoginServer.java:27`; `ChannelServer.java:29`; `Cosmic/docker-compose.yml:7-13`; `Dockerfile:30-46` | Não publicar portas: usar só a rede Docker interna, acessada pelo proxy. Usar `USER` não-root. |

### 2.4 Comandos GM e scripting

| ID | Sev. | Conf. | Achado | Evidência | Mitigação |
|---|---|---|---|---|---|
| G-01 | Médio | Comprovado | Três comandos registrados no bloco GM2 ficaram com **rank 0** (qualquer jogador). `@mobskill` aplica qualquer skill de mob a todos os monstros do mapa (cura, buffs, invocação), o que serve para griefing e para quebrar PQs e bosses. `@loot` funciona como vac de itens próprios. | `CommandsExecutor.java:424-426`; `commands/gm2/MobSkillCommand.java:19-38`; `LootCommand.java:42-50` | Passar para rank 2+. |
| G-02 | Info | Comprovado | Comandos GM6 perigosos: `setgmlevel`, `shutdown`, `addworld`/`removeworld`, `getacc`, `dcall`, `devtest`. Os GM3/4 incluem `givems`, `givenx`, `proitem`, `seteqstat`, `exprate` e `ban`. Só a conta admin padrão (A-02) torna isso explorável. | `CommandsExecutor.java:~465-560` | Manter apenas 1 GM, com senha forte, e logar o uso de comandos. |
| G-03 | Baixo | Comprovado | Scripts JS (GraalVM) rodam com `allowHostAccess` e `allowHostClassLookup`, ou seja, código de script vira código Java arbitrário. Jogadores não injetam script, então o risco é de cadeia de suprimento (pasta `scripts/` montada por volume). | `scripting/AbstractScriptManager.java:83-86`; `Cosmic/docker-compose.yml:18` | Montar `scripts/` somente leitura e revisar PRs de scripts. |

### 2.5 Validação server-side (anti-cheat / dupes)

| ID | Sev. | Conf. | Achado | Evidência | Mitigação |
|---|---|---|---|---|---|
| V-01 | Alto | Comprovado | **O dano é decidido pelo cliente.** O servidor calcula um máximo teórico, mas acima de 1,5x ou 5x apenas gera alerta ou ponto de autoban. O dano **é aplicado mesmo assim** (`damageLines.add`). Excesso de linhas também só gera ponto. `USE_AUTOBAN: false`. | `AbstractDealDamageHandler.java:862-886`; `config.yaml:234` | Fazer clamp do dano em `maxWithCrit` (e das linhas em `attackCount`) em vez de só alertar. Avaliar `USE_AUTOBAN` com log antes. |
| V-02 | Alto | Comprovado | **Movimento sem validação.** Os fragmentos de movimento (posição absoluta, teleporte) do cliente são aceitos. Hack de distância só alerta e reposiciona o mob. Isso permite teleporte, vac de mobs e ataque à distância. | `AbstractMovementPacketHandler.java:44-120`; `AbstractDealDamageHandler.java:252-254` | Checagem de velocidade/delta por tick e validação de foothold. Pode ser opcional para o público-alvo. |
| V-03 | Médio | Comprovado (upstream #223, #273) | Dupes conhecidos e **abertos**: Hired Merchant com 2 personagens (#223), itens one-of-a-kind via Fredrick (#273), recompensas abusando de espaço no inventário (#220). | GitHub P0nk/Cosmic issues #223, #273, #220 | Desabilitar Hired Merchant/Fredrick até haver correção. Acompanhar as issues. |
| V-04 | Baixo | Provável | O storage não verifica se foi aberto via NPC, então o pacote dá acesso remoto ao armazém. A validação de slot e mesos existe. | `StorageProcessor.java:55-75,201-231` | Flag "storage aberto" setada pelo NPC. |
| V-05 | Info | Comprovado | **Pontos positivos:** shop valida quantidade e slot/itemId (`NPCShopHandler.java:43-52`, `Shop.java:86-117,194-215`); trade rejeita meso negativo (`Trade.java:180-191`); drop de meso limitado a 10–50000 (`MesoDropHandler.java:53`); storage trata overflow (`StorageProcessor.java:201-231`); tamanho de pacote limitado a 16 bits (`PacketDecoder.java:27-28`); `IdleStateHandler` presente (`ServerChannelInitializer.java:58`). | — | — |

### 2.6 Dependências

Versões encontradas: `Cosmic/pom.xml:50-61` e `maplestory-wasm/web/requirements.txt`. Os CVEs abaixo vêm de conhecimento público e **não foram verificados com scanner**. Rode `mvn org.owasp:dependency-check-maven:check` e `pip-audit`.

| Componente | Versão | Situação | Sev. |
|---|---|---|---|
| netty (transport/codec/buffer/handler) | 4.2.2.Final | Houve correções em 4.2.4/4.2.5 (ex.: CVE-2025-55163 "MadeYouReset" HTTP/2; CVE-2025-58056/58057 em codec HTTP e compressão). Afetam sobretudo módulos HTTP e compressão que o Cosmic não usa no protocolo TCP próprio. Atualizar mesmo assim. | Baixo (Não verificado) |
| log4j-core | 2.25.0 | Fora das versões do Log4Shell. Houve correção menor depois (ver 2.25.3+). | Baixo (Não verificado) |
| mysql-connector-j | 9.3.0 | Sem CVE crítico conhecido. Atualizar para o patch mais recente. | Baixo |
| GraalVM js / js-scriptengine | 23.0.4 / 24.0.1 | Versões **descasadas**, e o GraalVM recebe CPUs trimestrais da Oracle. Alinhar e atualizar. | Baixo/Médio (Não verificado) |
| yamlbeans | 1.17 | Desserialização YAML pode instanciar classes arbitrárias, mas só lê `config.yaml`, que é confiável. | Baixo |
| HikariCP 6.3.0, jdbi 3.49.5, liquibase 4.32.0, slf4j 2.0.17 | — | Sem pendências conhecidas relevantes. | — |
| mysql (imagem) | 8.4.0 | LTS com patch antigo. Usar a 8.4.x mais recente. | Médio |
| amazoncorretto:21 / maven:3.9.6 | tags flutuantes/antigas | Fixar digest e rodar como não-root. | Baixo |
| websockets (Python) | 12.0 | Sem CVE conhecido. O CVE-2021-33880 afeta < 9.1. | Baixo |
| aiohttp | **sem pin** | Teve vários CVEs em 2024-2025 (ex.: CVE-2024-23334 em static com symlinks, request smuggling). Pinar a versão mais recente, ou nem usar (Caddy). | Médio |
| python:3.9-slim | EOL | Sem patches de segurança. | Médio |
| emsdk 4.0.21 | build-time | Só afeta o build. | — |

---

## 3. Requisitos mínimos antes de expor à internet (checklist)

**Rede e borda**
- [ ] Apenas **443** (e 80 para redirect/ACME) abertos publicamente. Cosmic (8484/75xx), MySQL, proxy WS e asset server ficam só em rede privada ou Docker interna, sem `ports:` publicados.
- [ ] Reverse proxy **Caddy/nginx** com TLS: `file_server` sem listagem, `reverse_proxy /ws` para o proxy WS (WSS) e assets por HTTP Range com cache.
- [ ] Headers: COOP/COEP (necessários), CSP com `connect-src 'self' wss://dominio`, sem `ACAO: *`, HSTS.
- [ ] Firewall de host (ufw/nftables) negando tudo exceto 80/443 e SSH restrito (chave, sem senha).

**Proxy WS (reescrever ou corrigir)**
- [ ] **Destino fixo/allowlist no servidor** e destino do cliente ignorado (corrige P-01 e P-02).
- [ ] Checagem de `Origin`, limite de conexões por IP e global, timeouts de handshake, connect e idle, rate limit de bytes/mensagens.
- [ ] Opcional, mas recomendado: **gate de acesso** (token emitido pelo site após login/convite, ou basic auth no Caddy, ou allowlist de IPs/VPN tipo Tailscale) para que só amigos abram o WS.
- [ ] Repassar o IP real ao Cosmic, ou aplicar ban/rate limit na borda.

**Cosmic e MySQL**
- [ ] Remover/alterar a conta `admin/admin` (`161-admin-data.sql`) antes do primeiro start.
- [ ] Usuário MySQL dedicado com senha forte via secret, sem root e sem senha vazia. Volume do DB com backup.
- [ ] `AUTOMATIC_REGISTER: false`. Contas criadas por convite.
- [ ] Corrigir o sequestro na troca de canal (A-05 / #355) com token de transição.
- [ ] Lockout por conta funcional (A-04) e rate limit de login na borda.
- [ ] Rebaixar `@mobskill`, `@loot` e `@gachalist` para rank GM (G-01).
- [ ] Desativar Hired Merchant/Fredrick até os dupes serem corrigidos (V-03).
- [ ] Clamp de dano em vez de só alertar (V-01). Ativar `USE_AUTOBAN_LOG` e revisar logs.
- [ ] Containers não-root, imagens com digest fixo, `scripts/` montado somente leitura.

**Operação**
- [ ] `pip-audit` e OWASP dependency-check no CI. Atualizar netty, GraalVM, a imagem MySQL e o Python.
- [ ] Logs de login (sucesso/falha) e de comandos GM, com retenção.
- [ ] Backup automatizado do MySQL e teste de restore.
- [ ] Repositório público sem segredos (`config.yaml` com credenciais fora do git; usar env).

---

## 4. Licenças e assets (sinalização, sem parecer jurídico)

- **maplestory-wasm:** AGPL-3.0 (`LICENSE`, `src/client/LICENSE`, `README.md:281-285`). **Cosmic:** também AGPL-3.0 (`Cosmic/LICENSE`, cabeçalhos como `net/server/Server.java`).
- **Obrigação relevante (AGPL §13):** quem disponibiliza uma versão **modificada** para usuários interagirem pela rede precisa oferecer a esses usuários o **código-fonte correspondente** da versão em execução. Isso inclui o cliente WASM servido ao navegador e o servidor Cosmic modificado, mesmo sem "distribuir" binários. Sugestão prática: link visível "Código-fonte" no site apontando para o repositório/tag exata do deploy, mantendo avisos de copyright e licença.
- Código novo que se combine/linke com esses componentes tende a herdar a AGPL. Vale confirmar a estratégia de licença do msidle com quem for responsável pelo projeto.
- **Assets proprietários (risco alto, não jurídico):** os arquivos `.wz`/`.nx` (e o XML extraído em `Cosmic/wz/`, copiado para a imagem Docker em `Cosmic/Dockerfile:35`) são dados da NEXON. O próprio README diz que o usuário deve fornecer cópias legais e que MapleStory é marca da NEXON (`maplestory-wasm/README.md:271-275`). **Servir publicamente os NX pelo site/asset server é distribuição desses assets.** Somado ao uso da marca, isso aumenta a exposição a takedown/DMCA. Recomenda-se: nada de assets no repositório público, acesso restrito ao grupo de amigos (gate de autenticação), nada de "MapleStory" no domínio/marca e avaliação jurídica própria se houver dúvida.

---

## 5. Recomendações por fase

- **Fase 0 (agora, local):** nada exposto. Registrar decisões em `docs/decisions/` (proxy próprio com allowlist; Caddy na borda; gate de acesso para amigos).
- **Fase 1 (protótipo jogável em LAN/VPN):** usar Tailscale/WireGuard em vez de internet aberta, o que evita a maioria dos riscos de borda. Aplicar já A-01, A-02, A-03, G-01 e P-01.
- **Fase 2 (exposição pública restrita):** checklist da seção 3 completo. Patch de A-05 (token de transição) e A-04. Caddy + WSS + gate de acesso. Containers não-root. Varredura de dependências.
- **Fase 3 (endurecimento de jogo):** clamp de dano (V-01), validação de movimento (V-02), correção ou desativação de merchant/Fredrick (V-03), flag de storage (V-04), repasse do IP real ao Cosmic (P-08) e telemetria de autoban.
