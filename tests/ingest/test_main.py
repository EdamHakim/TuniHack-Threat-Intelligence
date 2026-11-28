"""`python -m tunihack_ti.ingest [--update]` picks the full rebuild or the add-only update."""

import pytest

from tunihack_ti.ingest import __main__ as cli
from tunihack_ti.ingest.update import UpdateFailedError


@pytest.fixture
def calls(monkeypatch) -> list[str]:
    seen: list[str] = []
    monkeypatch.setattr(cli, "run", lambda job: seen.append("run"))  # record, no network
    monkeypatch.setattr(cli, "update", lambda job: seen.append("update"))
    return seen


def test_update_flag_calls_update(calls):
    cli.main(["--update"])
    assert calls == ["update"]


def test_no_flag_calls_full_rebuild(calls):
    cli.main([])
    assert calls == ["run"]


def test_failed_update_exits_non_zero(monkeypatch):
    def fail(job):
        raise UpdateFailedError("every source failed")

    monkeypatch.setattr(cli, "update", fail)
    with pytest.raises(SystemExit) as exc:
        cli.main(["--update"])
    assert exc.value.code == 1
