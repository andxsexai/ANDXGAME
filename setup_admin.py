"""One-time setup on a new Mac. Never replace an existing verifier."""
import getpass
import json
import os
import re
import sys
from server import credential, HOME

if __name__ == "__main__":
    os.umask(0o077)
    HOME.mkdir(mode=0o700, exist_ok=True)
    path = HOME / "admin.json"
    if path.exists() or not sys.stdin.isatty() or HOME.stat().st_mode & 0o077:
        raise SystemExit("Нужен терминал, приватный каталог и новая установка.")
    name = input("Логин администратора: ").strip().lower()
    password = getpass.getpass("Пароль (от 10 символов): ")
    if (not re.fullmatch(r"[a-z0-9_][a-z0-9_.-]{2,39}", name)
            or not 10 <= len(password) <= 256 or not password.strip()
            or password != getpass.getpass("Повторите пароль: ")):
        raise SystemExit("Проверьте логин и пароль.")
    record = credential(name, password)
    with path.open("x") as file:
        json.dump(record, file)
