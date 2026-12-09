# infra/

Configuração dos serviços orquestrados pelo `compose.yaml` da raiz.

| Pasta | Conteúdo | Tarefa |
|---|---|---|
| `caddy/` | `Caddyfile.dev` ✅ (local, só os 4 arquivos do cliente) e `Caddyfile.prod` (TLS, subdomínios, Fase 3) | 1.7 / 3.3 |
| `cosmic/` | `Dockerfile` multi-stage Java 21 (sem `COPY wz`, sem `config.yaml`, usuário sem root) | 1.5 |
| `web/` | `Dockerfile` da imagem que roda o proxy WebSocket→TCP e o servidor de assets (scripts do fork `maplestory-wasm`, sem alteração) | 1.7 |
| `tools/` | `Dockerfile` + `requirements.txt` do container de administração (Python 3.12, `bcrypt`, `PyMySQL`) | 1.6 |

O MySQL usa a imagem oficial `mysql:8.4` sem configuração extra. O `config.yaml` do Cosmic é gerado em `data/config/` por `scripts/init_local_env.py`.

Ver [ADR-005](../docs/decisions/ADR-005-topologia-deploy-online.md).
