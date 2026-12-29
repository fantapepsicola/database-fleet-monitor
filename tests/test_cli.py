import json

import pytest
import psycopg

from fleet_monitor import cli
from fleet_monitor.monitor import Result


def test_failed_instance_does_not_skip_other_instances(tmp_path, monkeypatch, capsys):
    path = tmp_path / "fleet.json"
    path.write_text(json.dumps({"instances": [
        {"name": name, "dsn_env": name.upper()} for name in ("a", "b", "c")
    ]}))
    for name in ("A", "B", "C"):
        monkeypatch.setenv(name, "secret-dsn")
    visited = []

    def check(name, dsn):
        visited.append(name)
        return Result(name, "unknown" if name == "b" else "ok", [])

    monkeypatch.setattr(cli, "check_instance", check)
    assert cli.main(["--config", str(path), "--json"]) == 1
    report = json.loads(capsys.readouterr().out)
    assert visited == ["a", "b", "c"]
    assert report["preflight_passed"] is False
    assert "secret-dsn" not in str(report)


def test_missing_environment_variable(tmp_path, monkeypatch):
    path = tmp_path / "fleet.json"
    path.write_text('{"instances":[{"name":"a","dsn_env":"MISSING_DSN"}]}')
    monkeypatch.delenv("MISSING_DSN", raising=False)
    with pytest.raises(SystemExit) as error:
        cli.main(["--config", str(path)])
    assert error.value.code == 2


def test_report_needs_no_monitored_database_credentials(monkeypatch, capsys):
    monkeypatch.setenv("FLEET_HISTORY_DSN", "reporting-dsn")
    monkeypatch.setattr(cli, "attention_report", lambda dsn: [])
    assert cli.main(["--report", "--json", "--config", "nonexistent.json"]) == 0
    assert json.loads(capsys.readouterr().out) == {"needs_attention": []}


def test_save_failure_still_prints_scan_results(monkeypatch, capsys):
    monkeypatch.setenv("FLEET_HISTORY_DSN", "secret")
    monkeypatch.setattr(cli, "load_config", lambda path: [("a", "dsn", "team")])
    monkeypatch.setattr(cli, "check_instance", lambda *args: Result("a", "ok", []))

    def fail(*args):
        raise psycopg.OperationalError("secret")

    monkeypatch.setattr(cli, "save_scan", fail)
    assert cli.main(["--save", "--json"]) == 2
    captured = capsys.readouterr()
    assert json.loads(captured.out)["instances"][0]["status"] == "ok"
    assert "secret" not in captured.err
