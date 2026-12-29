"""CLI exit codes: 0 healthy, 1 unhealthy/unknown, 2 invalid configuration."""

import argparse
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

import psycopg

from fleet_monitor.monitor import check_instance
from fleet_monitor.history import attention_report, save_scan


def load_config(path):
    config = json.loads(Path(path).read_text())
    instances = config["instances"]
    if not isinstance(instances, list) or not instances:
        raise ValueError("instances must be a non-empty list")
    targets = []
    names = set()
    for item in instances:
        name, variable = item["name"], item["dsn_env"]
        if not isinstance(name, str) or not name.strip() or name in names:
            raise ValueError("instance names must be non-empty and unique")
        if not isinstance(variable, str) or not os.environ.get(variable):
            raise ValueError("each instance needs a populated DSN environment variable")
        owner = item.get("owner", "unassigned")
        if not isinstance(owner, str) or not owner.strip():
            raise ValueError("owner must be a non-empty string")
        names.add(name)
        targets.append((name, os.environ[variable], owner))
    return targets


def main(argv=None):
    parser = argparse.ArgumentParser(description="Check PostgreSQL fleet maintenance preconditions")
    parser.add_argument("--config", default="fleet.example.json")
    parser.add_argument("--json", action="store_true", help="Print a machine-readable report")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--save", action="store_true", help="Save scan to FLEET_HISTORY_DSN")
    mode.add_argument("--report", action="store_true", help="Show latest instances needing attention")
    args = parser.parse_args(argv)
    history_dsn = os.environ.get("FLEET_HISTORY_DSN")
    if (args.save or args.report) and not history_dsn:
        parser.exit(2, "Set FLEET_HISTORY_DSN to use reporting.\n")
    if args.report:
        try:
            rows = attention_report(history_dsn)
        except psycopg.Error:
            parser.exit(2, "Report unavailable: check reporting database connectivity and schema.\n")
        if args.json:
            print(json.dumps({"needs_attention": rows}, indent=2))
        else:
            for row in rows:
                print(f"{row['name']} | owner={row['owner']} | {row['status'].upper()}")
                for reason in row["reasons"]:
                    print(f"  {reason}")
            print(f"{len(rows)} instance(s) need attention.")
            print("Report covers stored inventory; checks older than 5 minutes are unknown.")
        return 1 if rows else 0
    try:
        targets = load_config(args.config)
    except (OSError, ValueError, KeyError, TypeError):
        parser.exit(2, "Invalid configuration: check the JSON file and DSN environment variables.\n")
    checked_at = datetime.now(timezone.utc)
    results = [check_instance(name, dsn) for name, dsn, _ in targets]
    save_failed = False
    if args.save:
        try:
            save_scan(history_dsn, targets, results, checked_at)
        except psycopg.Error:
            print("History save failed; check reporting connectivity and schema. Scan results follow.", file=sys.stderr)
            save_failed = True
    ready = all(result.status == "ok" for result in results)
    if args.json:
        print(json.dumps({
            "checked_at": checked_at.isoformat(),
            "preflight_passed": ready,
            "instances": [result.to_dict() for result in results],
        }, indent=2))
    else:
        for result in results:
            metrics = "" if result.connections is None else (
                f" connections={result.connections}/{result.max_connections}"
                f" long_queries={result.long_queries}"
            )
            print(f"{result.name}: {result.status.upper()}{metrics}")
            for reason in result.reasons:
                print(f"  {reason}")
        print("Preflight: " + ("PASS" if ready else "HOLD"))
        print("These checks alone do not establish that maintenance is safe.")
    return 2 if save_failed else (0 if ready else 1)


if __name__ == "__main__":
    raise SystemExit(main())
