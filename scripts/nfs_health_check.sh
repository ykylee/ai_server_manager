#!/bin/bash

NFS_SERVER="192.168.0.42"
MOUNT_POINT="/srv/gitea/shared"
ANSIBLE=/Users/yklee/Library/Python/3.9/bin/ansible
INV=inventory/ansible_hosts.private.yml

echo "=== Gitea HA Lab Health Check ==="
echo "Time: $(date '+%Y-%m-%d %H:%M:%S')"
echo ""

echo "--- deskpi1 (Gitea Node 1) ---"
$ANSIBLE -i $INV -m shell -a "mount | grep -q '$NFS_SERVER' && echo 'NFS: OK'" deskpi1 | grep -E "(CHANGED|OK)" || echo "NFS: not mounted"
echo ""

echo "--- deskpi2 (Gitea Node 2) ---"
$ANSIBLE -i $INV -m shell -a "mount | grep -q '$NFS_SERVER' && echo 'NFS: OK'" deskpi2 | grep -E "(CHANGED|OK)" || echo "NFS: not mounted"
echo ""

echo "--- dacpi (HAProxy) ---"
$ANSIBLE -i $INV -m shell -a "systemctl is-active haproxy" dacpi 2>&1 | tail -1
echo ""

echo "--- yklee-n5095 (PostgreSQL) ---"
$ANSIBLE -i $INV -m shell -a "systemctl is-active postgresql" yklee-n5095 2>&1 | tail -1
echo ""

echo "=== Gitea Containers ==="
$ANSIBLE -i $INV -m shell -a "docker ps --filter name=gitea" deskpi1 2>&1 | tail -1
$ANSIBLE -i $INV -m shell -a "docker ps --filter name=gitea" deskpi2 2>&1 | tail -1
echo ""

echo "=== Done ==="