import { ChangeEvent, FormEvent, useRef, useState } from "react";

import { Source } from "../workbench/types";
import { MaterialLibrary } from "./MaterialLibrary";

type ImportResult = { imported_count: number; skipped_paths: string[]; errors: string[] };
function isImportResult(value: unknown): value is ImportResult {
  const result = value as ImportResult | null;
  return Boolean(result && Number.isSafeInteger(result.imported_count) && result.imported_count >= 0
    && Array.isArray(result.skipped_paths) && result.skipped_paths.every((item) => typeof item === "string")
    && Array.isArray(result.errors) && result.errors.every((item) => typeof item === "string"));
}

const allowedExtensions = new Set([".cfg", ".docx", ".ini", ".js", ".json", ".jsx", ".md", ".pdf", ".py", ".toml", ".ts", ".tsx", ".txt", ".yaml", ".yml"]);
const blockedDirectories = new Set([".git", ".venv", "__pycache__", "node_modules", "venv"]);
export function filterUploads(files: File[]) {
  const allowed: File[] = []; const skipped: string[] = [];
  for (const file of files) {
    const path = (file.webkitRelativePath || file.name).replaceAll("\\", "/");
    const parts = path.split("/"); const name = parts[parts.length - 1];
    const extension = name.lastIndexOf(".") > 0 ? name.slice(name.lastIndexOf(".")).toLowerCase() : "";
    let reason = "";
    if (/[\x00-\x1f:]/.test(path) || parts.some((part) => !part || part === "." || part === ".." || blockedDirectories.has(part.toLowerCase())) || name.toLowerCase().startsWith(".env.") || (name !== "Dockerfile" && !allowedExtensions.has(extension))) reason = "路径或文件类型不允许";
    else if (file.size > 2 * 1024 * 1024) reason = "超过 2 MB";
    else if (allowed.length >= 200) reason = "超过 200 个文件";
    if (reason) skipped.push(`${path}：${reason}`); else allowed.push(file);
  }
  return { allowed, skipped };
}

export function MaterialsPage({ taskId, sources, onChanged, claimCount = 0, onReview, needsClaimRefresh = false, onClaimsGenerated }: { taskId: number; sources: Source[]; onChanged: () => void | Promise<void>; claimCount?: number; onReview?: () => void; needsClaimRefresh?: boolean; onClaimsGenerated?: (count: number) => void }) {
  const [kind, setKind] = useState("project");
  const [importMode, setImportMode] = useState<"files" | "directory" | "text">("files");
  const [message, setMessage] = useState<string | null>(null);
  const [isError, setIsError] = useState(false);
  const [label, setLabel] = useState("");
  const [text, setText] = useState("");
  const directoryInput = useRef<HTMLInputElement>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const locked = useRef(false);
  const [result, setResult] = useState<ImportResult | null>(null);
  const [skipLimit, setSkipLimit] = useState(100);
  const [uncertain, setUncertain] = useState(false);
  const [refreshing, setRefreshing] = useState(false);
  const [refreshFailed, setRefreshFailed] = useState(false);
  const [refreshSubject, setRefreshSubject] = useState("材料已保存");
  const refreshLock = useRef(false);
  const blocked = Boolean(busy) || refreshing || uncertain || refreshFailed || needsClaimRefresh;
  const [generated, setGenerated] = useState<{ taskId: number; count: number } | null>(null);
  const existingCount = claimCount || (generated?.taskId === taskId ? generated.count : 0);
  const hasResume = sources.some((source) => source.kind === "resume");
  const begin = (description: string, subject = "材料已保存") => {
    if (locked.current || refreshLock.current || blocked) return false;
    locked.current = true; setBusy(description); setMessage(null); setIsError(false);
    setResult(null); setSkipLimit(100);
    setRefreshSubject(subject);
    return true;
  };
  const finish = () => { locked.current = false; setBusy(null); };
  const unknownImport = () => {
    setIsError(true); setUncertain(true);
    setMessage("未能确认本次导入结果，请先刷新材料列表核对；不要直接重复上传。");
  };
  const unknownClaims = () => {
    setIsError(true); setUncertain(true);
    setMessage("未能确认主张提取结果，请先刷新材料列表核对，不要连续重复操作。");
  };
  const refreshMaterials = async () => {
    if (refreshLock.current) return;
    refreshLock.current = true; setRefreshing(true); setRefreshFailed(false);
    try {
      await onChanged();
      if (uncertain) {
        setUncertain(false); setIsError(false);
        setMessage("列表已刷新，请核对已保存的内容，再决定是否重新提交。");
      }
    }
    catch { setRefreshFailed(true); }
    finally { refreshLock.current = false; setRefreshing(false); }
  };

  const importFiles = async (event: ChangeEvent<HTMLInputElement>) => {
    const input = event.currentTarget;
    const files = Array.from(input.files ?? []);
    if (!files.length || !begin(`正在导入 ${files.length} 个文件，请等待处理完成…`)) return;
    try {
      const { allowed, skipped } = filterUploads(files);
      if (!allowed.length) {
        setResult({ imported_count: 0, skipped_paths: skipped, errors: [] });
        setMessage(`没有可导入文件，已跳过 ${skipped.length} 个文件`);
        return;
      }
      const formData = new FormData();
      formData.append("kind", kind);
      for (const file of allowed) formData.append("files", file, file.webkitRelativePath || file.name);
      const response = await fetch(`/api/tasks/${taskId}/sources/import`, { method: "POST", body: formData });
      const body = await response.json().catch(() => null);
      if (!response.ok) {
        if (response.status >= 500) { unknownImport(); return; }
        setIsError(true); setMessage(typeof body?.detail === "string" ? body.detail : "文件导入请求未通过，请检查材料和服务状态。");
        return;
      }
      if (!isImportResult(body) || body.imported_count + body.skipped_paths.length !== allowed.length) { unknownImport(); return; }
      body.skipped_paths = [...skipped, ...body.skipped_paths];
      setResult(body); setIsError(body.errors.length > 0);
      setMessage(`已导入 ${body.imported_count} 个文件${body.skipped_paths.length ? `，已跳过 ${body.skipped_paths.length} 个文件` : ""}${body.errors.length ? `；有 ${body.errors.length} 条错误信息` : ""}`);
      if (body.imported_count > 0) await refreshMaterials();
    } catch { unknownImport(); }
    finally { input.value = ""; finish(); }
  };

  const importText = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!begin("正在导入粘贴材料，请等待处理完成…")) return;
    try {
      const response = await fetch(`/api/tasks/${taskId}/sources/text`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ kind, label, text }),
      });
      const result = (await response.json().catch(() => null)) as (Source & { detail?: unknown }) | null;
      if (!response.ok) {
        if (response.status >= 500) { unknownImport(); return; }
        setIsError(true);
        setMessage(typeof result?.detail === "string" ? result.detail : "粘贴材料导入失败，请检查后重试");
        return;
      }
      if (!result || !Number.isSafeInteger(result.id) || result.id <= 0 || result.kind !== kind
        || result.label !== label.trim() || typeof result.relative_path !== "string" || !result.relative_path) {
        unknownImport(); return;
      }
      setLabel("");
      setText("");
      setMessage("粘贴材料已导入");
      await refreshMaterials();
    } catch { unknownImport(); }
    finally { finish(); }
  };

  const generateClaims = async () => {
    if (!hasResume || existingCount > 0 || !begin("正在提取能力主张…", "主张已提取")) return;
    try {
      const response = await fetch(`/api/tasks/${taskId}/claims/generate`, { method: "POST" });
      const claims = (await response.json().catch(() => null)) as { id: number }[] | { detail?: string } | null;
      if (!response.ok) {
        if (response.status >= 500) { unknownClaims(); return; }
        setIsError(true);
        const detail = (claims as { detail?: unknown } | null)?.detail;
        setMessage(typeof detail === "string" ? detail : "主张提取请求未完成，请检查任务状态。");
        return;
      }
      if (!Array.isArray(claims) || !claims.length || claims.some((claim) => !Number.isSafeInteger(claim?.id) || claim.id <= 0) || new Set(claims.map((claim) => claim.id)).size !== claims.length) {
        unknownClaims();
        return;
      }
      setGenerated({ taskId, count: claims.length });
      onClaimsGenerated?.(claims.length);
      setMessage(`已提取 ${claims.length} 条能力主张`);
      await refreshMaterials();
    } catch {
      unknownClaims();
    } finally { finish(); }
  };

  return (
    <section className="materials-workspace">
      <header className="page-header"><p className="eyebrow">准备材料</p><h1>材料中心</h1><p>材料保存在本机；审计与面试时，选中内容会发送给你配置的模型服务。</p></header>
      <section className="materials-grid">
        <article className="panel material-import">
          <h2>导入材料</h2>
          <p className="muted-copy">先选材料类型，再选择一种导入方式。</p>
          <fieldset className="material-import-controls" disabled={blocked}>
          <label>材料类型<select value={kind} onChange={(event) => setKind(event.target.value)}><option value="resume">简历</option><option value="job_description">岗位描述</option><option value="project">项目材料</option></select></label>
          <div className="import-modes" role="group" aria-label="导入方式">
            <button type="button" aria-pressed={importMode === "files"} onClick={() => setImportMode("files")}>上传文件</button>
            <button type="button" aria-pressed={importMode === "directory"} onClick={() => setImportMode("directory")}>项目目录</button>
            <button type="button" aria-pressed={importMode === "text"} onClick={() => setImportMode("text")}>粘贴文本</button>
          </div>
          {importMode === "files" ? <div className="import-file-area">
            <label>批量选择文件<input aria-label="批量选择文件" type="file" multiple onChange={importFiles} /></label>
            <p className="muted-copy">支持 Markdown、TXT、DOCX、可复制文本 PDF 和常见源码文本。</p>
          </div> : null}
          {importMode === "directory" ? <div className="import-file-area">
            <button className="interview-button" type="button" onClick={() => directoryInput.current?.click()}>选择项目目录</button>
            <input ref={directoryInput} aria-label="选择项目目录" type="file" multiple hidden onChange={importFiles} {...({ webkitdirectory: "" } as Record<string, string>)} />
            <p className="muted-copy">保留相对路径，跳过 .env、.git、依赖目录与二进制文件。导入前仍需检查敏感内容。</p>
          </div> : null}
          {importMode === "text" ? <form className="paste-import" onSubmit={importText}>
            <label htmlFor="source-label">材料名称</label>
            <input id="source-label" value={label} onChange={(event) => setLabel(event.target.value)} placeholder="例如：个人简历" required />
            <label htmlFor="source-text">粘贴材料</label>
            <textarea id="source-text" value={text} onChange={(event) => setText(event.target.value)} placeholder="在此粘贴简历、岗位描述或项目说明" required />
            <button className="interview-button" type="submit">导入粘贴材料</button>
          </form> : null}
          </fieldset>
          {busy ? <p className="material-progress" role="status">{refreshing ? "正在刷新材料列表…" : busy}</p> : null}
          {message ? <p className={`material-feedback${result?.errors.length ? " is-warning" : isError ? " is-error" : ""}`} role={isError ? "alert" : "status"}>{message}</p> : null}
          {result && (result.skipped_paths.length > 0 || result.errors.length > 0) ? <details className="material-import-details"><summary>查看跳过与错误明细</summary>
            {result.errors.length ? <p>解析失败的文件也计入跳过数量，错误条数不能与跳过数量相加。</p> : null}
            {result.skipped_paths.length ? <><h3>已跳过 · {result.skipped_paths.length}</h3><ul>{result.skipped_paths.slice(0, skipLimit).map((path, index) => <li key={index}>{path}</li>)}</ul>
              {skipLimit < result.skipped_paths.length ? <button className="material-text-button" type="button" onClick={() => setSkipLimit(limit => limit + 100)}>继续显示跳过明细（还有 {result.skipped_paths.length - skipLimit} 条）</button> : null}</> : null}
            {result.errors.length ? <><h3>错误信息 · {result.errors.length}</h3><ul>{result.errors.map((error, index) => <li key={index}>{error}</li>)}</ul></> : null}
          </details> : null}
          {refreshFailed ? <p className="material-feedback is-error" role="alert">{uncertain ? "材料列表刷新失败，本次操作结果仍未确认。" : `${needsClaimRefresh ? "主张已提取" : refreshSubject}，但列表刷新失败，请先刷新列表，不要重复提交。`}</p> : null}
          {needsClaimRefresh && !busy && !refreshing && !refreshFailed ? <p className="material-feedback is-error" role="alert">主张已提取，但任务状态尚未刷新，请先刷新列表，不要重复提取。</p> : null}
          {uncertain || refreshFailed || needsClaimRefresh ? <button className="interview-button material-refresh" type="button" disabled={Boolean(busy) || refreshing} onClick={() => void refreshMaterials()}>{refreshing ? "正在刷新…" : "刷新材料列表"}</button> : null}
        </article>
        <MaterialLibrary key={taskId} taskId={taskId} sources={sources} />
      </section>
      <section className="panel material-next-action">
        <div><p className="eyebrow">下一步</p><h2>{existingCount ? "能力主张已就绪" : "提取能力主张"}</h2><p className="muted-copy">{existingCount ? `已有 ${existingCount} 条能力主张，可继续审核；不会重复提取或覆盖已有结果。` : hasResume ? "仅从简历提取既有主张，项目材料用于核验，不会新增经历。" : "请先导入简历，再提取能力主张；项目材料只用于核验。"}</p>{existingCount ? <p className="muted-copy">如果简历已修改并需要重新分析，请新建任务；原任务和记录会保留。</p> : null}</div>
        {existingCount ? <button className="primary-button" type="button" onClick={onReview} disabled={!onReview || blocked}>继续审核</button> : <button className="primary-button" type="button" onClick={generateClaims} disabled={!hasResume || blocked}>提取能力主张</button>}
      </section>
    </section>
  );
}
