"""DOCX 段落解析。"""

from io import BytesIO
from zipfile import ZipFile

from docx import Document

from job_evidence_agent.models import EvidenceChunk
from job_evidence_agent.parsers import DocumentError
from job_evidence_agent.parsers.text import detect_language


def parse_docx(content: bytes) -> list[EvidenceChunk]:
    with ZipFile(BytesIO(content)) as archive:
        if sum(item.file_size for item in archive.infolist()) > 10 * 1024 * 1024:
            raise DocumentError("DOCX 解压内容超过 10 MB 限制")
    document = Document(BytesIO(content))
    chunks: list[EvidenceChunk] = []
    for paragraph_number, paragraph in enumerate(document.paragraphs, start=1):
        text = paragraph.text.strip()
        if text:
            chunks.append(
                EvidenceChunk(0, 0, text, f"第 {paragraph_number} 段", detect_language(text))
            )
    return chunks
