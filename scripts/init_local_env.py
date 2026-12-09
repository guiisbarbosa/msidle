"""Prepara o ambiente local do msidle (tarefa 1.5).

Gera, dentro de data/ (fora do git):
  data/secrets/mysql_root_password.txt  senha do root do MySQL (só administração)
  data/secrets/mysql_password.txt       senha do usuário "cosmic" do MySQL
  data/config/config.yaml               config do Cosmic apontando para o MySQL do compose

As senhas são aleatórias (módulo secrets do Python). O config.yaml parte do
config.yaml do submodule vendor/cosmic, trocando só as linhas do banco.

Arquivos que já existem não são sobrescritos, a menos que se use --force.
Atenção: trocar a senha com --force depois que o volume do MySQL já foi criado
quebra o login do Cosmic; nesse caso apague o volume (docker compose down -v).

Uso (na raiz do repositório):
  python scripts/init_local_env.py
  python scripts/init_local_env.py --force
"""

import argparse
import re
import secrets
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
SECRETS = DATA / "secrets"
CONFIG_DIR = DATA / "config"
COSMIC_CONFIG = ROOT / "vendor" / "cosmic" / "config.yaml"

ROOT_PW_FILE = SECRETS / "mysql_root_password.txt"
USER_PW_FILE = SECRETS / "mysql_password.txt"
CONFIG_FILE = CONFIG_DIR / "config.yaml"

# Nome do serviço MySQL no compose.yaml e usuário dedicado do Cosmic.
DB_HOST = "mysql"
DB_USER = "cosmic"


def write_secret(path: Path, force: bool) -> str:
    if path.exists() and not force:
        print(f"mantido: {path.relative_to(ROOT)}")
        return path.read_text(encoding="utf-8").strip()
    value = secrets.token_urlsafe(32)
    path.write_text(value, encoding="utf-8")
    print(f"gerado:  {path.relative_to(ROOT)}")
    return value


def replace_key(text: str, key: str, value: str) -> str:
    # Troca a linha "    KEY: ..." do bloco server:, preservando a indentação.
    pattern = re.compile(rf"^(\s*{key}:\s*).*$", re.MULTILINE)
    new_text, count = pattern.subn(lambda m: f'{m.group(1)}"{value}"', text, count=1)
    if count != 1:
        raise SystemExit(f"erro: chave {key} não encontrada em {COSMIC_CONFIG}")
    return new_text


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8")

    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--force", action="store_true", help="regera senhas e config.yaml")
    args = parser.parse_args()

    if not COSMIC_CONFIG.is_file():
        print(f"erro: {COSMIC_CONFIG} não existe. Rode: git submodule update --init", file=sys.stderr)
        return 1

    SECRETS.mkdir(parents=True, exist_ok=True)
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)

    write_secret(ROOT_PW_FILE, args.force)
    user_pw = write_secret(USER_PW_FILE, args.force)

    if CONFIG_FILE.exists() and not args.force:
        print(f"mantido: {CONFIG_FILE.relative_to(ROOT)}")
        return 0

    text = COSMIC_CONFIG.read_text(encoding="utf-8")
    text = replace_key(text, "DB_HOST", DB_HOST)
    text = replace_key(text, "DB_USER", DB_USER)
    text = replace_key(text, "DB_PASS", user_pw)
    CONFIG_FILE.write_text(text, encoding="utf-8", newline="\n")
    print(f"gerado:  {CONFIG_FILE.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
