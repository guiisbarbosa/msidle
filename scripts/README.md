# scripts/

Utilitários em Python 3.12, executados dentro de containers sempre que possível.

| Script (planejado) | Função | Tarefa |
|---|---|---|
| `extract_server_wz.py` ✅ | extrai `wz/` do commit upstream do Cosmic para `data/server-wz/` (`--force` refaz) | 1.4 |
| `init_local_env.py` ✅ | gera senhas do MySQL em `data/secrets/` e o `config.yaml` do Cosmic em `data/config/` (`--force` refaz) | 1.5 |
| `create_account.py` | cria contas com bcrypt (custo 12); substitui o auto-registro | 1.6 |
| verificação de alinhamento | compara IDs entre `data/server-wz` e `data/client-nx` | 1.9 |
| smoke test | login → canal via proxy, headless | 2.1 |
