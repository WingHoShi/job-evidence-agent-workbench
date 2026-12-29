import { useEffect, useId, useRef, useState, type ReactNode } from "react";

import { isAssessment, isAuditState, isGate, TaskSnapshot } from "../workbench/types";

type Evidence = { id: number; text: string; locator: string; relative_path?: string };

function isEvidenceList(value: unknown): value is Evidence[] {
  return Array.isArray(value) && value.every(item => Number.isSafeInteger(item?.id) && item.id > 0
    && typeof item.text === "string" && typeof item.locator === "string"
    && (item.relative_path === undefined || typeof item.relative_path === "string"));
}

function EvidenceList({ taskId, claimId, links, candidates }: { taskId: number; claimId: number; links: number[]; candidates?: Evidence[] }) {
  const [saved, setSaved] = useState<Evidence[]>();
  const [loading, setLoading] = useState(false);
  const [failed, setFailed] = useState(false);
  const load = async () => {
    setLoading(true); setFailed(false);
    try {
      const response = await fetch(`/api/tasks/${taskId}/claims/${claimId}/evidence?cited_only=true`);
      if (!response.ok) throw new Error();
      const items: unknown = await response.json();
      if (!isEvidenceList(items) || items.some(item => !links.includes(item.id))) throw new Error();
      setSaved(items);
    } catch { setFailed(true); }
    finally { setLoading(false); }
  };
  const items = candidates && links.every(id => candidates.some(item => item.id === id)) ? candidates : saved;
  if (!items && links.length) return <>
    <button type="button" className="audit-text-action" disabled={loading} onClick={load}>{loading ? "正在读取引用…" : "查看已引用原文（不调用模型）"}</button>
    {failed ? <p role="alert">引用读取失败或判定已变化，请刷新后重试。</p> : null}
  </>;
  return <>
    {saved && !candidates && saved.length < new Set(links).size ? <p className="muted-copy">部分历史引用缺失或不符合证据来源要求，已跳过。</p> : null}
    <ul className="audit-evidence-list">{items?.map(item => <li key={item.id}><details>
      <summary>[E{item.id}] {item.relative_path ? `${item.relative_path} · ` : ""}{item.locator}{links.includes(item.id) ? " · 已引用" : ""}</summary>
      <p>{item.text}</p></details></li>)}
      {!items?.length ? <li className="audit-empty">{items ? "已检索，没有可核验的候选证据" : "暂无已保存的证据引用。"}</li> : null}
    </ul>
  </>;
}
export type AuditOperation = { id: number; phase: "pending" | "saved" | "unknown"; message: string };
let nextOperationId = 0;
class AuditRequestRejected extends Error {}

const verdictLabel = {
  strong: "充分支持",
  partial: "部分支持",
  none: "没有证据",
  conflict: "材料冲突",
} as const;

function AuditConfirmDialog({ title, children, tone, confirmLabel, busy, error, onCancel, onConfirm }: {
  title: string; children: ReactNode; tone: "danger" | "warning" | "primary";
  confirmLabel: string; busy: boolean; error: string | null; onCancel: () => void; onConfirm: () => void;
}) {
  const ref = useRef<HTMLElement>(null);
  const titleId = useId();
  useEffect(() => {
    const previous = document.activeElement as HTMLElement | null;
    ref.current?.querySelector<HTMLButtonElement>("button")?.focus();
    return () => { if (previous?.isConnected) previous.focus(); };
  }, []);
  return <div className="audit-modal-backdrop">
    <section ref={ref} role="dialog" aria-modal="true" aria-labelledby={titleId} className="audit-modal-card" onKeyDown={(event) => {
      if (event.key === "Escape" && !busy) { event.preventDefault(); onCancel(); }
      if (event.key === "Tab") {
        const buttons = ref.current?.querySelectorAll<HTMLButtonElement>("button:not(:disabled)");
        if (!buttons?.length) { event.preventDefault(); return; }
        const first = buttons[0]; const last = buttons[buttons.length - 1];
        if (event.shiftKey && document.activeElement === first) { event.preventDefault(); last.focus(); }
        else if (!event.shiftKey && document.activeElement === last) { event.preventDefault(); first.focus(); }
      }
    }}>
      <div className={`audit-modal-icon tone-${tone}`} aria-hidden="true">{tone === "primary" ? "↶" : "!"}</div>
      <h2 id={titleId}>{title}</h2>
      <div className="audit-modal-copy">{children}</div>
      {error ? <p role="alert" className="audit-feedback is-error">{error}</p> : null}
      <footer className="audit-modal-footer">
        <button className="audit-button" type="button" onClick={onCancel} disabled={busy}>取消</button>
        <button className={`audit-button audit-button-${tone}`} type="button" onClick={onConfirm} disabled={busy}>{confirmLabel}</button>
      </footer>
    </section>
  </div>;
}

export function AuditWorkspacePage({ snapshot, onChanged, operation, onOperationChange }: { snapshot: TaskSnapshot; onChanged: () => void | Promise<void>; operation?: AuditOperation | null; onOperationChange?: (value: AuditOperation | null, expectedId?: number) => void }) {
  const [showDetails, setShowDetails] = useState(false);
  const [filter, setFilter] = useState("全部");
  const [query, setQuery] = useState("");
  const search = query.trim().toLowerCase();
  const statusLabel = (status: string) => status === "pending_review" ? "待审核" : status === "confirmed" ? "已接受" : "已拒绝";
  const visibleClaims = snapshot.claims.filter(claim => {
    const status = statusLabel(claim.status);
    return (filter === "全部" || filter === status) && (!search || claim.text.toLowerCase().includes(search));
  });
  const [selectedId, setSelectedId] = useState<number | null>(snapshot.audit.claim_id ?? snapshot.claims[0]?.id ?? null);
  const [evidence, setEvidence] = useState<Record<number, Evidence[]>>({});
  const [message, setMessage] = useState<string | null>(null);
  const [isError, setIsError] = useState(false);
  const [busy, setBusy] = useState(false);
  const [confirmReject, setConfirmReject] = useState(false);
  const [confirmAccept, setConfirmAccept] = useState(false);
  const [confirmUndo, setConfirmUndo] = useState(false);
  const [supplement, setSupplement] = useState("");
  const [showSupplement, setShowSupplement] = useState(false);
  const [localOperation, setLocalOperation] = useState<AuditOperation | null>(null);
  const recovery = operation === undefined ? localOperation : operation;
  const operationLock = useRef(false);
  const blocked = busy || Boolean(recovery);
  const setOperation = (value: AuditOperation | null, expectedId?: number) => {
    setLocalOperation((current) => expectedId !== undefined && current?.id !== expectedId ? current : value);
    onOperationChange?.(value, expectedId);
  };

  const selectedClaim = visibleClaims.find((claim) => claim.id === selectedId) ?? null;
  const assessment = selectedClaim ? snapshot.assessments[String(selectedClaim.id)] : undefined;
  const gate = selectedClaim ? snapshot.gates[String(selectedClaim.id)] : undefined;
  const isCurrentAuditClaim = selectedClaim?.id === snapshot.audit.claim_id;
  useEffect(() => {
    if (snapshot.audit.claim_id !== null) {
      setSelectedId(snapshot.audit.claim_id);
      setQuery(""); setFilter("全部");
    }
    setConfirmAccept(false); setConfirmReject(false); setConfirmUndo(false);
    setShowSupplement(false); setSupplement("");
  }, [snapshot.audit.claim_id]);

  const selectClaim = (id: number) => {
    if (blocked) return;
    setSelectedId(id); setConfirmAccept(false); setConfirmUndo(false); setConfirmReject(false);
  };

  const request = async (url: string, options: RequestInit, assessmentClaimId?: number) => {
    const response = await fetch(url, options);
    const body = await response.json().catch(() => null) as { detail?: unknown } | null;
    if (!response.ok) {
      if (assessmentClaimId && [502, 503].includes(response.status) && typeof body?.detail === "string") {
        throw new AuditRequestRejected(body.detail);
      }
      if (response.status >= 500) throw new Error("结果尚未确认");
      throw new AuditRequestRejected(typeof body?.detail === "string" ? body.detail : "请求未通过，请检查任务状态后重试");
    }
    if (!body || typeof body !== "object" || Array.isArray(body)) throw new Error("结果尚未确认");
    if (assessmentClaimId === undefined) {
      if (!isAuditState(body)) throw new Error("结果尚未确认");
    } else {
      const result = body as { assessment?: unknown; gate?: unknown; evidence?: Evidence[] } | null;
      if (!result || !isAssessment(result.assessment) || result.assessment.claim_id !== assessmentClaimId || !isGate(result.gate)
        || !isEvidenceList(result.evidence)) throw new Error("结果尚未确认");
    }
    return body;
  };

  const refreshAudit = async () => {
    if (operationLock.current || recovery?.phase === "pending") return;
    operationLock.current = true; setBusy(true);
    try {
      await onChanged();
      setOperation(null, recovery?.id); setMessage(null); setIsError(false);
    } catch { /* 保留待核对状态，只允许刷新，不重发写入。 */ }
    finally { operationLock.current = false; setBusy(false); }
  };

  const performOperation = async (savedMessage: string, url: string, options: RequestInit, onSuccess?: (body: object) => void, assessmentClaimId?: number) => {
    if (operationLock.current || recovery) return;
    operationLock.current = true; setBusy(true); setMessage(null); setIsError(false);
    const id = ++nextOperationId;
    setOperation({ id, phase: "pending", message: "正在提交审核操作，请等待结果，不要重复提交。" });
    try {
      const body = await request(url, options, assessmentClaimId);
      setOperation({ id, phase: "saved", message: `${savedMessage}，页面状态尚未同步，请刷新审核状态后继续，不要重复提交。` }, id);
      setConfirmReject(false); setConfirmAccept(false); setConfirmUndo(false);
      onSuccess?.(body);
      setMessage(savedMessage);
      try { await onChanged(); setOperation(null, id); }
      catch { /* 提交已成功，不能把刷新失败报告为保存失败。 */ }
    } catch (error) {
      if (error instanceof AuditRequestRejected) {
        setOperation(null, id); setIsError(true); setMessage(error.message);
      } else {
        setConfirmReject(false); setConfirmAccept(false); setConfirmUndo(false);
        setOperation({ id, phase: "unknown", message: "本次操作结果尚未确认，请先刷新审核状态核对；不要直接重复提交。" }, id);
      }
    } finally { operationLock.current = false; setBusy(false); }
  };

  const runAssessment = async () => {
    if (!selectedClaim) return;
    const claimId = selectedClaim.id;
    await performOperation("候选证据判定已完成", `/api/tasks/${snapshot.id}/claims/${claimId}/assessment`, { method: "POST" }, (body) => {
      const result = body as { evidence?: Evidence[] };
      setEvidence((current) => ({ ...current, [claimId]: result.evidence || [] }));
    }, claimId);
  };

  const startAudit = async () => {
    await performOperation("已开始逐条审核", `/api/tasks/${snapshot.id}/audit/start`, { method: "POST" });
  };

  const submitDecision = async (decision: "accepted" | "rejected" | "supplement", riskAcknowledged = false) => {
    if (!selectedClaim || !isCurrentAuditClaim) return;
    await performOperation(decision === "supplement" ? "补充证据已保存" : "审核结果已保存", `/api/tasks/${snapshot.id}/audit/review`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ decision, claim_id: selectedClaim.id, risk_acknowledged: riskAcknowledged, supplemental_text: decision === "supplement" ? supplement : undefined }),
      }, () => setSupplement(""));
  };

  const acceptClaim = () => {
    if (!assessment || !gate || !gate.eligible || gate.requires_review) setConfirmAccept(true);
    else void submitDecision("accepted");
  };

  const undoReview = async () => {
    if (!selectedClaim) return;
    await performOperation("已撤销审核，返回待审核", `/api/tasks/${snapshot.id}/claims/${selectedClaim.id}/undo-review`, { method: "POST" });
  };

  return (
    <section className="audit-workspace">
      <header className="page-header"><p className="eyebrow">当前阶段</p><h1>证据审计</h1><p>逐条核验简历中的能力主张，并保留可追溯的审核结论。</p></header>
      {recovery ? <section className="panel action-panel" aria-label="审核状态恢复"><p className={`audit-feedback ${recovery.phase === "unknown" ? "is-error" : ""}`} role={recovery.phase === "pending" ? "status" : "alert"}>{recovery.message}</p>{recovery.phase !== "pending" ? <button className="audit-button audit-button-primary" style={{ justifySelf: "start" }} type="button" disabled={busy} onClick={() => void refreshAudit()}>{busy ? "正在刷新审核状态…" : "刷新审核状态"}</button> : null}</section> : null}
      <fieldset disabled={blocked} style={{ border: 0, padding: 0, margin: 0, minWidth: 0 }}>
      {snapshot.audit.status === "created" ? <section className="panel action-panel"><h2>开始审核</h2><p>提取完成后，按主张逐条确认、拒绝或补充证据。</p><button className="primary-button" type="button" onClick={startAudit} disabled={busy || !snapshot.claims.length}>开始逐条审核</button></section> : null}
      <section className="audit-grid">
        <article className={showDetails ? "panel table-panel expanded" : "panel table-panel compact"}>
          <div className="panel-title"><h2>能力主张</h2><span>共 {snapshot.claims.length} 条 · 待审核 {snapshot.claims.filter((claim) => claim.status === "pending_review").length} 条</span></div>
          {snapshot.audit.claim_id && !isCurrentAuditClaim ? <button className="audit-text-action" type="button" onClick={() => {
            setQuery(""); setFilter("全部"); selectClaim(snapshot.audit.claim_id!);
          }}>返回当前待审核主张</button> : null}
          <div className="queue-tools">
            <select aria-label="筛选审核状态" value={filter} onChange={event => setFilter(event.target.value)}>
              {["全部", "待审核", "已接受", "已拒绝"].map(value => <option key={value} value={value}>{value} ({snapshot.claims.filter(c => value === "全部" || statusLabel(c.status) === value).length})</option>)}
            </select>
            <input type="search" aria-label="搜索主张" placeholder="搜索主张" value={query} onChange={event => setQuery(event.target.value)} />
            <button type="button" aria-pressed={showDetails} onClick={() => setShowDetails(!showDetails)}>{showDetails ? "隐藏明细" : "显示明细"}</button>
          </div>
          {visibleClaims.length === 0 && snapshot.claims.length > 0 && <p className="audit-empty">没有符合条件的主张。</p>}
          <div className="table-scroll" onKeyDown={event => {
            if (blocked || event.altKey || event.ctrlKey || event.metaKey || !["j", "k"].includes(event.key)) return;
            const index = visibleClaims.findIndex(claim => claim.id === selectedId);
            const next = index + (event.key === "j" ? 1 : -1);
            if (visibleClaims[next]) {
              selectClaim(visibleClaims[next].id);
              event.currentTarget.querySelectorAll<HTMLTableRowElement>("tbody tr").item(next)?.focus();
            }
          }}><table>
            <thead><tr><th>主张</th><th>证据数量</th><th>支持度</th><th>风险等级</th><th>审核状态</th><th>操作</th></tr></thead>
            <tbody>{visibleClaims.map((claim, index) => {
              const claimAssessment = snapshot.assessments[String(claim.id)];
              const claimGate = snapshot.gates[String(claim.id)];
              const riskLabel = !claimAssessment || !claimGate ? "待评估" : claimGate.requires_review ? "需关注" : "低";
              const verdictTone = !claimAssessment ? "neutral" : claimAssessment.verdict === "strong" ? "primary" : claimAssessment.verdict === "conflict" ? "danger" : "warning";
              const groupStart = visibleClaims[index - 1]?.status !== claim.status;
              return <tr key={claim.id} data-group={groupStart ? statusLabel(claim.status) : undefined} role="row" tabIndex={0} aria-selected={claim.id === selectedId} className={claim.id === selectedId ? "is-selected" : ""} onClick={() => selectClaim(claim.id)} onKeyDown={(event) => { if (event.key === "Enter" || event.key === " ") { event.preventDefault(); selectClaim(claim.id); } }}>
                <td><span className="claim-text">{claim.text}</span></td><td><span className="audit-evidence-count">{claimAssessment?.links.length || 0}</span></td>
                <td><span className={`audit-badge tone-${verdictTone}`}>{claimAssessment ? verdictLabel[claimAssessment.verdict] : "未判定"}</span></td>
                <td><span className={`audit-badge tone-${riskLabel === "待评估" ? "neutral" : riskLabel === "需关注" ? "warning" : "primary"}`}>{riskLabel}</span></td>
                <td><span className={`audit-badge tone-${claim.status === "pending_review" ? "neutral" : claim.status === "confirmed" ? "primary" : "danger"}`}>{statusLabel(claim.status)}</span></td>
                <td><button className="audit-button audit-button-small" type="button" onClick={(event) => { event.stopPropagation(); selectClaim(claim.id); }}>查看</button></td>
              </tr>;
            })}</tbody>
          </table></div>
          {snapshot.claims.length === 0 ? <p className="audit-empty">还没有可审核的能力主张，请先返回材料中心提取。</p> : null}
        </article>
        <article className="panel audit-detail" key={selectedId}>
          <h2>主张详情</h2>
          {selectedClaim ? <>
            <div className="audit-claim-summary"><p className="detail-claim">{selectedClaim.text}</p><p className="muted-copy">来源：{selectedClaim.resume_locator}</p></div>
            <section className={`audit-gate-panel ${!gate || gate.requires_review ? "needs-review" : ""}`}>
              <h3>审核提示</h3><p className="audit-gate-reason">{gate?.reason || "尚未运行判定"}</p>
              <p>{assessment ? `支持程度：${verdictLabel[assessment.verdict]}。${assessment.rationale}` : snapshot.report_ready ? "生成报告时未判定，本条支持度已锁定。" : "运行候选证据判定后，将显示支持程度与理由。"}</p>
            </section>
            {!assessment && !snapshot.report_ready ? <button className="audit-button audit-button-primary" type="button" onClick={runAssessment} disabled={busy}>运行候选证据判定</button> : null}
            {isCurrentAuditClaim ? <div className={`audit-actions ${!assessment || !gate?.eligible || gate.requires_review ? "prioritize-evidence" : ""}`}>
              <div className="audit-decision-buttons" role="group" aria-label="人工审核"><span className="audit-decision-label">人工审核</span><div className="audit-decision-controls"><button className="audit-button audit-decision-button is-accept" type="button" onClick={acceptClaim} disabled={busy}>接受主张</button><button className="audit-button audit-decision-button is-reject" type="button" onClick={() => setConfirmReject(true)} disabled={busy}>拒绝主张</button></div></div>
              <div className="audit-secondary-actions"><button className="audit-text-action" type="button" aria-expanded={showSupplement} onClick={() => setShowSupplement(!showSupplement)} disabled={busy}>{showSupplement ? "收起补充证据" : "补充证据"}</button>{assessment && selectedClaim.status === "pending_review" ? <button className="audit-text-action" type="button" onClick={runAssessment} disabled={busy}>重新判定当前主张</button> : null}</div>
              {assessment && selectedClaim.status === "pending_review" ? <p className="audit-operation-note">重新判定更新支持程度与审核提示，不改变人工决定；有候选材料时会调用模型。</p> : null}
              {showSupplement ? <div className="audit-supplement-form"><label htmlFor="supplement">补充说明</label><textarea id="supplement" value={supplement} onChange={(event) => setSupplement(event.target.value)} placeholder="补充可核验的项目事实或材料说明" /><button className="audit-button" type="button" onClick={() => submitDecision("supplement")} disabled={busy || !supplement.trim()}>保存补充证据</button></div> : null}
            </div> : <p className="muted-copy">{selectedClaim.status === "pending_review" ? "请先完成当前审核主张后再处理其他条目。" : "本条已审核，可在生成报告前撤销人工决定。"}</p>}
            {selectedClaim.status !== "pending_review" ? <><button className="audit-button" type="button" onClick={() => setConfirmUndo(true)} disabled={busy || snapshot.report_ready}>撤销审核，返回待审核</button>{snapshot.report_ready ? <p className="muted-copy">已生成报告，暂不支持撤销审核。</p> : null}</> : null}
            <section className="audit-detail-section audit-originals">
              <div className="panel-title"><h3>候选证据</h3><span>展开核对原文</span></div>
              <EvidenceList key={assessment?.links.join(",")} taskId={snapshot.id} claimId={selectedClaim.id} links={assessment?.links ?? []} candidates={evidence[selectedClaim.id]} />
            </section>
          </> : <p className="audit-empty">选择一条主张后查看详情。</p>}
        </article>
      </section>
      {confirmReject ? <AuditConfirmDialog title="确认拒绝主张" tone="danger" confirmLabel="确认拒绝" busy={busy} error={isError ? message : null} onConfirm={() => submitDecision("rejected")} onCancel={() => setConfirmReject(false)}><p className="audit-modal-claim">{selectedClaim?.text}</p><p>拒绝后，该能力主张不会进入报告中的已采信证据。</p></AuditConfirmDialog> : null}
      {confirmAccept ? <AuditConfirmDialog title="确认接受风险主张" tone="warning" confirmLabel="确认风险并接受" busy={busy} error={isError ? message : null} onConfirm={() => submitDecision("accepted", true)} onCancel={() => setConfirmAccept(false)}><p className="audit-modal-claim">{selectedClaim?.text}</p><p>{gate?.reason || "该主张尚未完成证据判定"}。接受仅记录你的人工决定，不会把证据不足改成证据充分。</p></AuditConfirmDialog> : null}
      {confirmUndo ? <AuditConfirmDialog title="确认撤销审核" tone="primary" confirmLabel="确认撤销" busy={busy} error={isError ? message : null} onConfirm={undoReview} onCancel={() => setConfirmUndo(false)}><p className="audit-modal-claim">{selectedClaim?.text}</p><p>将撤销本条人工决定，返回待审核并切回这条主张。证据判定、材料和历史记录会保留；重新审核后可再次接受或拒绝。</p></AuditConfirmDialog> : null}
      </fieldset>
      {message && !recovery && !(isError && (confirmReject || confirmAccept || confirmUndo)) ? <p className={`audit-feedback ${isError ? "is-error" : ""}`} role={isError ? "alert" : "status"}>{message}</p> : null}
    </section>
  );
}
