---
name: phase-gate
description: Verificar se uma fase ou tarefa do roadmap do msidle está realmente concluída (critério de conclusão com evidência prática) e atualizar a documentação. Use quando o usuário disser que terminou uma tarefa ou fase, perguntar "podemos avançar?", ou antes de começar a próxima fase.
---

# Portão de fase

1. Abra `docs/00-fase0-relatorio.md` (seção Roadmap) e identifique a fase e as tarefas em questão, com seus critérios de conclusão.
2. Para cada critério, obtenha **evidência prática**, não suposição:
   - serviços: `docker compose ps`, logs (`docker compose logs --tail=100 <svc>`), healthchecks;
   - conectividade: comando reproduzível (curl, script de smoke test, teste no navegador com captura de tela);
   - gameplay: o que foi feito no navegador e o que o servidor registrou (log/consulta ao MySQL).
3. Classifique cada critério como ✅ comprovado (com a evidência), ⚠️ parcial, ou ❌ não atendido. Não marque ✅ sem evidência.
4. Rode o checklist de segurança relevante para a fase (ver skill `pre-deploy-check` a partir da Fase 3).
5. Atualize `docs/roadmap-status.md` (crie se não existir): data, fase, tabela de critérios com status e evidência, pendências.
6. Se surgiu decisão nova durante a fase, registre com a skill `adr`.
7. Só recomende avançar se todos os critérios da fase forem ✅; caso contrário, liste a menor próxima tarefa que desbloqueia.
