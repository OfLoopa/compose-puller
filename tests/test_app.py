from src.main import app


def test_root_imports_without_runtime_gitlab_config():
    paths = {route.path for route in app.routes}

    assert "/" in paths
    assert "/api/status" in paths
    assert "/api/update" in paths
