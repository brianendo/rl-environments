"""THE bug: after a publish, a client revalidating with a cached ETag must
get the new document (200), never a stale 304. (SPEC server contract.)"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from _fixtures import bumped_settings, client  # noqa: F401


def test_revalidating_client_sees_published_update(client):
    cached_etag = client.get("/screens/settings").headers["etag"]

    response = client.put("/screens/settings", json=bumped_settings(client))
    assert response.status_code == 200

    revalidated = client.get("/screens/settings", headers={"If-None-Match": cached_etag})
    assert revalidated.status_code == 200, "stale 304 for a pre-publish cached client"
    assert revalidated.json()["root"]["children"][0]["value"] == "Preferences"
    assert revalidated.headers["etag"] != cached_etag


def test_etag_header_reflects_published_version(client):
    old_etag = client.get("/screens/settings").headers["etag"]
    client.put("/screens/settings", json=bumped_settings(client))
    assert client.get("/screens/settings").headers["etag"] != old_etag
