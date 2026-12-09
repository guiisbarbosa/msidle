# Status do roadmap

Fonte das tarefas: [00-fase0-relatorio.md §11](00-fase0-relatorio.md#11-roadmap-revisado).

| Fase / tarefa | Status | Data | Evidência |
|---|---|---|---|
| Fase 0 — Auditoria e planejamento | ✅ | 2026-12-09 | `docs/audit/`, `docs/decisions/`, `docs/00-fase0-relatorio.md` |
| 1.1 Build do cliente WASM em Docker | ✅ | 2026-12-09 | [notes/build-cliente.md](notes/build-cliente.md): 2 builds com sha256 idênticos |
| 1.2 Repo msidle (git init, estrutura, `.env.example`) | ✅ | 2026-12-09 | `git check-ignore` confirma `data/x.nx`, `.env`, `refs/`, `work/`, `secrets/`; `.env.example` versionado; `git status` limpo após o 1º commit |
| 1.3 Forks no GitHub + submodules em `vendor/` | ✅ | 2026-12-09 | `git submodule status`: `vendor/maplestory-wasm` = `9eef4c7`, `vendor/cosmic` = `fec53bc77`; rebuild do cliente pelo submodule com sha256 idênticos. Branch `msidle` só local (push na 1.4, quando houver mudança) |
| 1.4 Remover `wz/` do fork do Cosmic + script de extração para `data/server-wz` | ⏳ próxima | | |
