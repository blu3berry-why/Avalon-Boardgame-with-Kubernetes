import importlib.util
from pathlib import Path

import pytest

CONF_PATH = Path(__file__).resolve().parent.parent / "gunicorn.conf.py"


def load_conf():
    spec = importlib.util.spec_from_file_location("gunicorn_conf", CONF_PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_master_refuses_to_start_without_jwt_secret(monkeypatch):
    monkeypatch.delenv("JWT_SECRET", raising=False)
    with pytest.raises(SystemExit):
        load_conf().on_starting(server=None)


def test_master_starts_with_jwt_secret(monkeypatch):
    monkeypatch.setenv("JWT_SECRET", "test-signing-key")
    load_conf().on_starting(server=None)


def test_binds_the_service_port_with_two_sync_workers():
    conf = load_conf()
    assert conf.bind == "0.0.0.0:5000"
    assert (conf.workers, conf.worker_class) == (2, "sync")
