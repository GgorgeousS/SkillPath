"""Назначение роли: python tools/set_role.py <email> <user|content_manager|admin>.

База берётся из DATABASE_URL (переменная окружения или backend/.env). Нужен для первого администратора.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import psycopg  # noqa: E402

from app import config  # noqa: E402
from app.services import accounts  # noqa: E402


# Скрипт меняет роль существующего аккаунта в выбранной базе. Регистрацию он не выполняет.
def main(argv) -> int:
    if len(argv) != 3 or argv[2] not in accounts.ROLES:
        print("Использование: python tools/set_role.py <email> <%s>" % "|".join(accounts.ROLES))
        return 2
    with psycopg.connect(config.database_url()) as conn:
        found = accounts.find_by_email(conn, argv[1])
        if not found:
            print("Учётная запись не найдена")
            return 1
        try:
            before = accounts.set_role(conn, found[0], argv[2])
        except accounts.LastAdmin:
            print("Нельзя снять роль у последнего администратора")
            return 1
    print("Роль %s: %s -> %s" % (found[1], before, argv[2]))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
