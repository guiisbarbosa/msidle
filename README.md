# msidle

Projeto pessoal de estudo: rodar um **cliente MapleStory v83 no navegador** (C++ compilado para WebAssembly), primeiro sozinho em ambiente local e depois para um pequeno grupo de amigos online, sem que eles precisem instalar nada.

## Estado

**Fase 1 em andamento.** Andamento por tarefa em [docs/roadmap-status.md](docs/roadmap-status.md).

## Pré-requisitos no host

**Git**, **Docker Desktop** (iniciado) e **Python 3.12** (só para os scripts de preparação, sem bibliotecas extras). Java, Maven, emsdk e MySQL rodam em containers.

```powershell
git clone --recurse-submodules https://github.com/guiisbarbosa/msidle.git
```

## Subir o servidor local (Cosmic + MySQL)

```powershell
python scripts/extract_server_wz.py   # dados do servidor -> data/server-wz/
python scripts/init_local_env.py      # senhas aleatórias + config.yaml -> data/
docker compose up -d --build
docker compose logs -f cosmic         # espere "Cosmic is now online"
```

Não existe auto-registro nem conta padrão. Para criar uma conta (a senha aparece uma única vez):

```powershell
docker compose run --rm tools create_account.py create minhaconta
```

Depois abra **http://127.0.0.1:8000** no navegador. Só as portas 8000 (página), 8080 (proxy) e 8765 (assets) são abertas, e apenas em `127.0.0.1`; Cosmic e MySQL ficam numa rede interna. O cliente precisa estar compilado (`vendor/maplestory-wasm/build/`, ver [docs/notes/build-cliente.md](docs/notes/build-cliente.md)) e, para passar da tela preta, dos arquivos NX em `data/client-nx/` (tarefa 1.8). Detalhes em [docs/notes/servidor-local.md](docs/notes/servidor-local.md) e [docs/notes/cliente-local.md](docs/notes/cliente-local.md).

## Componentes planejados

- Cliente: fork de [maplestory-wasm](https://github.com/nmnsnv/maplestory-wasm) (C++17, Emscripten 4.0.21, WebGL2).
- Servidor: fork de [Cosmic](https://github.com/P0nk/Cosmic) (**Java 21**) + MySQL 8.4.
- Proxy WebSocket→TCP e serviço de assets em Python 3.12. Caddy na borda (HTTPS/WSS).
- Tudo orquestrado por Docker Compose. Nada além de Docker e Git no host.

## Documentação

- [Relatório consolidado da Fase 0](docs/00-fase0-relatorio.md): estado real, arquitetura, riscos e roadmap.
- [Decisões de arquitetura (ADRs)](docs/decisions/README.md)
- [Auditorias detalhadas](docs/audit/)

## Aviso legal

- Projeto **sem nenhuma afiliação** com a NEXON. MapleStory é marca registrada da NEXON.
- **Nenhum asset proprietário** (arquivos WZ, NX ou XML derivados) é ou será incluído neste repositório, nos forks mantidos pelo projeto ou em imagens Docker. Quem usar precisa obter os próprios arquivos de forma legal. Eles ficam no diretório `data/`, fora do controle de versão.
- O código dos componentes de terceiros segue as respectivas licenças (AGPL-3.0). As versões modificadas são publicadas nos forks correspondentes.

## Licença

O código deste repositório (orquestração, scripts e infraestrutura) é distribuído sob a [GNU AGPL-3.0](LICENSE), a mesma licença dos forks em `vendor/`.
