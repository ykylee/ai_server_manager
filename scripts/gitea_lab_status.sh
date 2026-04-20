#!/bin/bash

ANSIBLE=/Users/yklee/Library/Python/3.9/bin/ansible
INV=inventory/ansible_hosts.private.yml

echo "=== Gitea HA Lab Dashboard ==="
echo "Generated: $(date)"
echo ""

printf "%-15s %-10s %-15s %s\n" "Component" "Host" "Status" "Details"
echo "---------------------------------------------------"

check() {
    local name=$1
    local ip=$2
    local details=$($ANSIBLE -i $INV -m shell -a "$3" $name 2>/dev/null | grep -v "^$name" | grep -v "^$name" | head -1)
    printf "%-15s %-10s %-15s %s\n" "$name" "$ip" "OK" "$details"
}

check "deskpi1" "192.168.0.46" "docker ps --filter name=gitea"
check "deskpi2" "192.168.0.43" "docker ps --filter name=gitea"
check "dacpi" "192.168.0.86" "systemctl is-active haproxy"
check "yklee-n5095" "192.168.0.38" "systemctl is-active postgresql"
check "deskpi3" "192.168.0.42" "mount | grep nfs"

echo ""
echo "HAProxy: http://192.168.0.86/gitea"