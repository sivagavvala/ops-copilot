# Monitoring and Alerting

## When to use
User wants to understand or configure monitoring for their service.

## Monitoring stack
- **Metrics**: Prometheus + Grafana. Dashboards at https://grafana.internal
- **Logs**: Loki + Grafana. Query with LogQL in the Explore tab.
- **Traces**: Jaeger at https://jaeger.internal. Linked from Grafana dashboards.
- **Alerts**: Alertmanager. Configured via Prometheus rules in the service's `monitoring/` directory.

## Setting up alerts for a new service
1. Add a `monitoring/alerts.yml` file to your service repo:
   ```yaml
   groups:
     - name: my-service
       rules:
         - alert: HighErrorRate
           expr: rate(http_requests_total{status=~"5.."}[5m]) > 0.05
           for: 5m
           labels:
             severity: warning
           annotations:
             summary: "High 5xx error rate on {{ $labels.service }}"
   ```
2. Merge to main — the CI pipeline auto-deploys alert rules.
3. Configure notification routing in `monitoring/routes.yml`:
   - `warning` → Slack channel
   - `critical` → PagerDuty on-call

## Common alert queries
- Error rate: `rate(http_requests_total{status=~"5.."}[5m])`
- Latency P99: `histogram_quantile(0.99, rate(http_request_duration_seconds_bucket[5m]))`
- CPU usage: `rate(container_cpu_usage_seconds_total[5m])`

## Silencing alerts
During planned maintenance, silence alerts in Alertmanager UI: https://alertmanager.internal/#/silences

## Escalation
If monitoring itself is down (Grafana unreachable, Prometheus not scraping), page the Observability team on-call.
