# AI Agent Server Management Workflow

## Goal

Use AI agents to manage multiple home-lab servers in a controlled, auditable, and low-risk way.
Any action that can change server state should be executed through Ansible so the workflow stays idempotent.

## Inputs

- `server_list.json`: legacy raw server list
- `inventory/servers.private.json`: normalized private inventory generated from the raw list
- `inventory/ansible_hosts.private.yml`: generated private Ansible inventory
- `inventory/servers.example.json`: safe schema reference
- `reports/server_probe.json`: latest live probe result
- `reports/server_probe.md`: human-readable probe report
- `docs/onboarding_workflow.md`: first-registration and SSH bootstrap workflow
- `docs/reporting_workflow.md`: fleet status reporting workflow
- `docs/application_workflow.md`: application discovery and management workflow

## Operating principle

- Discovery and diagnosis can use direct SSH probes.
- Configuration drift correction, package changes, service restarts, and any mutating action should use Ansible.
- The AI agent decides what should happen next, but the state-changing step is delegated to Ansible playbooks.

## Inventory model

Each host should carry:

- identity and role
- registration completeness
- connection details
- authentication transition state
- management metadata including Ansible groups
- detailed observed spec
- application inventory
- last known health state
- action policy and approval requirements

## Agent roles

### 1. Inventory agent

Responsibilities:

- load the normalized inventory
- detect which hosts are only minimally registered
- merge probe results into host specs
- group hosts by role, OS, and risk profile
- validate whether credentials and Ansible metadata exist
- identify hosts that still need SSH key bootstrap

Expected output:

- target host list
- missing metadata list
- action plan per host

### 2. Health-check agent

Responsibilities:

- verify SSH connectivity
- collect uptime, CPU load, memory, disk usage, and failed services
- detect spec drift such as changed OS or kernel
- summarize warnings by severity

Expected output:

- one-line status per host
- alert list with severity
- recommended next action

### 3. Maintenance agent

Responsibilities:

- select the correct playbook and host group
- run only idempotent Ansible changes
- capture changed/ok/failed counts from the play recap
- review recent logs for known failures before and after changes

Allowed by default:

- read-only probes
- package metadata refresh
- package installation or upgrade through Ansible modules
- service state enforcement through Ansible modules

Must require human approval:

- reboot
- package removal
- config edits
- firewall changes

Execution rule:

- If the task can change remote state, run an Ansible playbook instead of raw shell commands.

### 4. Incident agent

Responsibilities:

- inspect a single degraded host
- compare current state with last known healthy state
- propose the smallest corrective action
- if a change is approved, express the fix as an Ansible task or playbook run

Expected output:

- root-cause hypothesis
- evidence
- rollback-aware action proposal

### 5. Change agent

Responsibilities:

- translate an approved action into an Ansible run
- prefer existing playbooks over ad hoc commands
- run host-limited or group-limited changes
- store the Ansible recap and outcome in the report

Expected output:

- executed playbook
- target hosts
- changed count
- failed count
- post-change verification result

### 6. Reporting agent

Responsibilities:

- refresh fleet state before summarizing
- classify each host into healthy, warning, critical, or drifted
- produce both human-readable and machine-readable briefings
- surface only the most important findings in the top summary

Expected output:

- fleet counts by severity
- top findings
- one short brief per host

### 7. Application agent

Responsibilities:

- discover the meaningful applications running on each host
- separate OS plumbing from real management targets
- keep application state in the inventory
- hand off application changes to Ansible playbooks

Expected output:

- host-by-host application list
- application manager type such as `systemd` or `docker`
- app-level change candidates

## Recommended operating loop

### Daily

1. Generate or refresh `inventory/servers.private.json`
2. Run the health-check agent across all hosts
3. Merge the latest probe result back into the inventory
4. For newly registered password-based hosts, bootstrap SSH keys
5. Create a short report grouped by `healthy`, `warning`, and `critical`
6. Publish the fleet briefing artifacts

### Weekly

1. Review the latest inventory for warnings and drift
2. Run the maintenance agent on Ubuntu hosts through Ansible
3. Save the Ansible recap
4. Re-run health checks
5. Exclude hosts with active incidents
6. Request approval before rebooting any system

### On incident

1. Scope one host
2. Collect system state
3. Ask the incident agent for diagnosis
4. Express the smallest approved fix as an Ansible change where possible
5. Re-run health checks

## Suggested decision policy

- If disk usage is below 80 percent and there are no failed services, mark host `healthy`.
- If disk usage is 80 to 90 percent or one service is failed, mark host `warning`.
- If disk usage exceeds 90 percent, SSH fails, or multiple services fail, mark host `critical`.
- If the observed OS or kernel differs from the declared baseline, mark host `drifted`.

## Current host mapping from your inventory

- `yklee-retro`: `lab`, Ubuntu-based experimental or general-purpose node
- `yklee-n5095`: `general`, Ubuntu-based low-power node
- `plex`: `media`, likely media service host
- `dacpi`: `edge`, Raspberry Pi based auxiliary node

## Suggested repository flow

1. Update inventory from `server_list.json`
2. Probe hosts and collect live specs
3. Merge probe data into `inventory/servers.private.json`
4. Bootstrap SSH keys for new password-based hosts
5. Export `inventory/ansible_hosts.private.yml`
6. For read-only checks, use probe scripts
7. For any mutating action, run an Ansible playbook
8. Save play recap and refresh probe state
9. Generate the fleet briefing
10. Refresh application inventory when needed

## Safety notes

- Do not commit private inventories with passwords.
- Prefer SSH keys and external secret references over inline credentials.
- Keep destructive actions behind explicit approval.
- Keep mutable operations in Ansible so reruns converge cleanly.
- Store every agent action and result in a report file or chat thread for auditability.

## Example commands

```bash
python3 scripts/build_inventory.py --input server_list.json --output inventory/servers.private.json
python3 scripts/probe_servers.py --inventory inventory/servers.private.json --output reports/server_probe.json
python3 scripts/update_inventory_specs.py --inventory inventory/servers.private.json --probe reports/server_probe.json
python3 scripts/export_ansible_inventory.py --inventory inventory/servers.private.json --output inventory/ansible_hosts.private.yml
ansible-playbook -i inventory/ansible_hosts.private.yml playbooks/recurring/bootstrap_ssh_key.yml --limit new-host -e bootstrap_public_key_path=~/.ssh/id_ed25519.pub
python3 scripts/promote_ssh_key_auth.py --inventory inventory/servers.private.json --hosts new-host --private-key ~/.ssh/id_ed25519 --public-key ~/.ssh/id_ed25519.pub --drop-password
ansible-playbook -i inventory/ansible_hosts.private.yml playbooks/recurring/health_check.yml
ansible-playbook -i inventory/ansible_hosts.private.yml playbooks/recurring/apt_maintenance.yml --limit plex
python3 scripts/generate_status_report.py --inventory inventory/servers.private.json --markdown-output reports/status_briefing.md --json-output reports/status_briefing.json
```
