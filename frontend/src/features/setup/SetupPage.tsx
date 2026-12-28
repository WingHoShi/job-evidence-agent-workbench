import { FormEvent, useState } from "react";

export type ModelConfigStatus = {
  configured: boolean;
  base_url: string | null;
  model_name: string | null;
};

type SetupPageProps = {
  onConfigured: (status: ModelConfigStatus) => void;
};

type SetupForm = {
  base_url: string;
  model_name: string;
  api_key: string;
};

const initialForm: SetupForm = {
  base_url: "",
  model_name: "",
  api_key: "",
};

export function readStatus(body: unknown): ModelConfigStatus {
  const value = body as ModelConfigStatus | null;
  if (value?.configured === false && value.base_url === null && value.model_name === null) return value;
  if (value?.configured === true && typeof value.base_url === "string" && value.base_url.trim()
    && typeof value.model_name === "string" && value.model_name.trim()) return value;
  throw new Error("未能确认模型配置，请刷新后核对当前状态。");
}

export function SetupPage({ onConfigured }: SetupPageProps) {
  const [form, setForm] = useState<SetupForm>(initialForm);
  const [message, setMessage] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);

  const updateField = (field: keyof SetupForm, value: string) => {
    setForm((current) => ({ ...current, [field]: value }));
  };

  const request = async (save: boolean) => {
    if (isSubmitting) return;
    setIsSubmitting(true);
    setMessage(null);
    const controller = new AbortController();
    const timer = window.setTimeout(() => controller.abort(), 60000);
    try {
      const response = await fetch(save ? "/api/setup" : "/api/setup/test", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(form),
        signal: controller.signal,
      });
      const body = await response.json();
      if (!response.ok && response.status < 500) {
        setMessage(typeof body?.detail === "string" && !body.detail.includes(form.api_key.trim())
          ? body.detail : "配置请求未通过，请检查地址、模型和密钥。");
        return;
      }
      const status = readStatus(body);
      if (!response.ok || !status.configured) throw new Error();
      if (save) onConfigured(status);
      else setMessage("连接测试通过。保存后即可进入工作台。");
    } catch {
      setMessage(save ? "未确认保存结果，请刷新页面核对当前配置，避免重复请求。" : "连接测试未完成，请检查工作台服务和网络后重试。");
    } finally {
      window.clearTimeout(timer);
      setIsSubmitting(false);
    }
  };

  return (
    <main>
      <h1>初始化模型配置</h1>
      <p>请填写 OpenAI 兼容模型的信息。系统会先测试连接，保存时会再次验证。</p>
      <form onSubmit={(event: FormEvent<HTMLFormElement>) => { event.preventDefault(); void request(true); }}>
        <p>
          <label htmlFor="base-url">Base URL</label>
          <input
            id="base-url"
            name="base_url"
            disabled={isSubmitting}
            type="url"
            value={form.base_url}
            onChange={(event) => updateField("base_url", event.target.value)}
            placeholder="https://api.example.com/v1"
            required
          />
        </p>
        <p>
          <label htmlFor="model-name">模型名</label>
          <input
            id="model-name"
            name="model_name"
            disabled={isSubmitting}
            value={form.model_name}
            onChange={(event) => updateField("model_name", event.target.value)}
            placeholder="例如：gpt-4.1-mini"
            required
          />
        </p>
        <p>
          <label htmlFor="api-key">API Key</label>
          <input
            id="api-key"
            name="api_key"
            disabled={isSubmitting}
            type="password"
            value={form.api_key}
            onChange={(event) => updateField("api_key", event.target.value)}
            autoComplete="off"
            required
          />
        </p>
        <button type="button" onClick={() => void request(false)} disabled={isSubmitting}>
          测试连接
        </button>{" "}
        <button type="submit" disabled={isSubmitting}>
          保存并进入工作台
        </button>
      </form>
      {message ? <p role="status">{message}</p> : null}
    </main>
  );
}
