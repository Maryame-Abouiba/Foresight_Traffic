from contextlib import closing
from pathlib import Path

from src.repositories.connection import get_conn

MIGRATIONS = Path(__file__).resolve().parents[2] / "migrations"


def run() -> list[str]:
    applied_now = []
    with closing(get_conn()) as conn:
        with conn, conn.cursor() as cur:
            cur.execute(
                "CREATE TABLE IF NOT EXISTS schema_migrations ("
                "name TEXT PRIMARY KEY, applied_at TIMESTAMPTZ NOT NULL DEFAULT NOW())")
            cur.execute("SELECT name FROM schema_migrations")
            done = {r[0] for r in cur.fetchall()}
            for f in sorted(MIGRATIONS.glob("*.sql")):
                if f.name in done:
                    continue
                cur.execute(f.read_text(encoding="utf-8"))
                cur.execute("INSERT INTO schema_migrations (name) VALUES (%s)", (f.name,))
                applied_now.append(f.name)
    return applied_now


if __name__ == "__main__":
    print(run() or "Aucune migration à appliquer")