import { WorkspacePage } from "./WorkbenchShell";
import { TaskSnapshot } from "./types";

export function TaskOverviewPage({ snapshot, onNavigate }: { snapshot: TaskSnapshot; onNavigate: (page: WorkspacePage) => void }) {
  const pending = snapshot.claims.filter((claim) => claim.status === "pending_review");
  const reviewed = snapshot.claims.length - pending.length;
  const riskCount = snapshot.claims.filter((claim) => {
    const verdict = snapshot.assessments[String(claim.id)]?.verdict;
    return verdict === "partial" || verdict === "none" || verdict === "conflict";
  }).length;
  const needsMaterials = !snapshot.sources.some(source => source.kind === "resume");
  const needsClaims = snapshot.claims.length === 0;
  const accepted = snapshot.claims.some(claim => claim.status === "confirmed");
  const nextPage: WorkspacePage = snapshot.audit.status === "completed"
    ? snapshot.report_ready && accepted ? "interview" : "report"
    : needsClaims ? "materials" : "audit";
  const nextAction = nextPage === "audit" ? "继续审核" : nextPage === "materials" ? "导入材料" : nextPage === "report" ? (snapshot.report_ready ? "查看报告" : "生成报告") : "开始模拟面试";
  const nextDescription = snapshot.audit.status === "completed"
    ? !accepted ? "没有人工接受的主张，可查看审核结论，暂时无法开始面试。"
      : snapshot.report_ready ? "报告已就绪，可以开始一轮文字模拟面试。" : "审核已完成，生成报告后即可进入模拟面试。"
    : !needsClaims ? "逐条确认能力主张与候选证据。"
      : !needsMaterials ? "简历已就绪，下一步将从简历中提取能力主张。"
        : snapshot.sources.length ? "请先导入简历，再提取能力主张。" : "先导入简历、岗位描述或项目材料";

  return (
    <>
      <header className="page-header">
        <p className="eyebrow">当前任务</p>
        <h1>任务概览</h1>
        <p>{snapshot.name}</p>
      </header>
      <section className="summary-grid" aria-label="任务统计">
        <article className="summary-card"><span>能力主张总数</span><strong>{snapshot.claims.length}</strong></article>
        <article className="summary-card"><span>待人工确认</span><strong>{pending.length}</strong></article>
        <article className="summary-card"><span>审计进度</span><strong>{reviewed} / {snapshot.claims.length} 条已审核</strong></article>
        <article className="summary-card"><span>高风险或材料不足</span><strong>{riskCount}</strong></article>
      </section>
      <section className="overview-grid">
        <article className="panel">
          <div className="panel-title"><h2>待处理队列</h2><span>{pending.length} 项</span></div>
          {pending.length ? <ul className="queue-list">{pending.slice(0, 5).map((claim) => <li key={claim.id}><strong>{claim.text}</strong><span>来源：{claim.resume_locator}</span></li>)}</ul> : <p>当前没有待审核主张。</p>}
        </article>
        <article className="panel next-action">
          <h2>下一步操作</h2>
          <p>{nextDescription}</p>
          <button className="primary-button" onClick={() => onNavigate(nextPage)} type="button">
            {nextAction}
          </button>
        </article>
      </section>
    </>
  );
}
