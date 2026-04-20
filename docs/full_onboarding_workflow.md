# Full Server Onboarding Workflow

## Goal

When a new server is registered, the default workflow should continue all the way through:

1. registration
2. inventory enrichment
3. SSH key bootstrap
4. application discovery
5. read-only health check
6. fleet reporting

The intent is to avoid partial onboarding.
A newly added host should move from "known by name" to "managed and visible in reports" in one continuous workflow.

## When to use it

Use this workflow whenever:

- a brand-new server is added
- an existing server is re-registered with fresh credentials
- a host was known before, but was never fully onboarded into inventory, key auth, app inventory, and reports

## Required input

The minimum required registration data is:

- host name
- IP or DNS name
- login user
- initial password

Optional metadata such as role, OS, hardware details, storage layout, and application list can be omitted at registration time.
The workflow should probe and fill those automatically where possible.

## End-To-End Workflow

### Phase 1. Register the host

1. Add the new host to `server_list.json`.
2. Use the best currently known connection values.
3. Treat the server as `minimal` until probe results are merged.

At this point, registration is only considered started, not complete.

### Phase 2. Build or refresh the normalized inventory

Run:

```bash
python3 scripts/build_inventory.py \
  --input server_list.json \
  --output inventory/servers.private.json
```

If the private inventory already exists and contains richer existing state, update it carefully instead of wiping previously observed data for unrelated hosts.

Recommended behavior:

- preserve existing managed hosts
- add only the new host entry when possible
- avoid resetting app inventory, bootstrap state, or observed state for already-managed hosts

### Phase 3. Probe and enrich server specs

Run:

```bash
python3 scripts/probe_servers.py \
  --inventory inventory/servers.private.json \
  --output reports/server_probe.json

python3 scripts/update_inventory_specs.py \
  --inventory inventory/servers.private.json \
  --probe reports/server_probe.json
```

This phase should populate:

- hostname
- observed OS
- kernel
- architecture
- CPU model
- CPU core count
- memory size
- root disk information
- attached storage devices
- external volumes where detectable
- reachability
- load average
- uptime
- failed service count

After a successful merge, the host should move to `registration.completeness = probed`.

### Phase 4. Export the Ansible inventory

Run:

```bash
python3 scripts/export_ansible_inventory.py \
  --inventory inventory/servers.private.json \
  --output inventory/ansible_hosts.private.yml
```

This prepares the new host for both bootstrap and later management actions.

### Phase 5. Bootstrap SSH key authentication

If the new host is still password-based, bootstrap key authentication immediately.

Run:

```bash
ansible-playbook \
  -i inventory/ansible_hosts.private.yml \
  playbooks/recurring/bootstrap_ssh_key.yml \
  --limit <host> \
  -e bootstrap_public_key_path=~/.ssh/id_ed25519.pub
```

Then promote the host in inventory:

```bash
python3 scripts/promote_ssh_key_auth.py \
  --inventory inventory/servers.private.json \
  --hosts <host> \
  --private-key ~/.ssh/id_ed25519 \
  --public-key ~/.ssh/id_ed25519.pub \
  --drop-password
```

Re-export the Ansible inventory after promotion:

```bash
python3 scripts/export_ansible_inventory.py \
  --inventory inventory/servers.private.json \
  --output inventory/ansible_hosts.private.yml
```

### Phase 6. Verify key-based SSH access

Do not assume promotion succeeded only because the playbook completed.
Verify key login explicitly.

Example:

```bash
ssh -i ~/.ssh/id_ed25519 -o BatchMode=yes <user>@<host> hostname
```

If key login fails:

- do not mark the host as fully managed
- do not remove bootstrap fallback assumptions
- resolve authentication issues first

### Phase 7. Discover applications

Once SSH access is stable, discover meaningful applications on the host.

Run:

```bash
python3 scripts/probe_applications.py \
  --inventory inventory/servers.private.json \
  --output reports/application_probe.json

python3 scripts/update_inventory_applications.py \
  --inventory inventory/servers.private.json \
  --probe reports/application_probe.json
```

This should add representative applications into the host inventory.
Dependent components should remain collapsed where practical.

### Phase 8. Run a read-only health check

Run the Ansible health check as a validation step after onboarding:

```bash
~/Library/Python/3.9/bin/ansible-playbook \
  -i inventory/ansible_hosts.private.yml \
  playbooks/recurring/health_check.yml \
  --limit <host> \
  -e ansible_become=false
```

This is intended to confirm that the host is reachable and visible through the standard automation path.

### Phase 9. Regenerate fleet reporting

After the host is registered and verified, refresh the reporting artifacts so the new server is visible in normal operations.

Run:

```bash
python3 scripts/generate_status_report.py \
  --inventory inventory/servers.private.json \
  --markdown-output reports/status_briefing.md \
  --json-output reports/status_briefing.json
```

If preferred, you can instead rerun the wrapper after onboarding is complete:

```bash
python3 scripts/run_reporting_workflow.py
```

## Recommended Status Transition

The intended progression for a newly added server is:

- `minimal`
- `probed`
- `ssh_key_bootstrapped`
- `managed`

A server should be treated as fully onboarded only when:

- it is reachable
- specs are enriched
- SSH key login is verified
- application discovery has run
- health check has completed
- reporting artifacts include the host

## AI Agent Behavior

When a new server is registered, the agent should default to continuing through all phases unless blocked by a real issue.

The agent should not stop after:

- just adding the host to `server_list.json`
- just probing specs
- just exporting inventory
- just installing the public key

The expected default is end-to-end completion.

## Failure Handling

### If spec probe fails

- mark the host unreachable
- keep the registration record
- stop before key bootstrap
- report the failure clearly

### If key bootstrap fails

- keep the host registered
- preserve password-based bootstrap state
- do not falsely promote to `ssh_key`
- report the host as partially onboarded

### If application discovery fails

- do not roll back the rest of onboarding
- keep the host reachable and managed
- report application inventory as incomplete

### If health check fails

- keep the inventory updates
- report the host as warning or critical depending on evidence
- include the failure in the next briefing

## Current Important Exception

SSH key login and privilege escalation are separate concerns.

Some hosts may still require a `sudo` password after SSH key onboarding.
Hosts using `sudo-rs` may not work reliably with standard Ansible `become` prompt handling and can require a documented `sudo -S` compatible pattern for mutating operations.
If Ansible reports `Missing sudo password`, interpret that as a privilege-escalation requirement, not a broken SSH path.
If Ansible reports `interactive authentication is required` or times out waiting for a privilege prompt, treat that as a likely `sudo-rs` mismatch and switch to a repository-standard `sudo -S` pattern.
If direct `ssh` plus `printf '%s\n' '<password>' | sudo -S -k true` succeeds while Ansible `become` fails, record the host as requiring a documented `sudo -S` exception.

That exception does not block this onboarding workflow, but it must be recorded once discovered.
Reboot operations on such hosts can also require a dedicated one-off playbook that calls `/sbin/reboot` through `sudo -S` instead of `ansible.builtin.reboot`.

## Recommended Command Sequence

```bash
python3 scripts/build_inventory.py --input server_list.json --output inventory/servers.private.json
python3 scripts/probe_servers.py --inventory inventory/servers.private.json --output reports/server_probe.json
python3 scripts/update_inventory_specs.py --inventory inventory/servers.private.json --probe reports/server_probe.json
python3 scripts/export_ansible_inventory.py --inventory inventory/servers.private.json --output inventory/ansible_hosts.private.yml
ansible-playbook -i inventory/ansible_hosts.private.yml playbooks/recurring/bootstrap_ssh_key.yml --limit <host> -e bootstrap_public_key_path=~/.ssh/id_ed25519.pub
python3 scripts/promote_ssh_key_auth.py --inventory inventory/servers.private.json --hosts <host> --private-key ~/.ssh/id_ed25519 --public-key ~/.ssh/id_ed25519.pub --drop-password
python3 scripts/export_ansible_inventory.py --inventory inventory/servers.private.json --output inventory/ansible_hosts.private.yml
python3 scripts/probe_applications.py --inventory inventory/servers.private.json --output reports/application_probe.json
python3 scripts/update_inventory_applications.py --inventory inventory/servers.private.json --probe reports/application_probe.json
~/Library/Python/3.9/bin/ansible-playbook -i inventory/ansible_hosts.private.yml playbooks/recurring/health_check.yml --limit <host> -e ansible_become=false
python3 scripts/generate_status_report.py --inventory inventory/servers.private.json --markdown-output reports/status_briefing.md --json-output reports/status_briefing.json
```

## Related Docs

- `docs/onboarding_workflow.md`
- `docs/application_workflow.md`
- `docs/reporting_workflow.md`
- `docs/ai_agent_server_management_guide.md`
