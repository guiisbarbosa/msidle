# Contas: sem auto-registro e sem admin padrão (tarefa 1.6)

Registro de 2026-12-09. Decisão: [ADR-007](../decisions/ADR-007-contas-e-autenticacao.md).

## O que mudou

| Onde | Mudança |
|---|---|
| fork `Cosmic`, branch `msidle` (`678fdb58d`) | removido o changeset 161 (`161-admin-data.sql`), que criava a conta `admin/admin`, um personagem `Admin` com GM 6 e itens |
| `scripts/init_local_env.py` | o `config.yaml` passa a ser sempre regerado e leva `AUTOMATIC_REGISTER: false` |
| `scripts/create_account.py` | administração de contas: `create`, `reset-password`, `lock`, `unlock`, `set-gm`, `list` |
| `infra/tools/` + serviço `tools` no `compose.yaml` | container de administração (Python 3.12, `bcrypt`, `PyMySQL`), profile `tools`, só na rede interna |

## Como usar

```powershell
docker compose run --rm tools create_account.py create amigo01
docker compose run --rm tools create_account.py reset-password amigo01
docker compose run --rm tools create_account.py lock amigo01
docker compose run --rm tools create_account.py unlock amigo01
docker compose run --rm tools create_account.py set-gm NomeDoPersonagem 6
docker compose run --rm tools create_account.py list
```

- **Nome da conta:** de 4 a 12 letras ou dígitos.
- **Senha:** gerada pelo script, com 12 caracteres, e mostrada uma única vez. O banco guarda só o hash bcrypt de custo 12. O script não aceita senha por argumento para que ela não fique no histórico do terminal.
- **Primeiro login:** o jogador aceita os termos de uso e define PIN e PIC no cliente, como acontecia com o auto-registro.
- **GM:** `set-gm` vale para um personagem, então crie o personagem antes. O nível novo vale a partir do próximo login.

## Verificação (evidência)

| Critério | Resultado |
|---|---|
| Banco recriado (`down -v`) com o fork novo | Liquibase ok (30 593 linhas, antes 30 646); `accounts` = 0, `characters` = 0, changeset 161 ausente de `DATABASECHANGELOG` |
| Config dentro do container | `AUTOMATIC_REGISTER: false` |
| Log do Cosmic | `Cosmic is now online`, 0 linhas com `error`/`exception` |
| `create` | conta criada, hash `$2b$12$` com 60 caracteres, `banned = 0` |
| `lock` / `list` / `unlock` | estado `bloqueada` aparece no `list` e volta a `ok` |
| `reset-password` | uma senha nova impressa e o hash no banco mudou |
| Erros | conta duplicada, nome inválido, conta inexistente, personagem inexistente e nível de GM fora de 0–6: todos com mensagem clara e código de saída 1 |
| Compatibilidade do hash | hash do `bcrypt` do Python verificado pelo `tools.BCrypt.checkpw` do próprio `Server.jar`: senha certa `true`, errada `false` |
| Usuário do container `tools` | `uid=10002(tools)` |

As contas criadas no teste foram apagadas depois.

## Ainda não verificado

- **Login real pelo cliente.** Ainda não temos cliente conectando (proxy na 1.7, assets na 1.8+). O que está provado é que o Cosmic aceita o formato do hash; o fluxo completo de login fica para o smoke test da 2.1.
- **Lockout por tentativas.** O Cosmic conta tentativas por conexão, não por conta, então isso não protege contra força bruta. É a tarefa 2.5 (ADR-008).
- **Dependências do `tools`.** As versões estão fixas, mas sem hash (`--require-hashes`). Reavaliar antes da Fase 3.
