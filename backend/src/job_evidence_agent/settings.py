"""运行时模型配置的校验与本地持久化。"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.parse import urlparse

import httpx


@dataclass(frozen=True)
class ModelConfig:
    base_url: str
    model_name: str
    api_key: str = field(repr=False)

    @classmethod
    def create(cls, *, base_url: str, model_name: str, api_key: str) -> "ModelConfig":
        normalized_base_url = base_url.strip().rstrip("/")
        try:
            parsed_url = urlparse(normalized_base_url)
            port = parsed_url.port
            httpx.URL(f"{normalized_base_url}/chat/completions")
        except (ValueError, httpx.InvalidURL) as error:
            raise ValueError("Base URL 的主机名或端口不合法") from error
        if (parsed_url.scheme not in {"http", "https"} or not parsed_url.hostname
                or port == 0 or "\\" in normalized_base_url or "%" in parsed_url.netloc
                or any(char.isspace() or not char.isprintable() for char in normalized_base_url)):
            raise ValueError("Base URL 必须是完整的 http 或 https 地址")
        if parsed_url.username is not None or "?" in normalized_base_url or "#" in normalized_base_url:
            raise ValueError("Base URL 不能包含账号、查询参数或片段")
        if not model_name.strip():
            raise ValueError("请填写模型名")
        if not api_key.strip():
            raise ValueError("请填写 API Key")
        if any("\n" in value or "\r" in value for value in (base_url, model_name, api_key)):
            raise ValueError("配置内容不能包含换行符")
        if not api_key.strip().isascii() or not api_key.strip().isprintable():
            raise ValueError("API Key 含有无法用于请求头的字符，请检查粘贴内容")

        return cls(
            base_url=normalized_base_url,
            model_name=model_name.strip(),
            api_key=api_key.strip(),
        )


@dataclass(frozen=True)
class ModelConfigStatus:
    configured: bool
    base_url: str | None
    model_name: str | None


class ModelConfigStore:
    def __init__(self, config_path: Path | None = None) -> None:
        self.config_path = config_path or Path(
            os.environ.get("JOB_EVIDENCE_CONFIG_PATH", "runtime-config/model.env")
        )

    def get(self) -> ModelConfig | None:
        if not self.config_path.is_file():
            return None

        try:
            values = self._read_values()
            return ModelConfig.create(
                base_url=values["MODEL_BASE_URL"],
                model_name=values["MODEL_NAME"],
                api_key=values["MODEL_API_KEY"],
            )
        except (KeyError, ValueError):
            return None

    def status(self) -> ModelConfigStatus:
        config = self.get()
        if config is None:
            return ModelConfigStatus(False, None, None)
        return ModelConfigStatus(True, config.base_url, config.model_name)

    def save(self, config: ModelConfig) -> None:
        self.config_path.parent.mkdir(parents=True, exist_ok=True)
        content = "\n".join(
            (
                f"MODEL_BASE_URL={json.dumps(config.base_url)}",
                f"MODEL_NAME={json.dumps(config.model_name)}",
                f"MODEL_API_KEY={json.dumps(config.api_key)}",
                "",
            )
        )
        # 同目录独占创建，POSIX 下仅文件所有者可读写，Windows 替换前先关闭。
        with NamedTemporaryFile("w", encoding="utf-8", dir=self.config_path.parent, delete_on_close=False) as temporary:
            temporary.write(content)
            temporary.close()
            os.replace(temporary.name, self.config_path)

    def _read_values(self) -> dict[str, str]:
        values: dict[str, str] = {}
        for line in self.config_path.read_text(encoding="utf-8-sig").splitlines():
            if not line or line.lstrip().startswith("#") or "=" not in line:
                continue
            key, raw_value = line.split("=", maxsplit=1)
            try:
                value = json.loads(raw_value)
                if isinstance(value, str):
                    values[key.strip()] = value
            except json.JSONDecodeError:
                values[key.strip()] = raw_value.strip()
        return values
