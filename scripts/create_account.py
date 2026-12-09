"""Administração de contas do Cosmic (tarefa 1.6, ADR-007).

Roda dentro do container "tools" (rede interna do compose, usuário MySQL "cosmic"):

  docker compose run --rm tools create_account.py create <conta>
  docker compose run --rm tools create_account.py reset-password <conta>
  docker compose run --rm tools create_account.py lock <conta>
  docker compose run --rm tools create_account.py unlock <conta>
  docker compose run --rm tools create_account.py set-gm <personagem> <nível 0-6>
  docker compose run --rm tools create_account.py list

A senha é sempre gerada aqui (nunca passada por argumento, para não ficar no
histórico do terminal), mostrada uma única vez e gravada só como hash bcrypt
custo 12. Entregue-a ao jogador por um canal privado.
"""

import argparse
import re
import secrets
import sys
from pathlib import Path

import bcrypt
import pymysql

DB_HOST = "mysql"
DB_NAME = "cosmic"
DB_USER = "cosmic"
DB_PASSWORD_FILE = Path("/run/secrets/mysql_password")

BCRYPT_COST = 12
# O cliente v83 aceita no máximo 12 caracteres em conta e senha (UILogin.cpp).
MAX_LEN = 12
# Sem caracteres parecidos (0/O, 1/l/I) para a senha poder ser digitada sem erro.
# 57 símbolos x 12 posições ≈ 70 bits de entropia.
PASSWORD_ALPHABET = "abcdefghijkmnopqrstuvwxyzABCDEFGHJKLMNPQRSTUVWXYZ23456789"
ACCOUNT_RE = re.compile(rf"^[A-Za-z0-9]{{4,{MAX_LEN}}}$")

# Valores que o próprio Cosmic usa ao criar contas (LoginPasswordHandler/DefaultDates).
DEFAULT_BIRTHDAY = "2005-05-11"
DEFAULT_TEMPBAN = "2005-05-11 00:00:00"
LOCK_REASON = "Bloqueada pelo administrador"


def connect() -> pymysql.connections.Connection:
    password = DB_PASSWORD_FILE.read_text(encoding="utf-8").strip()
    return pymysql.connect(host=DB_HOST, user=DB_USER, password=password,
                           database=DB_NAME, charset="utf8mb4", autocommit=False)


def new_password() -> str:
    return "".join(secrets.choice(PASSWORD_ALPHABET) for _ in range(MAX_LEN))


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt(BCRYPT_COST)).decode("ascii")


def check_account_name(name: str) -> str:
    if not ACCOUNT_RE.match(name):
        raise SystemExit(f"erro: nome de conta deve ter 4 a {MAX_LEN} letras/dígitos (sem acento, sem espaço)")
    return name


def show_password(name: str, password: str) -> None:
    print(f"conta: {name}")
    print(f"senha: {password}")
    print("Anote agora: a senha não fica guardada em lugar nenhum, só o hash.")


def cmd_create(con, args) -> int:
    name = check_account_name(args.account)
    password = new_password()
    with con.cursor() as cur:
        cur.execute("SELECT 1 FROM accounts WHERE name = %s", (name,))
        if cur.fetchone():
            print(f"erro: a conta '{name}' já existe", file=sys.stderr)
            return 1
        cur.execute(
            "INSERT INTO accounts (name, password, birthday, tempban) VALUES (%s, %s, %s, %s)",
            (name, hash_password(password), DEFAULT_BIRTHDAY, DEFAULT_TEMPBAN),
        )
    con.commit()
    show_password(name, password)
    return 0


def update_account(con, name: str, sql: str, params: tuple) -> bool:
    with con.cursor() as cur:
        changed = cur.execute(sql, params + (name,))
    con.commit()
    if changed == 0:
        with con.cursor() as cur:
            cur.execute("SELECT 1 FROM accounts WHERE name = %s", (name,))
            if not cur.fetchone():
                print(f"erro: a conta '{name}' não existe", file=sys.stderr)
                return False
    return True


def cmd_reset_password(con, args) -> int:
    name = args.account
    password = new_password()
    if not update_account(con, name, "UPDATE accounts SET password = %s WHERE name = %s",
                          (hash_password(password),)):
        return 1
    show_password(name, password)
    return 0


def cmd_lock(con, args) -> int:
    if not update_account(con, args.account,
                          "UPDATE accounts SET banned = 1, banreason = %s WHERE name = %s", (LOCK_REASON,)):
        return 1
    print(f"conta '{args.account}' bloqueada (se estiver online, só sai do jogo no próximo login)")
    return 0


def cmd_unlock(con, args) -> int:
    if not update_account(con, args.account,
                          "UPDATE accounts SET banned = 0, banreason = NULL WHERE name = %s", ()):
        return 1
    print(f"conta '{args.account}' desbloqueada")
    return 0


def cmd_set_gm(con, args) -> int:
    if not 0 <= args.level <= 6:
        raise SystemExit("erro: nível de GM vai de 0 (jogador) a 6 (admin)")
    with con.cursor() as cur:
        changed = cur.execute("UPDATE characters SET gm = %s WHERE name = %s", (args.level, args.character))
        if changed == 0:
            cur.execute("SELECT gm FROM characters WHERE name = %s", (args.character,))
            if not cur.fetchone():
                print(f"erro: o personagem '{args.character}' não existe", file=sys.stderr)
                return 1
    con.commit()
    print(f"personagem '{args.character}' agora tem gm = {args.level} (vale a partir do próximo login)")
    return 0


def cmd_list(con, args) -> int:
    with con.cursor() as cur:
        cur.execute(
            "SELECT a.name, a.createdat, a.lastlogin, a.banned, a.loggedin,"
            " (SELECT GROUP_CONCAT(CONCAT(c.name, IF(c.gm > 0, CONCAT(' [gm', c.gm, ']'), ''))"
            "   ORDER BY c.name SEPARATOR ', ') FROM characters c WHERE c.accountid = a.id)"
            " FROM accounts a ORDER BY a.name"
        )
        rows = cur.fetchall()
    if not rows:
        print("nenhuma conta")
        return 0
    print(f"{'conta':<13} {'criada':<19} {'último login':<19} {'estado':<10} personagens")
    for name, created, last, banned, loggedin, chars in rows:
        state = "bloqueada" if banned else ("online" if loggedin else "ok")
        print(f"{name:<13} {created!s:<19} {last or '-'!s:<19} {state:<10} {chars or '-'}")
    return 0


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8")

    parser = argparse.ArgumentParser(description="Administração de contas do Cosmic")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("create", help="cria conta com senha aleatória")
    p.add_argument("account")
    p.set_defaults(func=cmd_create)

    p = sub.add_parser("reset-password", help="gera nova senha para a conta")
    p.add_argument("account")
    p.set_defaults(func=cmd_reset_password)

    p = sub.add_parser("lock", help="bloqueia a conta (banned = 1)")
    p.add_argument("account")
    p.set_defaults(func=cmd_lock)

    p = sub.add_parser("unlock", help="desbloqueia a conta")
    p.add_argument("account")
    p.set_defaults(func=cmd_unlock)

    p = sub.add_parser("set-gm", help="define o nível de GM de um personagem (0-6)")
    p.add_argument("character")
    p.add_argument("level", type=int)
    p.set_defaults(func=cmd_set_gm)

    p = sub.add_parser("list", help="lista contas e personagens")
    p.set_defaults(func=cmd_list)

    args = parser.parse_args()
    con = connect()
    try:
        return args.func(con, args)
    finally:
        con.close()


if __name__ == "__main__":
    sys.exit(main())
