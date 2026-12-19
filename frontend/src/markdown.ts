// Saved/model/user text stays literal: embedded Markdown and HTML must not become document structure.
export function literal(text: string): string {
  const runs = text.match(/`+/g) ?? [];
  const fence = "`".repeat(Math.max(3, ...runs.map((run) => run.length + 1)));
  return `${fence}text\n${text}\n${fence}`;
}

export function prose(text: string): string {
  return text.split(/\r?\n/).map((line) => "> " + line.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/[\\`*_\[\]()!#]/g, "\\$&")).join("\n");
}
