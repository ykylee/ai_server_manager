# Server Onboarding Workflow

## Goal

Allow a user to register a server with minimal initial data, then let the system enrich the inventory and migrate access to SSH key authentication.

## Minimal registration input

The user only needs to provide:

- host name
- IP or DNS name
- login user
- initial password

Optional fields such as role, OS, hardware details, and service list can be omitted.
Login user and password may also be temporarily omitted for draft registration when the goal is to reserve inventory space before remote access is enabled.

## Onboarding flow

### Phase 1. Minimal registration

1. Add the server to `server_list.json` with the minimum connection fields.
2. Run `scripts/build_inventory.py` to create placeholder inventory entries.
3. Mark the host as `registration.completeness = minimal`.

At this point the host is known, but the inventory is incomplete.
Draft hosts without working SSH credentials should remain in the inventory with a pending auth method and be skipped by probe automation until access is prepared.

### Phase 2. Read-only probe and enrichment

1. Run `scripts/probe_servers.py` against the private inventory.
2. Run `scripts/update_inventory_specs.py` to merge discovered values.
3. Fill in:
   - observed OS and kernel
   - hostname
   - architecture
   - CPU model and core count
   - memory size
   - root filesystem size and usage
   - current reachability and health summary
4. Mark the host as `registration.completeness = probed`.

This step should be the default response whenever the user provides incomplete server metadata.

### Phase 3. SSH key bootstrap

If the user provides an initial password, use it only for the first bootstrap.

1. Ensure a local SSH key pair exists.
2. Export the private Ansible inventory while the host still uses password auth.
3. Run the bootstrap playbook:

```bash
ansible-playbook -i inventory/ansible_hosts.private.yml \
  playbooks/recurring/bootstrap_ssh_key.yml \
  --limit <host> \
  -e bootstrap_public_key_path=~/.ssh/id_ed25519.pub
```

4. Verify key login works for that host.
5. Run `scripts/promote_ssh_key_auth.py` to change the inventory auth method to `ssh_key`.
6. Re-export `inventory/ansible_hosts.private.yml`.

After that point, SSH login should no longer be treated as password-based for routine operations.
However, SSH authentication and privilege escalation are separate concerns.
Some hosts may still require a `sudo` password for mutating operations even after SSH key bootstrap is complete.
In the current fleet, hosts that use `sudo-rs` can require `ansible_become_password` and a `sudo -S` compatible playbook pattern until passwordless privilege escalation is set up.
If Ansible reports `Missing sudo password`, treat that as a privilege-escalation requirement rather than an SSH failure.
If Ansible reports `interactive authentication is required` or times out waiting for a privilege prompt, treat that as a likely `sudo-rs` mismatch and switch to the documented `sudo -S` playbook pattern.
If direct `ssh` plus `printf '%s\n' '<password>' | sudo -S -k true` works while Ansible `become` fails, record the host as requiring a `sudo -S` compatible exception.

## AI agent behavior

When a newly registered host is missing details:

- do not block on optional metadata
- attempt a read-only probe first
- write discovered values back to the inventory
- if password auth is still configured, prioritize SSH key bootstrap

When a mutating action is needed:

- do not use ad hoc shell commands
- prefer Ansible playbooks
- keep host changes idempotent and repeatable

## Recommended bootstrap state machine

- `minimal`: user supplied only connection basics
- `probed`: hardware and OS details were discovered
- `ssh_key_bootstrapped`: public key installed and verified
- `managed`: host is ready for normal Ansible-based operations

## Suggested command sequence

```bash
python3 scripts/build_inventory.py --input server_list.json --output inventory/servers.private.json
python3 scripts/probe_servers.py --inventory inventory/servers.private.json --output reports/server_probe.json
python3 scripts/update_inventory_specs.py --inventory inventory/servers.private.json --probe reports/server_probe.json
python3 scripts/export_ansible_inventory.py --inventory inventory/servers.private.json --output inventory/ansible_hosts.private.yml
ansible-playbook -i inventory/ansible_hosts.private.yml playbooks/recurring/bootstrap_ssh_key.yml --limit new-host -e bootstrap_public_key_path=~/.ssh/id_ed25519.pub
python3 scripts/promote_ssh_key_auth.py --inventory inventory/servers.private.json --hosts new-host --private-key ~/.ssh/id_ed25519 --public-key ~/.ssh/id_ed25519.pub --drop-password
python3 scripts/export_ansible_inventory.py --inventory inventory/servers.private.json --output inventory/ansible_hosts.private.yml
```

## Notes

- The initial password is a bootstrap credential, not the desired steady state.
- Password login should be removed from the inventory after key authentication is verified.
- SSH key bootstrap does not automatically imply passwordless `sudo`.
- If a host uses `sudo-rs` or rejects Ansible's normal `become` prompt handling, document that host as requiring a privilege-escalation exception during mutating runs.
- Reboot actions on `sudo-rs` hosts may require a dedicated one-off playbook that triggers reboot through `sudo -S` instead of `ansible.builtin.reboot`.
- If the local machine does not yet have an SSH key pair, generate one before running the bootstrap playbook.
