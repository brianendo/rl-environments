"""Shared fixture: a fresh server registry per test."""
import copy
import importlib

import pytest
from fastapi.testclient import TestClient


@pytest.fixture()
def client():
    import server.app as app_module

    importlib.reload(app_module)
    return TestClient(app_module.app)


def bumped_settings(client, text="Preferences"):
    doc = copy.deepcopy(client.get("/screens/settings").json())
    doc["version"] += 1
    doc["root"]["children"][0]["value"] = text
    return doc
