# Build do cliente WASM (tarefa 1.1)

- **Data:** 2026-12-09
- **Status:** ✅ Concluída. O build foi reproduzido duas vezes com o mesmo resultado bit a bit.

## Fonte

| Item | Valor |
|---|---|
| Repositório | fork `guiisbarbosa/maplestory-wasm` (submodule `vendor/maplestory-wasm`, branch local `msidle`), upstream `nmnsnv/maplestory-wasm` |
| Commit | `9eef4c730ff5639089eeccae51bf6266c878c30c` (2026-09-23) |
| Finais de linha | LF (clone com `core.autocrlf=false`, `core.eol=lf`) |

Builds 1 e 2 foram feitos numa cópia temporária em `work/`; o build 3 (tarefa 1.3, 168 s) a partir do submodule produziu os **mesmos sha256**.

## Ambiente

| Item | Valor |
|---|---|
| Host | Windows 11 Pro, Git Bash, Docker Desktop 29.8.0 (backend WSL2) |
| VM do Docker | 4 CPUs, ~3,8 GB RAM |
| Imagem base | `emscripten/emsdk:4.0.21`, digest do índice `sha256:631841e7ee7a808bc2735a4f26aff3c1354119764df8459c38abfe2d0923dffb` (manifest linux/amd64 `sha256:58f172ec996cf8c5ef78986c3ee6957ee5b046faa5cecf08f4bb0ed34fc41344`) |
| Imagem do builder (local) | `maplestory-wasm-wasm-builder:latest`, `sha256:76fed2a2faa7…` (`docker/builder.Dockerfile` = emsdk + `apt-get install git`) |
| Cache | volume `maplestory-wasm_emscripten-cache` (libs do Emscripten como zlib e freetype), reaproveitado entre builds |

Não é preciso emsdk, CMake nem compilador no host.

## Comando

Docker Desktop precisa estar rodando. No Git Bash, a partir de `vendor/maplestory-wasm`:

```bash
./scripts/docker_build_wasm.sh --jobs 3
```

O script cria a rede `maplestory-network` se ela não existir e executa `docker compose run --rm wasm-builder ./scripts/build_wasm.sh --jobs 3`.
Use `--jobs 3`: o padrão de `build_wasm.sh` é `-j36`, o que arrisca falta de memória numa VM de 4 GB.

## Resultado

| Build | Condição | Tempo | Warnings |
|---|---|---|---|
| 1 | primeiro build: imagem do builder construída e cache do Emscripten vazio | 268 s | 0 |
| 2 | `build/` apagado, imagem e cache do Emscripten reaproveitados | 148 s | 0 |

| Artefato | Tamanho | sha256 (idêntico nos 2 builds) |
|---|---|---|
| `build/JourneyClient.wasm` | 5 837 420 B (5,6 MiB) | `649ba569b008d899e3985887eb16736be8d0830bfbf17b4b1813df154069cfc3` |
| `build/JourneyClient.js` | 233 885 B (228 KiB) | `fad335f478030ec6738f63fd2863a15f11ee84ef068d344f6ecee602c12aebcc` |

Os logs estão em `work/logs/build1.log` e `build2.log`, fora do git.

## Observações

- **Comprovado:** o build é reprodutível e não depende de nada do host além do Docker.
- **Não verificado:** se o `.wasm` carrega no navegador. Isso é a tarefa 1.7 (Caddy local). Sem os NX, o esperado é o erro `MISSING_FILE`.
- O bind mount de `D:\` **não** foi gargalo: 2–4 min é aceitável, então não foi preciso migrar o build para o WSL2.
- Uso de disco do Docker depois disso: imagens ~10 GB (inclui outras imagens já existentes), build cache ~6,3 GB. Libere com `docker builder prune` se precisar.
- O Docker Desktop não inicia sozinho nesta máquina. É preciso abri-lo antes de qualquer tarefa.
