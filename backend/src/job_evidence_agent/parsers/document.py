"""在独立进程解析上传的二进制文档，避免单页解压拖垮工作台。"""

import json
import subprocess
import sys
from threading import BoundedSemaphore

from job_evidence_agent.models import EvidenceChunk
from job_evidence_agent.parsers import DocumentError

_parser_slot = BoundedSemaphore(1)


def parse_document(suffix: str, content: bytes) -> list[EvidenceChunk]:
    try:
        with _parser_slot:
            result = subprocess.run(
                [sys.executable, "-P", "-m", __name__, suffix],
                input=content, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                timeout=10, check=True,
            )
        rows = json.loads(result.stdout)
    except subprocess.TimeoutExpired as error:
        raise DocumentError("文档解析超过 10 秒，请拆分文档或粘贴文本") from error
    except (OSError, subprocess.CalledProcessError, json.JSONDecodeError) as error:
        raise DocumentError("无法读取文档，请检查格式、加密设置或改用较小文件") from error
    if isinstance(rows, str):
        raise DocumentError(rows)
    return [EvidenceChunk(0, 0, *row) for row in rows]


def _run():
    if sys.platform == "linux":
        import resource

        # 在导入解析库、读取文档前限制整个子进程，包括 PDF 单页解压。
        limit = 384 * 1024 * 1024
        current, _ = resource.getrlimit(resource.RLIMIT_AS)
        if current == resource.RLIM_INFINITY or current > limit:
            resource.setrlimit(resource.RLIMIT_AS, (limit, limit))
    if sys.argv[1] == ".pdf":
        from job_evidence_agent.parsers.pdf import parse_pdf as parse
    else:
        from job_evidence_agent.parsers.docx import parse_docx as parse
    try:
        chunks = parse(sys.stdin.buffer.read())
        data = [(chunk.text, chunk.locator, chunk.language) for chunk in chunks]
    except DocumentError as error:
        data = str(error)
    sys.stdout.buffer.write(json.dumps(data, ensure_ascii=False).encode("utf-8"))


if __name__ == "__main__":
    _run()
