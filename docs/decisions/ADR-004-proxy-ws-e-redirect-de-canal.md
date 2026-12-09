# ADR-004 — Proxy WebSocket→TCP e modelo de rede do redirect de canal

- **Status:** Aceita
- **Data:** 2026-12-09

## Problema

O navegador não abre TCP, então o cliente fala com um proxy WS→TCP. Hoje:

- o cliente abre `ws(s)://host:porta` **sem path** e manda `"host:porta"` como 1ª mensagem (`SockInternal.cpp:119-136,193-195`);
- o proxy `ws_proxy.py` conecta em **qualquer destino**, o que faz dele um open relay/SSRF [C];
- no redirect login→canal, o Cosmic manda IPv4 + porta (`PacketCreator.java:854-879`) e o cliente abre outro WS no mesmo proxy;
- atrás do proxy, o Cosmic vê **todos os jogadores com o IP do proxy**. Isso anula `USE_IP_VALIDATION`, ban por IP e `DETERRED_MULTICLIENT`, e afeta o mapa HWID-por-IP da transição (`SessionCoordinator.pickLoginSessionHwid`). Há ainda a #355, sequestro de sessão por falta de token.

Precisamos decidir o proxy, como o destino é escolhido e se o Cosmic precisa do IP real (PROXY protocol), e em que fase.

## Alternativas

**Proxy:**
1. **Manter o proxy Python do fork, com patch**: host fixo, allowlist de portas, Origin, limites e timeouts.
2. Reescrever em Rust no modelo do Maplewright (porta no path).
3. websockify ou outro proxy genérico.
4. Deixar o proxy como está, isolado por rede Docker.

**IP real / sessão:**
- (a) **Token de transição no Cosmic + cliente (Fase 2) e PROXY protocol depois (Fase 3).**
- (b) PROXY protocol já na Fase 2, sem token.
- (c) Nada: aceitar o IP do proxy.

## Comparação

| Critério | 1. Python + patch | 2. Rust | 3. websockify | 4. Sem patch |
|---|---|---|---|---|
| Complexidade | Baixa (~50–100 linhas, linguagem da stack) | Alta (linguagem nova) | Média: protocolo de 1ª mensagem incompatível, exige mudar o cliente | Nenhuma |
| Manutenção | Junto do cliente, no mesmo fork | Toolchain extra | Dependência externa | — |
| Segurança | Boa com allowlist + Origin + limites | Boa | Boa | **Inaceitável online**: ainda alcança qualquer porta do container e o gateway |

| Critério | (a) Token + PROXY depois | (b) Só PROXY protocol | (c) Nada |
|---|---|---|---|
| Corrige #355 | **Sim**, independente de IP e de NAT compartilhado | Só se amigos tiverem IPs distintos (falha com 2 amigos na mesma casa) | Não |
| Corrige HWID por IP na transição | Sim (HWID guardado junto do token) | Sim | Não |
| Esforço | Mudança nos 2 forks (Cosmic e cliente) | Cosmic (`netty-codec-haproxy`) + proxy | Zero |
| Benefício extra | — | Logs e ban por IP real | — |

## Decisão

1. **Proxy:** manter `ws_proxy.py` **no fork do `maplestory-wasm`** (fica junto do cliente, cujo protocolo de 1ª mensagem ele implementa), em Python 3.12. Patch obrigatório antes de qualquer exposição (tarefa 2.2):
   - **ignorar o host enviado pelo cliente** e conectar sempre em `TARGET_HOST` (ex.: `cosmic`);
   - aceitar só a porta pedida se estiver em `ALLOWED_PORTS` (`8484,7575-7577`; o Cash Shop reutiliza porta de canal);
   - `ALLOWED_ORIGINS` (domínio do jogo);
   - limite de conexões por IP real (lido de `X-Forwarded-For` **só** quando a conexão vem do Caddy) e limite global;
   - timeouts: 1ª mensagem 5 s, connect 5 s, idle maior que o PING do Cosmic (30 s);
   - nenhum log por pacote; frame inesperado fecha a conexão.
2. **Redirect de canal:** sem mudar o protocolo. `HOST`/`LANHOST`/`LOCALHOST` do Cosmic ficam em `127.0.0.1` (o IP vira só um "rótulo"); o cliente reescreve loopback; **o proxy decide o host e valida só a porta**. Na Fase 1 local, o proxy upstream sem patch funciona com `IS_DOCKER=true` + `WS_PROXY_LOCALHOST_TARGET=cosmic`, preso em `127.0.0.1` [P; validar na 1.10].
3. **Sessão / IP:** opção **(a)**. **Token de transição** aleatório (≥ 64 bits, `SecureRandom`), de uso único, TTL ≤ 30 s, guardado com `cid`, conta e HWID, e exigido no `PLAYER_LOGGEDIN`. Implementado nos dois forks na **Fase 2** (tarefa 2.4); o formato exato no pacote é definido na implementação. **PROXY protocol v1** (proxy → Cosmic) fica na **Fase 3** (tarefa 3.9), para logs e ban por IP real. Até lá, rate limit e bloqueio por IP ficam no proxy.

## Consequências

- O cliente não precisa de mudança para o modelo de destino fixo. A config de produção só aponta `ProxyIP`/`ProxyPort` para `ws.jogo.dominio:443`.
- Ao mudar o número de mundos ou canais, é preciso atualizar `ALLOWED_PORTS`.
- `USE_IP_VALIDATION`, `DETERRED_MULTICLIENT` e ban por IP continuam **desligados ou ineficazes** até a 3.9. Isso fica documentado.
- O token cria um diff que não é trivial em dois forks. É a correção crítica da #355 e candidata a PR upstream.
- Smoke test em Python (2.1) é obrigatório para validar proxy e token a cada mudança.
