"""纯文本解析。"""

import re

from job_evidence_agent.models import EvidenceChunk


def parse_text(text: str) -> list[EvidenceChunk]:
    cleaned_text = text.strip()
    if not cleaned_text:
        return []
    return [EvidenceChunk(0, 0, cleaned_text, "全文", detect_language(cleaned_text))]


def detect_language(text: str) -> str:
    return "zh" if re.search(r"[\u4e00-\u9fff]", text) else "en"
