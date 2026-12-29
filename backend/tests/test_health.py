from fastapi.testclient import TestClient

from job_evidence_agent.app import create_app


def test_health_endpoint_returns_ok_status() -> None:
    client = TestClient(create_app())

    response = client.get("/api/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
    assert response.headers["cache-control"] == "no-store"


def test_api_accepts_local_and_non_browser_clients_but_blocks_foreign_browser_requests(tmp_path):
    origin = "http://127.0.0.1:8011"
    client = TestClient(create_app(database_path=tmp_path / "test.db"), base_url=origin)
    for headers in ({"Origin": "null"}, {"Origin": "http://127.0.0.1:8001"}, {"Sec-Fetch-Site": "cross-site"}):
        assert client.post("/api/tasks", json={"name": "外部"}, headers=headers).status_code == 403
        assert client.get("/api/tasks/1/report", headers=headers).status_code == 403
    assert client.get("/api/tasks").json() == []
    assert client.post("/api/tasks", json={"name": "本机"}, headers={"Origin": origin}).status_code == 201


def test_default_app_respects_isolated_database_and_config(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("JOB_EVIDENCE_DATABASE_PATH", str(tmp_path / "test.sqlite3"))
    client = TestClient(create_app())
    assert client.get("/api/setup/status").json()["configured"] is False
    assert (tmp_path / "test.sqlite3").is_file()
    assert not (tmp_path / "data").exists()


def test_app_serves_frontend_build_when_available(tmp_path) -> None:
    (tmp_path / "index.html").write_text("<h1>前端已加载</h1>", encoding="utf-8")
    client = TestClient(create_app(frontend_dist_dir=tmp_path))

    response = client.get("/")

    assert response.status_code == 200
    assert "前端已加载" in response.text


def test_app_reads_frontend_build_directory_from_environment(
    tmp_path, monkeypatch
) -> None:
    (tmp_path / "index.html").write_text("<h1>环境变量前端</h1>", encoding="utf-8")
    monkeypatch.setenv("JOB_EVIDENCE_FRONTEND_DIST_DIR", str(tmp_path))
    client = TestClient(create_app())

    response = client.get("/")

    assert response.status_code == 200
    assert "环境变量前端" in response.text
