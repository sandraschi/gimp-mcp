import pytest


def test_api_health_basic(api_client):
    """Verify the /api/health endpoint returns 200 OK and basic fields."""
    response = api_client.get("/api/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"
    assert "version" in data
    assert "server_name" in data


def test_api_status_consistency(api_client):
    """Verify that /api/status is /api/health plus the state of GIMP and its bridge."""
    res1 = api_client.get("/api/health")
    res2 = api_client.get("/api/status")
    assert res1.status_code == res2.status_code
    status = res2.json()
    assert status.items() >= res1.json().items()
    assert status["live_mode"]["mode"] == ("live" if status["bridge"]["connected"] else "headless")
    assert status["bridge"]["connected"] or status["bridge"]["next_step"]


@pytest.mark.skip(reason="live_mode health fields are served by GimpMCPServer, not http_app")
def test_api_health_live_mode(mock_bridge, mcp_server):
    pass


@pytest.mark.skip(reason="live_mode health fields are served by GimpMCPServer, not http_app")
def test_api_health_offline_mode(mcp_server):
    pass
