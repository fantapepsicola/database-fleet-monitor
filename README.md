# Database Fleet Monitor

A small Python CLI that checks PostgreSQL instances and reports maintenance
preconditions. Built as a learning portfolio project for the Aiven Database Fleet
role; it is not an Aiven product.

## First milestone

- Availability, connection usage, and currently active queries older than 5 seconds.
- Separate results per instance; database failures do not interrupt the fleet scan.
- Terminal and JSON reports, bounded connection and SQL execution times.
- Read-only monitoring role, failure tests, and CI with real PostgreSQL containers.
- PostgreSQL check history and a SQL join report showing which owners need to act.

## Run locally

Requires Python 3.9+ and Docker Compose. Ports 55431–55433 must be free.

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e '.[dev]'
docker compose up -d --wait
docker compose exec -T db-a psql -v ON_ERROR_STOP=1 -U demo -d fleet < sql/reporting.sql
source scripts/demo-env.sh
fleet-monitor
fleet-monitor --json
fleet-monitor --save
fleet-monitor --report
pytest -q
```

Run the reporting setup SQL once per fresh demo database. It intentionally fails
if the role or tables already exist; do not rerun it on an initialized database.

Demo credentials are intentionally public and only for localhost containers.
For other databases, supply DSNs through environment variables and configure
TLS as required by the provider. Never commit real connection strings.

Exit codes: `0` all checks pass (or no stored instances need attention);
`1` warning or unknown; `2` configuration or reporting error.
An unavailable or insufficiently privileged database is **unknown**, never healthy.

## Demonstrate failure and recovery

Stop one database:

```sh
docker compose stop db-b
fleet-monitor --save
fleet-monitor --report
docker compose start db-b
```

The saved report should identify `db-b`, its owner `payments`, and status
`UNKNOWN`. Once db-b is accepting connections, run `fleet-monitor --save` again,
then `fleet-monitor --report`: the previous failure stays in history but no longer
appears in the attention report.

In a second terminal, start a long-running query:

```sh
docker compose exec db-c psql -U demo -d fleet -c 'SELECT pg_sleep(30);'
```

Wait at least 6 seconds, then run `fleet-monitor` in the first terminal. It should
flag db-c. Run it again after the query completes to show recovery.

Investigate with these commands:

```sh
docker compose logs --tail=50 db-b
docker compose exec db-a sh -c 'ps aux'
docker compose exec db-c psql -U demo -d fleet -c "SELECT pid, state, query_start FROM pg_stat_activity WHERE state = 'active';"
```

The monitor never terminates sessions or restarts databases. Diagnose first;
escalate if the cause is unclear. To remove the disposable demo and its data:

```sh
docker compose down -v
```

## SQL report: inventory joined with check history

`reporting.instances` stores each database's name and owner.
`reporting.checks` stores timestamped observations, metrics, and reasons.
`--save` inserts a complete scan in one transaction using parameterized SQL.
Connection strings and raw query text are not saved.

The actual query is in [attention.sql](src/fleet_monitor/attention.sql):

1. Select the most recent check for each instance using PostgreSQL `DISTINCT ON`.
2. `LEFT JOIN` inventory with those checks, preserving instances without a check.
3. Filter with `WHERE` for non-healthy, missing, or older-than-five-minute checks.
4. Include the owner and reason so an operator knows where to investigate.

Selecting the latest check **before** filtering is essential: filtering failures
first would incorrectly keep showing an old incident after recovery.

Monitoring credentials have `pg_monitor` and read-only sessions. A separate
`fleet_reporter` role owns the reporting schema on db-a. If db-a is unavailable,
ordinary scans still work; saving and querying history fail explicitly. The CLI
still prints scan results if saving fails. An empty attention report only covers
stored inventory, not databases that have never been registered through a scan.
Removed config entries remain in inventory and eventually show as stale; inventory
retirement and history retention are future work.

## Automated demonstration

With the containers running and the reporting schema initialized:

```sh
source .venv/bin/activate
source scripts/demo-env.sh
FLEET_INTEGRATION=1 pytest -q
```

The opt-in integration suite briefly stops db-b, checks the saved failure and owner
report, restarts it, and verifies recovery. It also runs a nine-second query on db-c
to verify long-running-query detection and tests missing/stale history. Use only the
disposable local demo environment, without other workloads. Normal `pytest -q`
skips these tests. GitHub Actions provisions a fresh fleet and runs both suites.

## Scope and limitations

PASS means only that these checks passed, not that maintenance is safe. Backup
verification, replicas, failover readiness, and workload-specific checks are absent.
Checks run sequentially; this version targets a small local fleet. The 80% limit
uses max_connections and does not model reserved connection slots. Query duration
is a snapshot of active queries, not historical slow-query analysis. The monitor
connection itself is included in connection usage. There is no automatic log analysis.

## AI-assisted development

AI assisted with the initial implementation and tests. The applicant should review
the SQL, run the failure scenarios, and record their own findings in
`docs/learning-notes.md` before presenting this project. CI configuration exists;
a successful GitHub Actions run requires publishing the repository.
