from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, StrictBool

from job_evidence_agent.database import SQLiteRepository
from job_evidence_agent.workflows.audit import AuditWorkflow
from job_evidence_agent.importing import ImportUpload, import_sources

class ReviewRequest(BaseModel):
    decision: str
    claim_id: int | None = None
    risk_acknowledged: StrictBool = False
    edited_text: None = None  # 旧客户端不得用编辑后的表述沿用原判定。
    supplemental_text: str | None = None

def create_audit_router(repository: SQLiteRepository, workflow: AuditWorkflow) -> APIRouter:
    router = APIRouter(prefix="/api/tasks", tags=["audit"])
    @router.post("/{task_id}/audit/start")
    def start(task_id: int):
        if repository.get_task(task_id) is None:
            raise HTTPException(404, "任务不存在")
        workflow.start(task_id)
        return {**workflow.current(task_id), "events": workflow.events(task_id)}
    @router.get("/{task_id}/audit")
    def current(task_id: int):
        return {**workflow.current(task_id), "events": workflow.events(task_id)}
    @router.post("/{task_id}/audit/review")
    def review(task_id: int, request: ReviewRequest):
        state = workflow.current(task_id)
        claim_id = state["claim_id"]
        if not isinstance(claim_id, int): raise HTTPException(409, "没有待审核主张")
        if request.claim_id is not None and request.claim_id != claim_id:
            raise HTTPException(409, "当前审核主张已变化，请刷新后重试")
        if request.decision not in {"accepted", "rejected", "supplement"}:
            raise HTTPException(422, "审核决策不合法")
        if request.decision == "supplement":
            if not request.supplemental_text or not request.supplemental_text.strip():
                raise HTTPException(422, "请填写补充证据")
            result = import_sources(repository=repository, task_id=task_id, kind="supplement", uploads=[ImportUpload(f"supplement/{claim_id}.txt", request.supplemental_text.encode())])
            if result.imported_count != 1:
                raise HTTPException(422, "补充证据未保存，请检查内容和大小")
            return {**workflow.current(task_id), "events": workflow.events(task_id), "message": "补充证据已接收，请继续审核当前主张"}
        try:
            workflow.review(task_id, claim_id, request.decision, request.risk_acknowledged)
        except ValueError as error:
            raise HTTPException(409, str(error)) from error
        return {**workflow.current(task_id), "events": workflow.events(task_id)}

    @router.post("/{task_id}/claims/{claim_id}/undo-review")
    def undo_review(task_id: int, claim_id: int):
        try:
            repository.undo_claim_review(task_id, claim_id, workflow.database_path)
        except LookupError as error:
            raise HTTPException(404, str(error)) from error
        except ValueError as error:
            raise HTTPException(409, str(error)) from error
        return {**workflow.current(task_id), "events": workflow.events(task_id)}
    return router
