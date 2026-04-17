# Application Management Workflow

## Goal

Extend server management so each host also carries an inventory of managed applications.

## Scope

This workflow should track:

- important `systemd` services that represent real applications
- running Docker containers
- application discovery timestamps

It should avoid cluttering the inventory with low-level OS services that are not meaningful management targets.
It should also prefer representative apps over dependent components when a stack contains helper services or internal databases.
End-user browsers, simple desktop utilities, games, and emulators should normally be excluded unless they are an explicit management target.

## Output

Application state should live in the `applications` field of each host inside `inventory/servers.private.json`.

## Discovery flow

### Phase 1. Probe application candidates

Run:

```bash
python3 scripts/probe_applications.py \
  --inventory inventory/servers.private.json \
  --output reports/application_probe.json
```

This reads host state over SSH and discovers:

- interesting enabled or running `systemd` services
- running Docker containers
- candidate applications that may later be filtered before inventory merge

### Phase 2. Merge into inventory

Run:

```bash
python3 scripts/update_inventory_applications.py \
  --inventory inventory/servers.private.json \
  --probe reports/application_probe.json
```

Each application entry should include:

- application name
- manager type such as `systemd` or `docker`
- current state
- discovery metadata

When multiple discovered items belong to the same stack:

- keep the representative application
- suppress helper components such as internal runtimes or app-specific sidecars where practical

## AI agent behavior

When managing applications:

- use discovery to understand what is currently present
- treat the discovered list as the current-state inventory
- use Ansible for state changes such as install, restart, enable, disable, and config rollout

When an application is newly discovered:

- keep the discovered record
- add richer metadata later only when needed
- avoid deleting entries just because they were temporarily stopped unless the operator confirms

## Suggested next step after discovery

- group applications by host
- decide which ones are intended management targets
- add app-specific playbooks for the important ones such as Plex, Docker workloads, reverse proxies, or VPN agents
