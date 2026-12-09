# Servidor local: Cosmic + MySQL em Docker (tarefa 1.5)

Registro de 2026-12-09.

## O que foi montado

| Arquivo | Papel |
|---|---|
| `compose.yaml` | serviços `mysql` e `cosmic`, rede `backend` interna, volumes `mysql-data` e `cosmic-logs`, secrets do MySQL |
| `infra/cosmic/Dockerfile` | build multi-stage: Maven + Corretto 21 compila o JAR; runtime `eclipse-temurin:21-jre` como usuário `cosmic` (uid 10001) |
| `scripts/init_local_env.py` | gera `data/secrets/mysql_root_password.txt`, `data/secrets/mysql_password.txt` e `data/config/config.yaml` |

Montagens no container `cosmic`, todas fora do git:

- `data/server-wz` → `/opt/server/wz` (somente leitura), lido via `-Dwz-path`;
- `data/config/config.yaml` → `/opt/server/config.yaml` (somente leitura);
- volume `cosmic-logs` → `/opt/server/logs`, o único lugar onde o servidor escreve.

## Decisões pequenas desta tarefa

- **Senhas em arquivos, não no `.env`.** O MySQL lê `MYSQL_ROOT_PASSWORD_FILE` e `MYSQL_PASSWORD_FILE` como Docker secrets. O Cosmic só sabe ler a senha do `config.yaml` (`DatabaseConnection.java:59-60`), por isso ela aparece em `data/config/config.yaml`. Esse arquivo fica fora do git e é montado somente leitura.
- **Usuário dedicado.** O Cosmic conecta como `cosmic`, com `GRANT ALL` apenas no banco `cosmic`. O root fica só para administração.
- **Runtime com JRE e sem root.** O Dockerfile do upstream usa `amazoncorretto:21` (JDK) rodando como root. Troquei por `eclipse-temurin:21-jre`, que é menor e tem `useradd`. O build continua com a mesma imagem Maven do upstream.
- **Opções da JVM via `JDK_JAVA_OPTIONS`**, uma variável que o próprio launcher do Java lê. Isso evita um `sh -c` no entrypoint. O padrão é `-Xmx1536m`, ajustável por `COSMIC_JAVA_OPTS` no `.env`.
- **Volume nomeado para o MySQL**, não uma pasta em `data/`. Bind mounts do Windows são lentos e têm problemas de permissão com o MySQL.

## Verificação (evidência)

| Critério | Resultado |
|---|---|
| Build da imagem | ok; `msidle/cosmic:local` |
| Log de subida | `Cosmic is now online after 23129 ms` (1ª subida, com migrations); `5970 ms` nas seguintes |
| Liquibase | `Update has been successful. Rows affected: 30646`; 75 tabelas no schema `cosmic` |
| Conexão | `jdbc:mysql://mysql:3306/cosmic` com usuário `cosmic`; `SHOW GRANTS` = `ALL` só em `cosmic.*` |
| Erros no log | 0 linhas com `error`/`exception` |
| Portas publicadas | `docker port` vazio para `msidle-cosmic-1` e `msidle-mysql-1` |
| Rede | `msidle_backend` com `internal=true` |
| Usuário do processo | `uid=10001(cosmic)` |
| Root do MySQL | `Access denied ... (using password: NO)` |
| Persistência | após `docker compose down` + `up`, nenhuma migration roda de novo |
| Memória em uso | cosmic ~537 MiB, mysql ~454 MiB (VM do Docker com 3,8 GiB) |

## Limitações conhecidas (não resolvidas aqui)

- A conta `admin/admin` (GM) ainda é criada pela migration `161-admin-data.sql` (1 conta em `accounts`), e `AUTOMATIC_REGISTER` continua `true`. Isso é a tarefa 1.6. Como nenhuma porta está publicada, por enquanto ninguém de fora alcança o servidor.
- `HOST: 127.0.0.1` no `config.yaml`: o pacote de troca de canal manda o cliente para loopback. O proxy remapeia esse endereço (ADR-004), e isso entra na 1.7 em diante.
- A senha do MySQL fica em texto no `config.yaml` porque o Cosmic não oferece outra forma de recebê-la. Mitigação: arquivo fora do git e montado somente leitura.
- A rede `backend` interna não tem saída para a internet. Se algum recurso do Cosmic precisar de rede externa, isso vai aparecer como erro no log (até agora nenhum).

## Comandos úteis

```powershell
docker compose ps
docker compose logs -f cosmic
docker compose down        # para, mantém o banco
docker compose down -v     # para e APAGA o banco (necessário se regerar as senhas)
```
