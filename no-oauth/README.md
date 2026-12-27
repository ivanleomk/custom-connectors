# Custom Connector (Without OAuth)

Minimal FastMCP + FastAPI connector deployed to Google Cloud Run with no user authentication.

> **Warning:** `--allow-unauthenticated` makes `/mcp/` reachable by anyone with the URL. Use [`../with-oauth`](../with-oauth) for any personal or private data.

## Run Locally

```bash
uv sync
uv run uvicorn no_oauth_connector.server:app --reload --port 8080
```

Check health:

```bash
curl http://127.0.0.1:8080/health
```

## Deploy to Cloud Run

```bash
GCP_PROJECT_ID=your-gcp-project ./deploy.sh
```

## Connect to Gemini Agent

1. Open **Gemini Agent → Connectors / Integrations → Add Custom Connector**.
2. Set the URL to `https://<YOUR_CLOUD_RUN_URL>/mcp/`.
3. Leave Authentication set to **None** and save.
