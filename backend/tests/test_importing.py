from io import BytesIO
from pathlib import Path
import subprocess
from unittest.mock import patch

from docx import Document

from job_evidence_agent.database import SQLiteRepository
from job_evidence_agent.importing import ImportUpload, allowed_file, import_sources


def test_document_timeout_and_crash_are_isolated_from_batch_and_error_output(tmp_path):
    repo = SQLiteRepository(tmp_path / "test.db")
    task = repo.create_task("隔离解析")
    with patch("job_evidence_agent.parsers.document.subprocess.run", side_effect=[
        subprocess.TimeoutExpired("private", 10), subprocess.CalledProcessError(1, "private"),
    ]) as run:
        result = import_sources(repository=repo, task_id=task.id, kind="project", uploads=[
            ImportUpload("first.pdf", b"one"), ImportUpload("second.docx", b"two"),
            ImportUpload("last.txt", b"ok"),
        ])
    assert run.call_args.kwargs["timeout"] == 10 and run.call_args.kwargs["check"]
    assert result.skipped_paths == ["first.pdf", "second.docx"]
    assert "10 秒" in result.errors[0] and "private" not in str(result.errors)
    assert [item.label for item in repo.list_sources(task.id)] == ["last.txt"]


def test_import_limits_reads_and_preserves_skipped_order(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr("job_evidence_agent.importing.MAX_FILES_PER_IMPORT", 3)
    monkeypatch.setattr("job_evidence_agent.importing.MAX_FILE_BYTES", 3)
    repository = SQLiteRepository(tmp_path / "workbench.sqlite3")
    task = repository.create_task("导入限制")
    large, blocked, extra = BytesIO(b"abcdef"), BytesIO(b"x"), BytesIO(b"y")
    summary = import_sources(
        repository=repository, task_id=task.id, kind="project",
        uploads=[
            ImportUpload("large.txt", large),
            ImportUpload(".env", blocked),
            ImportUpload("ok.txt", BytesIO(b"abc")),
            ImportUpload("extra.txt", extra),
        ],
    )
    assert large.tell() == 4
    assert blocked.tell() == extra.tell() == 0
    assert summary.imported_count == 1
    assert summary.skipped_paths == ["large.txt", ".env", "extra.txt"]


def test_allowed_file_rejects_sensitive_binary_and_oversized_paths() -> None:
    assert allowed_file("src/app.py", 100)
    assert allowed_file("web/package.json", 100)
    assert allowed_file("Dockerfile", 100)
    assert not allowed_file(".env", 100)
    assert not allowed_file(".git/config", 100)
    assert not allowed_file("node_modules/react/index.js", 100)
    assert not allowed_file("assets/logo.png", 100)
    assert not allowed_file("C:/Users/Syh/secret.md", 100)
    assert allowed_file(r"src\app.py", 100)
    for path in ("/home/user/resume.md", r"\\server\share\a.txt", "a/./b.txt", "a//b.txt", "a.txt/"):
        assert not allowed_file(path, 100)
    assert not allowed_file("large.md", 2 * 1024 * 1024 + 1)
    assert not allowed_file("a\x00.txt", 100)


def test_import_reports_text_failures_and_stops_reading_at_limit(tmp_path, monkeypatch):
    monkeypatch.setattr("job_evidence_agent.importing.MAX_TEXT_BYTES_PER_IMPORT", 4)
    repo = SQLiteRepository(tmp_path / "db.sqlite3")
    task = repo.create_task("限制")
    remaining = BytesIO(b"unused")
    result = import_sources(repository=repo, task_id=task.id, kind="project", uploads=[
        ImportUpload("bad.txt", b"\xff"), ImportUpload("empty.txt", b"  "),
        ImportUpload("large.txt", b"12345"), ImportUpload("ok.md", "# 示例\n1234".encode("utf-8-sig")),
        ImportUpload("remaining.pdf", remaining),
    ])
    assert remaining.tell() == 0
    assert result.skipped_paths == ["bad.txt", "empty.txt", "large.txt", "remaining.pdf"]
    assert len(result.errors) == 4 and "UTF-8" in result.errors[0] and "分批" in result.errors[-1]
    assert repo.list_chunks(result.sources[0].id)[0].locator == "示例"


def test_import_excludes_unsafe_content_and_never_persists_absolute_paths(tmp_path: Path) -> None:
    repository = SQLiteRepository(tmp_path / "workbench.sqlite3")
    task = repository.create_task("AI 应用开发")

    summary = import_sources(
        repository=repository,
        task_id=task.id,
        kind="project",
        uploads=[
            ImportUpload("README.md", "# 项目说明\n使用 FastAPI。".encode()),
            ImportUpload("src/service.py", b"def run():\n    return 'ok'\n"),
            ImportUpload(".env", b"MODEL_API_KEY=sk-secret"),
            ImportUpload(".git/config", b"[remote]\nurl = private"),
            ImportUpload("node_modules/lib/index.js", b"module.exports = 1"),
            ImportUpload("assets/logo.png", b"\x89PNG\r\n\x1a\n"),
        ],
    )

    sources = repository.list_sources(task.id)
    saved_paths = [source.relative_path for source in sources]
    saved_text = "\n".join(
        chunk.text for source in sources for chunk in repository.list_chunks(source.id)
    )

    assert summary.imported_count == 2
    assert summary.skipped_paths == [
        ".env",
        ".git/config",
        "node_modules/lib/index.js",
        "assets/logo.png",
    ]
    assert saved_paths == ["README.md", "src/service.py"]
    assert "sk-secret" not in saved_text
    assert all(not Path(path).is_absolute() for path in saved_paths)


def test_import_accepts_docx_as_a_supported_document_format(tmp_path: Path) -> None:
    document = Document()
    document.add_paragraph("使用 FastAPI 完成服务开发。")
    output = tmp_path / "resume.docx"
    document.save(output)
    repository = SQLiteRepository(tmp_path / "workbench.sqlite3")
    task = repository.create_task("AI 应用开发")

    summary = import_sources(
        repository=repository,
        task_id=task.id,
        kind="resume",
        uploads=[ImportUpload("resume.docx", output.read_bytes())],
    )

    assert summary.imported_count == 1
    source = repository.list_sources(task.id)[0]
    assert repository.list_chunks(source.id)[0].text == "使用 FastAPI 完成服务开发。"
