"""Read-only checks; each instance has its own connection and query timeout."""

from dataclasses import asdict, dataclass
from typing import Optional

import psycopg


METRICS_SQL = """
SELECT
    (SELECT count(*) FROM pg_stat_activity WHERE backend_type = 'client backend'),
    current_setting('max_connections')::int,
    (SELECT count(*) FROM pg_stat_activity
     WHERE state = 'active' AND pid <> pg_backend_pid()
       AND query_start < clock_timestamp() - (%s * interval '1 second'))
"""


@dataclass
class Result:
    name: str
    status: str
    reasons: list
    connections: Optional[int] = None
    max_connections: Optional[int] = None
    long_queries: Optional[int] = None

    def to_dict(self):
        return asdict(self)


def check_instance(name, dsn, *, connect=psycopg.connect):
    try:
        with connect(
            dsn,
            connect_timeout=3,
            options="-c statement_timeout=3000 -c default_transaction_read_only=on",
            application_name="fleet-monitor",
            autocommit=True,
        ) as connection:
            with connection.cursor() as cursor:
                # Without pg_monitor, other sessions' activity may be hidden.
                cursor.execute("SELECT pg_has_role(current_user, 'pg_monitor', 'MEMBER')")
                if not cursor.fetchone()[0]:
                    return Result(name, "unknown", ["Monitoring role required; grant pg_monitor."])
                cursor.execute(METRICS_SQL, (5,))
                connections, maximum, long_queries = cursor.fetchone()
        reasons = []
        if connections / maximum >= 0.8:
            reasons.append("Connection usage at or above 80%; inspect client pools.")
        if long_queries:
            reasons.append("Active queries exceed 5 seconds; inspect activity before maintenance.")
        return Result(name, "warning" if reasons else "ok", reasons,
                      connections, maximum, long_queries)
    except psycopg.Error as error:
        # Exception messages may contain credentials, hosts, or query text.
        reason = (
            "Authentication failed; verify credentials."
            if error.sqlstate in ("28P01", "28000")
            else "Database check failed; inspect connectivity, permissions, and server logs."
        )
        return Result(name, "unknown", [reason])
