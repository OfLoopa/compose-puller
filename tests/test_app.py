import asyncio

from src.main import app, root


def test_root_imports_without_runtime_gitlab_config():
    paths = {route.path for route in app.routes}

    assert "/" in paths
    assert "/api/status" in paths
    assert "/api/update" in paths


def test_root_redirects_to_ui():
    response = asyncio.run(root())

    assert response.status_code == 307
    assert response.headers["location"] == "/ui"
