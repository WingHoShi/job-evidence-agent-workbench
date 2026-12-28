"""受限材料导入：先过滤，再解析，最后保存快照。"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import PurePosixPath
from typing import BinaryIO
from zipfile import BadZipFile
from zlib import error as ZlibError

from pypdf.errors import PyPdfError

from job_evidence_agent.database import SQLiteRepository
from job_evidence_agent.models import Source
from job_evidence_agent.parsers.docx import parse_docx
from job_evidence_agent.parsers.markdown import parse_markdown
from job_evidence_agent.parsers.pdf import parse_pdf
from job_evidence_agent.parsers.text import parse_text

MAX_FILE_BYTES = 2 * 1024 * 1024
MAX_FILES_PER_IMPORT = 200
MAX_TEXT_BYTES_PER_IMPORT = 10 * 1024 * 1024

ALLOWED_SUFFIXES = {
    ".cfg", ".docx", ".ini", ".js", ".json", ".jsx", ".md", ".pdf", ".py", ".toml", ".ts", ".tsx", ".txt", ".yaml", ".yml"
}
BLOCKED_PATH_PARTS = {".git", ".venv", "__pycache__", "node_modules", "venv"}


@dataclass(frozen=True)
class ImportUpload:
    relative_path: str
    content: bytes | BinaryIO


@dataclass(frozen=True)
class ImportSummary:
    imported_count: int
    skipped_paths: list[str]
    errors: list[str] = field(default_factory=list)
    sources: list[Source] = field(default_factory=list)


def allowed_file(relative_path: str, size_bytes: int) -> bool:
    return 0 <= size_bytes <= MAX_FILE_BYTES and _allowed_path(relative_path) is not None


def _allowed_path(relative_path: str) -> PurePosixPath | None:
    normalized_path = normalize_relative_path(relative_path)
    if normalized_path is None:
        return None
    path = PurePosixPath(normalized_path)
    lower_name = path.name.lower()
    if lower_name == ".env" or lower_name.startswith(".env."):
        return None
    if any(part.lower() in BLOCKED_PATH_PARTS for part in path.parts):
        return None
    return path if path.name == "Dockerfile" or path.suffix.lower() in ALLOWED_SUFFIXES else None


def import_sources(
    *, repository: SQLiteRepository, task_id: int, kind: str, uploads: list[ImportUpload], label: str | None = None
) -> ImportSummary:
    sources = []
    total_text_bytes = 0
    skipped_paths: list[str] = []
    errors: list[str] = []

    for upload in uploads[:MAX_FILES_PER_IMPORT]:
        path = _allowed_path(upload.relative_path)
        if path is None:
            skipped_paths.append(upload.relative_path)
            continue
        if total_text_bytes >= MAX_TEXT_BYTES_PER_IMPORT:
            skipped_paths.append(upload.relative_path)
            errors.append(f"{upload.relative_path}: 本批次入库文本已达到 10 MB 上限，请分批导入")
            continue
        content = upload.content
        if not isinstance(content, bytes):
            content = content.read(MAX_FILE_BYTES + 1)
        suffix = path.suffix.lower()
        if len(content) > MAX_FILE_BYTES or (suffix not in {".docx", ".pdf"} and b"\x00" in content):
            skipped_paths.append(upload.relative_path)
            continue
        try:
            chunks = parse_content(path.as_posix(), content)
        except ValueError as error:
            skipped_paths.append(upload.relative_path)
            errors.append(f"{upload.relative_path}: {error}")
            continue
        if not chunks:
            skipped_paths.append(upload.relative_path)
            errors.append(f"{upload.relative_path}: 没有可导入的正文，请检查文件内容")
            continue
        text_size = sum(len(chunk.text.encode("utf-8")) for chunk in chunks)
        if total_text_bytes + text_size > MAX_TEXT_BYTES_PER_IMPORT:
            skipped_paths.append(upload.relative_path)
            errors.append(f"{upload.relative_path}: 本批次入库文本将超过 10 MB 上限，请分批导入")
            continue
        source = repository.create_source(
            task_id=task_id,
            kind=kind,
            label=label if label is not None else path.name,
            relative_path=path.as_posix(),
            chunks=chunks,
        )
        sources.append(source)
        total_text_bytes += text_size

    if len(uploads) > MAX_FILES_PER_IMPORT:
        skipped_paths.extend(upload.relative_path for upload in uploads[MAX_FILES_PER_IMPORT:])
    return ImportSummary(len(sources), skipped_paths, errors, sources)


def normalize_relative_path(relative_path: str) -> str | None:
    candidate = relative_path.replace("\\", "/")
    if ":" in candidate or any(ord(char) < 32 for char in candidate) or any(part in {"", ".", ".."} for part in candidate.split("/")):
        return None
    return candidate


def parse_content(relative_path: str, content: bytes):
    suffix = PurePosixPath(relative_path).suffix.lower()
    if suffix in {".docx", ".pdf"}:
        try:
            return parse_docx(content) if suffix == ".docx" else parse_pdf(content)
        except (BadZipFile, PyPdfError, KeyError, SyntaxError, RuntimeError, ZlibError, EOFError) as error:
            raise ValueError("无法读取文档，请检查文件格式、完整性或加密设置") from error
    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError as error:
        raise ValueError("无法读取文本编码，请转换为 UTF-8 后重试") from error
    return parse_markdown(text) if suffix == ".md" else parse_text(text)
