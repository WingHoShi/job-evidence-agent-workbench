// Saved/model/user text stays literal: embedded Markdown and HTML must not become document structure.
export function literal(text: string): string {
  let size = 3;
  for (const [run] of text.matchAll(/`{3,}/g)) size = Math.max(size, run.length + 1);
  const fence = "`".repeat(size);
  return `${fence}text\n${text}\n${fence}`;
}

export function downloadMarkdown(text: string, filename: string) {
  const anchor = document.createElement("a");
  const url = URL.createObjectURL(new Blob([text], { type: "text/markdown;charset=utf-8" }));
  try {
    anchor.href = url; anchor.download = filename;
    anchor.hidden = true; document.body.appendChild(anchor); anchor.click();
  } finally {
    anchor.remove();
    // 等待浏览器开始读取后再释放下载地址。
    window.setTimeout(URL.revokeObjectURL.bind(URL, url), 1000);
  }
}

export function prose(text: string): string {
  return text.split(/\r?\n/).map((line) => "> " + line.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/[\\`*_\[\]()!#]/g, "\\$&")).join("\n");
}
