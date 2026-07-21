"""Publish flow: PUT /screens/{name} updates the served screen in place.
"""
import copy
import importlib

import pytest
from fastapi.testclient import TestClient


@pytest.fixture()
def client():
    import server.app as app_module

    importlib.reload(app_module)  # fresh in-memory registry per test
    return TestClient(app_module.app)


def _bumped_settings(client, text="Preferences"):
    doc = copy.deepcopy(client.get("/screens/settings").json())
    doc["version"] += 1
    doc["root"]["children"][0]["value"] = text
    return doc


def test_publish_updates_screen(client):
    doc = _bumped_settings(client)
    response = client.put("/screens/settings", json=doc)
    assert response.status_code == 200
    assert response.json()["version"] == doc["version"]
    fetched = client.get("/screens/settings").json()
    assert fetched["root"]["children"][0]["value"] == "Preferences"


def test_publish_rejects_schema_invalid(client):
    doc = _bumped_settings(client)
    doc["root"]["children"][0]["style"] = "#FF0000"  # raw value, not a token
    response = client.put("/screens/settings", json=doc)
    assert response.status_code == 422


def test_publish_rejects_non_increasing_version(client):
    doc = copy.deepcopy(client.get("/screens/settings").json())  # same version
    response = client.put("/screens/settings", json=doc)
    assert response.status_code == 409


def test_publish_rejects_name_mismatch(client):
    doc = _bumped_settings(client)
    doc["screen"] = "other_screen"
    response = client.put("/screens/settings", json=doc)
    assert response.status_code == 422
