-- Select the newest observation per instance BEFORE filtering failures.
-- Otherwise an old failure would remain visible after recovery.
WITH latest AS (
    SELECT DISTINCT ON (instance_name) *
    FROM reporting.checks
    ORDER BY instance_name, checked_at DESC, id DESC
)
SELECT i.name, i.owner,
       CASE WHEN c.id IS NULL OR c.checked_at < now() - interval '5 minutes'
            THEN 'unknown' ELSE c.status END AS status,
       c.checked_at,
       CASE WHEN c.id IS NULL THEN '["No recorded check; run a scan."]'::jsonb
            WHEN c.checked_at < now() - interval '5 minutes'
            THEN '["Last check is stale; run a fresh scan."]'::jsonb
            ELSE c.reasons END AS reasons
FROM reporting.instances AS i
LEFT JOIN latest AS c ON c.instance_name = i.name
WHERE c.status <> 'ok'
   OR c.id IS NULL
   OR c.checked_at < now() - interval '5 minutes'
ORDER BY i.owner, i.name;
