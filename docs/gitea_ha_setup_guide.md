# Gitea HA Lab Setup Guide

## Overview

Gitea HA Lab is a high-availability Git service deployed across multiple nodes with load balancing via HAProxy and Redis for distributed session/cache management.

## Architecture

```
                    ┌─────────────────┐
                    │   Tailscale IP  │
                    │ 100.90.113.29  │
                    └────────┬────────┘
                             │
                    ┌────────▼────────┐
                    │  HAProxy (plex) │
                    │   port 80      │
                    └────────┬────────┘
                             │
              ┌──────────────┼──────────────┐
              │              │              │
        ┌─────▼─────┐ ┌────▼────┐ ┌────▼────┐
        │ deskpi1   │ │ deskpi2  │ │  ...    │
        │ 192.168.0 │ │ 192.168. │ │         │
        │ .46:3000  │ │ .43:3000 │ │         │
        └─────┬─────┘ └────┬────┘ └─────────┘
             │            │
        NFS ─┴───────────┘
        (deskpi3)
```

## Components

| Component | Host | Purpose |
|-----------|------|---------|
| Gitea Node 1 | deskpi1 (192.168.0.46:3000) | Primary Git service |
| Gitea Node 2 | deskpi2 (192.168.0.43:3000) | Secondary Git service |
| NFS Storage | deskpi3 (192.168.0.42) | Shared data storage |
| HAProxy | plex (100.90.113.29) | Load balancer |
| PostgreSQL | yklee-n5095 (192.168.0.38:5432) | Database |
| Redis | yklee-n5095 (192.168.0.38:6379) | Session/Cache/Queue |

## Prerequisites

- 2+ ARM devices (deskpi series) or equivalent
- 1 x86 server for HAProxy (plex)
- 1 server for PostgreSQL + Redis (yklee-n5095)
- Tailscale installed on HAProxy server
- NFS server for shared storage

## Installation Steps

### 1. NFS Server Setup (deskpi3)

```bash
# Install NFS server
sudo apt-get install nfs-kernel-server

# Create gitea-shared directory
sudo mkdir -p /srv/external_ssd/gitea-shared
sudo chown -R pi:pi /srv/external_ssd/gitea-shared

# Export in /etc/exports
/srv/external_ssd/gitea-shared 192.168.0.0/24(rw,sync,no_subtree_check,no_root_squash)

# Restart NFS
sudo systemctl restart nfs-kernel-server
```

### 2. Mount NFS on Gitea Nodes

```bash
# Add to /etc/fstab
192.168.0.42:/srv/external_ssd/gitea-shared /srv/gitea/shared nfs4 defaults,_netdev 0 0

# Mount
sudo mount -a
```

### 3. PostgreSQL Setup (yklee-n5095)

```bash
# Install PostgreSQL
sudo apt-get install postgresql postgresql-contrib

# Create database
sudo -u postgres createuser gitea
sudo -u postgres createdb gitea -O gitea

# Set password
sudo -u postgres psql -c "ALTER USER gitea WITH PASSWORD 'your_password';"
```

### 4. Redis Setup (yklee-n5095)

```bash
# Install Redis
sudo apt-get install redis-server

# Configure in /etc/redis/redis.conf
bind 0.0.0.0
port 6379
protected-mode no

# Restart
sudo systemctl restart redis-server
```

### 5. Deploy Gitea Nodes

Create systemd service on each Gitea node:

```bash
# /etc/systemd/system/gitea.service
[Unit]
Description=Gitea Docker Container
Requires=docker.service
After=docker.service network-online.target

[Service]
Restart=always
RestartSec=10
ExecStartPre=-/usr/bin/docker stop gitea
ExecStartPre=-/usr/bin/docker rm gitea
ExecStart=/usr/bin/docker run --name gitea \
  -p 3000:3000 -p 2222:22 \
  -v /srv/gitea/shared:/data \
  -v /etc/localtime:/etc/localtime:ro \
  -e GITEA__CACHE__HOST=redis://192.168.0.38:6379/1 \
  -e GITEA__SESSION__PROVIDER_CONFIG=redis://192.168.0.38:6379/2 \
  -e GITEA__QUEUE__CONN_STR=redis://192.168.0.38:6379/0 \
  gitea/gitea:latest

[Install]
WantedBy=multi-user.target
```

```bash
# Enable and start
sudo systemctl daemon-reload
sudo systemctl enable gitea
sudo systemctl start gitea
```

### 6. HAProxy Setup (plex)

Install and configure HAProxy:

```bash
sudo apt-get install haproxy

# /etc/haproxy/haproxy.cfg
global
    daemon

defaults
    mode http
    timeout connect 5s
    timeout client 30s
    timeout server 30s

frontend gitea_http
    bind *:80
    acl is_gitea path_beg /gitea
    use_backend gitea_nodes if is_gitea

backend gitea_nodes
    balance roundrobin
    http-request set-path %[path,regsub(^/gitea,/,)]
    server deskpi1 192.168.0.46:3000 check
    server deskpi2 192.168.0.43:3000 check
```

```bash
sudo systemctl enable haproxy
sudo systemctl start haproxy
```

### 7. Tailscale Setup

On plex server:

```bash
# Install Tailscale
curl -fsSL https://tailscale.com/install.sh | sh

# Start Tailscale
sudo tailscale up --advertise-exit-node

# Note the Tailscale IP (e.g., 100.90.113.29)
tailscale ip -4
```

## Access URLs

| Service | URL |
|--------|-----|
| Gitea (via Tailscale) | http://100.90.113.29/gitea |
| Gitea (local via HAProxy) | http://plex/gitea |
| Gitea direct (node 1) | http://deskpi1:3000 |
| Grafana | http://plex:3001 |

## Redis Configuration

Redis is used for three purposes:

| DB | Purpose |
|----|---------|
| DB 0 | Queue |
| DB 1 | Cache |
| DB 2 | Session |

Environment variables for Gitea:
```
GITEA__QUEUE__CONN_STR=redis://192.168.0.38:6379/0
GITEA__CACHE__HOST=redis://192.168.0.38:6379/1
GITEA__SESSION__PROVIDER_CONFIG=redis://192.168.0.38:6379/2
```

## Troubleshooting

### Check Gitea status
```bash
docker ps
docker logs gitea
```

### Check HAProxy status
```bash
systemctl status haproxy
journalctl -u haproxy -n 50
```

### Check Redis connectivity
```bash
redis-cli -h 192.168.0.38 ping
```

### Check NFS mount
```bash
mount | grep gitea
df -h /srv/gitea/shared
```

### Restart services
```bash
# Gitea node
sudo systemctl restart gitea

# HAProxy
sudo systemctl restart haproxy
```

## Backup

### Gitea data backup (from NFS mount)
```bash
tar -czf gitea-backup-$(date +%Y%m%d).tar.gz /srv/gitea/shared
```

### Database backup
```bash
pg_dump -h 192.168.0.38 -U gitea gitea > gitea-db-$(date +%Y%m%d).sql
```

## References

- Playbooks: `playbooks/recurring/gitea_docker_node.yml`
- HAProxy: `playbooks/recurring/haproxy_gitea.yml`
- Monitoring: `playbooks/recurring/grafana_prometheus.yml`