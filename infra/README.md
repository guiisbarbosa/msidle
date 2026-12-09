# infra/

Configuração dos serviços orquestrados pelo `compose.yaml` da raiz.

| Pasta | Conteúdo | Tarefa |
|---|---|---|
| `caddy/` | `Caddyfile.dev` (local, 127.0.0.1) e `Caddyfile.prod` (TLS, subdomínios) | 1.7 / 3.3 |
| `cosmic/` | `Dockerfile` multi-stage Java 21 (sem `COPY wz`) e `config.yaml.example` | 1.5 |
| `mysql/` | configuração mínima do MySQL 8.4 | 1.5 |

Ver [ADR-005](../docs/decisions/ADR-005-topologia-deploy-online.md).
