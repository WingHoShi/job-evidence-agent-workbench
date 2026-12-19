import sqlite3
from pathlib import Path

import pytest

from job_evidence_agent.database import SQLiteRepository
from job_evidence_agent.models import Claim, EvidenceAssessment, EvidenceChunk, GateDecision


def test_connections_close_after_commit_and_rollback(tmp_path):
    repo = SQLiteRepository(tmp_path / "test.db")
    with repo._connect() as committed:
        committed.execute("INSERT INTO tasks (name, status) VALUES ('saved', 'draft')")
    with pytest.raises(RuntimeError):
        with repo._connect() as rolled_back:
            rolled_back.execute("INSERT INTO tasks (name, status) VALUES ('lost', 'draft')")
            raise RuntimeError("abort")
    for connection in (committed, rolled_back):
        with pytest.raises(sqlite3.ProgrammingError):
            connection.execute("SELECT 1")
    assert [task.name for task in repo.list_tasks()] == ["saved"]


def test_source_and_full_text_index_rollback_together(tmp_path):
    repo = SQLiteRepository(tmp_path / "test.db")
    task = repo.create_task("事务测试")
    with repo._connect() as db:
        db.execute("""CREATE TRIGGER fail_second BEFORE INSERT ON evidence_chunks
                      WHEN NEW.text = 'fail' BEGIN SELECT RAISE(ABORT, 'failed chunk'); END""")
    with pytest.raises(sqlite3.IntegrityError, match="failed chunk"):
        repo.create_source(
            task_id=task.id, kind="project", label="doc", relative_path="doc.md",
            chunks=[EvidenceChunk(0, 0, text, "p", "en") for text in ("first", "fail")],
        )
    with repo._connect() as db:
        for table in ("sources", "evidence_chunks", "evidence_chunks_fts"):
            assert db.execute(f"SELECT count(*) FROM {table}").fetchone()[0] == 0


def test_task_decisions_use_one_query_and_keep_partial_results(tmp_path, monkeypatch):
    repo = SQLiteRepository(tmp_path / "test.db")
    first = repo.create_task("first")
    second = repo.create_task("second")
    a, b, other = [
        repo.create_claim(Claim(0, task.id, "text", "p", (), "pending_review"))
        for task in (first, first, second)
    ]
    assessment = EvidenceAssessment(a.id, (3,), "partial", "reason")
    gate = GateDecision(False, True, "review")
    repo.save_assessment(assessment)
    repo.save_gate_decision(b.id, gate)
    repo.save_gate_decision(other.id, gate)
    statements = []
    with repo._connect() as db:
        db.set_trace_callback(statements.append)
        monkeypatch.setattr(repo, "_connect", lambda: db)
        assert repo.task_decisions(first.id) == ({a.id: assessment}, {b.id: gate})
    assert len([sql for sql in statements if sql.startswith("SELECT")]) == 1


def test_task_sources_and_chunks_survive_repository_restart(tmp_path: Path) -> None:
    database_path = tmp_path / "data" / "workbench.sqlite3"
    repository = SQLiteRepository(database_path)

    task = repository.create_task("后端开发工程师")
    source = repository.create_source(
        task_id=task.id,
        kind="resume",
        label="我的简历.md",
        relative_path="resume.md",
    )
    chunk = repository.create_chunk(
        source_id=source.id,
        text="熟悉 FastAPI 与 Docker Compose 部署。",
        locator="第 1 段",
        language="zh",
    )
    repository.update_task_status(task.id, "ready")

    restarted_repository = SQLiteRepository(database_path)
    restored_task = restarted_repository.get_task(task.id)
    restored_sources = restarted_repository.list_sources(task.id)
    restored_chunks = restarted_repository.list_chunks(source.id)

    assert restored_task is not None
    assert restored_task.name == "后端开发工程师"
    assert restored_task.status == "ready"
    assert [(item.label, item.relative_path) for item in restored_sources] == [
        ("我的简历.md", "resume.md")
    ]
    assert [(item.text, item.locator, item.language) for item in restored_chunks] == [
        ("熟悉 FastAPI 与 Docker Compose 部署。", "第 1 段", "zh")
    ]
    assert chunk.id > 0


def test_claim_review_status_survives_repository_restart(tmp_path: Path) -> None:
    database_path = tmp_path / "workbench.sqlite3"
    repository = SQLiteRepository(database_path)
    task = repository.create_task("AI 应用开发")
    claim = repository.create_claim(
        Claim(0, task.id, "熟悉 FastAPI", "第 1 段", ("fastapi",), "pending_review")
    )
    repository.update_claim_status(claim.id, "confirmed")

    restored = SQLiteRepository(database_path).list_claims(task.id)

    assert [(item.text, item.capability_tags, item.status) for item in restored] == [
        ("熟悉 FastAPI", ("fastapi",), "confirmed")
    ]
