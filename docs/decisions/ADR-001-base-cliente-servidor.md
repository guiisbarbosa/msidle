# ADR-001 — Base do cliente e do servidor

- **Status:** Aceita
- **Data:** 2026-12-09

## Problema

Precisamos de um cliente MapleStory v83 que rode no navegador sem instalação e de um servidor v83 compatível. O cliente precisa ser em C++/Emscripten/WASM e o servidor tem que caber na stack pedida.

## Alternativas

1. **`maplestory-wasm` + Cosmic** (C++17/Emscripten + Java 21).
2. **Maplewright** (Rust/wgpu/WASM) + Cosmic.
3. Portar **OpenStory/HeavenClient** para WASM por conta própria.
4. Escrever cliente ou servidor do zero.

## Comparação

| Critério | 1. maplestory-wasm + Cosmic | 2. Maplewright | 3. Port próprio | 4. Do zero |
|---|---|---|---|---|
| Complexidade | Baixa a média: o port já existe e roda login, mapa, combate, NPC, quests e cash shop [P] | Alta: renderer "early", sem som, sem NPC/quests/lojas | Muito alta: refazer o trabalho de rede, FS e áudio já feito em (1) | Inviável |
| Manutenção | Dois upstreams com bus factor 1, por isso forks próprios | 1 commit público, sem histórico | Fork parado desde 2020 | Total |
| Custo | Zero | Zero | Meses | Anos |
| Segurança | Proxy e defaults inseguros, todos corrigíveis (ADR-004, ADR-008) | Proxy com allowlist (bom modelo) | Idem (1) | — |
| Stack pedida | C++/WASM + Java + Python ✔ | Rust ✘ | ✔ | — |

## Decisão

Cliente: **fork de `maplestory-wasm`** a partir do commit `9eef4c7`. Servidor: **fork do Cosmic** a partir de `fec53bc77`. O Maplewright fica como **referência de design**: proxy com host fixo e allowlist de portas, e o smoke test `wsprobe`, que será reescrito em Python. OpenStory é consulta pontual. **Não copiar código do maple-rs** (não tem licença).

## Consequências

- Herdamos AGPL-3.0 nos dois componentes (ADR-003).
- Herdamos os problemas conhecidos: open relay, #355, memória do cliente, aba de fundo e dupes. Cada um tem tarefa no roadmap.
- A compatibilidade ponta a ponta ainda é **não verificada**. A tarefa 1.10 é o teste de aceitação desta ADR. Se falhar em algo estrutural (opcodes, redirect), esta ADR é revista.
- Assumimos manter forks com diffs pequenos e documentados, sem depender de merges upstream.
