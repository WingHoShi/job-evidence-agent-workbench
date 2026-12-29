"""SQLite 业务仓储与 FTS5 文本索引。"""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Iterable, Iterator
from contextlib import closing, contextmanager, nullcontext
from itertools import batched
from pathlib import Path

from job_evidence_agent.taxonomy import chinese_terms

from job_evidence_agent.models import (
    Claim,
    EvidenceAssessment,
    EvidenceChunk,
    GateDecision,
    InterviewSession,
    InterviewTurn,
    Source,
    Task,
)


class SQLiteRepository:
    def __init__(self, database_path: Path) -> None:
        self.database_path = database_path
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    def create_task(self, name: str) -> Task:
        if not name.strip():
            raise ValueError("任务名称不能为空")
        with self._connect() as connection:
            cursor = connection.execute(
                "INSERT INTO tasks (name, status) VALUES (?, ?)", (name.strip(), "draft")
            )
            return Task(cursor.lastrowid, name.strip(), "draft")

    def list_tasks(self) -> list[Task]:
        with self._connect() as connection:
            rows = connection.execute("SELECT id, name, status FROM tasks ORDER BY id DESC").fetchall()
        return [Task(*row) for row in rows]

    def get_task(self, task_id: int) -> Task | None:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT id, name, status FROM tasks WHERE id = ?", (task_id,)
            ).fetchone()
        return Task(*row) if row else None

    def create_source(
        self, *, task_id: int, kind: str, label: str, relative_path: str,
        chunks: Iterable[EvidenceChunk] = (),
    ) -> Source:
        with self._connect() as connection:
            cursor = connection.execute(
                """
                INSERT INTO sources (task_id, kind, label, relative_path)
                VALUES (?, ?, ?, ?)
                """,
                (task_id, kind, label, relative_path),
            )
            source = Source(cursor.lastrowid, task_id, kind, label, relative_path)
            for chunk in chunks:
                self._insert_chunk(connection, source.id, chunk.text, chunk.locator, chunk.language)
            return source

    def list_sources(self, task_id: int, db: sqlite3.Connection | None = None) -> list[Source]:
        with self._read(db) as connection:
            rows = connection.execute(
                """
                SELECT id, task_id, kind, label, relative_path
                FROM sources WHERE task_id = ? ORDER BY id
                """,
                (task_id,),
            ).fetchall()
        return [Source(*row) for row in rows]

    def create_chunk(
        self, *, source_id: int, text: str, locator: str, language: str
    ) -> EvidenceChunk:
        with self._connect() as connection:
            return self._insert_chunk(connection, source_id, text, locator, language)

    @staticmethod
    def _insert_chunk(
        connection: sqlite3.Connection, source_id: int, text: str, locator: str, language: str
    ) -> EvidenceChunk:
        cursor = connection.execute(
            """
            INSERT INTO evidence_chunks (source_id, text, locator, language)
            VALUES (?, ?, ?, ?)
            """,
            (source_id, text, locator, language),
        )
        chunk_id = cursor.lastrowid
        connection.execute(
            "INSERT INTO evidence_chunks_fts (rowid, text, source_id) VALUES (?, ?, ?)",
            (chunk_id, text, source_id),
        )
        return EvidenceChunk(chunk_id, source_id, text, locator, language)

    def list_chunks(self, source_id: int) -> list[EvidenceChunk]:
        with self._connect() as connection:
            rows = connection.execute(
                """
                SELECT id, source_id, text, locator, language
                FROM evidence_chunks WHERE source_id = ? ORDER BY id
                """,
                (source_id,),
            ).fetchall()
        return [EvidenceChunk(*row) for row in rows]

    def cited_chunks(self, task_id: int, ids: Iterable[int]) -> Iterator[EvidenceChunk]:
        valid_ids = {key for key in ids if type(key) is int and 0 < key < 2**63}
        if not valid_ids:
            return
        with self._connect() as connection:
            for batch in batched(valid_ids, 500):
                rows = connection.execute(
                    f"""SELECT c.id, c.source_id, c.text, c.locator, c.language
                        FROM evidence_chunks c JOIN sources s ON s.id = c.source_id
                        WHERE s.task_id = ? AND s.kind IN ('project', 'supplement')
                        AND c.id IN ({','.join('?' for _ in batch)})""",
                    (task_id, *batch),
                )
                for row in rows:
                    yield EvidenceChunk(*row)

    def preview_chunks(self, source_id: int, offset: int, limit: int) -> tuple[int, list[EvidenceChunk]]:
        with self._connect() as connection:
            connection.execute("BEGIN")
            total = connection.execute(
                "SELECT count(*) FROM evidence_chunks WHERE source_id = ?", (source_id,)
            ).fetchone()[0]
            rows = connection.execute(
                """SELECT id, source_id, text, locator, language FROM evidence_chunks
                   WHERE source_id = ? ORDER BY id LIMIT ? OFFSET ?""",
                (source_id, limit, offset),
            ).fetchall()
        return total, [EvidenceChunk(*row) for row in rows]

    def search_chunks(self, task_id: int, query: str, limit: int) -> list[EvidenceChunk]:
        query = query[:4000].replace("\x00", " ").replace('"', " ").replace("/", " ")
        terms = list(dict.fromkeys(query.split()))[:64]
        if not terms or limit <= 0:
            return []
        fts_query = " OR ".join(f'"{term}"' for term in terms)
        with self._connect() as connection:
            rows = connection.execute(
                """
                SELECT evidence_chunks.id, evidence_chunks.source_id, evidence_chunks.text,
                       evidence_chunks.locator, evidence_chunks.language
                FROM evidence_chunks_fts
                JOIN evidence_chunks ON evidence_chunks.id = evidence_chunks_fts.rowid
                JOIN sources ON sources.id = evidence_chunks.source_id
                WHERE sources.task_id = ? AND sources.kind IN ('project', 'supplement')
                      AND evidence_chunks_fts MATCH ?
                ORDER BY bm25(evidence_chunks_fts) LIMIT ?
                """,
                (task_id, fts_query, limit),
            ).fetchall()
            chunks = [EvidenceChunk(*row) for row in rows]
            terms = chinese_terms(query)
            if terms and len(chunks) < limit:
                # 先对本任务的合规片段排名，仅取回前排正文，避免早期弱匹配挤掉后续强匹配。
                score = " + ".join("(instr(c.text, ?) > 0)" for _ in terms)
                candidates = connection.execute(
                    f"""WITH ranked AS (
                            SELECT c.id, {score} AS hits FROM evidence_chunks c
                            JOIN sources s ON s.id = c.source_id
                            WHERE s.task_id = ? AND s.kind IN ('project', 'supplement')
                            ORDER BY hits DESC, c.id LIMIT ?
                        )
                        SELECT c.id, c.source_id, c.text, c.locator, c.language
                        FROM ranked r JOIN evidence_chunks c ON c.id = r.id
                        WHERE r.hits > 0 ORDER BY r.hits DESC, r.id""",
                    (*terms, task_id, limit),
                )
                seen = {chunk.id for chunk in chunks}
                chunks.extend(EvidenceChunk(*row) for row in candidates if row[0] not in seen)
        return chunks[:limit]

    def create_claim(self, claim: Claim) -> Claim:
        with self._connect() as connection:
            cursor = connection.execute(
                """INSERT INTO claims (task_id, text, resume_locator, capability_tags, status)
                VALUES (?, ?, ?, ?, ?)""",
                (claim.task_id, claim.text, claim.resume_locator, json.dumps(claim.capability_tags), claim.status),
            )
        return Claim(cursor.lastrowid, claim.task_id, claim.text, claim.resume_locator, claim.capability_tags, claim.status)

    def update_claim_status(self, claim_id: int, status: str) -> None:
        with self._connect() as connection:
            connection.execute("UPDATE claims SET status = ? WHERE id = ?", (status, claim_id))

    def create_claims_once(self, task_id: int, claims: list[Claim]) -> list[Claim]:
        # The check and whole batch share one writer transaction, including
        # requests from other tabs/processes. Existing rows are never rebuilt.
        query = "SELECT id, task_id, text, resume_locator, capability_tags, status FROM claims WHERE task_id = ? ORDER BY id"
        with self._connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            rows = connection.execute(query, (task_id,)).fetchall()
            if not rows:
                for claim in claims:
                    connection.execute(
                        "INSERT INTO claims (task_id, text, resume_locator, capability_tags, status) VALUES (?, ?, ?, ?, ?)",
                        (task_id, claim.text, claim.resume_locator, json.dumps(claim.capability_tags), claim.status),
                    )
                rows = connection.execute(query, (task_id,)).fetchall()
        return [Claim(row[0], row[1], row[2], row[3], tuple(json.loads(row[4])), row[5]) for row in rows]

    def undo_claim_review(self, task_id: int, claim_id: int, checkpoint_path: Path) -> None:
        """同一 SQLite 事务恢复主张、审核队列和事件，保留证据判定。"""
        with self._connect() as connection:
            connection.execute("ATTACH DATABASE ? AS audit_store", (str(checkpoint_path),))
            connection.execute("BEGIN IMMEDIATE")
            row = connection.execute("SELECT status FROM claims WHERE task_id = ? AND id = ?", (task_id, claim_id)).fetchone()
            if row is None:
                raise LookupError("主张不存在")
            if row[0] not in {"confirmed", "rejected"}:
                raise ValueError("该主张尚未审核或已撤销")
            if connection.execute("SELECT 1 FROM generated_reports WHERE task_id = ?", (task_id,)).fetchone():
                raise ValueError("任务已生成报告，暂不支持撤销审核，以免报告与审核状态不一致")
            pending_ids = [item[0] for item in connection.execute(
                "SELECT id FROM claims WHERE task_id = ? AND status = 'pending_review' AND id != ? ORDER BY id", (task_id, claim_id)
            ).fetchall()]
            connection.execute("UPDATE claims SET status = 'pending_review' WHERE id = ?", (claim_id,))
            connection.execute(
                "INSERT OR REPLACE INTO audit_store.audit_checkpoints (task_id, claim_ids, position, status) VALUES (?, ?, 0, 'awaiting_review')",
                (task_id, ",".join(map(str, [claim_id, *pending_ids]))),
            )
            connection.execute("INSERT INTO audit_store.audit_events (task_id, event) VALUES (?, ?)", (task_id, f"主张 {claim_id} 已撤销审核，返回待审核"))

    def list_claims(self, task_id: int, db: sqlite3.Connection | None = None) -> list[Claim]:
        with self._read(db) as connection:
            rows = connection.execute("SELECT id, task_id, text, resume_locator, capability_tags, status FROM claims WHERE task_id = ? ORDER BY id", (task_id,)).fetchall()
        return [Claim(row[0], row[1], row[2], row[3], tuple(json.loads(row[4])), row[5]) for row in rows]

    def task_decisions(self, task_id: int, db: sqlite3.Connection | None = None) -> tuple[dict[int, EvidenceAssessment], dict[int, GateDecision]]:
        with self._read(db) as connection:
            rows = connection.execute(
                """SELECT c.id, a.links, a.verdict, a.rationale, g.eligible, g.requires_review, g.reason
                   FROM claims c
                   LEFT JOIN evidence_assessments a ON a.claim_id = c.id
                   LEFT JOIN gate_decisions g ON g.claim_id = c.id
                   WHERE c.task_id = ?""",
                (task_id,),
            ).fetchall()
        assessments, gates = {}, {}
        for claim_id, links, verdict, rationale, eligible, review, reason in rows:
            if links is not None:
                assessments[claim_id] = EvidenceAssessment(claim_id, tuple(json.loads(links)), verdict, rationale)
            if eligible is not None:
                gates[claim_id] = GateDecision(bool(eligible), bool(review), reason)
        return assessments, gates

    def save_assessment(
        self, assessment: EvidenceAssessment, gate: GateDecision | None = None,
        *, expected: tuple[str, EvidenceAssessment | None] | None = None,
    ) -> None:
        with self._connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            row = connection.execute(
                """SELECT c.status, r.task_id FROM claims c
                   LEFT JOIN generated_reports r ON r.task_id = c.task_id WHERE c.id = ?""",
                (assessment.claim_id,),
            ).fetchone()
            if row is None:
                raise ValueError("主张不存在")
            status, report = row
            if report is not None:
                raise ValueError("任务已生成报告，不能修改判定")
            if expected is not None and expected != (status, self.get_assessment(assessment.claim_id, connection)):
                raise ValueError("审核状态或证据判定已变化，本次结果未保存，请刷新后核对")
            connection.execute(
                """INSERT INTO evidence_assessments (claim_id, links, verdict, rationale)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(claim_id) DO UPDATE SET
                    links = excluded.links,
                    verdict = excluded.verdict,
                    rationale = excluded.rationale""",
                (
                    assessment.claim_id,
                    json.dumps(assessment.links),
                    assessment.verdict,
                    assessment.rationale,
                ),
            )

            if gate is not None:
                self._save_gate(connection, assessment.claim_id, gate)

    def get_assessment(self, claim_id: int, db: sqlite3.Connection | None = None) -> EvidenceAssessment | None:
        with self._read(db) as connection:
            row = connection.execute(
                "SELECT claim_id, links, verdict, rationale FROM evidence_assessments WHERE claim_id = ?",
                (claim_id,),
            ).fetchone()
        if row is None:
            return None
        return EvidenceAssessment(row[0], tuple(json.loads(row[1])), row[2], row[3])

    def save_gate_decision(self, claim_id: int, decision: GateDecision) -> None:
        with self._connect() as connection:
            self._save_gate(connection, claim_id, decision)

    @staticmethod
    def _save_gate(connection: sqlite3.Connection, claim_id: int, decision: GateDecision) -> None:
        connection.execute(
            """INSERT INTO gate_decisions (claim_id, eligible, requires_review, reason)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(claim_id) DO UPDATE SET
                eligible = excluded.eligible,
                requires_review = excluded.requires_review,
                reason = excluded.reason""",
            (claim_id, int(decision.eligible), int(decision.requires_review), decision.reason),
        )

    def get_gate_decision(self, claim_id: int) -> GateDecision | None:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT eligible, requires_review, reason FROM gate_decisions WHERE claim_id = ?",
                (claim_id,),
            ).fetchone()
        if row is None:
            return None
        return GateDecision(bool(row[0]), bool(row[1]), row[2])

    def generate_report(self, task_id: int, build):
        # Lock assessment writers until the report snapshot and marker agree.
        with self._connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            report = build(self, task_id)
            connection.execute("INSERT OR REPLACE INTO generated_reports (task_id) VALUES (?)", (task_id,))
            return report

    def mark_report_generated(self, task_id: int) -> None:
        with self._connect() as connection:
            connection.execute(
                "INSERT OR REPLACE INTO generated_reports (task_id) VALUES (?)", (task_id,)
            )

    def has_generated_report(self, task_id: int, db: sqlite3.Connection | None = None) -> bool:
        with self._read(db) as connection:
            row = connection.execute(
                "SELECT 1 FROM generated_reports WHERE task_id = ?", (task_id,)
            ).fetchone()
        return row is not None

    def create_interview(
        self,
        *,
        task_id: int,
        mode: str,
        question_count: int,
        focus_areas: tuple[str, ...],
        duration_minutes: int | None,
    ) -> InterviewSession:
        with self._connect() as connection:
            cursor = connection.execute(
                """INSERT INTO interviews
                (task_id, mode, question_count, focus_areas, status, duration_minutes)
                VALUES (?, ?, ?, ?, ?, ?)""",
                (task_id, mode, question_count, json.dumps(focus_areas), "in_progress", duration_minutes),
            )
        return InterviewSession(
            cursor.lastrowid, task_id, mode, question_count, focus_areas, "in_progress", duration_minutes
        )

    def get_interview(self, session_id: int) -> InterviewSession | None:
        with self._connect() as connection:
            row = connection.execute(
                """SELECT id, task_id, mode, question_count, focus_areas, status, duration_minutes
                FROM interviews WHERE id = ?""", (session_id,)
            ).fetchone()
        if row is None:
            return None
        return InterviewSession(row[0], row[1], row[2], row[3], tuple(json.loads(row[4])), row[5], row[6])

    def create_interview_turn(
        self, *, session_id: int, question: str, evidence_ids: tuple[int, ...]
    ) -> InterviewTurn:
        with self._connect() as connection:
            cursor = connection.execute(
                "INSERT INTO interview_turns (session_id, question, answer, evidence_ids) VALUES (?, ?, NULL, ?)",
                (session_id, question, json.dumps(evidence_ids)),
            )
        return InterviewTurn(cursor.lastrowid, session_id, question, None, evidence_ids)

    def answer_interview_turn(self, turn_id: int, answer: str) -> None:
        with self._connect() as connection:
            connection.execute("UPDATE interview_turns SET answer = ? WHERE id = ?", (answer, turn_id))

    def list_interview_turns(self, session_id: int) -> list[InterviewTurn]:
        with self._connect() as connection:
            rows = connection.execute(
                "SELECT id, session_id, question, answer, evidence_ids FROM interview_turns WHERE session_id = ? ORDER BY id",
                (session_id,),
            ).fetchall()
        return [InterviewTurn(row[0], row[1], row[2], row[3], tuple(json.loads(row[4]))) for row in rows]

    def _initialize(self) -> None:
        with self._connect() as connection:
            connection.executescript(
                """
                PRAGMA foreign_keys = ON;
                CREATE TABLE IF NOT EXISTS tasks (
                    id INTEGER PRIMARY KEY,
                    name TEXT NOT NULL,
                    status TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS sources (
                    id INTEGER PRIMARY KEY,
                    task_id INTEGER NOT NULL REFERENCES tasks(id),
                    kind TEXT NOT NULL,
                    label TEXT NOT NULL,
                    relative_path TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS evidence_chunks (
                    id INTEGER PRIMARY KEY,
                    source_id INTEGER NOT NULL REFERENCES sources(id),
                    text TEXT NOT NULL,
                    locator TEXT NOT NULL,
                    language TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS claims (
                    id INTEGER PRIMARY KEY,
                    task_id INTEGER NOT NULL REFERENCES tasks(id),
                    text TEXT NOT NULL,
                    resume_locator TEXT NOT NULL,
                    capability_tags TEXT NOT NULL,
                    status TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS generated_reports (
                    task_id INTEGER PRIMARY KEY REFERENCES tasks(id)
                );
                CREATE TABLE IF NOT EXISTS evidence_assessments (
                    claim_id INTEGER PRIMARY KEY REFERENCES claims(id),
                    links TEXT NOT NULL,
                    verdict TEXT NOT NULL,
                    rationale TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS gate_decisions (
                    claim_id INTEGER PRIMARY KEY REFERENCES claims(id),
                    eligible INTEGER NOT NULL,
                    requires_review INTEGER NOT NULL,
                    reason TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS interviews (
                    id INTEGER PRIMARY KEY,
                    task_id INTEGER NOT NULL REFERENCES tasks(id),
                    mode TEXT NOT NULL,
                    question_count INTEGER NOT NULL,
                    focus_areas TEXT NOT NULL,
                    status TEXT NOT NULL,
                    duration_minutes INTEGER
                );
                CREATE TABLE IF NOT EXISTS interview_turns (
                    id INTEGER PRIMARY KEY,
                    session_id INTEGER NOT NULL REFERENCES interviews(id),
                    question TEXT NOT NULL,
                    answer TEXT,
                    evidence_ids TEXT NOT NULL
                );
                CREATE VIRTUAL TABLE IF NOT EXISTS evidence_chunks_fts
                USING fts5(text, source_id UNINDEXED);
                """
            )

    def _read(self, db: sqlite3.Connection | None):
        return nullcontext(db) if db is not None else self._connect()

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        # sqlite3 的事务上下文只负责提交或回滚，退出后仍需关闭连接。
        with closing(sqlite3.connect(self.database_path)) as connection, connection:
            connection.execute("PRAGMA foreign_keys = ON")
            yield connection
