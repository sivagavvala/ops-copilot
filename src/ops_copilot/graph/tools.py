"""Mock tools that read from JSON fixtures.

These simulate real ops tools (status pages, deploy systems, PagerDuty, access
portals) without any external dependencies. In production, each would call a
real API; here they just read data/fixtures/*.json.
"""

import json

from ops_copilot.core.config import REPO_ROOT

FIXTURES_DIR = REPO_ROOT / "data" / "fixtures"

_cache: dict[str, dict] = {}


def _load(name: str) -> dict:
    if name not in _cache:
        _cache[name] = json.loads((FIXTURES_DIR / f"{name}.json").read_text())
    return _cache[name]


def check_service_status(service: str) -> dict:
    """Check a service's current health: status, error rate, pod count."""
    services = _load("services")
    info = services.get(service)
    if not info:
        return {"error": f"Unknown service: {service}. Known: {list(services.keys())}"}
    return {
        "service": service,
        "status": info["status"],
        "error_rate": info["error_rate"],
        "latency_p99_ms": info["latency_p99_ms"],
        "healthy_pods": info["healthy_pods"],
        "total_pods": info["total_pods"],
    }


def get_recent_deploys(service: str) -> dict:
    """Get the most recent deployments for a service."""
    services = _load("services")
    info = services.get(service)
    if not info:
        return {"error": f"Unknown service: {service}"}
    return {"service": service, "deploys": info["recent_deploys"]}


def get_on_call(service: str) -> dict:
    """Find who is on-call for a service and their escalation channel."""
    services = _load("services")
    info = services.get(service)
    if not info:
        return {"error": f"Unknown service: {service}"}
    return {"service": service, **info["on_call"]}


def check_access_policy(resource: str, access_level: str = "read") -> dict:
    """Look up the access policy for a database/resource."""
    policies = _load("policies")
    resource_policy = policies.get(resource)
    if not resource_policy:
        return {"error": f"Unknown resource: {resource}. Known: {list(policies.keys())}"}
    level_policy = resource_policy.get(access_level)
    if not level_policy:
        return {"error": f"Unknown access level: {access_level}. Use: read, write"}
    return {"resource": resource, "access_level": access_level, **level_policy}
