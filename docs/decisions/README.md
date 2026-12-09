# Decisões de arquitetura (ADRs)

Formato: `ADR-NNN-titulo.md`, com Status, Data, Problema, Alternativas, Comparação (complexidade, manutenção, custo, segurança), Decisão e Consequências. Uma decisão substituída não é apagada: muda o status para "Substituída por ADR-XXX".

| ADR | Título | Status | Data |
|---|---|---|---|
| [ADR-001](ADR-001-base-cliente-servidor.md) | Base do cliente e do servidor (maplestory-wasm + Cosmic) | Aceita | 2026-12-09 |
| [ADR-002](ADR-002-java-21.md) | Java 21 (e não Java 8) para o Cosmic | Aceita | 2026-12-09 |
| [ADR-003](ADR-003-repositorios-forks-submodules-agpl.md) | Repositórios, forks, submodules e AGPL (inclui a pasta `wz/`) | Aceita | 2026-12-09 |
| [ADR-004](ADR-004-proxy-ws-e-redirect-de-canal.md) | Proxy WebSocket→TCP e modelo de rede do redirect de canal | Aceita | 2026-12-09 |
| [ADR-005](ADR-005-topologia-deploy-online.md) | Topologia de execução local e deploy online (Caddy, subdomínios, VPS) | Aceita | 2026-12-09 |
| [ADR-006](ADR-006-pipeline-e-politica-de-assets.md) | Pipeline e política de assets | Aceita | 2026-12-09 |
| [ADR-007](ADR-007-contas-e-autenticacao.md) | Contas e autenticação (sem auto-registro, sem portal web) | Aceita | 2026-12-09 |
| [ADR-008](ADR-008-hardening-minimo-antes-de-expor.md) | Endurecimento mínimo antes de expor a amigos | Aceita | 2026-12-09 |

Contexto completo: [`../00-fase0-relatorio.md`](../00-fase0-relatorio.md). Auditorias de origem: [`../audit/`](../audit/).
