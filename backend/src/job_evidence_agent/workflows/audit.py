"""按主张顺序暂停的 LangGraph 审核工作流。"""

from pathlib import Path
from typing import TypedDict

from langgraph.graph import END, START, StateGraph

from job_evidence_agent.workflows.checkpoints import SQLiteAuditCheckpointer


class AuditGraphState(TypedDict):
    position: int
    total: int
    status: str


def build_audit_graph():
    graph = StateGraph(AuditGraphState)
    graph.add_node("advance", lambda state: {"position": state["position"] + 1})
    graph.add_node("await_review", lambda state: {"status": "awaiting_review"})
    graph.add_node("complete", lambda state: {"status": "completed"})
    graph.add_edge(START, "advance")
    graph.add_conditional_edges(
        "advance",
        lambda state: "complete" if state["position"] >= state["total"] else "await_review",
        {"await_review": "await_review", "complete": "complete"},
    )
    graph.add_edge("await_review", END)
    graph.add_edge("complete", END)
    return graph.compile()


class AuditWorkflow:
    def __init__(self, business_path: Path) -> None:
        self.business_path = business_path
        database_path = business_path.with_name("workflow.db")
        self.database_path = database_path
        self.checkpointer = SQLiteAuditCheckpointer(database_path)
        self.graph = build_audit_graph()

    def start(self, task_id: int) -> None:
        with self.checkpointer.transaction(self.business_path) as db:
            checkpoint = db.execute("SELECT status FROM audit_checkpoints WHERE task_id = ?", (task_id,)).fetchone()
            if checkpoint and checkpoint[0] == "awaiting_review":
                return  # 另一标签页重复启动不能重排撤销后优先审核的主张。
            ids = [str(row[0]) for row in db.execute(
                "SELECT id FROM business.claims WHERE task_id = ? AND status = 'pending_review' ORDER BY id", (task_id,)
            )]
            if checkpoint and not ids:
                return
            db.execute("INSERT OR REPLACE INTO audit_checkpoints VALUES (?, ?, 0, ?)",
                       (task_id, ",".join(ids), "awaiting_review" if ids else "completed"))
            db.execute("INSERT INTO audit_events (task_id, event) VALUES (?, ?)", (task_id, "审核工作流已启动"))

    def current(self, task_id: int) -> dict[str, object]:
        with self.read_transaction() as db:
            return self._current(db, task_id)

    def read_transaction(self):
        return self.checkpointer.transaction(self.business_path, write=False)

    def _current(self, db, task_id: int) -> dict[str, object]:
        checkpoint = self.checkpointer.load(db, task_id)
        if checkpoint is None:
            return {"status": "created", "claim_id": None}
        ids, position, status = checkpoint
        return {"status": status, "claim_id": ids[position] if status == "awaiting_review" else None}

    def review(self, task_id: int, claim_id: int, decision: str,
               risk_acknowledged: bool = False) -> None:
        with self.checkpointer.transaction(self.business_path) as db:
            row = db.execute("SELECT claim_ids, position, status FROM audit_checkpoints WHERE task_id = ?", (task_id,)).fetchone()
            if not row or row[2] != "awaiting_review" or decision not in {"accepted", "rejected"}:
                raise ValueError("审核状态或决策不合法")
            ids, position = row[0].split(","), row[1]
            if ids[position] != str(claim_id):
                raise ValueError("当前审核主张已变化，请刷新后重试")
            if decision == "accepted" and not risk_acknowledged and not db.execute(
                """SELECT 1 FROM business.gate_decisions g JOIN business.evidence_assessments a USING (claim_id)
                   WHERE claim_id = ? AND g.eligible = 1 AND g.requires_review = 0""", (claim_id,)
            ).fetchone():
                raise ValueError("该主张尚未判定或证据存在风险，请明确确认风险后再接受")
            status = "confirmed" if decision == "accepted" else "rejected"
            if not db.execute(
                "UPDATE business.claims SET status = ? WHERE task_id = ? AND id = ? AND status = 'pending_review'",
                (status, task_id, claim_id),
            ).rowcount:
                raise ValueError("主张已变化，请刷新后重试")
            state = self.graph.invoke({"position": position, "total": len(ids), "status": "awaiting_review"})
            db.execute("UPDATE audit_checkpoints SET position = ?, status = ? WHERE task_id = ?",
                       (state["position"], state["status"], task_id))
            db.execute("INSERT INTO audit_events (task_id, event) VALUES (?, ?)", (task_id, f"主张 {claim_id} 已{decision}"))

    def snapshot(self, task_id: int, db=None) -> dict[str, object]:
        if db is None:
            with self.read_transaction() as connection:
                return self.snapshot(task_id, connection)
        return {**self._current(db, task_id), "events": self.checkpointer.events(db, task_id)}
