"""Opt in with FLEET_INTEGRATION=1; operates only on the local demo fleet."""

import json
import os
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from uuid import uuid4

import psycopg
import pytest

from fleet_monitor.history import attention_report, open_history, save_scan
from fleet_monitor.monitor import Result, check_instance


pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(os.environ.get("FLEET_INTEGRATION") != "1",
                       reason="Set FLEET_INTEGRATION=1 for disposable local fleet tests"),
]


def run_cli(*args):
    result = subprocess.run(
        [sys.executable, "-m", "fleet_monitor.cli", *args, "--json"],
        capture_output=True, text=True, timeout=30,
    )
    assert result.returncode in (0, 1), result.stderr
    return result.returncode, json.loads(result.stdout)


def compose(*args):
    subprocess.run(["docker", "compose", *args], check=True, timeout=90,
                   capture_output=True, text=True)


def test_stopped_database_history_and_recovery():
    assert run_cli("--save")[0] == 0
    try:
        compose("stop", "db-b")
        code, report = run_cli("--save")
        assert code == 1
        statuses = {row["name"]: row["status"] for row in report["instances"]}
        assert statuses == {"db-a": "ok", "db-b": "unknown", "db-c": "ok"}
        code, report = run_cli("--report")
        assert code == 1
        assert [(row["name"], row["owner"]) for row in report["needs_attention"]] == [
            ("db-b", "payments")
        ]
    finally:
        compose("up", "-d", "--wait", "db-b")
    assert run_cli("--save")[0] == 0
    assert run_cli("--report") == (0, {"needs_attention": []})


def test_real_long_query_and_recovery():
    dsn = os.environ["FLEET_DB_C"]

    def slow_query():
        with psycopg.connect(dsn, application_name="fleet-test-slow", autocommit=True) as conn:
            conn.execute("SELECT pg_sleep(9)")

    with ThreadPoolExecutor(max_workers=1) as executor:
        future = executor.submit(slow_query)
        deadline = time.monotonic() + 8
        detected = False
        while time.monotonic() < deadline:
            result = check_instance("db-c", dsn)
            if result.status == "warning" and result.long_queries >= 1:
                detected = True
                break
            time.sleep(0.2)
        future.result(timeout=12)
    assert detected, "Monitor did not detect the active query after 5 seconds"
    assert check_instance("db-c", dsn).status == "ok"


def test_sql_latest_check_staleness_and_missing_observation():
    dsn = os.environ["FLEET_HISTORY_DSN"]
    name = "test-" + uuid4().hex
    targets = [(name, "never-stored", "test-owner")]
    now = datetime.now(timezone.utc)
    try:
        with open_history(dsn) as conn:
            conn.execute("INSERT INTO reporting.instances VALUES (%s, %s)", (name, "test-owner"))
        rows = [row for row in attention_report(dsn) if row["name"] == name]
        assert rows[0]["status"] == "unknown"
        assert rows[0]["checked_at"] is None
        save_scan(dsn, targets, [Result(name, "warning", ["old failure"])], now - timedelta(minutes=10))
        save_scan(dsn, targets, [Result(name, "ok", [])], now - timedelta(minutes=6))
        rows = [row for row in attention_report(dsn) if row["name"] == name]
        assert rows[0]["status"] == "unknown"
        assert "stale" in rows[0]["reasons"][0]
        save_scan(dsn, targets, [Result(name, "ok", [])], now)
        assert not any(row["name"] == name for row in attention_report(dsn))
    finally:
        with open_history(dsn) as conn:
            conn.execute("DELETE FROM reporting.checks WHERE instance_name = %s", (name,))
            conn.execute("DELETE FROM reporting.instances WHERE name = %s", (name,))
