import asyncio

from fastapi.testclient import TestClient

from no_oauth_connector.server import app, get_pokemon, list_pokemon_by_type


def test_health():
    with TestClient(app) as client:
        resp = client.get("/health")
        assert resp.status_code == 200
        assert resp.json() == {"status": "ok"}


def test_pokeapi_tools():
    pikachu = asyncio.run(get_pokemon("pikachu"))
    assert pikachu["name"] == "pikachu"
    assert "electric" in pikachu["types"]
    assert "speed" in pikachu["stats"]

    electric = asyncio.run(list_pokemon_by_type("electric", limit=3))
    assert electric["type"] == "electric"
    assert len(electric["pokemon"]) == 3
