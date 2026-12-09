---
name: pre-deploy-check
description: Checklist de segurança e operação antes de expor o msidle a outros jogadores ou à internet (Fases 3 e 4) e antes de cada atualização em produção. Use quando o usuário falar em publicar, colocar online, abrir para amigos, deploy, VPS ou domínio.
---

# Checklist antes de expor

Fonte dos riscos: `docs/audit/04-security.md` e os ADRs em `docs/decisions/`. Verifique cada item **no ambiente real** (não só no arquivo) e reporte ✅/❌ com evidência.

## Rede
- [ ] Apenas 22, 80 e 443 abertas no firewall do VPS (`ufw status`, varredura externa das portas 3306/3307/8484/7575-7577/8080/8765 → fechadas).
- [ ] Nenhum `ports:` em cosmic, mysql, proxy e assets no compose de produção (só no Caddy).
- [ ] Rede `backend` marcada `internal: true`.
- [ ] TLS válido; o cliente usa `wss://` para jogo e assets.

## Proxy WebSocket
- [ ] Destino fixo (host do Cosmic) + allowlist de portas; pedido para outro host/porta é recusado (teste).
- [ ] Origin verificado; limites de conexões por IP, tamanho de mensagem e timeouts ativos.
- [ ] Sem log de conteúdo de pacotes (contém senha).

## Servidor de jogo / banco
- [ ] Conta `admin/admin` removida ou com senha forte; nenhuma conta GM padrão.
- [ ] `AUTOMATIC_REGISTER: false`; contas criadas pelo script de admin.
- [ ] MySQL com usuário dedicado (sem root), senha forte vinda de `.env`/secret fora do git.
- [ ] Correções do fork aplicadas: token de transição de canal (#355), lockout por conta, rank dos comandos `@mobskill/@loot/@gachalist`.
- [ ] Mitigação dos dupes conhecidos (Hired Merchant / Fredrick) aplicada ou recurso desativado.
- [ ] JVM com `-Xmx` definido; containers não-root quando possível.

## Operação
- [ ] Backup diário do MySQL rodando e **um restore testado** recentemente.
- [ ] Logs persistentes com rotação.
- [ ] Alerta de falha do backup / serviço fora do ar.

## Legal / licenças
- [ ] Link "Código-fonte" visível no site apontando para os commits exatos dos forks (AGPL-3.0).
- [ ] Nenhum asset proprietário (NX/WZ/XML de dados) em repositório público; acesso ao jogo restrito ao grupo.
- [ ] Sem uso da marca/logo oficial no site.

Qualquer ❌ em Rede, Proxy ou Servidor de jogo/banco **bloqueia** a publicação.
