---
name: adr
description: Registrar uma decisão técnica do msidle como ADR em docs/decisions. Use sempre que uma decisão importante for tomada ou revista (stack, rede, segurança, assets, deploy, contas), ou quando o usuário pedir "registre/salve essa decisão".
---

# Registrar decisão (ADR)

1. Leia `docs/decisions/README.md` e liste os ADRs existentes. Se a decisão substitui uma anterior, a anterior recebe `Status: Substituída por ADR-NNN` (não apague).
2. Próximo número: maior `ADR-NNN` + 1, com 3 dígitos. Arquivo: `docs/decisions/ADR-NNN-titulo-em-kebab-case.md`.
3. Use exatamente este modelo, em português:

```markdown
# ADR-NNN: Título

- **Status:** Proposta | Aceita | Substituída por ADR-XXX
- **Data:** AAAA-MM-DD

## Problema
O problema real, com evidência (arquivo:linha ou relatório em docs/audit).

## Alternativas consideradas
Só as realistas (2–3).

## Comparação
| Critério | Alt. A | Alt. B |
|---|---|---|
| Complexidade | | |
| Manutenção | | |
| Custo | | |
| Segurança | | |

## Decisão
Uma recomendação, em uma frase, seguida do porquê.

## Consequências
O que fica mais fácil, o que fica mais difícil, o que precisa ser feito depois e em que fase.
```

4. Adicione uma linha ao índice em `docs/decisions/README.md`.
5. Separe sempre o **comprovado** (testado/visto no código) do **planejado**.
