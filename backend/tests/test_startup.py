from unittest.mock import Mock

import pytest

from app import startup


class FakeConnection:
    def __init__(self, events, lock_result=1):
        self.events = events
        self.lock_result = lock_result

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return None

    def scalar(self, statement, parameters):
        self.events.append(("lock", parameters))
        return self.lock_result

    def execute(self, statement, parameters):
        self.events.append(("release", parameters))


class FakeEngine:
    def __init__(self, connection):
        self.connection = connection

    def connect(self):
        return self.connection


def test_migrations_run_under_mysql_lock_and_release_after_failure(monkeypatch):
    events = []
    connection = FakeConnection(events)
    monkeypatch.setattr(startup, "engine", FakeEngine(connection))
    monkeypatch.setattr(
        startup.command,
        "upgrade",
        Mock(side_effect=RuntimeError("migration failed")),
    )

    with pytest.raises(RuntimeError, match="migration failed"):
        startup.upgrade_database()

    assert [event[0] for event in events] == ["lock", "release"]
    assert events[0][1]["lock_name"] == startup.MIGRATION_LOCK_NAME
    assert events[1][1]["lock_name"] == startup.MIGRATION_LOCK_NAME


def test_startup_fails_when_mysql_migration_lock_times_out(monkeypatch):
    events = []
    connection = FakeConnection(events, lock_result=0)
    monkeypatch.setattr(startup, "engine", FakeEngine(connection))
    upgrade = Mock()
    monkeypatch.setattr(startup.command, "upgrade", upgrade)

    with pytest.raises(RuntimeError, match="migration lock"):
        startup.upgrade_database()

    upgrade.assert_not_called()
    assert [event[0] for event in events] == ["lock"]
