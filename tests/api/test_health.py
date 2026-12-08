from app import __version__


def test_health_reports_ok_and_version(client):
    body = client.get("/health").json()
    assert body["status"] == "ok"
    assert body["database"] == "ok"
    assert body["version"] == __version__
