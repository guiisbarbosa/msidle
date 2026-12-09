# ADR-003 — Repositórios, forks, submodules e AGPL

- **Status:** Aceita
- **Data:** 2026-12-09

## Problema

Vamos modificar o cliente e o servidor, ambos AGPL-3.0, e oferecê-los pela rede a terceiros (amigos). Pela §13 da AGPL, quem usa a versão modificada pela rede tem direito ao código-fonte correspondente. Também precisamos de builds reprodutíveis e de garantir que **nenhum asset proprietário** (WZ, NX ou XML derivado) fique em repositório público que controlamos. Detalhe incômodo: o Cosmic upstream **versiona** `wz/` (592 MB, 22 180 XML derivados de dados da Nexon e customizados).

## Alternativas

**Estrutura:**
1. **Repo `msidle` de orquestração + forks públicos no GitHub como git submodules fixados em commit.**
2. Monorepo copiando o código dos dois projetos.
3. Clonar upstream em tempo de build e aplicar patches (`.patch`) guardados no `msidle`.

**Pasta `wz/` no fork do Cosmic:**
- (a) Manter como está no fork.
- (b) **Remover `wz/` na ponta da branch `msidle` do fork** e extrair os dados localmente do commit upstream fixado.
- (c) Criar repositório novo sem histórico (import "squash" sem `wz/`).

## Comparação

| Critério | 1. Submodules + forks | 2. Monorepo | 3. Patches |
|---|---|---|---|
| Complexidade | Média (comandos de submodule) | Baixa no início | Alta (patches quebram a cada rebase) |
| Manutenção | Merge do upstream no fork é natural | Merge do upstream penoso | Frágil |
| AGPL §13 | Link direto para o commit exato de cada fork | Repo gigante com tudo | Fonte "correspondente" mais difícil de apontar |
| Assets | `data/` fora do git | Arrasta `wz/` junto | Idem (1) |

| Critério (wz) | (a) Manter | (b) Remover na ponta | (c) Repo sem histórico |
|---|---|---|---|
| Complexidade | Nenhuma | Baixa: 1 commit + script de extração | Alta |
| Merge upstream | Trivial | Conflitos delete/modify ocasionais, resolvidos com `git rm` | Impossível via git |
| Exposição legal | Republicamos e mantemos dados da Nexon sob nosso nome | Ponta limpa; o histórico herdado ainda contém `wz/` (inevitável em fork) | Mínima |
| Imagem Docker | Tentação de `COPY wz` | Imagem sem dados por construção | Idem (b) |

## Decisão

1. **Estrutura:** repositório **`msidle`** (orquestração: compose, `infra/`, `scripts/`, `docs/`) com **forks públicos** `maplestory-wasm` e `Cosmic` no GitHub do usuário, incluídos como **submodules em `vendor/`** e fixados em commit. Trabalhamos numa branch `msidle` em cada fork. Os commits base são `9eef4c7` e `fec53bc77`.
2. **`wz/`:** opção **(b)**. Na branch `msidle` do fork do Cosmic, um commit remove `wz/`. O script `scripts/extract_server_wz.py` extrai `wz/` do **commit upstream fixado** (`git archive <commit> wz`) para `data/server-wz/`, que fica fora do git e é montado como volume somente leitura. Customizações nossas de dados de jogo, se houver, ficam só em `data/` (privado).
3. **Assets:** `data/`, `.env` e `secrets/` estão no `.gitignore`. Nenhuma imagem Docker contém WZ, NX ou XML. Nada vai para registry público.
4. **AGPL:** a página do jogo exibe o link "Código-fonte" para os commits exatos dos dois forks em produção (tarefa 2.9). Manter os headers de copyright. O `msidle` (scripts e infra) também é publicado sob AGPL-3.0 por simplicidade e coerência.

## Consequências

- **Mitigação, não eliminação:** como fork do GitHub, o histórico herdado ainda contém `wz/`. Aceitamos isso para manter a capacidade de merge com o upstream (e PRs de correção, como a #355), e documentamos aqui. Não reescrevemos histórico.
- O usuário precisa aprender `git submodule update --init` e o fluxo "commit no fork → atualizar ponteiro no msidle".
- Merges do upstream que mexem em `wz/` exigem `git rm` no conflito e re-extração com o novo commit fixado.
- Arial (fonte proprietária embutida no cliente) é trocada por Liberation Sans (tarefa 2.9).
- Não é parecer jurídico. Se houver dúvida legal, o usuário deve buscar orientação própria.
