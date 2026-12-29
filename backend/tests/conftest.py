"""在收集测试、导入 ASGI 应用之前隔离默认数据库和模型配置。"""

from pathlib import Path
from tempfile import TemporaryDirectory

import pytest


def pytest_configure(config):
    directory = TemporaryDirectory(prefix="workbench-tests-")
    config.add_cleanup(directory.cleanup)
    env = pytest.MonkeyPatch()
    config.add_cleanup(env.undo)
    env.setenv("JOB_EVIDENCE_DATABASE_PATH", str(Path(directory.name) / "workbench.sqlite3"))
    env.setenv("JOB_EVIDENCE_CONFIG_PATH", str(Path(directory.name) / "missing.env"))
