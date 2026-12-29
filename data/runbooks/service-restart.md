# Service Restart

## When to use
A service is unresponsive, stuck, or in a bad state and needs a restart. This should be tried AFTER checking logs and BEFORE escalating to the service owner.

## Steps
1. Identify the service and its environment (production, staging).
2. Check current status at https://deploy.internal/dashboard — look for health check status.
3. Restart via the CLI:
   ```
   ops-ctl restart <service-name> --env production
   ```
   Or through the dashboard: service page → Actions → Restart.
4. Wait 2 minutes for the service to pass health checks.
5. Verify by hitting the health endpoint:
   ```
   curl https://<service-name>.internal/health
   ```

## When NOT to restart
- If the service is in the middle of processing a batch job — check the job queue first.
- If the service was deliberately stopped for maintenance — check #infra-status.
- If the error is a data issue (bad records, schema mismatch) — a restart won't help.

## Rolling restart vs full restart
- **Rolling restart** (default): restarts pods one at a time. Zero downtime.
- **Full restart**: stops all pods, then starts them. Use only if rolling restart doesn't fix the issue.
  ```
  ops-ctl restart <service-name> --env production --full
  ```

## Escalation
If the service doesn't come healthy after two restart attempts, escalate to the service owner. Provide logs from `ops-ctl logs <service-name> --tail 100`.
