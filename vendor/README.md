# vendor/

Submodules git dos forks públicos, fixados em commit (tarefa 1.3, [ADR-003](../docs/decisions/ADR-003-repositorios-forks-submodules-agpl.md)):

| Pasta | Fork (`origin`) | Original (`upstream`) | Commit base |
|---|---|---|---|
| `maplestory-wasm/` | `guiisbarbosa/maplestory-wasm` | `nmnsnv/maplestory-wasm` | `9eef4c7` |
| `cosmic/` | `guiisbarbosa/Cosmic` | `P0nk/Cosmic` | `fec53bc77` (v1.1.3) |

- As mudanças do msidle ficam na branch `msidle` de cada fork. Até haver uma mudança real, ela só existe localmente e aponta para o commit base.
- O repositório msidle registra o **commit exato** de cada submodule. Se você alterar um fork, faça commit nele e depois `git add vendor/<nome>` aqui.
- A pasta `wz/` do Cosmic sai da branch `msidle` na tarefa 1.4 e passa a ser extraída para `data/server-wz/`, fora do git.

Mudanças na branch `msidle` do Cosmic, em relação ao commit base:

| Commit | Mudança | Tarefa |
|---|---|---|
| `21fa5ecc1` | remove `wz/` | 1.4 |
| `678fdb58d` | remove o changeset 161 do Liquibase (conta `admin/admin` com personagem GM 6) | 1.6 |

Para clonar:

```powershell
git clone --recurse-submodules https://github.com/guiisbarbosa/msidle.git
```

Num clone já existente:

```powershell
git submodule update --init
```
