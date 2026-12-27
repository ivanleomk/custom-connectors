import os

os.environ["BASE_URL"] = "https://example.run.app"
os.environ["GOOGLE_CLIENT_ID"] = "test-client-id"
os.environ["GOOGLE_CLIENT_SECRET"] = "test-client-secret"
os.environ["SESSION_SECRET"] = "test-session-secret-0123456789abcdef"
os.environ["ALLOWED_EMAILS"] = "you@gmail.com"
os.environ["GCS_BUCKET"] = "test-bucket"

from fastapi.testclient import TestClient

from oauth_connector.server import app


def test_health_discovery_and_mcp_requires_auth():
    with TestClient(app) as client:
        health = client.get("/health")
        assert health.status_code == 200
        assert health.json() == {"status": "ok"}

        discovery = client.get("/.well-known/oauth-protected-resource")
        assert discovery.status_code == 200
        body = discovery.json()
        assert body["resource"] == "https://example.run.app/mcp/"
        assert body["authorization_servers"] == ["https://example.run.app/mcp"]

        # Unauthenticated MCP call must be rejected with 401
        unauth = client.post("/mcp/", json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
        assert unauth.status_code == 401
