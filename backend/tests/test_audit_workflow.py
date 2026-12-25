from pathlib import Path

from job_evidence_agent.database import SQLiteRepository
from job_evidence_agent.models import Claim
from job_evidence_agent.workflows.audit import AuditWorkflow


def test_audit_workflow_pauses_each_claim_and_resumes_from_same_checkpoint(tmp_path: Path) -> None:
    database_path = tmp_path / "workbench.sqlite3"
    repository = SQLiteRepository(database_path)
    task = repository.create_task("example")
    for text in ("one", "two"):
        repository.create_claim(Claim(0, task.id, text, "resume", (), "pending_review"))
    workflow = AuditWorkflow(database_path)
    workflow.start(task_id=1)

    first = workflow.current(task_id=1)
    workflow.review(task_id=1, claim_id=1, decision="accepted", risk_acknowledged=True)
    restarted = AuditWorkflow(database_path)
    second = restarted.current(task_id=1)

    assert first == {"status": "awaiting_review", "claim_id": 1}
    assert second == {"status": "awaiting_review", "claim_id": 2}
