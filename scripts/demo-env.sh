# Source this file in a shell; credentials apply only to local demo databases.
export FLEET_DB_A='postgresql://fleet_monitor:monitor-demo-only@127.0.0.1:55431/fleet'
export FLEET_DB_B='postgresql://fleet_monitor:monitor-demo-only@127.0.0.1:55432/fleet'
export FLEET_DB_C='postgresql://fleet_monitor:monitor-demo-only@127.0.0.1:55433/fleet'
export FLEET_HISTORY_DSN='postgresql://fleet_reporter:report-demo-only@127.0.0.1:55431/fleet'
