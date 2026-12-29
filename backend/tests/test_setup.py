from pathlib import Path
import os
from unittest.mock import patch

import httpx
import pytest

from fastapi.testclient import TestClient

from job_evidence_agent.app import create_app
from job_evidence_agent.model_client import ModelConnectionError
from job_evidence_agent.settings import ModelConfig, ModelConfigStore


@pytest.mark.parametrize("response", [httpx.Response(302), httpx.Response(200, text="<html>登录</html>"), httpx.Response(200, json={"choices": []})])
def test_invalid_success_does_not_replace_working_model(tmp_path, response):
    path = tmp_path / "model.env"
    store = ModelConfigStore(path)
    store.save(ModelConfig.create(base_url="https://example.com", model_name="old", api_key="old"))
    client = TestClient(create_app(config_path=path, database_path=tmp_path / "db.sqlite3"))
    with patch("job_evidence_agent.model_client.httpx.post", return_value=response) as post:
        result = client.post("/api/setup", json={"base_url": "https://example.com", "model_name": "new", "api_key": "new"})
    assert result.status_code == 400
    post.assert_called_once()
    assert store.get().model_name == "old"


def test_invalid_config_is_rejected_before_network_and_bad_saved_types_are_ignored(tmp_path):
    path = tmp_path / "model.env"
    path.write_text('MODEL_BASE_URL=https://example.com\nMODEL_NAME=null\nMODEL_API_KEY=123\n')
    assert ModelConfigStore(path).get() is None
    for url, key in [("https://:443", "x"), ("https://a:bad", "x"), ("https://[", "x"), ("https://example.com", "中文")]:
        with pytest.raises(ValueError):
            ModelConfig.create(base_url=url, model_name="test", api_key=key)


@pytest.mark.parametrize("url", [
    "https://example.org/v1?", "https://example.org/#", "http://example.org:a",
    "https://example.org\\path", "https://exa%20mple.org", "http://example.org/\x00",
    "https://user:pass@example.org/v1", "http://[::1]:70000",
])
def test_ambiguous_model_address_is_rejected_before_connection(url, tmp_path):
    client = TestClient(create_app(config_path=tmp_path / "model.env"))
    with patch("job_evidence_agent.model_client.httpx.post") as post:
        result = client.post("/api/setup/test", json={"base_url": url, "model_name": "test", "api_key": "private-key"})
    assert result.status_code == 422 and "private-key" not in result.text
    post.assert_not_called()


def test_config_loading_handles_bom_corrupt_bytes_and_private_key(tmp_path):
    path = tmp_path / "model.env"
    store = ModelConfigStore(path)
    config = ModelConfig.create(base_url="http://[::1]:8080/v1/", model_name="test", api_key="private-key")
    assert "private-key" not in repr(config)
    store.save(config)
    if os.name == "posix":
        assert path.stat().st_mode & 0o077 == 0
    path.write_bytes(b"\xef\xbb\xbf" + path.read_bytes())
    assert store.get() == config
    path.write_bytes(b"\xff")
    assert store.get() is None


def test_validation_error_never_echoes_incomplete_setup_input(tmp_path):
    client = TestClient(create_app(config_path=tmp_path / "model.env"))
    result = client.post("/api/setup", json={"api_key": "private-key"})
    assert result.status_code == 422 and "private-key" not in result.text
    assert result.json()["detail"][0]["loc"] == ["body", "base_url"]


class FailingModelClient:
    def test_connection(self, config: object) -> None:
        raise ModelConnectionError("无法连接到模型服务")


class SuccessfulModelClient:
    def __init__(self) -> None:
        self.received_config: object | None = None

    def test_connection(self, config: object) -> None:
        self.received_config = config


def test_setup_status_reports_unconfigured_without_sensitive_fields(tmp_path: Path) -> None:
    client = TestClient(create_app(config_path=tmp_path / "model.env"))

    response = client.get("/api/setup/status")

    assert response.status_code == 200
    assert response.json() == {
        "configured": False,
        "base_url": None,
        "model_name": None,
    }
    assert "key" not in response.text.lower()


def test_failed_connection_does_not_create_local_config(tmp_path: Path) -> None:
    config_path = tmp_path / "runtime-config" / "model.env"
    client = TestClient(
        create_app(config_path=config_path, model_client=FailingModelClient())
    )

    response = client.post(
        "/api/setup",
        json={
            "base_url": "https://api.example.com/v1",
            "model_name": "test-model",
            "api_key": "sk-secret-value",
        },
    )

    assert response.status_code == 400
    assert response.json() == {"detail": "无法连接到模型服务"}
    assert not config_path.exists()
    assert "sk-secret-value" not in response.text


def test_successful_setup_saves_config_and_only_returns_safe_status(tmp_path: Path) -> None:
    config_path = tmp_path / "runtime-config" / "model.env"
    model_client = SuccessfulModelClient()
    client = TestClient(create_app(config_path=config_path, model_client=model_client))

    response = client.post(
        "/api/setup",
        json={
            "base_url": "https://api.example.com/v1",
            "model_name": "test-model",
            "api_key": "sk-secret-value",
        },
    )

    assert response.status_code == 200
    assert response.json() == {
        "configured": True,
        "base_url": "https://api.example.com/v1",
        "model_name": "test-model",
    }
    assert model_client.received_config is not None
    assert config_path.is_file()
    assert "sk-secret-value" in config_path.read_text(encoding="utf-8")
    assert "sk-secret-value" not in response.text


def test_rejected_replacement_preserves_existing_config_bytes(tmp_path: Path) -> None:
    config_path = tmp_path / "model.env"
    store = ModelConfigStore(config_path)
    store.save(ModelConfig.create(base_url="https://example.com/v1", model_name="old-model", api_key="fictional-old-key"))
    before = config_path.read_bytes()
    client = TestClient(create_app(config_path=config_path, model_client=FailingModelClient()))
    response = client.post("/api/setup", json={"base_url": "https://new.example.com/v1", "model_name": "new-model", "api_key": "fictional-new-key"})
    assert response.status_code == 400
    assert config_path.read_bytes() == before
    status = client.get("/api/setup/status")
    assert status.json() == {"configured": True, "base_url": "https://example.com/v1", "model_name": "old-model"}
    assert "fictional-old-key" not in status.text


def test_testing_replacement_does_not_save_existing_config(tmp_path: Path) -> None:
    config_path = tmp_path / "model.env"
    store = ModelConfigStore(config_path)
    store.save(ModelConfig.create(base_url="https://example.com/v1", model_name="old-model", api_key="fictional-old-key"))
    before = config_path.read_bytes()
    model_client = SuccessfulModelClient()
    client = TestClient(create_app(config_path=config_path, model_client=model_client))
    response = client.post("/api/setup/test", json={"base_url": "https://new.example.com/v1", "model_name": "new-model", "api_key": "fictional-new-key"})
    assert response.status_code == 200
    assert response.json()["model_name"] == "new-model"
    assert model_client.received_config.model_name == "new-model"
    assert config_path.read_bytes() == before
    assert client.get("/api/setup/status").json()["model_name"] == "old-model"

