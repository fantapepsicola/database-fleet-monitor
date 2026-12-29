"""Store complete scans transactionally; never persist connection strings."""

from importlib.resources import files

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb


def open_history(dsn):
    return psycopg.connect(
        dsn, connect_timeout=3, options="-c statement_timeout=3000",
        application_name="fleet-reporting",
    )


def save_scan(dsn, targets, results, checked_at):
    with open_history(dsn) as connection:
        with connection.cursor() as cursor:
            for name, _, owner in targets:
                cursor.execute(
                    "INSERT INTO reporting.instances (name, owner) VALUES (%s, %s) "
                    "ON CONFLICT (name) DO UPDATE SET owner = EXCLUDED.owner",
                    (name, owner),
                )
            for result in results:
                cursor.execute(
                    "INSERT INTO reporting.checks "
                    "(instance_name, checked_at, status, reasons, connections, "
                    "max_connections, long_queries) VALUES (%s, %s, %s, %s, %s, %s, %s)",
                    (result.name, checked_at, result.status, Jsonb(result.reasons),
                     result.connections, result.max_connections, result.long_queries),
                )


def attention_report(dsn):
    query = files("fleet_monitor").joinpath("attention.sql").read_text()
    with open_history(dsn) as connection:
        with connection.cursor(row_factory=dict_row) as cursor:
            cursor.execute(query)
            rows = cursor.fetchall()
    for row in rows:
        if row["checked_at"] is not None:
            row["checked_at"] = row["checked_at"].isoformat()
    return rows
