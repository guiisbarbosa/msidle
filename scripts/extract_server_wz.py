"""Extrai os dados do servidor (pasta wz/ do Cosmic) para data/server-wz/.

Por quê: a pasta wz/ (XML derivados dos arquivos da NEXON) foi removida da
branch msidle do fork do Cosmic (ADR-003). Ela continua existindo no commit
upstream fixado, então a extraímos de lá com `git archive`, para fora do git.

Uso (na raiz do msidle):
    python scripts/extract_server_wz.py            # extrai se ainda não existir
    python scripts/extract_server_wz.py --force    # apaga e extrai de novo

Requer apenas Python 3.12+ e git. Não acessa a rede.
"""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REPO = ROOT / "vendor" / "cosmic"
DEST = ROOT / "data" / "server-wz"

# Commit upstream auditado na Fase 0 (P0nk/Cosmic v1.1.3).
DEFAULT_COMMIT = "fec53bc7714dc0f1ae3f50b2986cdf2727e0912a"
EXPECTED_DIRS = 16
EXPECTED_FILES = 22180


def git(*args: str, **kw) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", str(REPO), *args], check=True, **kw)


def main() -> int:
    # O console do Windows usa cp1252 por padrão e quebra os acentos.
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8")
    ap =argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--commit", default=DEFAULT_COMMIT, help="commit do Cosmic que contém wz/")
    ap.add_argument("--force", action="store_true", help="apaga data/server-wz antes de extrair")
    args = ap.parse_args()

    if not (REPO / ".git").exists():
        print(f"ERRO: submodule não encontrado em {REPO}. Rode: git submodule update --init", file=sys.stderr)
        return 1

    try:
        git("cat-file", "-e", f"{args.commit}^{{tree}}", capture_output=True)
    except subprocess.CalledProcessError:
        print(f"ERRO: commit {args.commit} não existe no submodule. Rode: git -C vendor/cosmic fetch upstream", file=sys.stderr)
        return 1

    if DEST.exists():
        if not args.force:
            print(f"{DEST} já existe. Use --force para extrair de novo.")
            return verify()
        shutil.rmtree(DEST)

    DEST.parent.mkdir(parents=True, exist_ok=True)
    print(f"Extraindo wz/ de {args.commit[:9]} para {DEST} ...")
    with tempfile.TemporaryDirectory(dir=DEST.parent) as tmp:
        tar_path = Path(tmp) / "wz.tar"
        with tar_path.open("wb") as fh:
            git("archive", "--format=tar", args.commit, "wz", stdout=fh)
        with tarfile.open(tar_path) as tar:
            # filter="data" bloqueia caminhos absolutos, ".." e links perigosos.
            tar.extractall(tmp, filter="data")
        (Path(tmp) / "wz").rename(DEST)

    return verify()


def verify() -> int:
    dirs = sorted(p.name for p in DEST.iterdir() if p.is_dir() and p.name.endswith(".wz"))
    files = sum(1 for p in DEST.rglob("*") if p.is_file())
    print(f"Pastas .wz: {len(dirs)} (esperado {EXPECTED_DIRS})")
    print(f"Arquivos:   {files} (esperado {EXPECTED_FILES})")
    if len(dirs) != EXPECTED_DIRS or files != EXPECTED_FILES:
        print("AVISO: contagem diferente do esperado para o commit padrão.", file=sys.stderr)
        return 2
    print("OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
