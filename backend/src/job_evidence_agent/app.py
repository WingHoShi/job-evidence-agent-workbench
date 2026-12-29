import os
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from job_evidence_agent.routes.setup import ModelClient, create_setup_router
from job_evidence_agent.routes.tasks import create_tasks_router
from job_evidence_agent.routes.audit import create_audit_router
from job_evidence_agent.routes.reports import create_reports_router
from job_evidence_agent.routes.interviews import create_interviews_router
from job_evidence_agent.workflows.audit import AuditWorkflow
from job_evidence_agent.database import SQLiteRepository
from job_evidence_agent.settings import ModelConfigStore
from job_evidence_agent.model_client import OpenAICompatibleClient


def create_app(
    frontend_dist_dir: Path | None = None,
    config_path: Path | None = None,
    model_client: ModelClient | None = None,
    database_path: Path | None = None,
) -> FastAPI:
    """创建本地工作台的 HTTP 应用。"""
    app = FastAPI(title="求职证据审计与模拟面试工作台", version="0.1.0")

    @app.middleware("http")
    async def protect_local_api(request: Request, call_next):
        if not request.scope["path"].startswith("/api/"):
            return await call_next(request)
        # 跨源表单可直接发出请求；读取报告的 GET 也会锁定审核状态。
        origin = request.headers.get("origin")
        local_origin = f"{request.scope['scheme']}://{request.headers.get('host')}"
        if (origin is not None and origin != local_origin) or request.headers.get("sec-fetch-site") in {"same-site", "cross-site"}:
            return JSONResponse({"detail": "请从工作台本身访问本地接口"}, status_code=403)
        response = await call_next(request)
        response.headers["Cache-Control"] = "no-store"
        return response

    @app.exception_handler(RequestValidationError)
    async def validation_error(request: Request, error: RequestValidationError):
        # FastAPI 默认会把缺少字段的整份请求放进 input，包括密钥、材料和回答。
        details = [{key: item[key] for key in ("type", "loc", "msg")} for item in error.errors()]
        return JSONResponse({"detail": details}, status_code=422)

    config_store = ModelConfigStore(config_path)
    runtime_model_client = model_client or OpenAICompatibleClient()
    app.include_router(
        create_setup_router(
            config_store=config_store, model_client=runtime_model_client
        )
    )
    repository = SQLiteRepository(database_path or Path(
        os.environ.get("JOB_EVIDENCE_DATABASE_PATH", "data/workbench.sqlite3")
    ))
    audit_workflow = AuditWorkflow(repository.database_path)
    app.include_router(
        create_tasks_router(repository, audit_workflow, config_store, runtime_model_client)
    )
    app.include_router(create_audit_router(repository, audit_workflow))
    app.include_router(create_reports_router(repository))
    app.include_router(create_interviews_router(repository, config_store, runtime_model_client))

    @app.get("/api/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    resolved_frontend_dist_dir = frontend_dist_dir or Path(
        os.environ.get("JOB_EVIDENCE_FRONTEND_DIST_DIR", "frontend/dist")
    )

    if (resolved_frontend_dist_dir / "index.html").is_file():
        app.mount(
            "/",
            StaticFiles(directory=str(resolved_frontend_dist_dir), html=True),
            name="frontend",
        )

    return app


app = create_app()
