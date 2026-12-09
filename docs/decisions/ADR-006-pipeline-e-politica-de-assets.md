# ADR-006 — Pipeline e política de assets

- **Status:** Aceita
- **Data:** 2026-12-09

## Problema

- O **cliente** lê só NX: 15 arquivos v83 (`NxFiles.cpp:38-55`), com `UI.nx` **v153+/v154+** (checagem de nó em `NxFiles.cpp:81-90`), mais `UI_83.nx` só para o Cash Shop (`CashShop.cpp:29-32`). A issue #37 (suporte a `UI.nx` v83) está aberta.
- O **servidor** lê XML do `wz/` do Cosmic, que é **customizado** (README do Cosmic; `docs/wzchanges_gist.txt`).
- O conversor (`scripts/wz-converter`) clona `NoLifeWzToNx` em `master` sem fixar commit e **substitui bitmaps corrompidos por blocos vazios sem avisar**.
- Todos esses dados são da Nexon. O usuário precisa obter os WZ originais **legalmente**, e isso é bloqueio da Fase 1 completa.

## Alternativas

**UI:**
1. **Seguir o requisito atual do cliente:** WZ v83 + `UI.wz` v153+ convertido para `UI.nx`, mais `UI_83.nx` (a partir do `UI.wz` v83).
2. Implementar #37 (cliente usando só `UI.nx` v83).

**Pipeline:**
- (a) **Conversor do fork em Docker com commit fixado + manifesto sha256 + relatório de substituições.**
- (b) Usar NX prontos de terceiros.
- (c) Conversão manual no Windows (HaRepacker etc.).

**Alinhamento servidor × cliente:**
- (i) **Servidor com `wz/` do Cosmic (commit fixado); cliente com NX dos WZ do usuário; script de comparação de IDs para detectar divergência.**
- (ii) Gerar o `wz/` do servidor a partir dos mesmos WZ do cliente (perde as customizações do Cosmic, que o servidor espera).

## Comparação

| Critério | 1. UI v153+ + UI_83 | 2. #37 |
|---|---|---|
| Complexidade | Nenhum código; exige obter 2 versões de `UI.wz` | Trabalho de C++ em toda a UI (login, worldselect etc.) |
| Manutenção | Igual ao upstream | Diverge muito do upstream |
| Legal | Duas versões de dados proprietários para obter | Só v83 |

| Critério | (a) Docker fixado | (b) NX de terceiros | (c) Manual |
|---|---|---|---|
| Reprodutível | ✔ | ✘ | ✘ |
| Legal | Converte o que o usuário possui | Download de dados proprietários de fonte não confiável (✘) | ✔ |
| Segurança | Imagem conhecida | NX não confiável é parseado por C++ | — |

## Decisão

- **UI:** alternativa **1** para as Fases 1–3. A #37 fica fora do roadmap até haver motivo concreto.
- **Pipeline:** **(a)**. Fork do conversor no fork do cliente com `NO_LIFE_WZ_TO_NX_REF` fixado num commit (escolhido e registrado na 1.8). Execução em Docker. Saída em `data/client-nx/`. `manifest.json` com nome, tamanho e sha256. Log de bitmaps e strings substituídos, guardado com o manifesto.
- **Alinhamento:** **(i)**. `data/server-wz/` é extraído do commit upstream fixado do Cosmic (ADR-003). Um script (1.9) compara IDs de itens, NPCs e mapas e lista divergências. Divergências relevantes são tratadas caso a caso, sem mexer em dados públicos.
- **Política:**
  - nenhum WZ, NX ou XML em repositório público, imagem Docker ou registry;
  - só volumes somente leitura vindos de `data/` (fora do git);
  - na VPS, envio por `rsync`;
  - assets servidos só pelo serviço de assets endurecido (allowlist `.nx`, Origin);
  - não baixar NX ou WZ de terceiros;
  - a **origem legal dos arquivos é responsabilidade do usuário** e não será indicada por este projeto.
- **Cache no navegador:** a chave do IndexedDB hoje é o mtime. Ao trocar NX, alterar o mtime (cópia normal, sem preservar). Chave por hash de conteúdo fica na Fase 4 (4.4).

## Consequências

- As tarefas 1.8 a 1.11 ficam **bloqueadas** até o usuário ter os arquivos.
- O que não depende de assets (build do cliente, Cosmic + MySQL, Caddy/proxy) pode e deve ser feito antes.
- Servir NX publicamente na Fase 3 é distribuição de conteúdo de terceiros, com risco legal (R1). Reduzir com acesso só para amigos e domínio sem marca, mas o risco não some.
- Bitmaps vazios podem aparecer no jogo. O relatório de substituições permite investigar.
