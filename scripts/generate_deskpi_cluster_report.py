#!/usr/bin/env python3
"""Generate a dedicated briefing for the deskpi cluster."""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Generate a deskpi cluster briefing.")
    parser.add_argument("--inventory", required=True, help="Path to private inventory JSON")
    parser.add_argument("--markdown-output", required=True, help="Path to write Markdown briefing")
    parser.add_argument("--json-output", required=True, help="Path to write JSON summary")
    return parser.parse_args()


def summarize_external_volume(storage: dict[str, object]) -> dict[str, object]:
    volumes = storage.get("external_volumes", []) or []
    usage = storage.get("external_ssd_usage", []) or []
    volume = volumes[0] if volumes else {}
    usage_entry = usage[0] if usage else {}
    return {
        "path": volume.get("path"),
        "mountpoint": volume.get("mountpoint"),
        "uuid": volume.get("uuid"),
        "fstype": volume.get("fstype"),
        "size": usage_entry.get("size"),
        "used": usage_entry.get("used"),
        "available": usage_entry.get("available"),
        "use_percent": usage_entry.get("use_percent"),
    }


def summarize_host(host: dict[str, object]) -> dict[str, object]:
    spec = host.get("spec", {})
    hardware = spec.get("hardware", {})
    storage = spec.get("storage", {})
    observed = host.get("observed_state", {})
    connection = host.get("connection", {})

    return {
        "name": host.get("name"),
        "host": connection.get("host"),
        "platform": host.get("platform"),
        "kernel": spec.get("os", {}).get("kernel"),
        "reachable": observed.get("reachable"),
        "reboot_required": observed.get("reboot_required"),
        "cpu_model": hardware.get("cpu_model"),
        "cpu_cores": hardware.get("cpu_cores"),
        "memory_gib": hardware.get("memory_gib"),
        "root_total": storage.get("root_total"),
        "root_used": storage.get("root_used"),
        "root_free": storage.get("root_free"),
        "root_use_percent": storage.get("root_use_percent"),
        "failed_services": observed.get("failed_services"),
        "load_average": observed.get("load_average"),
        "last_probe_at": observed.get("last_probe_at"),
        "external_ssd": summarize_external_volume(storage),
    }


def build_summary(inventory: dict[str, object]) -> dict[str, object]:
    hosts = [
        summarize_host(host)
        for host in inventory.get("hosts", [])
        if str(host.get("name", "")).startswith("deskpi")
    ]
    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "host_count": len(hosts),
        "hosts": hosts,
    }


def render_markdown(summary: dict[str, object]) -> str:
    lines = [
        "# DeskPi Cluster Briefing",
        "",
        f"Generated at: `{summary['generated_at']}`",
        "",
        f"Cluster nodes: `{summary['host_count']}`",
        "",
        "## Node Summary",
        "",
        "| Host | IP | Reachable | Reboot | Root Disk | External SSD | UUID |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ]

    for host in summary["hosts"]:
        external = host["external_ssd"]
        root_disk = f"{host['root_used']} / {host['root_total']} ({host['root_use_percent']})"
        external_usage = "-"
        if external.get("size"):
            external_usage = (
                f"{external.get('used')} / {external.get('size')} ({external.get('use_percent')})"
            )
        lines.append(
            f"| {host['name']} | {host['host']} | {host['reachable']} | {host['reboot_required']} | {root_disk} | {external_usage} | {external.get('uuid') or '-'} |"
        )

    lines.append("")
    lines.append("## Node Notes")
    lines.append("")

    for host in summary["hosts"]:
        external = host["external_ssd"]
        lines.append(f"### {host['name']}")
        lines.append("")
        lines.append(f"- IP: `{host['host']}`")
        lines.append(f"- Platform: `{host['platform']}`")
        lines.append(f"- Kernel: `{host['kernel']}`")
        lines.append(f"- CPU: `{host['cpu_model']}`")
        lines.append(f"- Memory: `{host['memory_gib']} GiB`")
        lines.append(
            f"- Root disk: `{host['root_used']} / {host['root_total']} used ({host['root_use_percent']}, {host['root_free']} free)`"
        )
        lines.append(f"- Reachable: `{host['reachable']}`")
        lines.append(f"- Failed services: `{host['failed_services']}`")
        lines.append(f"- Reboot required: `{host['reboot_required']}`")
        lines.append(f"- Load average: `{host['load_average']}`")
        lines.append(f"- Last probe: `{host['last_probe_at']}`")
        if external.get("path"):
            lines.append(f"- External SSD device: `{external.get('path')}`")
            lines.append(f"- External SSD mount: `{external.get('mountpoint')}`")
            lines.append(f"- External SSD UUID: `{external.get('uuid')}`")
            lines.append(f"- External SSD filesystem: `{external.get('fstype')}`")
            lines.append(
                "- External SSD usage: "
                f"`{external.get('used')} / {external.get('size')} used "
                f"({external.get('use_percent')}, {external.get('available')} free)`"
            )
        else:
            lines.append("- External SSD: `not detected`")
        lines.append("")

    return "\n".join(lines)


def main() -> int:
    args = parse_args()
    inventory = json.loads(Path(args.inventory).read_text(encoding="utf-8"))
    summary = build_summary(inventory)

    markdown_path = Path(args.markdown_output)
    json_path = Path(args.json_output)
    markdown_path.parent.mkdir(parents=True, exist_ok=True)
    json_path.parent.mkdir(parents=True, exist_ok=True)

    markdown_path.write_text(render_markdown(summary) + "\n", encoding="utf-8")
    json_path.write_text(json.dumps(summary, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
