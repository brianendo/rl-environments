"""The fix must not break caching: up-to-date validators still get 304,
and screens still carry weak ETags."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from _fixtures import bumped_settings, client  # noqa: F401


def test_up_to_date_client_still_gets_304(client):
    etag = client.get("/screens/settings").headers["etag"]
    assert client.get("/screens/settings", headers={"If-None-Match": etag}).status_code == 304


def test_304_works_after_a_publish_cycle(client):
    client.put("/screens/settings", json=bumped_settings(client))
    fresh_etag = client.get("/screens/settings").headers["etag"]
    assert client.get("/screens/settings", headers={"If-None-Match": fresh_etag}).status_code == 304


def test_etags_stay_weak_validators(client):
    for name in ("settings", "home"):
        assert client.get(f"/screens/{name}").headers["etag"].startswith('W/"')
