"""Exercise collection and retry behavior without a live GBFS source or database."""

import json
from threading import Event, Thread

from src.speed import collector


def test_acquisition_archives_feeds_without_connecting_to_database(tmp_path, monkeypatch):
    monkeypatch.setattr(collector, "ROOT", tmp_path)
    def unexpected_connection(*_args, **_kwargs):
        raise AssertionError("acquisition must not wait for PostgreSQL")

    monkeypatch.setattr(collector.psycopg, "connect", unexpected_connection)
    archived = []

    def fake_archive(endpoint, _url):
        folder = tmp_path / endpoint
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / f"snapshot-{len(archived)}.json"
        if endpoint == "discovery":
            payload = {
                "data": {
                    "en": {
                        "feeds": [
                            {"name": feed, "url": f"https://example.test/{feed}"}
                            for feed in collector.MODELS
                        ]
                    }
                }
            }
        else:
            payload = {"ttl": 60}
        raw = json.dumps(payload).encode()
        path.write_bytes(raw)
        archived.append(path)
        return path, raw

    class StopAfterOnePollingCycle:
        stopped = False

        def is_set(self):
            return self.stopped

        def wait(self, _timeout=None):
            self.stopped = True
            return True

    monkeypatch.setattr(collector, "archive", fake_archive)
    collector.acquire(StopAfterOnePollingCycle(), Event())

    assert {path.parent.name for path in archived} == {"discovery", *collector.MODELS}
    assert all(path.is_file() for path in archived)


def test_publisher_reconnects_and_replays_pending_archives(monkeypatch):
    stop, wake, replayed = Event(), Event(), Event()
    attempts = []
    replays = []
    monkeypatch.setenv("DATABASE_URL", "postgresql://test:test@localhost/test")

    class FakeConnection:
        def close(self):
            pass

    connection = FakeConnection()

    def connect(*_args, **_kwargs):
        attempts.append(None)
        if len(attempts) == 1:
            raise collector.psycopg.OperationalError("database is unavailable")
        return connection

    def replay(db):
        assert db is connection
        replays.append(db)
        replayed.set()
        stop.set()
        wake.set()

    monkeypatch.setattr(collector.psycopg, "connect", connect)
    monkeypatch.setattr(collector, "replay", replay)
    wake.set()
    worker = Thread(target=collector.publish_pending, args=(stop, wake), daemon=True)
    worker.start()
    try:
        assert replayed.wait(5), "publisher did not reconnect and replay the pending archive"
    finally:
        stop.set()
        wake.set()
        worker.join(timeout=1)

    assert not worker.is_alive()
    assert len(attempts) >= 2
    assert replays == [connection]