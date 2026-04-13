#!/usr/bin/env python3
"""Run the full reporting workflow end-to-end."""

from __future__ import annotations

import argparse
import subprocess
from pathlib import Path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run the fleet reporting workflow.")
    parser.add_argument(
        "--inventory",
        default="inventory/servers.private.json",
        help="Path to private inventory JSON",
    )
    parser.add_argument(
        "--probe-output",
        default="reports/server_probe.json",
        help="Path to probe result JSON",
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
        "--ansible-inventory",
        default="inventory/ansible_hosts.private.yml",
        help="Path to private Ansible inventory YAML",
    )
    parser.add_argument(
        "--skip-ansible-health-check",
        action="store_true",
        help="Skip the optional read-only Ansible health check step",
    )
    return parser.parse_args()


def run_step(cmd: list[str], cwd: Path) -> None:
    print(f"$ {' '.join(cmd)}", flush=True)
    subprocess.run(cmd, cwd=cwd, check=True)


def main() -> int:
    args = parse_args()
    cwd = Path.cwd()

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

    if not args.skip_ansible_health_check:
        run_step(
            [
                str(Path.home() / "Library/Python/3.9/bin/ansible-playbook"),
                "-i",
                args.ansible_inventory,
                "playbooks/recurring/health_check.yml",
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

    print(f"Markdown briefing: {args.briefing_markdown}", flush=True)
    print(f"JSON briefing: {args.briefing_json}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
