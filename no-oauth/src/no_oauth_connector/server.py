from __future__ import annotations

import httpx
from fastapi import FastAPI
from fastmcp import FastMCP

POKEAPI_BASE = "https://pokeapi.co/api/v2"

mcp = FastMCP(name="pokemon-connector")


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
app = FastAPI(title="Pokémon Connector (No OAuth)", lifespan=mcp_app.lifespan)
app.mount("/mcp", mcp_app)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
