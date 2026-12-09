"""Prepara o ambiente local do msidle (tarefas 1.5 e 1.6).

Gera, dentro de data/ (fora do git):
  data/secrets/mysql_root_password.txt  senha do root do MySQL (só administração)
  data/secrets/mysql_password.txt       senha do usuário "cosmic" do MySQL
  data/config/config.yaml               config do Cosmic apontando para o MySQL do compose

As senhas são aleatórias (módulo secrets do Python) e só são geradas se ainda
não existirem; --force gera senhas novas. Atenção: trocar a senha depois que o
volume do MySQL já foi criado quebra o login do Cosmic; nesse caso apague o
volume (docker compose down -v).

O config.yaml é sempre regerado a partir do config.yaml do submodule
vendor/cosmic, trocando só as chaves de OVERRIDES. Não edite
data/config/config.yaml à mão: mude OVERRIDES aqui e rode o script de novo.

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

# Chaves do bloco server: do config.yaml que o msidle muda em relação ao upstream.
# O valor é escrito como está (strings já levam aspas).
OVERRIDES = {
    "DB_HOST": '"mysql"',             # nome do serviço MySQL no compose.yaml
    "DB_USER": '"cosmic"',            # usuário dedicado, não o root
    "AUTOMATIC_REGISTER": "false",    # contas só via scripts/create_account.py (ADR-007)
}


def write_secret(path: Path, force: bool) -> str:
    if path.exists() and not force:
        print(f"mantido: {path.relative_to(ROOT)}")
        return path.read_text(encoding="utf-8").strip()
    value = secrets.token_urlsafe(32)
    path.write_text(value, encoding="utf-8")
    print(f"gerado:  {path.relative_to(ROOT)}")
    return value


def replace_key(text: str, key: str, value: str) -> str:
    # Troca a linha "    KEY: ..." preservando a indentação; o comentário da linha some.
    pattern = re.compile(rf"^(\s*{key}:\s*).*$", re.MULTILINE)
    new_text, count = pattern.subn(lambda m: f"{m.group(1)}{value}", text, count=1)
    if count != 1:
        raise SystemExit(f"erro: chave {key} não encontrada em {COSMIC_CONFIG}")
    return new_text


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8")

    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--force", action="store_true", help="gera senhas novas")
    args = parser.parse_args()

    if not COSMIC_CONFIG.is_file():
        print(f"erro: {COSMIC_CONFIG} não existe. Rode: git submodule update --init", file=sys.stderr)
        return 1

    SECRETS.mkdir(parents=True, exist_ok=True)
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)

    write_secret(ROOT_PW_FILE, args.force)
    user_pw = write_secret(USER_PW_FILE, args.force)

    text = COSMIC_CONFIG.read_text(encoding="utf-8")
    for key, value in OVERRIDES.items():
        text = replace_key(text, key, value)
    text = replace_key(text, "DB_PASS", f'"{user_pw}"')
    CONFIG_FILE.write_text(text, encoding="utf-8", newline="\n")
    print(f"gerado:  {CONFIG_FILE.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
