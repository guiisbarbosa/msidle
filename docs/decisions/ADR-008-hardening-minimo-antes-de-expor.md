# ADR-008 — Endurecimento mínimo antes de expor a amigos

- **Status:** Aceita
- **Data:** 2026-12-09

## Problema

Do jeito que vem, a stack não pode ir para a internet (relatório 04). Ela tem:

- proxy open relay;
- MySQL `root` sem senha e publicado;
- `admin/admin` gm=6;
- auto-registro;
- brute force sem lockout efetivo (`DETERRED_MULTICLIENT: false` + bug segundos×ms em `LoginStorage.java:43`);
- pass-the-hash (`Client.java:683`);
- sequestro de sessão #355;
- comandos `@mobskill`/`@loot` com rank 0;
- dupes abertos.

Precisamos de um conjunto **mínimo e obrigatório**, separado do que pode esperar.

## Alternativas

1. **Checklist obrigatório (Fase 2) antes de qualquer exposição + itens de integridade na Fase 4.**
2. Expor primeiro e endurecer depois.
3. Endurecer tudo, incluindo anti-cheat completo, antes de expor.

## Comparação

| Critério | 1. Mínimo obrigatório | 2. Expor antes | 3. Tudo antes |
|---|---|---|---|
| Complexidade | Média, com tarefas pequenas | Nenhuma | Alta (validação de movimento e dano é difícil) |
| Segurança | Cobre o que scanners exploram e o que afeta a conta | Inaceitável (SSRF, DB aberto, GM padrão) | Máxima |
| Prazo até jogar com amigos | Semanas [NV] | Imediato | Meses |

## Decisão

**Opção 1.** Gate da Fase 3: **todos** os itens abaixo concluídos e verificados.

**Rede e borda**
1. Proxy endurecido conforme a ADR-004: host fixo, allowlist de portas, Origin, limites, timeouts, sem log por pacote.
2. Serviço de assets endurecido: só `*.nx` do diretório de dados, `chunk_size` fixo, teto de chunks por pedido, `max_size` pequeno, Origin, erro genérico.
3. TLS na borda (Caddy), só 22/80/443 abertos, serviços internos sem `ports:`, nenhum `server.py`.

**Cosmic (fork)**
4. Token de transição login→canal (#355). Ver ADR-004.
5. Lockout por conta independente de `DETERRED_MULTICLIENT` + correção segundos→ms.
6. Remover o fallback texto puro/SHA sem salt/igualdade com o hash (pass-the-hash), mantendo só bcrypt.
7. `return` após falha de `tryacquireClient()` (`PlayerLoggedinHandler.java:117-120`).
8. `@mobskill` e `@loot` para rank 2+.
9. Remover `admin/admin`: changeset Liquibase de limpeza no fork (cobre DB já inicializado). GM criado pelo script (ADR-007).
10. `AUTOMATIC_REGISTER: false`, `BYPASS_PIN_EXPIRATION: 0`, `BYPASS_PIC_EXPIRATION: 0` (o HWID é sempre zero no cliente WASM).
11. Hired Merchant e Fredrick desativados até haver correção de #223/#273.
12. `DB_USER`/`DB_PASS` lidos de env (patch análogo ao `DB_HOST`); usuário MySQL `cosmic` com privilégios só no schema; senhas em secrets do compose.

**Containers e dependências**
13. Containers não-root, imagens com digest fixado, `scripts/` do Cosmic montado somente leitura, `JAVA_TOOL_OPTIONS=-Xmx1536m`, Python 3.12, bump de Netty 4.2.x e MySQL 8.4.x; `pip-audit` e dependency-check sem crítico/alto.

**Operação e licença**
14. Backup + restore testado (ADR-005) e logs de login e de comandos GM com retenção.
15. Link "Código-fonte" (AGPL) e fonte Arial substituída.

**Fica para depois (Fase 3/4, risco aceito para amigos de confiança):** PROXY protocol/IP real (3.9), clamp de dano e validação de movimento, hash de PIN/PIC, autosave menor, flag de storage aberto via NPC, `USE_AUTOBAN`.

## Consequências

- Os itens 4 a 12 geram um diff contido no fork do Cosmic, documentado no README do fork, um item por commit. Os itens 4 e 5 são candidatos a PR upstream.
- O smoke test (2.1) e os testes negativos de cada item são o critério de aceite. Sem teste, o item não conta como feito.
- Amigos de confiança ainda podem trapacear (dano e movimento decididos pelo cliente). Risco aceito e documentado.
