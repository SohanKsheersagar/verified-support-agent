"""Short transactions. PostgreSQL for deployment, SQLite for a standalone demo."""

import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")


class Database:
    def __init__(self, connection, postgres):
        self.connection = connection
        self.postgres = postgres

    def execute(self, sql, values=()):
        if self.postgres:
            sql = sql.replace("?", "%s")
        return self.connection.execute(sql, values)

    def one(self, sql, values=()):
        row = self.execute(sql, values).fetchone()
        return dict(row) if row is not None else None

    def all(self, sql, values=()):
        return [dict(row) for row in self.execute(sql, values)]


@contextmanager
def transaction(write=False):
    url = os.getenv("DATABASE_URL")
    if url:
        import psycopg
        from psycopg.rows import dict_row

        connection = psycopg.connect(url, row_factory=dict_row, connect_timeout=5)
    else:
        path = Path(os.getenv("SUPPORT_DB") or ROOT / ".local" / "support.sqlite3")
        path.parent.mkdir(mode=0o700, exist_ok=True, parents=True)
        connection = sqlite3.connect(path, timeout=5)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys=ON")
        connection.execute("BEGIN IMMEDIATE" if write else "BEGIN")
    try:
        yield Database(connection, bool(url))
        connection.commit()
    except BaseException:
        connection.rollback()
        raise
    finally:
        connection.close()


def initialize():
    with transaction(write=True) as db:
        for sql in Path(__file__).with_name("schema.sql").read_text().split(";"):
            if sql.strip():
                db.execute(sql)
