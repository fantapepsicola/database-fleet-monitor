from unittest.mock import MagicMock

import psycopg
import pytest

from fleet_monitor.monitor import check_instance


def connector(metrics, permitted=True):
    connect = MagicMock()
    cursor = connect.return_value.__enter__.return_value.cursor.return_value.__enter__.return_value
    cursor.fetchone.side_effect = [(permitted,), metrics]
    return connect


@pytest.mark.parametrize("metrics,status", [
    ((2, 100, 0), "ok"),
    ((80, 100, 0), "warning"),
    ((2, 100, 1), "warning"),
])
def test_health_thresholds(metrics, status):
    result = check_instance("a", "unused", connect=connector(metrics))
    assert result.status == status


def test_failure_redacts_connection_details():
    connect = MagicMock(side_effect=psycopg.OperationalError("password=secret host=private"))
    result = check_instance("a", "unused", connect=connect)
    assert result.status == "unknown"
    assert "secret" not in str(result.to_dict())
    assert "private" not in str(result.to_dict())


def test_insufficient_visibility_is_not_healthy():
    result = check_instance("a", "unused", connect=connector((1, 100, 0), False))
    assert result.status == "unknown"
