#!/usr/bin/env python3
"""Run the full onboarding workflow for one or more hosts."""

from __future__ import annotations

import argparse
import json
import subprocess
from pathlib import Path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Run full onboarding from probe through reporting for selected hosts."
    )
    parser.add_argument(
        "--hosts",
        required=True,
        help="Comma-separated host names to onboard",
    )
    parser.add_argument(
        "--inventory",
        default="inventory/servers.private.json",
        help="Path to private inventory JSON",
    )
    parser.add_argument(
        "--ansible-inventory",
        default="inventory/ansible_hosts.private.yml",
        help="Path to private Ansible inventory YAML",
    )
    parser.add_argument(
        "--probe-output",
        default="reports/server_probe.json",
        help="Path to probe result JSON",
    )
    parser.add_argument(
        "--application-probe-output",
        default="reports/application_probe.json",
        help="Path to application probe result JSON",
    )
    parser.add_argument(
        "--briefing-markdown",
        default="reports/status_briefing.md",
        help="Path to Markdown briefing output",
    )
    parser.add_argument(
        "--briefing-json",
        default="reports/status_briefing.json",
        help="Path to JSON briefing output",
    )
    parser.add_argument(
        "--private-key",
        default=str(Path.home() / ".ssh/id_ed25519"),
        help="Path to SSH private key used after bootstrap",
    )
    parser.add_argument(
        "--public-key",
        default=str(Path.home() / ".ssh/id_ed25519.pub"),
        help="Path to SSH public key used for bootstrap",
    )
    parser.add_argument(
        "--skip-ssh-bootstrap",
        action="store_true",
        help="Skip SSH key bootstrap and promotion",
    )
    parser.add_argument(
        "--skip-application-discovery",
        action="store_true",
        help="Skip application discovery steps",
    )
    parser.add_argument(
        "--skip-health-check",
        action="store_true",
        help="Skip the read-only Ansible health check step",
    )
    return parser.parse_args()


def run_step(cmd: list[str], cwd: Path) -> None:
    print(f"$ {' '.join(cmd)}", flush=True)
    subprocess.run(cmd, cwd=cwd, check=True)


def build_host_limit(hosts: list[str]) -> str:
    return ",".join(hosts)


def load_inventory(path: Path) -> dict[str, object]:
    return json.loads(path.read_text(encoding="utf-8"))


def hosts_requiring_bootstrap(inventory: dict[str, object], selected_hosts: set[str]) -> list[str]:
    pending: list[str] = []
    for host in inventory.get("hosts", []):
        if host.get("name") not in selected_hosts:
            continue
        auth = host.get("connection", {}).get("auth", {})
        if auth.get("method") == "password":
            pending.append(host["name"])
    return pending


def verify_key_login(inventory: dict[str, object], hosts: list[str], private_key: str, cwd: Path) -> None:
    hosts_by_name = {host["name"]: host for host in inventory.get("hosts", [])}
    for host_name in hosts:
        host = hosts_by_name[host_name]
        connection = host["connection"]
        target = f"{connection['user']}@{connection['host']}"
        run_step(
            [
                "ssh",
                "-i",
                private_key,
                "-o",
                "BatchMode=yes",
                "-o",
                "StrictHostKeyChecking=no",
                target,
                "hostname",
            ],
            cwd,
        )


def main() -> int:
    args = parse_args()
    cwd = Path.cwd()
    inventory_path = Path(args.inventory)
    selected_hosts = [host.strip() for host in args.hosts.split(",") if host.strip()]
    selected_host_set = set(selected_hosts)
    host_limit = build_host_limit(selected_hosts)

    run_step(
        [
            "python3",
            "scripts/probe_servers.py",
            "--inventory",
            args.inventory,
            "--output",
            args.probe_output,
        ],
        cwd,
    )
    run_step(
        [
            "python3",
            "scripts/update_inventory_specs.py",
            "--inventory",
            args.inventory,
            "--probe",
            args.probe_output,
        ],
        cwd,
    )
    run_step(
        [
            "python3",
            "scripts/export_ansible_inventory.py",
            "--inventory",
            args.inventory,
            "--output",
            args.ansible_inventory,
        ],
        cwd,
    )

    inventory = load_inventory(inventory_path)
    bootstrap_hosts = hosts_requiring_bootstrap(inventory, selected_host_set)
    if bootstrap_hosts and not args.skip_ssh_bootstrap:
        bootstrap_limit = build_host_limit(bootstrap_hosts)
        run_step(
            [
                str(Path.home() / "Library/Python/3.9/bin/ansible-playbook"),
                "-i",
                args.ansible_inventory,
                "playbooks/recurring/bootstrap_ssh_key.yml",
                "--limit",
                bootstrap_limit,
                "-e",
                f"bootstrap_public_key_path={args.public_key}",
            ],
            cwd,
        )
        run_step(
            [
                "python3",
                "scripts/promote_ssh_key_auth.py",
                "--inventory",
                args.inventory,
                "--hosts",
                bootstrap_limit,
                "--private-key",
                args.private_key,
                "--public-key",
                args.public_key,
                "--drop-password",
            ],
            cwd,
        )
        run_step(
            [
                "python3",
                "scripts/export_ansible_inventory.py",
                "--inventory",
                args.inventory,
                "--output",
                args.ansible_inventory,
            ],
            cwd,
        )
        inventory = load_inventory(inventory_path)
        verify_key_login(inventory, bootstrap_hosts, args.private_key, cwd)

    if not args.skip_application_discovery:
        run_step(
            [
                "python3",
                "scripts/probe_applications.py",
                "--inventory",
                args.inventory,
                "--output",
                args.application_probe_output,
            ],
            cwd,
        )
        run_step(
            [
                "python3",
                "scripts/update_inventory_applications.py",
                "--inventory",
                args.inventory,
                "--probe",
                args.application_probe_output,
            ],
            cwd,
        )

    if not args.skip_health_check:
        run_step(
            [
                str(Path.home() / "Library/Python/3.9/bin/ansible-playbook"),
                "-i",
                args.ansible_inventory,
                "playbooks/recurring/health_check.yml",
                "--limit",
                host_limit,
                "-e",
                "ansible_become=false",
            ],
            cwd,
        )

    run_step(
        [
            "python3",
            "scripts/generate_status_report.py",
            "--inventory",
            args.inventory,
            "--markdown-output",
            args.briefing_markdown,
            "--json-output",
            args.briefing_json,
        ],
        cwd,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
