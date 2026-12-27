from __future__ import annotations

import os

import httpx
from fastapi import FastAPI
from fastmcp import FastMCP
from fastmcp.server.auth.providers.google import GoogleProvider
from fastmcp.server.dependencies import get_access_token
from fastmcp.server.middleware import Middleware

from oauth_connector.oauth_store import GCSKeyValueStore

POKEAPI_BASE = "https://pokeapi.co/api/v2"

BASE_URL = os.environ["BASE_URL"].rstrip("/")
GOOGLE_CLIENT_ID = os.environ["GOOGLE_CLIENT_ID"]
GOOGLE_CLIENT_SECRET = os.environ["GOOGLE_CLIENT_SECRET"]
SESSION_SECRET = os.environ["SESSION_SECRET"]  # Generate once: openssl rand -hex 32
GCS_BUCKET = os.environ.get("GCS_BUCKET", "")
ALLOWED_EMAILS = {
    e.strip().lower()
    for e in os.environ.get("ALLOWED_EMAILS", "").split(",")
    if e.strip()
}

# Add extra Google API scopes here if your tools call Google APIs (e.g. Drive)
SCOPES = ["openid", "https://www.googleapis.com/auth/userinfo.email"]


class EmailAllowlistMiddleware(Middleware):
    """Restricts every MCP request strictly to ALLOWED_EMAILS."""

    async def on_request(self, context, call_next):
        if ALLOWED_EMAILS:
            token = get_access_token()
            email = str((token.claims or {}).get("email", "")).lower() if token else ""
            if not email or email not in ALLOWED_EMAILS:
                raise PermissionError(f"Unauthorized account: {email or 'unknown'}")
        return await call_next(context)


# Fixed jwt_signing_key + GCS client_storage keep OAuth working across Cloud Run restarts
auth = GoogleProvider(
    client_id=GOOGLE_CLIENT_ID,
    client_secret=GOOGLE_CLIENT_SECRET,
    base_url=f"{BASE_URL}/mcp",
    required_scopes=SCOPES,
    jwt_signing_key=SESSION_SECRET,
    client_storage=GCSKeyValueStore(bucket=GCS_BUCKET, prefix="pokemon-oauth") if GCS_BUCKET else None,
    extra_authorize_params={"access_type": "offline", "prompt": "consent"},
)

mcp = FastMCP(name="pokemon-connector", auth=auth)
mcp.add_middleware(EmailAllowlistMiddleware())


@mcp.tool()
async def get_pokemon(name: str) -> dict:
    """Look up a Pokémon by name or ID and return its types, abilities, and base stats."""
    slug = name.strip().lower()
    async with httpx.AsyncClient(timeout=15) as client:
        resp = await client.get(f"{POKEAPI_BASE}/pokemon/{slug}")
        if resp.status_code == 404:
            return {"error": f"Pokemon '{name}' not found."}
        resp.raise_for_status()
        data = resp.json()

    return {
        "id": data["id"],
        "name": data["name"],
        "types": [t["type"]["name"] for t in data["types"]],
        "abilities": [a["ability"]["name"] for a in data["abilities"]],
        "stats": {s["stat"]["name"]: s["base_stat"] for s in data["stats"]},
    }


@mcp.tool()
async def list_pokemon_by_type(pokemon_type: str, limit: int = 10) -> dict:
    """List Pokémon of a given type (e.g. electric, fire, water, dragon)."""
    slug = pokemon_type.strip().lower()
    async with httpx.AsyncClient(timeout=15) as client:
        resp = await client.get(f"{POKEAPI_BASE}/type/{slug}")
        if resp.status_code == 404:
            return {"error": f"Type '{pokemon_type}' not found."}
        resp.raise_for_status()
        data = resp.json()

    names = [entry["pokemon"]["name"] for entry in data["pokemon"][:limit]]
    return {"type": data["name"], "count": len(names), "pokemon": names}


# stateless_http=True is required on Cloud Run (containers scale to zero / run multiple instances)
mcp_app = mcp.http_app(path="/", stateless_http=True)
app = FastAPI(title="Pokémon Connector (Google OAuth)", lifespan=mcp_app.lifespan)
app.mount("/mcp", mcp_app)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


# Root discovery route so Gemini Agent finds the OAuth login server mounted at /mcp
@app.get("/.well-known/oauth-protected-resource")
@app.get("/.well-known/oauth-protected-resource/{rest:path}")
def oauth_protected_resource(rest: str = "") -> dict:
    return {
        "resource": f"{BASE_URL}/mcp/",
        "authorization_servers": [f"{BASE_URL}/mcp"],
        "scopes_supported": SCOPES,
        "bearer_methods_supported": ["header"],
    }
