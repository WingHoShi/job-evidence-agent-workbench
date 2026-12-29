"""审核工作流的 SQLite checkpoint 存储。"""

from __future__ import annotations

import sqlite3
from contextlib import closing, contextmanager
from pathlib import Path


class SQLiteAuditCheckpointer:
    def __init__(self, database_path: Path) -> None:
        self.database_path = database_path
        database_path.parent.mkdir(parents=True, exist_ok=True)
        with closing(self._connect()) as connection, connection:
            connection.execute(
                """CREATE TABLE IF NOT EXISTS audit_checkpoints (
                task_id INTEGER PRIMARY KEY, claim_ids TEXT NOT NULL,
                position INTEGER NOT NULL, status TEXT NOT NULL)"""
            )
            connection.execute(
                "CREATE TABLE IF NOT EXISTS audit_events (id INTEGER PRIMARY KEY, task_id INTEGER NOT NULL, event TEXT NOT NULL)"
            )

    @contextmanager
    def transaction(self, database: Path, *, write: bool = True):
        with closing(self._connect()) as db, db:
            db.execute("ATTACH DATABASE ? AS business", (str(database),))
            db.execute("BEGIN IMMEDIATE" if write else "BEGIN")
            yield db

    @staticmethod
    def load(connection: sqlite3.Connection, task_id: int) -> tuple[list[int], int, str] | None:
        # WAL 在首次读取各库时才确定快照，第一条查询必须同时访问两库。
        row = connection.execute(
            """SELECT a.claim_ids, a.position, a.status FROM audit_checkpoints a
               JOIN business.tasks t ON t.id = a.task_id WHERE a.task_id = ?""", (task_id,)
        ).fetchone()
        if row is None:
            return None
        return [int(value) for value in row[0].split(",") if value], row[1], row[2]

    @staticmethod
    def events(connection: sqlite3.Connection, task_id: int) -> list[str]:
        rows = connection.execute("SELECT event FROM audit_events WHERE task_id = ? ORDER BY id", (task_id,)).fetchall()
        return [row[0] for row in rows]

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(self.database_path)
