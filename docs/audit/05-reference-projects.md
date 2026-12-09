# 05 — Projetos de referência secundários

Auditoria feita pelo Tech Lead em 2026-12-09 sobre os clones em `refs/`.

| Projeto | Linguagem | Licença | Atividade | Estado real | Uso no msidle |
|---|---|---|---|---|---|
| **Maplewright** | Rust + wgpu + WASM | AGPL-3.0 | 1 commit ("Initial commit", 2026-07-23) — histórico não público | Alpha. README declara login→canal→in-game, mobs, combate, loot, EXP funcionando; renderer GPU "early", som "not started", NPCs/quests/shops "not started" | **Referência técnica apenas** |
| **OpenStory** | C++ (fork do HeavenClient) | AGPL-3.0 | 243 commits, último em 2020-09-12 | Abandonado. Windows-only (VS2017, GLFW/GLEW/BASS) | **Referência apenas** — mesma linhagem do cliente WASM |
| **maple-rs** | Rust + SDL3 | **Sem arquivo LICENSE** | 31 commits, último em 2025-04-14 | Prova de conceito, "não jogável" (README) | **Não usar código** (sem licença = todos os direitos reservados) |

## Maplewright — o que vale aproveitar como conhecimento

- **Proxy WS→TCP "dumb pipe" com allowlist de portas** (`crates/wsproxy/src/main.rs:1-63`): a porta de destino vem do path do WebSocket (`/8500` login, `/7575` canal 1), o host é fixo no servidor e só portas permitidas são aceitas. Esse é exatamente o modelo de segurança que queremos no proxy Python (sem open relay). Comparar com o que o proxy do maplestory-wasm faz (ver `01-client-wasm.md` / `04-security.md`).
- **`wsprobe`** (`crates/wsproxy/src/bin/wsprobe.rs`): teste headless que percorre login → world list → char list → select → migração de canal pelo proxy. Ideia útil para um *smoke test* automatizado da Fase 1/3 (implementado em Python, não em Rust).
- **Disciplina de "medir em vez de chutar"** para física e layout de UI — relevante se tivermos que corrigir física no cliente C++.

**Por que não adotar como base:** é um único commit público sem histórico de contribuição, renderer GPU ainda não integrado, sem som e sem conteúdo (NPC/quests/shops). Trocar C++ maduro (linhagem HeavenClient) por ele aumentaria muito o trabalho a fazer. Não há justificativa técnica forte.

## OpenStory

Fork do HeavenClient, mesma linhagem do cliente do maplestory-wasm. Pode servir para comparar implementações de UI/quests caso o fork WASM tenha lacunas, mas é Windows-only e parado desde 2020. Ambos AGPL-3.0, então copiar trechos é compatível em licença — porém só se for realmente necessário.

## maple-rs

Sem licença publicada: **não copiar código**. Conceito de UI reativa em Rust não se aplica à nossa stack.

## Conclusão

Nenhum dos três entra como dependência. Maplewright fica como referência de design do proxy e de testes de protocolo.
