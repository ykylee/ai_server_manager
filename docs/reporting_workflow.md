# Server Reporting Workflow

## Goal

Provide a repeatable workflow for creating a concise server status briefing from the current fleet state.

## When to use it

- daily fleet summary
- before a maintenance window
- after incidents
- before asking an AI agent to propose changes

## Output

The workflow should produce:

- `reports/status_briefing.md`: human-readable Markdown summary
- `reports/status_briefing.json`: machine-readable summary for agents

## Reporting flow

### Phase 1. Refresh live state

1. Rebuild or refresh `inventory/servers.private.json` if registration changed.
2. Run `scripts/probe_servers.py` to verify access and collect current host state.
3. Run `scripts/update_inventory_specs.py` to merge the latest observed values.

### Phase 2. Optional Ansible validation

If you want an extra read-only confirmation step, run:

```bash
ansible-playbook -i inventory/ansible_hosts.private.yml playbooks/recurring/health_check.yml -e ansible_become=false
```

This should stay read-only and is useful before sending a report to humans.

### Phase 3. Generate the briefing

Run:

```bash
python3 scripts/generate_status_report.py \
  --inventory inventory/servers.private.json \
  --markdown-output reports/status_briefing.md \
  --json-output reports/status_briefing.json
```

## Status policy

The report generator should classify hosts as:

- `healthy`: reachable, no failed services, root disk below 80 percent, no observed drift
- `warning`: exactly one failed service or root disk 80 to 90 percent
- `critical`: unreachable, multiple failed services, or root disk above 90 percent
- `drifted`: observed OS differs from declared OS baseline

## AI agent behavior

When creating a briefing:

- refresh state before summarizing if the last probe is stale
- keep the report short and decision-oriented
- call out only the most important findings in the fleet summary
- link the top finding to the host that needs attention

When no fleet issue is present:

- say that all hosts are reachable
- mention the current count of healthy hosts
- keep host-level details concise

## Suggested command sequence

```bash
python3 scripts/probe_servers.py --inventory inventory/servers.private.json --output reports/server_probe.json
python3 scripts/update_inventory_specs.py --inventory inventory/servers.private.json --probe reports/server_probe.json
~/Library/Python/3.9/bin/ansible-playbook -i inventory/ansible_hosts.private.yml playbooks/recurring/health_check.yml -e ansible_become=false
python3 scripts/generate_status_report.py --inventory inventory/servers.private.json --markdown-output reports/status_briefing.md --json-output reports/status_briefing.json
```

## One-command wrapper

You can run the whole reporting workflow with:

```bash
python3 scripts/run_reporting_workflow.py
```

If you want to skip the optional Ansible read-only check:

```bash
python3 scripts/run_reporting_workflow.py --skip-ansible-health-check
```

## Current interpretation guide

- Treat the current generated briefing as the source of truth for host attention level.
- If a historical warning has already been fixed, remove or update any host-specific triage note before reusing this document.
- Treat hosts with successful key-based SSH access but stale probe data as needing refresh, not immediate incident response.
