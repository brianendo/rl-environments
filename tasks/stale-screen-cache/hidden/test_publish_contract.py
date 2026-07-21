"""The fix must not weaken publishing: validation, name match, and version
monotonicity all stay enforced; publishes stay immediately visible."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from _fixtures import bumped_settings, client  # noqa: F401


def test_schema_invalid_publish_rejected(client):
    doc = bumped_settings(client)
    doc["root"]["children"][0]["style"] = "#FF0000"
    assert client.put("/screens/settings", json=doc).status_code == 422


def test_non_increasing_version_rejected(client):
    doc = bumped_settings(client)
    doc["version"] -= 1  # back to the current version
    assert client.put("/screens/settings", json=doc).status_code == 409


def test_name_mismatch_rejected(client):
    doc = bumped_settings(client)
    doc["screen"] = "other_screen"
    assert client.put("/screens/settings", json=doc).status_code == 422


def test_publish_immediately_visible_to_fresh_fetch(client):
    client.put("/screens/settings", json=bumped_settings(client, text="Fresh"))
    assert client.get("/screens/settings").json()["root"]["children"][0]["value"] == "Fresh"
