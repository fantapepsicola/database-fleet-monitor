-- Run once as the local demo administrator, against db-a/fleet.
-- Separate writer credentials keep the monitored databases read-only.
CREATE ROLE fleet_reporter LOGIN PASSWORD 'report-demo-only';
GRANT CONNECT ON DATABASE fleet TO fleet_reporter;
CREATE SCHEMA reporting AUTHORIZATION fleet_reporter;
SET ROLE fleet_reporter;
CREATE TABLE reporting.instances (
    name text PRIMARY KEY,
    owner text NOT NULL
);
CREATE TABLE reporting.checks (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    instance_name text NOT NULL REFERENCES reporting.instances(name),
    checked_at timestamptz NOT NULL,
    status text NOT NULL CHECK (status IN ('ok', 'warning', 'unknown')),
    reasons jsonb NOT NULL,
    connections integer,
    max_connections integer,
    long_queries integer
);
CREATE INDEX ON reporting.checks (instance_name, checked_at DESC, id DESC);
