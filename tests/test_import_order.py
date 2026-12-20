import os
import subprocess
import sys
from pathlib import Path


def test_app_imports_when_main_is_first_module() -> None:
    """Regresión: `uvicorn app.main:app` debe funcionar sin importar db.base antes."""
    project_root = Path(__file__).resolve().parents[1]
    env = os.environ.copy()
    env.update(
        {
            "APP_ENV": "test",
            "SECRET_KEY": "test-secret-key-change-me-1234567890",
            "DATABASE_URL": "sqlite+pysqlite:///:memory:",
            "FIRST_SUPERUSER_EMAIL": "",
            "FIRST_SUPERUSER_PASSWORD": "",
        }
    )
    result = subprocess.run(
        [sys.executable, "-c", "from app.main import app; print(app.title)"],
        cwd=project_root,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    assert "Starter Kit API" in result.stdout
