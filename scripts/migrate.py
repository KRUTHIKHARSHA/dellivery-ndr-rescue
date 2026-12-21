"""Apply only the numbered rescue migrations, in one transaction."""

import os
from pathlib import Path

import psycopg
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env", interpolate=False)


def migrate():
    with psycopg.connect(
        os.environ["DATABASE_URL"], sslmode="require", connect_timeout=10
    ) as conn:
        conn.execute("select pg_advisory_xact_lock(37841192)")
        conn.execute("create schema if not exists rescue_private")
        conn.execute(
            "revoke all on schema rescue_private from public, anon, authenticated"
        )
        conn.execute("""create table if not exists rescue_private.migrations
                     (name text primary key, applied_at timestamptz default now())""")
        for sql in sorted((ROOT / "migrations").glob("*.sql")):
            if conn.execute(
                "select 1 from rescue_private.migrations where name=%s", (sql.name,)
            ).fetchone():
                continue
            conn.execute(sql.read_text(encoding="utf8"))
            conn.execute(
                "insert into rescue_private.migrations(name) values (%s)", (sql.name,)
            )
            print("Applied", sql.name)


if __name__ == "__main__":
    try:
        migrate()
        print("Schema up to date")
    except Exception as error:
        raise SystemExit(f"Migration rolled back: {type(error).__name__}") from None
