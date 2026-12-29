-- Credentials are for the isolated local demo only.
CREATE ROLE fleet_monitor LOGIN PASSWORD 'monitor-demo-only';
GRANT CONNECT ON DATABASE fleet TO fleet_monitor;
GRANT pg_monitor TO fleet_monitor;
