# Server Manager

This repository is a starter workflow for managing home-lab style servers with AI agents.

## Current approach

- `server_list.json` is treated as the current raw source inventory.
- `scripts/build_inventory.py` converts that raw list into a normalized inventory for agents.
- `scripts/update_inventory_specs.py` merges live probe data into the inventory.
- `scripts/export_ansible_inventory.py` exports a private Ansible inventory from the normalized inventory.
- `scripts/promote_ssh_key_auth.py` switches hosts from bootstrap password auth to SSH key auth.
- `inventory/servers.private.json` is the generated private inventory and is ignored by Git.
- `inventory/ansible_hosts.private.yml` is the generated private Ansible inventory and is ignored by Git.
- `inventory/servers.example.json` is the safe, shareable schema example.
- `docs/agent_workflow.md` describes how an AI agent should operate against the inventory.
- `docs/ai_agent_server_management_guide.md` is the operator-facing guide for safe AI-driven server management.
- `docs/onboarding_workflow.md` describes minimal registration, probe enrichment, and SSH key bootstrap.
- `docs/full_onboarding_workflow.md` describes the default end-to-end onboarding flow from registration through reporting.
- `docs/reporting_workflow.md` describes how to generate a fleet briefing.
- `docs/application_workflow.md` describes how to inventory and manage applications on each host.
- `docs/homelab_bootstrap_workflow.md` describes the first reusable rollout path for the current Gitea-focused home-lab stack.
- `docs/tailscale_openclaw_gateway_workflow.md` describes the remote-access gateway pattern with Tailscale, OpenClaw, and LM Studio.
- `playbooks/recurring/` contains reusable operational playbooks.
- `playbooks/one_off/` contains issue-specific or one-time corrective playbooks.
- Reusable host operations such as standard reboot, `sudo-rs` compatible reboot, and hostname changes should live in `playbooks/recurring/`.
- Incident cleanup, config recovery, and narrow host remediation should remain in `playbooks/one_off/`.

## Why this structure

The raw file currently contains passwords in plain text. Instead of building automation directly on top of that shape, this repository now separates:

- raw discovery input
- normalized server metadata
- private connection details
- repeatable AI agent operating steps

## Generate the normalized inventory

```bash
python3 scripts/build_inventory.py \
  --input server_list.json \
  --output inventory/servers.private.json
```

## Probe server access and collect specs

```bash
python3 scripts/probe_servers.py \
  --inventory inventory/servers.private.json \
  --output reports/server_probe.json

python3 scripts/render_probe_report.py \
  --input reports/server_probe.json \
  --output reports/server_probe.md
```

## Merge live specs into the inventory

```bash
python3 scripts/update_inventory_specs.py \
  --inventory inventory/servers.private.json \
  --probe reports/server_probe.json
```

## Export a private Ansible inventory

```bash
python3 scripts/export_ansible_inventory.py \
  --inventory inventory/servers.private.json \
  --output inventory/ansible_hosts.private.yml
```

## Bootstrap SSH key authentication for newly registered hosts

```bash
ansible-playbook \
  -i inventory/ansible_hosts.private.yml \
  playbooks/recurring/bootstrap_ssh_key.yml \
  --limit new-host \
  -e bootstrap_public_key_path=~/.ssh/id_ed25519.pub

python3 scripts/promote_ssh_key_auth.py \
  --inventory inventory/servers.private.json \
  --hosts new-host \
  --private-key ~/.ssh/id_ed25519 \
  --public-key ~/.ssh/id_ed25519.pub \
  --drop-password
```

## Generate a fleet status briefing

```bash
python3 scripts/generate_status_report.py \
  --inventory inventory/servers.private.json \
  --markdown-output reports/status_briefing.md \
  --json-output reports/status_briefing.json
```

## Discover applications on each server

```bash
python3 scripts/probe_applications.py \
  --inventory inventory/servers.private.json \
  --output reports/application_probe.json

python3 scripts/update_inventory_applications.py \
  --inventory inventory/servers.private.json \
  --probe reports/application_probe.json
```

## Run the full reporting workflow

```bash
python3 scripts/run_reporting_workflow.py
```

## Start the current home-lab stack

```bash
cp inventory/lab_stack.example.yml inventory/lab_stack.private.yml

ansible-playbook \
  -i inventory/ansible_hosts.private.yml \
  playbooks/recurring/homelab_foundation.yml \
  -e @inventory/lab_stack.private.yml

ansible-playbook \
  -i inventory/ansible_hosts.private.yml \
  playbooks/recurring/homelab_gitea_lab.yml \
  -e @inventory/lab_stack.private.yml
```

## Prepare a remote gateway with Tailscale and OpenClaw

```bash
cp inventory/remote_gateway.example.yml inventory/remote_gateway.private.yml

ansible-playbook \
  -i inventory/ansible_hosts.private.yml \
  playbooks/recurring/remote_gateway_stack.yml \
  -e @inventory/remote_gateway.private.yml
```

## Operating model

- Read-only discovery can be done by agent scripts over SSH.
- Any action that changes server state should go through Ansible for idempotency.
- AI agents should decide what to run, but Ansible should perform the actual change.
- Newly registered hosts can start with only basic connection data, then be enriched by probe and promoted to SSH key auth.
- Draft hosts with incomplete connection details can exist in the private inventory and should be skipped safely until onboarding credentials are available.
- Linux is the current first-class platform, but the inventory model may also carry `macos` hosts in draft or partial-management state while macOS-specific probe and maintenance workflows are added.

## Recommended next step

Move away from password-based access and replace it with:

- SSH key authentication
- sudo policy per host
- secrets stored outside the repository
