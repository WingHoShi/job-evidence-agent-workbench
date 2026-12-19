import { fireEvent, render, screen, within } from "@testing-library/react";
import { expect, test, vi } from "vitest";

import { ReportWorkspacePage } from "./ReportWorkspacePage";
import { reportFixture } from "./reportFixtures.test-utils";

test("人工接受的主张仍可显示未判定并下载报告", async () => {
  const report = reportFixture();
  report.claim_reviews[0].verdict = "未判定";
  vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response(JSON.stringify(report))));
  render(<ReportWorkspacePage taskId={7} auditStatus="completed" onGenerated={vi.fn()} />);

  fireEvent.click(screen.getByRole("button", { name: "生成审计报告" }));

  expect(await screen.findByText("未判定")).toBeInTheDocument();
  expect(screen.getByRole("heading", { name: "岗位匹配与证据审计报告" })).toBeInTheDocument();
  expect(screen.getByText("人工已接受")).toBeInTheDocument();
  expect(screen.getByRole("button", { name: "下载 Markdown" })).toBeEnabled();
});

test("页面显示审核完成但服务端仍有待审核主张时展示冲突原因", async () => {
  vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response(JSON.stringify({ detail: "仍有待审核主张" }), { status: 409 })));
  render(<ReportWorkspacePage taskId={7} auditStatus="completed" onGenerated={vi.fn()} />);

  fireEvent.click(screen.getByRole("button", { name: "生成审计报告" }));

  expect(await screen.findByRole("alert")).toHaveTextContent("仍有待审核主张");
});

test("审核未完成时锁定报告生成", () => {
  render(<ReportWorkspacePage taskId={7} auditStatus="awaiting_review" onGenerated={vi.fn()} />);

  expect(screen.getByText("完成全部主张审核后可生成报告")).toBeInTheDocument();
  expect(screen.getByRole("button", { name: "生成审计报告" })).toBeDisabled();
});

test("报告生成失败时展示可理解提示", async () => {
  vi.stubGlobal("fetch", vi.fn().mockResolvedValue({
    ok: false,
    json: async () => ({ detail: "报告生成失败，请稍后重试" }),
  }));
  render(<ReportWorkspacePage taskId={7} auditStatus="completed" onGenerated={vi.fn()} />);

  fireEvent.click(screen.getByRole("button", { name: "生成审计报告" }));

  expect(await screen.findByRole("alert")).toHaveTextContent("报告生成失败，请稍后重试");
});

test("报告区分人工决定与证据支持度并展示来源和岗位初筛", async () => {
  vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response(JSON.stringify({
    generated_at: "2026-10-07T12:00:00",
    task_id: 7,
    confirmed_claims: [["使用 FastAPI 和 Docker Compose", "简历1"]],
    insufficient_claims: ["使用 FastAPI 和 Docker Compose", "性能优化"],
    conflicts: [], jd_coverage: "规则初筛，不代表岗位匹配率",
    jd_requirements: [{ text: "熟悉 FastAPI", locator: "岗位 · 要求", keywords: ["fastapi"], claim_ids: [1], status: "有关联主张，证据待补" }],
    next_steps: ["补充 Docker Compose 配置"],
    claim_reviews: [
      { claim_id: 1, text: "使用 FastAPI 和 Docker Compose", resume_locator: "简历1", review_status: "人工已接受", verdict: "部分支持", risk: "需关注", rationale: "缺少编排配置", gate_reason: "证据不足", warning: "人工接受不等于证据充分", evidence: [{ chunk_id: 8, source_kind: "project", source_label: "服务代码", relative_path: "src/app.py", locator: "第1行", excerpt: "from fastapi import FastAPI" }], suggestions: ["补充 Docker Compose 配置"] },
      { claim_id: 2, text: "性能优化", resume_locator: "简历2", review_status: "人工已拒绝", verdict: "没有证据", risk: "需关注", rationale: "无测试记录", gate_reason: "无证据", warning: "", evidence: [], suggestions: ["补充性能测试"] },
    ],
  }), { status: 200 })));
  render(<ReportWorkspacePage taskId={7} auditStatus="completed" onGenerated={vi.fn()} />);
  fireEvent.click(screen.getByRole("button", { name: "生成审计报告" }));
  expect(await screen.findByText("人工已接受")).toBeInTheDocument();
  expect(screen.getByText("人工已拒绝")).toBeInTheDocument();
  expect(screen.getByText("部分支持")).toBeInTheDocument();
  expect(screen.getAllByText(/人工接受不等于证据充分/).length).toBeGreaterThan(0);
  expect(screen.getByText(/src\/app.py/)).toBeInTheDocument();
  expect(screen.getByText("有关联主张，证据待补")).toBeInTheDocument();
  expect(screen.getByRole("button", { name: "下载 Markdown" })).toBeEnabled();
  const claim = screen.getByRole("heading", { name: "主张 1 · 使用 FastAPI 和 Docker Compose" }).closest("article")!;
  expect(within(claim).getByText("人工已接受")).toBeVisible();
  expect(within(claim).getByText("部分支持")).toBeVisible();
  expect(within(claim).getByText("风险：需关注")).toBeVisible();
  expect(within(claim).getByText("人工接受不等于证据充分")).toBeVisible();
  const detailToggle = within(claim).getByText("判定详情与建议");
  expect(detailToggle.closest("details")).not.toHaveAttribute("open");
  expect(within(claim).getByText("缺少编排配置")).not.toBeVisible();
  fireEvent.click(detailToggle);
  expect(within(claim).getByText("缺少编排配置")).toBeVisible();
  expect(within(claim).getByText("证据不足")).toBeVisible();
  expect(within(claim).getByText("补充 Docker Compose 配置")).toBeVisible();
  const evidenceToggle = within(claim).getByText(/\[E8\].*src\/app.py/);
  expect(evidenceToggle.closest("details")).not.toHaveAttribute("open");
  fireEvent.click(evidenceToggle);
  expect(within(claim).getByText("from fastapi import FastAPI")).toBeVisible();
  const summary = screen.getByRole("region", { name: "审核摘要" });
  expect(within(summary).getByRole("button", { name: "下载 Markdown" })).toBeVisible();
  expect(within(summary).getByRole("button", { name: "刷新报告" })).toBeEnabled();
});
