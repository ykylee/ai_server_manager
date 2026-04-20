# NFS Failure Recovery Workflow

## Overview

This document outlines the recovery strategy for NFS storage failures affecting the Gitea HA Lab cluster.

## Architecture

```
┌─────────────┐     ┌─────────────┐
│  deskpi1   │     │  deskpi2   │
│ (Gitea)   │     │ (Gitea)   │
└─────┬─────┘     └─────┬─────┘
      │                 │
      └────────┬────────┘
               │ NFS mount
               ▼
      ┌────────────────────┐
      │ deskpi3 (NFS)      │
      │ 192.168.0.42       │
      │ /srv/external_ssd/ │
      │   gitea-shared    │
      └────────────────────┘
```

## Failure Scenarios

### 1. NFS Server Unreachable (deskpi3 down)

**Symptoms:**
- `df -h /srv/gitea/shared` hangs or fails
- Gitea container can't access `/data`
- `mount` shows stale mount points

**Detection:**
```bash
# From Gitea nodes
ansible -i inventory/ansible_hosts.private.yml -m ping deskpi1:deskpi2
ansible -i inventory/ansible_hosts.private.yml -m shell -a "df -h /srv/gitea/shared" deskpi1:deskpi2
```

**Impact:**
- Gitea becomes read-only or unusable
- Repository pushes fail
- Web UI may still work with cached data

**Recovery Options:**

#### Option A: Failover to Local Storage (Temporary)
1. Stop Gitea containers: `docker stop gitea`
2. Unmount stale NFS: `umount -f /srv/gitea/shared`
3. Recreate local directory: `mkdir -p /srv/gitea/shared`
4. Remount local (or skip NFS): Start Gitea with local volume
5. Update playbook for local-only mode

#### Option B: Switch NFS to backup server
1. Identify backup NFS server (e.g., deskpi4)
2. Export new share on backup server
3. Update mount on Gitea nodes
4. Restart Gitea containers

### 2. NFS Export Deleted/Modified

**Symptoms:**
- Export exists but empty
- Permission denied errors
- Data corruption detected

**Detection:**
```bash
# Check export on NFS server
ansible -i inventory/ansible_hosts.private.yml -m shell -a "ls -la /srv/external_ssd/gitea-shared" deskpi3

# Compare checksums
ansible -i inventory/ansible_hosts.private.yml -m shell -a "sha256sum /srv/external_ssd/gitea-shared/gitea/conf/app.ini" deskpi3
```

**Recovery:**
1. Restore from backup (if available)
2. Re-run NFS playbook: `ansible-playbook -i inventory/ansible_hosts.private.yml playbooks/recurring/nfs_server.yml --limit deskpi3 -e @inventory/lab_stack.private.yml`
3. Restart Gitea nodes

### 3. Network Partition

**Symptoms:**
- NFS server pingable but mount fails
- Timeout errors in dmesg

**Recovery:**
```bash
# Force unmount on Gitea nodes
ansible -i inventory/ansible_hosts.private.yml -m shell -a "umount -f /srv/gitea/shared" deskpi1:deskpi2
ansible -i inventory/ansible_hosts.private.yml -m shell -a "mount -a" deskpi1:deskpi2
```

## Automated Recovery

### Playbook: NFS Health Check

```bash
ansible-playbook -i inventory/ansible_hosts.private.yml playbooks/recurring/nfs_health_check.yml
```

Create `playbooks/recurring/nfs_health_check.yml`:

```yaml
---
- name: NFS health check for Gitea Lab
  hosts: deskpi1:deskpi2
  gather_facts: false
  vars:
    nfs_server: "192.168.0.42"
    nfs_export: "/srv/external_ssd/gitea-shared"
  tasks:
    - name: Check NFS mount
      ansible.builtin.shell: df -h /srv/gitea/shared | grep -c {{ nfs_server }}
      register: mount_check
      changed_when: false
      failed_when: mount_check.rc != 0

    - name: Report status
      debug:
        msg: "NFS mount {{ 'OK' if mount_check.rc == 0 else 'FAILED' }}"
```

### Playbook: NFS Failover

```bash
ansible-playbook -i inventory/ansible_hosts.private.yml playbooks/one_off/nfs_failover.yml -e new_nfs_server=192.168.0.41
```

## Monitoring

### Recommended Checks

1. **Mount presence**: Every 5 minutes
2. **Write test**: Every 15 minutes  
3. **Disk space**: Every 5 minutes
4. **Service health**: Every 5 minutes

### Health Check Script

```bash
#!/bin/bash
# Check NFS health for Gitea Lab

NFS_SERVER="192.168.0.42"
MOUNT_POINT="/srv/gitea/shared"

# Check mount
if ! mount | grep -q "$NFS_SERVER"; then
    echo "CRITICAL: NFS not mounted"
    exit 2
fi

# Check write
if ! touch "$MOUNT_POINT/.health_check" 2>/dev/null; then
    echo "CRITICAL: NFS not writable"
    rm -f "$MOUNT_POINT/.health_check"
    exit 2
fi

# Check space
USE_PCT=$(df -h "$MOUNT_POINT" | tail -1 | awk '{print $5}' | tr -d '%')
if [ "$USE_PCT" -gt 90 ]; then
    echo "WARNING: Disk space low ($USE_PCT%)"
    exit 1
fi

echo "OK: NFS healthy"
exit 0
```

## Backup Strategy

### Local Backups

- PostgreSQL: Daily dumps on yklee-n5095
- Gitea config: NFS shared directory (already backed up)
- Application data: NFS shared directory

### Offsite Backup

- Use `rsync` or `rclone` to backup NAS/cloud
- Schedule: Daily at 02:00

## Recovery Time Objectives

| Scenario | RTO (Recovery Time Objective) | RPO (Recovery Point Objective) |
|---|---|---|
| NFS server restart | 5 min | 0 |
| Network partition | 2 min | 0 |
| Disk failure | 30 min | 24 hours |
| Data corruption | 1 hour | 24 hours |

## Backup Strategy

### Current Gitea HA Lab Components

| Component | Host | Backup Method |
|---|---|---|
| PostgreSQL | yklee-n5095 | pg_dump (daily) |
| Redis | yklee-n5095 | RDB (AOF disabled) |
| Gitea data | deskpi3 (NFS) | rsync to NAS |
| Gitea config | deskpi3 (NFS) | rsync to NAS |

### Backup Scripts

#### PostgreSQL Backup
```bash
# Daily at 02:00
pg_dump -h 192.168.0.38 -U gitea -d gitea > /backup/gitea_$(date +%Y%m%d).sql
```

#### NFS Data Backup
```bash
# Daily at 03:00
rsync -avz deskpi3:/srv/external_ssd/gitea-shared /backup/nfs/
```

### Restore Procedures

#### Restore PostgreSQL
```bash
psql -h 192.168.0.38 -U gitea -d gitea < /backup/gitea_20260419.sql
```

#### Restore NFS Data
```bash
rsync -avz /backup/nfs/ deskpi3:/srv/external_ssd/gitea-shared/
```

### Backup Schedule

| Time | Task | Retention |
|---|---|---|
| 02:00 | PostgreSQL dump | 7 days |
| 03:00 | NFS rsync | 7 days |
| 04:00 | Cleanup old backups | - |

## Contacts

- NFS Server: deskpi3 (192.168.0.42)
- Gitea Nodes: deskpi1 (192.168.0.46), deskpi2 (192.168.0.43)
- HAProxy: dacpi (192.168.0.86)