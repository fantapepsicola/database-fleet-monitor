# Learning and verification notes

Use this file to record your own observations; do not claim checks you haven't run.

1. What happens when db-b is stopped? Why do the other checks continue?
2. How do connection timeout and statement timeout differ?
3. Why is an unknown state different from a healthy result?
4. What can pg_monitor see, and why avoid using the admin account?
5. What did AI suggest that you changed or verified? Include actual examples.
6. What additional evidence would you need before restarting a production database?
7. Why does the SQL report select the latest check before filtering failures?
8. What would change if the LEFT JOIN were replaced by an INNER JOIN?
9. Why do stale checks count as unknown, even if the last recorded status was OK?
10. What happens when the history database fails during a scan?
