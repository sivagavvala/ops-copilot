# Deployment Rollback

## When to use
A recent deployment is causing errors (5xx, elevated latency, failed health checks).

## Before you rollback
1. Check the deployment dashboard: https://deploy.internal/dashboard
2. Identify the bad deploy: look for the most recent deploy that correlates with the error spike.
3. Verify it's not a downstream dependency (database, third-party API) causing the issue.

## Rollback steps
1. Go to https://deploy.internal/dashboard and find the service.
2. Click on the bad deployment and select "Rollback to previous version".
3. Confirm the rollback — this takes 2-5 minutes for most services.
4. Monitor the service health dashboard for 10 minutes after rollback.
5. If errors persist after rollback, the issue is NOT the deployment. Escalate to the service owner.

## Automated rollback
Services with `auto-rollback: true` in their deploy config will automatically roll back if the health check fails 3 times in 60 seconds. Check the deploy config at:
```
https://deploy.internal/config/<service-name>
```

## Post-rollback
- File an incident report in Jira under the DEPLOY project.
- Notify the service owner in their team Slack channel.
- The rolled-back code should NOT be re-deployed until the root cause is identified.

## Escalation
If the rollback button is greyed out or the rollback itself fails, page the Platform Engineering on-call.
