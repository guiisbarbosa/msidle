# scripts/

Utilitários em Python 3.12, executados dentro de containers sempre que possível.

| Script (planejado) | Função | Tarefa |
|---|---|---|
| `extract_server_wz.py` ✅ | extrai `wz/` do commit upstream do Cosmic para `data/server-wz/` (`--force` refaz) | 1.4 |
| `init_local_env.py` ✅ | gera senhas do MySQL em `data/secrets/` (`--force` gera novas) e sempre regera o `config.yaml` do Cosmic em `data/config/` (banco, auto-registro desligado) | 1.5 / 1.6 |
| `create_account.py` ✅ | `create`, `reset-password`, `lock`, `unlock`, `set-gm`, `list`; senha aleatória de 12 caracteres, bcrypt custo 12. Roda no container `tools`: `docker compose run --rm tools create_account.py ...` | 1.6 |
| verificação de alinhamento | compara IDs entre `data/server-wz` e `data/client-nx` | 1.9 |
| smoke test | login → canal via proxy, headless | 2.1 |
