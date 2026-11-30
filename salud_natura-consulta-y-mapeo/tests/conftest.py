import os
import tempfile

os.environ["DATABASE_URL"] = f"sqlite:///{tempfile.mkdtemp()}/test_salud_natura.db"
os.environ["AUTH_DATABASE_URL"] = f"sqlite+aiosqlite:///{tempfile.mkdtemp()}/test_sn_usuarios.db"

import pytest
from starlette.testclient import TestClient

from app.main import app


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c