# AGENTS.md

## Purpose

This repository manages home-lab style servers with AI agents.
Agents should use this file as the default project-level instruction set before making changes or running workflows.

The operating model is simple:

- probe first
- decide second
- change through Ansible
- verify and report after every change

## Source Of Truth

- Raw input: `server_list.json`
- Normalized private inventory: `inventory/servers.private.json`
- Generated Ansible inventory: `inventory/ansible_hosts.private.yml`
- Example schema: `inventory/servers.example.json`

For operational decisions, prefer `inventory/servers.private.json` over `server_list.json`.
Do not treat the raw file as the authoritative runtime inventory.

## Playbook Layout

- `playbooks/recurring/` is for reusable, repeatable operational playbooks.
- `playbooks/one_off/` is for host-specific, incident-specific, or temporary corrective playbooks.
- New default automation should prefer `playbooks/recurring/`.
- Do not place narrow incident remediation into the recurring set unless it has been generalized.

## Core Rules

### 1. Separate discovery from mutation

- Read-only discovery, diagnosis, comparison, and inventory enrichment can use direct SSH probing.
- Any action that can change server state should be executed through Ansible.
- If a mutating action is not yet represented as a playbook or task, create that Ansible path first.

### 2. Keep workflows idempotent

- Package install, upgrade, remove, config rollout, service restart, and bootstrapping should be expressed as Ansible operations.
- Avoid one-off remote shell changes unless they are inside an Ansible playbook and documented as an exception.
- After any change, refresh observed state and update reports.

### 3. Treat incomplete registration as normal

- A newly registered server may have only hostname, IP or DNS, login user, and initial password.
- Do not block on missing optional metadata.
- Use probe workflows to enrich missing OS, hardware, storage, and health fields.

### 4. Prefer SSH key auth for login

- Initial passwords are bootstrap credentials.
- After key exchange is verified, promote the host inventory to `ssh_key` authentication.
- Remove stored login passwords from the private inventory when appropriate.

### 5. Distinguish SSH auth from sudo escalation

- SSH key login does not imply passwordless `sudo`.
- Some hosts may still require `ansible_become_password` for mutating actions.
- In this repository, hosts using `sudo-rs` may require a `sudo -S` compatible Ansible pattern instead of normal `become`.
- Do not assume a host is fully non-interactive just because SSH key login works.

### 6. Never commit sensitive private data

- Do not commit `inventory/servers.private.json`.
- Do not commit `inventory/ansible_hosts.private.yml`.
- Do not commit plaintext passwords, private keys, or generated reports containing sensitive connection data.

## Default Workflow

For a newly registered host, the default should be the full onboarding flow in `docs/full_onboarding_workflow.md`.
Do not stop at registration or SSH key exchange if the remaining read-only onboarding steps can be completed safely.

### A. Build or refresh inventory

```bash
python3 scripts/build_inventory.py \
  --input server_list.json \
  --output inventory/servers.private.json
```

### B. Probe hosts and enrich specs

```bash
python3 scripts/probe_servers.py \
  --inventory inventory/servers.private.json \
  --output reports/server_probe.json

python3 scripts/update_inventory_specs.py \
  --inventory inventory/servers.private.json \
  --probe reports/server_probe.json
```

### C. Export Ansible inventory

```bash
python3 scripts/export_ansible_inventory.py \
  --inventory inventory/servers.private.json \
  --output inventory/ansible_hosts.private.yml
```

### D. Bootstrap SSH keys for new hosts

```bash
ansible-playbook \
  -i inventory/ansible_hosts.private.yml \
  playbooks/recurring/bootstrap_ssh_key.yml \
  --limit <host> \
  -e bootstrap_public_key_path=~/.ssh/id_ed25519.pub

python3 scripts/promote_ssh_key_auth.py \
  --inventory inventory/servers.private.json \
  --hosts <host> \
  --private-key ~/.ssh/id_ed25519 \
  --public-key ~/.ssh/id_ed25519.pub \
  --drop-password
```

### E. Generate status briefing

```bash
python3 scripts/generate_status_report.py \
  --inventory inventory/servers.private.json \
  --markdown-output reports/status_briefing.md \
  --json-output reports/status_briefing.json
```

### F. Discover applications

```bash
python3 scripts/probe_applications.py \
  --inventory inventory/servers.private.json \
  --output reports/application_probe.json

python3 scripts/update_inventory_applications.py \
  --inventory inventory/servers.private.json \
  --probe reports/application_probe.json
```

### G. Run the combined reporting flow

```bash
python3 scripts/run_reporting_workflow.py
```

### Quick Status Check

To check current server status at any time:

```bash
python3 scripts/run_reporting_workflow.py \
  --inventory inventory/servers.private.json \
  --briefing-markdown reports/status_briefing.md \
  --briefing-json reports/status_briefing.json \
  --skip-ansible-health-check
```

This will:
1. Probe all servers via SSH
2. Update inventory specs
3. Generate fresh status briefing in `reports/status_briefing.md` and `.json`

### H. Full new-server onboarding expectation

For a new host, the expected sequence is:

1. register host
2. enrich specs
3. export inventory
4. bootstrap SSH keys
5. promote to key auth
6. discover applications
7. run read-only health check
8. regenerate fleet reporting

## Agent Decision Policy

### Safe by default

Agents may usually run these without extra approval:

- inventory generation
- read-only SSH probes
- inventory enrichment
- application discovery
- status report generation
- read-only Ansible health checks

### Use Ansible for these

- package installation or upgrade
- package removal
- service enable, disable, start, stop, restart
- SSH public key deployment
- config file rollout
- network and system service changes

### Require extra caution

- reboot
- data deletion
- firewall changes
- package removal on production-like hosts
- configuration edits that can break remote access
- any workaround involving host-specific privilege escalation exceptions

## Reporting Expectations

Every meaningful operation should leave the repository in a state where a human can understand:

- what was observed
- what changed
- what still needs attention

Prefer concise summaries and tables over raw logs.
Use the latest generated briefing as the source of truth for host attention level.
Do not preserve stale host-specific warnings after the underlying issue has been fixed.

## Application Inventory Rules

- Track representative applications, not every helper component.
- Prefer meaningful management targets over plumbing.
- Docker containers and `systemd` services should be clearly distinguished.
- Low-value common services such as `cups`, `xrdp`, and `openvpn` can be excluded from the default application summary.
- Dependent components such as helper databases or sidecars should usually collapse into their parent application when possible.
- End-user browsers, simple desktop utilities, games, and emulators should usually be excluded from the default managed-application inventory unless there is a clear operational reason to track them.

## Current Operational Exception

This project currently includes hosts where normal Ansible `become` behavior is not sufficient because of `sudo-rs`.
When modifying those hosts:

- confirm whether `ansible_become_password` is required
- prefer the already-established repository pattern over inventing a new workaround
- document the exception in playbooks and user-facing summaries
- verify the host again after the change

### Common `become` Failure Patterns

- If Ansible fails with `Missing sudo password`, do not assume SSH access is broken.
- That error usually means SSH key login works but privilege escalation still requires `ansible_become_password`.
- If Ansible fails with `interactive authentication is required` or times out waiting for a privilege prompt on a `sudo-rs` host, prefer a repository-standard `sudo -S` shell pattern inside an Ansible playbook instead of normal `become`.
- If a direct SSH command like `printf '%s\n' '<password>' | sudo -S -k true` works but Ansible `become` fails, treat that as a `become` transport mismatch, not a bad password.
- For `sudo-rs` hosts, reboot operations may need a host-specific one-off playbook that triggers `/sbin/reboot` through `sudo -S` instead of `ansible.builtin.reboot`.
- After any reboot triggered through an exception path, verify the host is actually back and then regenerate probes and briefing output so stale `reboot required` findings are cleared.
- Do not silently keep retrying standard `become` on the same host once a `sudo-rs` pattern has already been confirmed to be necessary.

### Practical Decision Rule

- Standard `become` is the default for normal Linux hosts.
- Use `ansible_become_password` with standard `become` when the host uses ordinary `sudo` but is not passwordless.
- Use a documented `sudo -S` compatible playbook pattern when the host uses `sudo-rs` or when Ansible's privilege escalation layer is known to mis-handle the prompt.
- Record which path was required in the workflow docs or user-facing summary if the behavior is host-specific.

## Anti-Patterns

- Making remote changes manually over SSH and not encoding them in Ansible
- Updating the actual server state without updating inventory or reports
- Assuming stale reports still reflect reality
- Assuming SSH key bootstrap means passwordless privilege escalation
- Committing private inventories or secret-bearing files

## Related Docs

- `README.md`
- `docs/ai_agent_server_management_guide.md`
- `docs/agent_workflow.md`
- `docs/onboarding_workflow.md`
- `docs/reporting_workflow.md`
- `docs/application_workflow.md`

When in doubt, follow this order:

1. Read `AGENTS.md`
2. Read the relevant workflow doc
3. Probe current state
4. Use Ansible for mutation
5. Regenerate reports
