#!/usr/bin/env python3
"""Export a private Ansible inventory from the normalized inventory JSON."""

from __future__ import annotations

import argparse
import json
from pathlib import Path


def yaml_quote(value: str) -> str:
    escaped = value.replace("\\", "\\\\").replace('"', '\\"')
    return f'"{escaped}"'


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Export Ansible inventory YAML.")
    parser.add_argument("--inventory", required=True, help="Path to private inventory JSON")
    parser.add_argument("--output", required=True, help="Path to output Ansible inventory YAML")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    inventory = json.loads(Path(args.inventory).read_text(encoding="utf-8"))
    hosts = inventory.get("hosts", [])
    all_children: dict[str, list[dict[str, object]]] = {}
    exportable_hosts: list[dict[str, object]] = []

    for host in hosts:
        connection = host["connection"]
        auth = connection.get("auth", {})
        if not connection.get("host") or not connection.get("user"):
            continue
        if auth.get("method") not in {"password", "ssh_key"}:
            continue
        exportable_hosts.append(host)
        groups = host.get("management", {}).get("ansible_groups", ["all"])
        for group in groups:
            if group == "all":
                continue
            all_children.setdefault(group, []).append(host)

    lines: list[str] = [
        "all:",
        "  vars:",
        f"    ansible_connection: {yaml_quote(inventory.get('defaults', {}).get('transport', 'ssh'))}",
        "  hosts:",
    ]

    for host in exportable_hosts:
        connection = host["connection"]
        auth = connection.get("auth", {})
        lines.append(f"    {host['name']}:")
        lines.append(f"      ansible_host: {yaml_quote(connection.get('host', ''))}")
        lines.append(f"      ansible_user: {yaml_quote(connection.get('user', ''))}")
        if auth.get("method") == "password":
            lines.append(f"      ansible_password: {yaml_quote(auth.get('password', ''))}")
        if auth.get("method") == "ssh_key" and auth.get("ssh_private_key_path"):
            lines.append(
                f"      ansible_ssh_private_key_file: {yaml_quote(auth.get('ssh_private_key_path', ''))}"
            )
        if host.get("management", {}).get("become"):
            lines.append("      ansible_become: true")
        platform = host.get("platform")
        if platform:
            lines.append(f"      platform: {yaml_quote(platform)}")
        role = host.get("role")
        if role:
            lines.append(f"      role: {yaml_quote(role)}")
        platform_family = host.get("platform_family")
        if platform_family:
            lines.append(f"      platform_family: {yaml_quote(platform_family)}")

    if all_children:
        lines.append("  children:")
        for group in sorted(all_children):
            lines.append(f"    {group}:")
            lines.append("      hosts:")
            for host in all_children[group]:
                lines.append(f"        {host['name']}:")

    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
