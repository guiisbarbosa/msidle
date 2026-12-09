# ADR-007 — Contas e autenticação (sem auto-registro, sem portal web)

- **Status:** Aceita
- **Data:** 2026-12-09

## Problema

O Cosmic vem com `AUTOMATIC_REGISTER: true`: qualquer login com usuário inexistente cria conta (`LoginPasswordHandler.java:80-99`), sem rate limit e com bcrypt custo 12 por criação (DoS de CPU). Ele também semeia `admin/admin` gm=6 (`db/data/161-admin-data.sql`). O público é de 5 a 10 amigos conhecidos. Como as contas devem ser criadas? Precisamos de um portal web?

## Alternativas

1. **Auto-registro desligado; contas criadas pelo admin com script em container.**
2. Auto-registro ligado, "protegido" pela URL não divulgada.
3. Portal web de cadastro por convite (Python), com rate limit.
4. Gate de acesso adicional no Caddy (basic auth ou token em cookie) antes do jogo.

## Comparação

| Critério | 1. Script do admin | 2. Auto-registro | 3. Portal web | 4. Gate extra |
|---|---|---|---|---|
| Complexidade | Baixa (1 script Python: bcrypt + INSERT) | Nenhuma | Média/alta (formulários, CSRF, sessão, e-mail ou convite) | Média: o WS em subdomínio não herda basic auth; token em cookie exige `forward_auth` |
| Manutenção | Mínima | — | Mais um serviço exposto | Mais uma peça |
| Custo | Zero | Zero | Tempo | Tempo |
| Segurança | Superfície zero nova; senhas fortes geradas | Qualquer scanner cria contas | Nova superfície web | Reduz descoberta |
| Adequação a 5–10 amigos | ✔ | ✘ | Excesso | Opcional |

## Decisão

**Opção 1.**

- `AUTOMATIC_REGISTER: false` **desde a Fase 1** (local), para criar o hábito cedo.
- `scripts/create_account.py`, executado via `docker compose run --rm tools ...`:
  - gera senha aleatória forte;
  - grava hash **bcrypt custo 12** (o `tools/BCrypt.java` aceita `$2a$` e `$2b$`, linhas 786-789);
  - insere em `accounts` usando o usuário MySQL `cosmic`.
- Comandos derivados (mesmo script):
  - `reset-password`;
  - `set-gm` (só para a conta do admin);
  - `lock`/`unlock`.
- O admin entrega a senha por canal privado. PIN e PIC são definidos pelo jogador no 1º login.
- Conta `admin/admin` removida antes do 1º boot exposto (ADR-008). O GM é criado pelo script, com senha forte.
- **Sem portal web** nas Fases 1–3: com poucos usuários conhecidos, ele só adiciona superfície de ataque e código a manter. Reavaliar se o grupo passar de ~20 pessoas ou se os amigos precisarem trocar senha sem o admin.
- **Gate extra (opção 4): não adotado agora.** Proteções da Fase 2: Origin, limites no proxy, lockout por conta e senhas fortes. Reavaliar na Fase 3 se aparecer tráfego hostil nos logs.

## Consequências

- O admin é o gargalo para criar contas e redefinir senhas. Aceitável para 5–10 pessoas.
- Senha é a única credencial e trafega só dentro de WSS (TLS na borda).
- O lockout por conta precisa funcionar (ADR-008, tarefa 2.5). O fallback "pass-the-hash" é removido.
