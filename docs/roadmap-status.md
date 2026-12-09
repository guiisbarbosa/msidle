# Status do roadmap

Fonte das tarefas: [00-fase0-relatorio.md §11](00-fase0-relatorio.md#11-roadmap-revisado).

| Fase / tarefa | Status | Data | Evidência |
|---|---|---|---|
| Fase 0 — Auditoria e planejamento | ✅ | 2026-12-09 | `docs/audit/`, `docs/decisions/`, `docs/00-fase0-relatorio.md` |
| 1.1 Build do cliente WASM em Docker | ✅ | 2026-12-09 | [notes/build-cliente.md](notes/build-cliente.md): 2 builds com sha256 idênticos |
| 1.2 Repo msidle (git init, estrutura, `.env.example`) | ✅ | 2026-12-09 | `git check-ignore` confirma `data/x.nx`, `.env`, `refs/`, `work/`, `secrets/`; `.env.example` versionado; `git status` limpo após o 1º commit |
| 1.3 Forks no GitHub + submodules em `vendor/` | ✅ | 2026-12-09 | `git submodule status`: `vendor/maplestory-wasm` = `9eef4c7`, `vendor/cosmic` = `fec53bc77`; rebuild do cliente pelo submodule com sha256 idênticos. Branch `msidle` só local (push na 1.4, quando houver mudança) |
| 1.4 Remover `wz/` do fork do Cosmic + script de extração para `data/server-wz` | ✅ | 2026-12-09 | `scripts/extract_server_wz.py` → 16 pastas `.wz`, 22 180 arquivos, 577 MB, 38 s, sem rede; fork `msidle` @ `21fa5ecc1` sem `wz/`. branch publicada em `guiisbarbosa/Cosmic` (`git ls-remote` confirma `21fa5ecc1`) |
| 1.5 Cosmic + MySQL em Docker (Java 21, sem `COPY wz`, Liquibase) | ✅ | 2026-12-09 | [notes/servidor-local.md](notes/servidor-local.md): log `Cosmic is now online`, 75 tabelas criadas pelo Liquibase, `docker port` vazio nos dois containers, rede `backend` interna, Cosmic como uid 10001, root do MySQL exige senha; dados persistem após `down`/`up` |
| 1.6 Contas: auto-registro off, remover `admin/admin`, `create_account.py` | ✅ | 2026-12-09 | [notes/contas.md](notes/contas.md): banco recriado com 0 contas e 0 personagens; config no container com `AUTOMATIC_REGISTER: false`; `create`/`lock`/`unlock`/`list` e os 5 caminhos de erro testados; hash `$2b$12$` gerado pelo script validado pelo `tools.BCrypt.checkpw` do Cosmic (senha certa `true`, errada `false`). Fork `msidle` @ `678fdb58d` |
| 1.7 Caddy local em 127.0.0.1:8000 (cliente + proxy + assets) | ✅ | 2026-12-09 | [notes/cliente-local.md](notes/cliente-local.md): os 4 arquivos do cliente com 200 (`.wasm` como `application/wasm`), todo o resto 404; `crossOriginIsolated === false` sem erro; WebGL2 ok; proxy conectou em `cosmic:8484` e o Cosmic registrou o cliente; sem NX, o cliente para em `Missing a game file: Base.nx` |
| 1.8 Pipeline WZ→NX | ⛔ bloqueada | | depende dos arquivos WZ v83 do cliente, obtidos legitimamente pelo usuário |
